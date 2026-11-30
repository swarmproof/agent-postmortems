"""Related references are validated against the complete current corpus."""
import importlib.util
from pathlib import Path

import yaml

REPO = Path(__file__).resolve().parents[1]
spec = importlib.util.spec_from_file_location('related_validator', REPO / 'scripts/validate.py')
validator = importlib.util.module_from_spec(spec)
spec.loader.exec_module(validator)


def test_forward_reference_does_not_depend_on_iteration_order(tmp_path, monkeypatch, capsys):
    source = validator.load_yaml(REPO / 'incidents/2025-replit-prod-db-deletion.yaml')
    source['incident_id'] = '2099-a-referrer'
    source['related_incidents'] = ['2099-z-target']
    target = dict(source, incident_id='2099-z-target', related_incidents=[])
    for rec in (source, target):
        (tmp_path / (rec['incident_id'] + '.yaml')).write_text(yaml.safe_dump(rec))
    monkeypatch.setattr(validator, 'INCIDENTS_DIR', tmp_path)
    monkeypatch.setattr(validator, 'REPO', tmp_path.parent)
    assert validator.run_corpus() == 0
    capsys.readouterr()
    (tmp_path / '2099-z-target.yaml').unlink()
    assert validator.run_corpus() == 1
    assert "G-RELATED: related_incidents[0]: unknown incident_id '2099-z-target'" in capsys.readouterr().out
    target['incident_id'] = '2099-renamed-target'
    (tmp_path / '2099-renamed-target.yaml').write_text(yaml.safe_dump(target))
    assert validator.run_corpus() == 1
    assert 'G-RELATED' in capsys.readouterr().out


def test_related_shape_errors_are_left_to_schema():
    assert validator.gate_related({'related_incidents': None}, set()) == []
    assert validator.gate_related({'related_incidents': [None, {}]}, set()) == []
    assert validator.gate_related({'related_incidents': ['2099-known']}, {'2099-known'}) == []
