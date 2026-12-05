"""Strict, auditable reconstruction of ordered lab scan SYNs for declared pools.

This is deliberately restricted to the recorded no-retry low-intensity protocol.
Ambiguous or incomplete matches fail instead of guessing labels from features.
"""
import csv
import ipaddress
import json
from pathlib import Path

from scapy.layers.inet import IP, TCP
from scapy.utils import PcapReader
import yaml

from models.data import sha256


def expand_ports(spec):
    ports = []
    for part in spec.split(','):
        a, _, b = part.partition('-')
        ports.extend(range(int(a), int(b or a) + 1))
    if len(ports) != len(set(ports)) or any(not 1 <= p <= 65535 for p in ports):
        raise ValueError('Invalid scan ports')
    return sorted(ports)


def match_scan(flows, scan, anchor_port, tolerance):
    if scan['status'] != 'completed' or scan['returncode'] != 0:
        raise ValueError('Scan did not complete successfully')
    settings = scan['settings']
    if settings['max_retries'] != 0 or '-r' not in scan['command']:
        raise ValueError('Only ordered, no-retry scans can be reconstructed')
    ports = expand_ports(settings['ports'])
    if anchor_port not in ports:
        raise ValueError('Anchor port absent from scan')
    delay = settings['delay_milliseconds'] / 1000
    if not 0 < tolerance < delay / 2:
        raise ValueError('Matching tolerance must be positive and below half the delay')
    eligible = [f for f in flows if scan['start_timestamp'] <= f['timestamp'] < scan['end_timestamp']
                and f['target'] in scan['targets'] and not f['has_payload']]
    matched = []
    for target in scan['targets']:
        anchors = [f for f in eligible if f['target'] == target and f['port'] == anchor_port]
        if len(anchors) != 1:
            raise ValueError('Missing or ambiguous scan anchor')
        anchor = anchors[0]['timestamp']
        for index, port in enumerate(ports):
            expected = anchor + (index - ports.index(anchor_port)) * delay
            candidates = [f for f in eligible if f['target'] == target and f['port'] == port
                          and abs(f['timestamp'] - expected) <= tolerance]
            if len(candidates) != 1:
                raise ValueError('Missing or ambiguous scan flow; refuse inferred labels')
            matched.append(candidates[0])
    return matched


def reconstruct(session_dir, output, repair_config, *, network='network_a', role='training', source_manifest=None):
    session_dir, output = Path(session_dir).resolve(), Path(output).resolve()
    config_path = session_dir/'config.yaml'
    frozen = yaml.safe_load(config_path.read_text())
    controls = yaml.safe_load(Path(repair_config).read_text())
    spec = controls.get('packet_labeling', controls.get('training_repair'))
    if spec is None:
        raise ValueError('Packet labeling controls required')
    source_path = Path(source_manifest).resolve() if source_manifest else session_dir/'finalized/dataset.json'
    source = json.loads(source_path.read_text())
    if (network, role) not in (('network_a','training'), ('network_b','adaptation'), ('network_b','evaluation')):
        raise ValueError('Unsupported packet-label partition')
    if source['network'] != network or source['role'] != role:
        raise ValueError('Repair accepts A training only by default; other partitions require an explicit matching network and role')
    csv_path = source_path.parent/source['csv']
    pcap = source_path.parent/'capture.sorted.pcap'
    if sha256(csv_path) != source['sha256'] or sha256(pcap) != source['pcap_sha256']:
        raise ValueError('Source capture or dataset changed')
    if sha256(config_path) != source['config_sha256']:
        raise ValueError('Frozen config changed')
    anchor = spec['anchor_port']
    benign = set(frozen['network']['server_ports']) | set(frozen['network']['closed_server_ports'])
    if anchor in benign:
        raise ValueError('Anchor must be exclusive to the scan protocol')
    client = str(ipaddress.ip_interface(frozen['network']['client_address']).ip)
    flows, active = [], {}
    with PcapReader(str(pcap)) as packets:
        for packet in packets:
            if IP not in packet or TCP not in packet or packet[IP].src != client:
                continue
            tcp = packet[TCP]
            key = (int(tcp.sport), packet[IP].dst, int(tcp.dport))
            if int(tcp.flags) & 0x12 == 0x02:
                # Retransmissions retain the same sequence number. Port reuse
                # creates a new flow and must not inherit old payload evidence.
                if key not in active or active[key]['sequence'] != int(tcp.seq):
                    flow = dict(timestamp=float(packet.time), source=client,
                                source_port=int(tcp.sport), target=packet[IP].dst,
                                port=int(tcp.dport), sequence=int(tcp.seq), has_payload=False)
                    active[key] = flow
                    flows.append(flow)
            if key in active and bytes(tcp.payload):
                active[key]['has_payload'] = True
    matched, scans = [], []
    for entry in source['scan_metadata']:
        path = session_dir/Path(entry['path']).name
        if sha256(path) != entry['sha256']:
            raise ValueError('Scan metadata changed')
        scan = json.loads(path.read_text())
        if (scan['network'] != network or scan['run_id'] not in source['run_ids']
                or scan['config_sha256'] != source['config_sha256']):
            raise ValueError('Scan provenance mismatch')
        selected = match_scan(flows, scan, anchor, spec['match_tolerance_seconds'])
        matched.extend(selected)
        scans.append(dict(scan_id=scan['scan_id'], metadata_sha256=entry['sha256'], flows=selected))
    width = frozen['capture']['window_seconds']
    positive = {int(f['timestamp']//width)*width for f in matched}
    with csv_path.open(newline='') as stream:
        reader = csv.DictReader(stream)
        fields, rows = reader.fieldnames, list(reader)
    changes = []
    for index,row in enumerate(rows):
        label = int(float(row['window_start']) in positive)
        if label != int(row['IS_SCAN']):
            changes.append(dict(index=index, window_start=row['window_start'],
                                previous=int(row['IS_SCAN']), corrected=label))
        row['IS_SCAN'] = str(label)
    if not positive <= {int(float(r['window_start'])) for r in rows}:
        raise ValueError('Attributed scan lies outside fully observed windows')
    target = output.with_suffix('.csv')
    if output.exists() or target.exists():
        raise FileExistsError('Preserve original and prior repaired datasets')
    output.parent.mkdir(parents=True, exist_ok=True)
    with target.open('x', newline='') as stream:
        writer = csv.DictWriter(stream, fieldnames=fields)
        writer.writeheader()
        writer.writerows(rows)
    audit_path = output.with_name(output.stem+'-packet-audit.json')
    audit_path.write_text(json.dumps(dict(scans=scans, changes=changes,
        policy='Window contains at least one protocol-attributed scan SYN',
        restriction='Ordered no-retry lab scan; unique anchor, cadence and no payload required; ambiguous matches rejected',
        source_manifest_sha256=sha256(source_path), repair_config_sha256=sha256(repair_config)), indent=2)+'\n')
    manifest = {**source, 'csv':target.name, 'sha256':sha256(target),
                'positive_windows':sum(int(r['IS_SCAN']) for r in rows),
                'label_policy':'window contains a protocol-attributed scan SYN',
                'original_manifest':str(source_path), 'original_manifest_sha256':sha256(source_path),
                'packet_label_audit':str(audit_path), 'packet_label_audit_sha256':sha256(audit_path)}
    output.write_text(json.dumps(manifest,indent=2)+'\n')
    return manifest
