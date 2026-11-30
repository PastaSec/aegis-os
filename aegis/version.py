from aegis.knowledge import ROOT


VERSION_FILE = ROOT / "VERSION"
UNKNOWN_VERSION = "unknown"


def runtime_version() -> str:
    """Return the AEGIS OS version from the repository VERSION file.

    VERSION is the single source of truth. A missing or unreadable file
    yields "unknown" rather than breaking the System screen.
    """
    try:
        return VERSION_FILE.read_text(encoding="utf-8").strip() or UNKNOWN_VERSION
    except Exception:
        return UNKNOWN_VERSION
