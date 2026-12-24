import asyncio
import sys
from datetime import datetime

from aegis import settings
from aegis.dashboard import HOME_ITEMS, AegisDashboard
from aegis.plugin_host import PluginHost, build_context
from aegis.plugins import discover_plugins


def setup_module_ref():
    plugin = next(p for p in discover_plugins() if p.plugin_id == "setup")
    session = PluginHost().open(plugin)
    assert session.ok, session.error
    return sys.modules["aegis_plugin_setup"], build_context(plugin)


# ---------- profiles and settings ----------

def test_shipped_profiles_load_and_only_name_real_home_items():
    profiles = settings.load_profiles()
    assert {p.profile_id for p in profiles} >= {"family", "cert", "ares", "sar", "vehicle"}
    for profile in profiles:
        assert set(profile.home_order) <= set(HOME_ITEMS), profile.profile_id
        assert profile.journal_categories and profile.inventory_categories


def test_profile_reorders_but_never_drops_home_items():
    sar = settings.find_profile("sar")
    ordered = settings.ordered_home_items(HOME_ITEMS, sar)
    assert ordered[0] == "Navigation"
    assert sorted(ordered) == sorted(HOME_ITEMS)
    assert settings.ordered_home_items(HOME_ITEMS, None) == HOME_ITEMS


def test_settings_round_trip_and_defaults(isolated_settings):
    assert settings.load_settings().unit_name == "AEGIS"
    settings.save_settings(settings.Settings(unit_name="CERT-3", profile="cert"))
    loaded = settings.load_settings()
    assert (loaded.unit_name, loaded.profile) == ("CERT-3", "cert")


def test_starter_folders_are_created_not_deleted(tmp_path):
    profile = settings.Profile("x", "X", journal_categories=["Net Log"], inventory_categories=["radios"])
    (tmp_path / "inventory" / "radios").mkdir(parents=True)
    created = settings.create_starter_folders(profile, tmp_path / "journal", tmp_path / "inventory")
    assert created == ["journal/net-log"]
    assert (tmp_path / "inventory" / "radios").exists()


def test_apply_profile_reorders_home_in_the_app(isolated_field_data):
    mod, ctx = setup_module_ref()
    page = mod.Setup(ctx).apply_profile(settings.find_profile("ares"))
    assert "ARES" in "\n".join(page.lines)
    journal_root, _ = isolated_field_data
    assert (journal_root / "net-log").exists()

    async def home_order():
        app = AegisDashboard()
        async with app.run_test():
            return app.home_items

    assert asyncio.run(home_order())[0] == "Communications"


# ---------- USB pack install ----------

def make_usb_pack(root, pack_id="cooking", extra=True):
    pack = root / "media" / "user" / "USBSTICK" / "aegis-packs" / pack_id
    (pack / "docs").mkdir(parents=True)
    (pack / "manifest.yaml").write_text(f"id: {pack_id}\nname: Cooking\nversion: 1.0\n", encoding="utf-8")
    (pack / "docs" / "fire.md").write_text("# Cooking Without Power\n", encoding="utf-8")
    if extra:
        (pack / "docs" / "evil.sh").write_text("rm -rf /\n", encoding="utf-8")
        (pack / "run.py").write_text("print('x')\n", encoding="utf-8")
    return pack


def test_find_usb_packs_scans_mount_points(tmp_path):
    mod, _ = setup_module_ref()
    make_usb_pack(tmp_path)
    (tmp_path / "media" / "user" / "USBSTICK" / "aegis-packs" / "broken").mkdir()
    (found,) = mod.find_usb_packs([tmp_path / "media"])
    assert (found.pack_id, found.name, found.documents) == ("cooking", "Cooking", 1)


def test_install_copies_content_only_and_backs_up_existing(tmp_path):
    mod, _ = setup_module_ref()
    make_usb_pack(tmp_path)
    (pack,) = mod.find_usb_packs([tmp_path / "media"])
    packs_dir, backups = tmp_path / "packs", tmp_path / "backups"
    (packs_dir / "cooking").mkdir(parents=True)
    (packs_dir / "cooking" / "old.md").write_text("old", encoding="utf-8")

    copied, skipped, backup = mod.install_pack(pack, packs_dir, backups, datetime(2026, 12, 24, 12, 0, 0))
    assert (copied, skipped) == (2, 2)
    assert (packs_dir / "cooking" / "docs" / "fire.md").exists()
    assert not (packs_dir / "cooking" / "docs" / "evil.sh").exists()
    assert not (packs_dir / "cooking" / "run.py").exists()
    assert backup == backups / "cooking-20261224-120000" and (backup / "old.md").exists()


def test_installed_pack_loads_in_runtime(tmp_path, monkeypatch):
    import aegis.knowledge as knowledge

    mod, _ = setup_module_ref()
    make_usb_pack(tmp_path, extra=False)
    (pack,) = mod.find_usb_packs([tmp_path / "media"])
    packs_dir = tmp_path / "packs"
    packs_dir.mkdir()
    mod.install_pack(pack, packs_dir, tmp_path / "backups")
    monkeypatch.setattr(knowledge, "PACKS_DIR", packs_dir)
    (loaded,) = knowledge.load_packs()
    assert loaded.pack_id == "cooking" and loaded.documents[0].title == "Fire"  # title from file name


def test_unsafe_pack_ids_are_rejected(tmp_path):
    mod, _ = setup_module_ref()
    pack = make_usb_pack(tmp_path, pack_id="ok", extra=False)
    (pack / "manifest.yaml").write_text("id: ../../etc\nname: Bad\n", encoding="utf-8")
    assert mod.find_usb_packs([tmp_path / "media"]) == []


def test_system_screen_shows_unit_and_profile():
    from aegis.screens.system import render_system_screen

    text = render_system_screen([], "CERT-3", "CERT Team")
    assert "Unit: CERT-3" in text and "Profile: CERT Team" in text
