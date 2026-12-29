import importlib
import json
from types import SimpleNamespace


def test_mempalace_keeps_its_provider_and_never_invents_activity(tmp_path, monkeypatch):
    source = tmp_path/'sources.json'
    source.write_text(json.dumps({
        'memory': {'provider':'mempalace','cli':'/service-aware-helper'},
        'roots': [{'label':'Current project','path':str(tmp_path)}],
    }))
    monkeypatch.setenv('CONSTELLATION_CONFIG', str(source))
    import config
    config = importlib.reload(config)
    assert config.load_config()['memory']['provider'] == 'mempalace'
    import memory_map
    memory_map = importlib.reload(memory_map)
    commands = []

    def status(command, **kwargs):
        commands.append(command)
        return SimpleNamespace(returncode=0, stdout='{"total_drawers":7}')

    monkeypatch.setattr(memory_map.subprocess, 'run', status)
    assert memory_map.read_activities() == []
    assert commands == [['/service-aware-helper', 'mempalace_status']]
    assert memory_map.CONFIG['memory_status'] == {'provider':'MemPalace','drawers':7}
