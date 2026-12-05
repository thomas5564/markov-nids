"""Collect a controlled session with all traffic and capture on the Linux VM."""
import argparse
from contextlib import ExitStack
import json
import math
import os
from pathlib import Path
import re
import shutil
import signal
import subprocess
import sys
import time

import yaml
from traffic.benign_generator import DEFAULT_CONFIG
from traffic.run_experiment import scan_command
from models.data import sha256


def make_plan(network, role, run_id, seed, config_path, output):
    valid = {'network_a': {'calibration', 'training'},
             'network_b': {'calibration', 'adaptation', 'evaluation'}}
    if network not in valid or role not in valid[network] or not re.fullmatch(r'[A-Za-z0-9][A-Za-z0-9_-]*', run_id):
        raise ValueError('Invalid network, role or run ID')
    config_path, output = Path(config_path).resolve(), Path(output).resolve()
    config = yaml.safe_load(config_path.read_text())
    base = config['collection']
    overrides = base.get('role_overrides', {})
    if not isinstance(overrides, dict) or set(overrides)-{'calibration','training','adaptation','evaluation'}:
        raise ValueError('Invalid collection role overrides')
    override = overrides.get(role, {})
    if not isinstance(override, dict):
        raise ValueError('Collection role override must be a mapping')
    settings = {**base, **override}
    duration = float(settings['duration_seconds'])
    if role == 'calibration':
        offsets = []
    elif 'scan_interval_seconds' in override:
        start, spacing, padding = (float(override[key]) for key in
                                   ('scan_start_seconds','scan_interval_seconds','scan_end_padding_seconds'))
        if not all(math.isfinite(v) for v in (duration,start,spacing,padding)) or spacing <= 0 or padding < 10:
            raise ValueError('Invalid periodic scan schedule')
        count = max(0, int(math.floor((duration-padding-start)/spacing))+1)
        offsets = [start+i*spacing for i in range(count)]
    else:
        offsets = settings['scan_offsets_seconds']
    if not math.isfinite(duration) or duration <= 0 or offsets != sorted(set(offsets)) or any(not 10 <= t < duration-10 for t in offsets):
        raise ValueError('Invalid duration/scan schedule; retain edge padding')
    if 'scan_episode_budget_seconds' in settings and offsets:
        budget = float(settings['scan_episode_budget_seconds'])
        if (not math.isfinite(budget) or budget <= 0
                or any(b-a < budget for a,b in zip(offsets,offsets[1:]))
                or offsets[-1]+budget > duration):
            raise ValueError('Scan episode budget overlaps the next scan or generation end')
    for name in ('capture_ready_timeout_seconds', 'poll_seconds', 'max_clock_error_seconds', 'max_drain_seconds'):
        if not math.isfinite(settings[name]) or settings[name] <= 0:
            raise ValueError('Collection timeouts/tolerances must be positive and finite')
    scan_command(config, settings['scan_profile'])
    settings = {**settings, 'scan_offsets_seconds':offsets}
    # Both benign profiles use the same existing namespace topology and path.
    prefix = ['ip', 'netns', 'exec', 'mnids-b-client', sys.executable, '-u', '-m']
    benign = [*prefix, 'traffic.run_clients', '--network', network, '--duration-seconds', str(duration),
              '--seed', str(seed), '--config', str(config_path), '--metadata-output', str(output/'benign.json')]
    scans = [[*prefix, 'traffic.run_experiment', '--network', network, '--run-id', run_id,
              '--scan-profile', settings['scan_profile'], '--config', str(config_path),
              '--output', str(output/f'scan-{i+1}.json')] for i in range(len(offsets))]
    capture = ['ip', 'netns', 'exec', 'mnids-b-gateway', 'tcpdump', '-i', 'client0', '-nn', '-s', '0', '-U', '-w', str(output/'capture.pcap')]
    return dict(network=network, role=role, run_id=run_id, seed=seed, config_path=str(config_path),
                config_sha256=sha256(config_path), output=str(output), settings=settings,
                duration_seconds=duration, scan_offsets_seconds=offsets,
                benign_command=benign, scan_commands=scans, capture_command=capture,
                traffic_path='mnids-b-client/eth0 -> mnids-b-gateway/client0')


def check_clock(start_wall, start_raw, now_wall, now_raw, tolerance):
    error = (now_wall-start_wall) - (now_raw-start_raw)
    if abs(error) > tolerance:
        raise RuntimeError(f'Wall clock drift/step detected: {error:.6f}s; session invalid')
    return error


def stop(process):
    if process.poll() is None:
        try:
            os.killpg(process.pid, signal.SIGINT)
        except ProcessLookupError:
            process.wait(timeout=5)
            return
        try:
            process.wait(timeout=5)
        except subprocess.TimeoutExpired:
            os.killpg(process.pid, signal.SIGKILL)
            process.wait(timeout=5)


def collect(plan):
    if sys.platform != 'linux' or os.geteuid() != 0:
        raise RuntimeError('Collection requires Linux root; --dry-run works without privileges')
    for command in ('ip', 'tcpdump', 'nmap', 'chronyc'):
        if not shutil.which(command):
            raise RuntimeError(f'Install required command: {command}')
    if not hasattr(time, 'CLOCK_MONOTONIC_RAW'):
        raise RuntimeError('Linux CLOCK_MONOTONIC_RAW is required for drift detection')
    subprocess.run(['chronyc', 'waitsync', '1', '0.05', '0', '1'], check=True, timeout=5)
    output=Path(plan['output'])
    output.mkdir(parents=True, exist_ok=False)
    # Freeze acquisition config so later edits cannot change a running session.
    config=Path(plan['config_path']);snapshot=output/'config.yaml';snapshot.write_bytes(config.read_bytes())
    if sha256(snapshot) != plan['config_sha256']:
        raise RuntimeError('Config changed before session start')
    for command in [plan['benign_command'], *plan['scan_commands']]:
        command[command.index('--config')+1]=str(snapshot)
    processes=[];settings=plan['settings'];record={**plan, 'status':'starting'}
    raw=lambda:time.clock_gettime(time.CLOCK_MONOTONIC_RAW)
    wall0,raw0=time.time(),raw()
    try:
        with ExitStack() as stack:
            capture_log=stack.enter_context((output/'capture.log').open('w'))
            capture=subprocess.Popen(plan['capture_command'], stdout=capture_log, stderr=capture_log, start_new_session=True)
            processes.append(capture)
            deadline=raw()+settings['capture_ready_timeout_seconds']
            while 'listening on client0' not in (output/'capture.log').read_text():
                if capture.poll() is not None or raw()>deadline:
                    raise RuntimeError('Capture not ready; inspect capture.log')
                time.sleep(settings['poll_seconds'])
            record.update(status='running',capture_ready_timestamp=time.time())
            (output/'session-status.json').write_text(json.dumps(record,indent=2)+'\n')
            benign_log=stack.enter_context((output/'benign.log').open('w'))
            benign=subprocess.Popen(plan['benign_command'], stdout=benign_log, stderr=benign_log, start_new_session=True)
            processes.append(benign)
            begin=raw();next_scan=0;scans=[]
            with (output/'clock.jsonl').open('w') as clock_log:
                while True:
                    now_wall,now_raw=time.time(),raw()
                    error=check_clock(wall0,raw0,now_wall,now_raw,settings['max_clock_error_seconds'])
                    clock_log.write(json.dumps(dict(unix=now_wall,raw=now_raw,error_seconds=error))+'\n');clock_log.flush()
                    if capture.poll() is not None:
                        raise RuntimeError('Capture exited before traffic finished')
                    if benign.poll() is not None and benign.returncode != 0:
                        raise RuntimeError('Benign runner failed; inspect benign.log')
                    if any(p.poll() is not None and p.returncode != 0 for p in scans):
                        raise RuntimeError('A scan failed; inspect scan logs')
                    elapsed=now_raw-begin
                    if elapsed>plan['duration_seconds']+settings['max_drain_seconds']:
                        raise RuntimeError('Session exceeded maximum drain time')
                    if next_scan<len(plan['scan_offsets_seconds']) and elapsed>=plan['scan_offsets_seconds'][next_scan]:
                        if benign.poll() is not None or any(p.poll() is None for p in scans):
                            raise RuntimeError('Scan schedule overlaps or benign runner stopped early')
                        log=stack.enter_context((output/f'scan-{next_scan+1}.log').open('w'))
                        process=subprocess.Popen(plan['scan_commands'][next_scan],stdout=log,stderr=log,start_new_session=True)
                        processes.append(process);scans.append(process);next_scan+=1
                        print(f'Started scan {next_scan}/{len(plan["scan_commands"])}',flush=True)
                    if benign.poll() is not None and next_scan==len(plan['scan_commands']) and all(p.poll() is not None for p in scans):
                        break
                    time.sleep(settings['poll_seconds'])
            stop(capture)
            if capture.returncode != 0:
                raise RuntimeError('Capture failed during shutdown')
            record.update(status='captured',end_timestamp=time.time(),clock_stability_checked=True)
            print(f'Capture completed: {output}; preparing window data...',flush=True)
            from traffic.finalize_session import finalize
            dataset = finalize(output, record=record)
            record.update(status='completed', dataset_manifest=str(dataset), dataset_manifest_sha256=sha256(dataset))

    except BaseException as exc:
        record.update(status='failed',error=f'{type(exc).__name__}: {exc}')
        raise
    finally:
        for process in reversed(processes):
            stop(process)
        (output/'session-status.json').write_text(json.dumps(record,indent=2)+'\n')
    return record


def main():
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--network',required=True,choices=['network_a','network_b'])
    parser.add_argument('--role',required=True,choices=['calibration','training','adaptation','evaluation'])
    parser.add_argument('--run-id',required=True)
    parser.add_argument('--seed',required=True,type=int)
    parser.add_argument('--output',required=True)
    parser.add_argument('--config',default=DEFAULT_CONFIG)
    parser.add_argument('--dry-run',action='store_true')
    args=parser.parse_args()
    plan=make_plan(args.network,args.role,args.run_id,args.seed,args.config,args.output)
    if args.dry_run:
        print(json.dumps(plan,indent=2));return
    collect(plan)
    print(f'Completed: {args.output}',flush=True)


if __name__=='__main__':
    main()
