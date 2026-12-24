import pytest


@pytest.fixture(autouse=True)
def isolated_operator_state(tmp_path, monkeypatch):
    """Keep tests from rewriting the operator's real state/operator.json."""
    import aegis.operator as operator

    path = tmp_path / "operator.json"
    original_load = operator.load_operator_state
    original_save = operator.save_operator_state

    monkeypatch.setattr(operator, "OPERATOR_STATE_PATH", path)
    monkeypatch.setattr(operator, "load_operator_state", lambda p=path: original_load(p))
    monkeypatch.setattr(operator, "save_operator_state", lambda state, p=path: original_save(state, p))

    import aegis.dashboard as dashboard

    monkeypatch.setattr(dashboard, "load_operator_state", lambda p=path: original_load(p))
    monkeypatch.setattr(dashboard, "save_operator_state", lambda state, p=path: original_save(state, p))
    return path
