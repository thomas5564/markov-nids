from pathlib import Path

import pytest

from traffic.collect_session import make_plan, check_clock

CONFIG=Path(__file__).parents[1]/'config.yaml'


def test_matched_plan_uses_same_vm_path_and_scan_commands(tmp_path):
    a=make_plan('network_a','training','a-new-001',3101,CONFIG,tmp_path/'a')
    b=make_plan('network_b','evaluation','b-new-001',4101,CONFIG,tmp_path/'b')
    assert a['scan_offsets_seconds']==b['scan_offsets_seconds']==[30,150,270,390,510]
    assert a['capture_command'][:8]==b['capture_command'][:8]
    assert a['benign_command'][:5]==b['benign_command'][:5]
    assert a['benign_command'][3]=='mnids-b-client'
    assert 'client0' in a['capture_command']
    assert len(a['scan_commands'])==5
    assert all('low_intensity' in cmd for cmd in a['scan_commands'])


def test_calibration_disables_scans_and_invalid_roles_rejected(tmp_path):
    p=make_plan('network_b','calibration','b-cal-new-001',3001,CONFIG,tmp_path/'cal')
    assert p['scan_commands']==[] and p['scan_offsets_seconds']==[]
    with pytest.raises(ValueError):
        make_plan('network_a','evaluation','bad',1,CONFIG,tmp_path/'bad')
    with pytest.raises(ValueError):
        make_plan('network_b','evaluation','../bad',1,CONFIG,tmp_path/'bad')


def test_raw_clock_detects_steps_and_slews():
    assert check_clock(1000,100,1060.001,160,.1)==pytest.approx(.001)
    with pytest.raises(RuntimeError,match='drift/step'):
        check_clock(1000,100,1065,160,.1)
    with pytest.raises(RuntimeError):
        check_clock(1000,100,1059,160,.1)


def test_balanced_protocol_only_increases_adaptation_scans(tmp_path):
    config=CONFIG.parent/'configs/balanced-finetuning.yaml'
    adapt=make_plan('network_b','adaptation','b-balanced',5101,config,tmp_path/'adapt')
    evaluation=make_plan('network_b','evaluation','b-eval',5201,config,tmp_path/'eval')
    calibration=make_plan('network_b','calibration','b-cal',5001,config,tmp_path/'cal')
    assert adapt['duration_seconds']==2100
    assert adapt['scan_offsets_seconds']==list(range(30,2100,60))
    assert len(adapt['scan_commands'])==35
    assert adapt['settings']['scan_offsets_seconds']==adapt['scan_offsets_seconds']
    assert evaluation['duration_seconds']==600
    assert evaluation['scan_offsets_seconds']==[30,150,270,390,510]
    assert calibration['scan_commands']==[]
    assert adapt['settings']['label_policy']=='scan_syn'


def test_slow_profile_is_scheduled_without_overlap(tmp_path):
    import yaml
    config=CONFIG.parent/'configs/slow-scan-finetuning.yaml'
    adapt=make_plan('network_b','adaptation','b-slow',6101,config,tmp_path/'adapt')
    evaluation=make_plan('network_b','evaluation','b-slow-eval',6201,config,tmp_path/'eval')
    assert len(adapt['scan_commands'])==17
    assert adapt['scan_offsets_seconds'][-1]==1950
    assert len(evaluation['scan_commands'])==5
    assert all('slow_connect' in cmd for cmd in adapt['scan_commands'])
    controls=yaml.safe_load(config.read_text())
    controls['collection']['role_overrides']['adaptation']['scan_interval_seconds']=60
    bad=tmp_path/'overlap.yaml'
    bad.write_text(yaml.safe_dump(controls))
    with pytest.raises(ValueError,match='budget overlaps'):
        make_plan('network_b','adaptation','bad',1,bad,tmp_path/'bad')
