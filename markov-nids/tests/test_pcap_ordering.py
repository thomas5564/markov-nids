import json
from pathlib import Path
import struct
from unittest.mock import patch

import pytest
from scapy.layers.inet import IP, TCP
from scapy.layers.l2 import Ether
from scapy.utils import wrpcap
import yaml

from models.data import sha256
from traffic.order_pcap import sort_pcap, records
from traffic.finalize_session import finalize


def test_packet_policy_finalization_returns_audited_dataset(tmp_path):
    import yaml
    from scapy.layers.inet import IP, TCP
    from scapy.utils import wrpcap
    from models.data import sha256
    config=yaml.safe_load((Path(__file__).parents[1]/'config.yaml').read_text())
    config['collection']['label_policy']='scan_syn'
    config['packet_labeling']={'anchor_port':24,'match_tolerance_seconds':.1}
    cp=tmp_path/'config.yaml'
    cp.write_text(yaml.safe_dump(config))
    scan=dict(kind='lab_scan',IS_SCAN=1,scan_id='scan1',network='network_b',run_id='b1',
              config_sha256=sha256(cp),status='completed',returncode=0,
              start_timestamp=17.,end_timestamp=41.1,targets=['10.64.0.11'],
              command=['nmap','-r'],settings=dict(ports='21-25,80,443,8080',
                                                delay_milliseconds=3000,max_retries=0))
    (tmp_path/'scan-1.json').write_text(json.dumps(scan))
    packets=[]
    for index,(timestamp,port) in enumerate([(1.,80)]+[(20.+3*i,p) for i,p in enumerate([21,22,23,24,25,80,443,8080])]+[(62.,80)]):
        packet=IP(src='10.63.0.2',dst='10.64.0.11')/TCP(sport=40000+index,dport=port,seq=index,flags='S')
        packet.time=timestamp
        packets.append(packet)
    wrpcap(str(tmp_path/'capture.pcap'),packets)
    (tmp_path/'session-status.json').write_text(json.dumps(dict(network='network_b',role='adaptation',
        run_id='b1',config_sha256=sha256(cp),clock_stability_checked=True,status='captured',scan_offsets_seconds=[17.])))
    (tmp_path/'benign.json').write_text(json.dumps(dict(network='network_b',config_sha256=sha256(cp))))
    (tmp_path/'clock.jsonl').write_text('\n'.join(json.dumps(dict(error_seconds=0.)) for _ in range(2)))
    result=finalize(tmp_path)
    assert result.name=='packet-dataset.json'
    corrected=json.loads(result.read_text())
    original=json.loads((result.parent/'dataset.json').read_text())
    assert original['positive_windows']==4 and corrected['positive_windows']==3
    finalization=json.loads((result.parent/'finalization.json').read_text())
    assert finalization['dataset_sha256']==sha256(result)
    assert Path(finalization['dataset_manifest'])==result

CONFIG=Path(__file__).parents[1]/'config.yaml'


@pytest.mark.parametrize('endian,nano', [('<',False),('>',False),('<',True),('>',True)])
def test_stable_sort_preserves_every_record_and_precision(tmp_path,endian,nano):
    magic = {('<',False):b'\xd4\xc3\xb2\xa1',('>',False):b'\xa1\xb2\xc3\xd4',
             ('<',True):b'\x4d\x3c\xb2\xa1',('>',True):b'\xa1\xb2\x3c\x4d'}[endian,nano]
    header=magic+struct.pack(endian+'HHIIII',2,4,0,0,65535,1)
    source=tmp_path/'raw.pcap';target=tmp_path/'ordered.pcap'
    stamps=[(100,20),(99,30),(100,20),(101,10),(98,9),(100,20),(100,19)]
    with source.open('wb') as f:
        f.write(header)
        for i,(sec,fraction) in enumerate(stamps):
            f.write(struct.pack(endian+'IIII',sec,fraction,1,42)+bytes([i]))
    original=source.read_bytes()
    audit=sort_pcap(source,target,chunk_packets=1,merge_fan_in=2)
    assert audit['packet_count']==7 and audit['backward_adjacent_pairs']>0
    assert source.read_bytes()==original
    with source.open('rb') as f:
        assert f.read(24)==header
        before=list(records(f,header))
    with target.open('rb') as f:
        assert f.read(24)==header
        after=list(records(f,header))
    assert after==sorted(before,key=lambda item:item[0])
    with pytest.raises(FileExistsError):
        sort_pcap(source,target)


def test_finalize_recovers_failed_extraction_without_acquisition(tmp_path):
    config=yaml.safe_load(CONFIG.read_text());config_path=tmp_path/'config.yaml'
    config_path.write_text(yaml.safe_dump(config))
    packets=[]
    for timestamp in [100.1,121.0,110.1,141.0]:
        packet=Ether()/IP(src='10.63.0.2',dst='10.64.0.11')/TCP(sport=40000,dport=80,flags='A')
        packet.time=timestamp;packets.append(packet)
    source=tmp_path/'capture.pcap';wrpcap(str(source),packets)
    original=sha256(source)
    record=dict(status='failed',clock_stability_checked=True,config_sha256=sha256(config_path),
                network='network_a',role='calibration',run_id='recover-cal-001',scan_offsets_seconds=[])
    (tmp_path/'session-status.json').write_text(json.dumps(record))
    (tmp_path/'benign.json').write_text(json.dumps(dict(network='network_a',config_sha256=sha256(config_path))))
    (tmp_path/'clock.jsonl').write_text(json.dumps(dict(error_seconds=0))+'\n'+json.dumps(dict(error_seconds=.001))+'\n')
    (tmp_path/'windows.csv').write_text('preserve partial extraction\n')
    with patch('subprocess.Popen',side_effect=AssertionError('Must not launch acquisition')):
        dataset=finalize(tmp_path)
    manifest=json.loads(dataset.read_text())
    assert manifest['rows']==3 and manifest['positive_windows']==0
    assert manifest['original_pcap_sha256']==original==sha256(source)
    assert (tmp_path/'windows.csv').read_text()=='preserve partial extraction\n'
    assert json.loads((tmp_path/'session-status.json').read_text())==record
    audit=json.loads((tmp_path/'finalized/ordering.json').read_text())
    assert audit['backward_adjacent_pairs']==1
    with pytest.raises(FileExistsError):
        finalize(tmp_path)


def test_refuse_acquisition_failed_before_clock_checks(tmp_path):
    (tmp_path/'session-status.json').write_text(json.dumps(dict(status='failed')))
    with pytest.raises(ValueError,match='clock'):
        finalize(tmp_path)
