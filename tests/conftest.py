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


@pytest.fixture(autouse=True)
def isolated_field_data(tmp_path, monkeypatch):
    """Run against copies of journal/ and inventory/ so tests never edit them."""
    import shutil

    import aegis.inventory as inventory
    import aegis.journal as journal

    journal_copy = tmp_path / "journal"
    inventory_copy = tmp_path / "inventory"
    shutil.copytree(journal.JOURNAL, journal_copy)
    shutil.copytree(inventory.INVENTORY, inventory_copy)
    monkeypatch.setattr(journal, "JOURNAL", journal_copy)
    monkeypatch.setattr(inventory, "INVENTORY", inventory_copy)
    return journal_copy, inventory_copy


@pytest.fixture(autouse=True)
def isolated_user_root(tmp_path, monkeypatch):
    """Plugins write operator data (comms/, nav/) under a temporary root."""
    import shutil

    import aegis.plugin_host as plugin_host

    user_root = tmp_path / "user"
    user_root.mkdir()
    comms = plugin_host.ROOT / "comms"
    if comms.exists():
        shutil.copytree(comms, user_root / "comms")
    monkeypatch.setattr(plugin_host, "USER_ROOT", user_root)
    return user_root


@pytest.fixture(autouse=True)
def isolated_settings(tmp_path, monkeypatch):
    """Profiles and unit name are saved to a temporary settings file."""
    import aegis.settings as settings

    path = tmp_path / "settings.yaml"
    monkeypatch.setattr(settings, "SETTINGS_PATH", path)
    return path


@pytest.fixture(autouse=True)
def isolated_log(tmp_path, monkeypatch):
    """Technical log goes to a temporary file, never the unit's logs/aegis.log."""
    import logging

    import aegis.log as log

    logger = logging.getLogger(log.LOGGER_NAME)
    saved = list(logger.handlers)
    for handler in saved:
        logger.removeHandler(handler)
    monkeypatch.setattr(log, "LOG_DIR", tmp_path / "logs")
    monkeypatch.setattr(log, "LOG_FILE", tmp_path / "logs" / "aegis.log")
    yield tmp_path / "logs" / "aegis.log"
    for handler in list(logger.handlers):
        logger.removeHandler(handler)
        handler.close()
    for handler in saved:
        logger.addHandler(handler)
