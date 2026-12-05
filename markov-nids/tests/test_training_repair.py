import csv
import json
from pathlib import Path

import numpy as np
import pytest
from scapy.layers.inet import IP, TCP
from scapy.utils import wrpcap
import yaml

from features.scan_packets import match_scan, reconstruct
from models.data import sha256
from models.diagnostics import training_diagnostics
from models.mlp import FEATURES


def protocol():
    scan=dict(status='completed',returncode=0,command=['nmap','-r'],
              settings=dict(ports='21-25,80,443,8080',delay_milliseconds=3000,max_retries=0),
              start_timestamp=7.,end_timestamp=31.1,targets=['10.64.0.11'])
    flows=[dict(timestamp=10.+i*3,port=p,target='10.64.0.11',has_payload=False)
           for i,p in enumerate([21,22,23,24,25,80,443,8080])]
    return scan,flows


def test_scan_matching_requires_complete_unambiguous_protocol():
    scan,flows=protocol()
    assert len(match_scan(flows,scan,24,.1))==8
    with pytest.raises(ValueError,match='Missing or ambiguous scan flow'):
        match_scan(flows[:-1],scan,24,.1)
    with pytest.raises(ValueError,match='ambiguous scan flow'):
        match_scan(flows+[dict(flows[0])],scan,24,.1)
    with pytest.raises(ValueError,match='anchor'):
        match_scan([f for f in flows if f['port']!=24],scan,24,.1)
    flows[0]['has_payload']=True
    with pytest.raises(ValueError,match='scan flow'):
        match_scan(flows,scan,24,.1)


def test_slow_scan_retains_complete_packet_attribution():
    scan,flows=protocol()
    scan['settings']['delay_milliseconds']=10000
    scan['end_timestamp']=88.
    for i,flow in enumerate(flows):
        flow['timestamp']=17.+i*10
    selected=match_scan(flows,scan,24,.1)
    assert len(selected)==8
    assert selected[0]['timestamp']==17.
    assert selected[-1]['timestamp']==87.


def test_packet_labels_exclude_process_startup_and_preserve_features(tmp_path):
    session=tmp_path/'session'
    finalized=session/'finalized'
    finalized.mkdir(parents=True)
    config=dict(network=dict(client_address='10.63.0.2/24',server_ports=[21,22,80,443,8080],
                             closed_server_ports=[23,25]),capture=dict(window_seconds=10))
    cp=session/'config.yaml'
    cp.write_text(yaml.safe_dump(config))
    repair_config=tmp_path/'repair.yaml'
    repair_config.write_text(yaml.safe_dump(dict(training_repair=dict(anchor_port=24,match_tolerance_seconds=.1))))
    scan,flows=protocol()
    scan.update(network='network_a',run_id='a1',config_sha256=sha256(cp),scan_id='scan1')
    sp=session/'scan-1.json'
    sp.write_text(json.dumps(scan))
    packets=[]
    for i,flow in enumerate(flows):
        packet=IP(src='10.63.0.2',dst=flow['target'])/TCP(sport=40000+i,dport=flow['port'],flags='S',seq=i)
        packet.time=flow['timestamp']
        packets.append(packet)
    pcap=finalized/'capture.sorted.pcap'
    wrpcap(str(pcap),packets)
    csv_path=finalized/'dataset.csv'
    with csv_path.open('w',newline='') as stream:
        writer=csv.writer(stream)
        writer.writerow(['window_start','window_end',*FEATURES,'IS_SCAN','run_id'])
        for i in range(4):writer.writerow([i*10,(i+1)*10,1,1,1,0,1,'a1'])
    manifest=dict(network='network_a',role='training',run_ids=['a1'],csv=csv_path.name,
                  sha256=sha256(csv_path),pcap_sha256=sha256(pcap),config_sha256=sha256(cp),
                  scan_metadata=[dict(path=str(sp),sha256=sha256(sp))])
    mp=finalized/'dataset.json'
    mp.write_text(json.dumps(manifest))
    before={p:sha256(p) for p in (csv_path,mp,pcap)}
    result=reconstruct(session,tmp_path/'derived.json',repair_config)
    rows=list(csv.DictReader((tmp_path/'derived.csv').open()))
    assert [r['IS_SCAN'] for r in rows]==['0','1','1','1']
    assert result['positive_windows']==3
    assert all(r[FEATURES[0]]=='1' for r in rows)
    assert all(sha256(p)==h for p,h in before.items())
    manifest.update(network='network_b',role='evaluation')
    mp.write_text(json.dumps(manifest))
    with pytest.raises(ValueError,match='A training only'):
        reconstruct(session,tmp_path/'forbidden.json',repair_config)
    scan['network']='network_b'
    sp.write_text(json.dumps(scan))
    manifest['scan_metadata'][0]['sha256']=sha256(sp)
    mp.write_text(json.dumps(manifest))
    result=reconstruct(session,tmp_path/'b-explicit.json',repair_config,
                       network='network_b',role='evaluation')
    assert result['network']=='network_b' and result['role']=='evaluation'
    assert result['positive_windows']==3
    with pytest.raises(ValueError,match='explicit matching'):
        reconstruct(session,tmp_path/'wrong-role.json',repair_config,
                    network='network_b',role='adaptation')


def test_diagnostics_expose_impossible_perfect_fit():
    class Model:
        loss_history=[.8,.7]
        def predict_proba(self,x):return np.array([.4,.4,.8])
        def predict(self,x):return (self.predict_proba(x)>=.5).astype(int)
    x=np.array([[1,1,1,0],[1,1,1,0],[3,3,2,1]],dtype=float)
    report=training_diagnostics(Model(),x,np.array([0,1,1]))
    assert report['minimum_unavoidable_errors']==1
    assert report['maximum_possible_training_accuracy']==pytest.approx(2/3)
    assert report['conflicting_inputs'][0]['indices']==[0,1]
    assert report['missed_positive_rows'][0]['index']==1
