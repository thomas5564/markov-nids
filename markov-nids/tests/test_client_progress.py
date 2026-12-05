"""Progress output with a fake client: no network traffic."""
from pathlib import Path
import random
import threading
from types import SimpleNamespace
from unittest.mock import patch

import yaml

from traffic.run_clients import run_clients


def test_progress_reports_generation_and_draining(tmp_path, capsys):
    config = yaml.safe_load((Path(__file__).parents[1] / 'config.yaml').read_text())
    config['traffic']['status_interval_seconds'] = .005
    path = tmp_path / 'config.yaml'
    path.write_text(yaml.safe_dump(config))
    events = iter([{'success': True}])
    client = SimpleNamespace(rng=random.Random(1), generate_connection=lambda: next(events),
                             connect=lambda *args: threading.Event().wait(.04) or True)
    with patch('traffic.run_clients.Client', return_value=client), patch('traffic.run_clients.time.sleep'):
        result = run_clients('network_a', duration_seconds=.01, config_path=path, progress=True)
    output = capsys.readouterr().err
    assert 'Starting network_a:' in output
    assert 'Generating new TCP sessions' in output
    assert 'Generation stopped' in output
    assert 'Progress [draining]' in output
    assert 'pending_or_active=1' in output
    assert result['events'] == result['connected'] == 1
    assert result['profile']['connection_rate_per_second'] == config['traffic']['profiles']['network_a']['connection_rate_per_second']
    from models.data import sha256
    assert result['config_sha256'] == sha256(path)
    assert not any(thread.name == 'traffic-progress' for thread in threading.enumerate())
