#!/usr/bin/env bash
# AEGIS OS installer for Raspberry Pi OS (Bookworm or Trixie).
#
# Run from inside a clone of the repository, as the user who will operate AEGIS:
#
#   git clone https://github.com/PastaSec/aegis-os.git ~/aegis-os
#   cd ~/aegis-os && ./scripts/install.sh            # install the app
#   ./scripts/install.sh --appliance                 # also start AEGIS on boot
#   ./scripts/install.sh --nettools                  # add Net Tools programs
#
# Safe to re-run. It never edits /boot/firmware/config.txt; see
# docs/HARDWARE_GUIDE.md for display and hardware settings.
set -euo pipefail

REPO_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
RUN_USER="${SUDO_USER:-$(id -un)}"
APPLIANCE=0
NETTOOLS=0
TEMPLATE_DIR="/home/ianlwterry/cyberdeck/aegis-os"   # path baked into the reference unit
LAUNCHER="/usr/local/bin/aegis-console"
UNIT="/etc/systemd/system/aegis-console.service"

for arg in "$@"; do
  case "$arg" in
    --appliance) APPLIANCE=1 ;;
    --nettools) NETTOOLS=1 ;;
    -h|--help) sed -n '2,13p' "$0"; exit 0 ;;
    *) echo "Unknown option: $arg" >&2; exit 2 ;;
  esac
done

if [ "$(id -u)" -eq 0 ] && [ -z "${SUDO_USER:-}" ]; then
  echo "Run as your normal user (the script uses sudo when needed), not as root." >&2
  exit 1
fi

say() { printf '\n== %s\n' "$*"; }

say "Installing system packages"
sudo apt-get update -qq
sudo apt-get install -y -qq python3-venv python3-pip git console-setup

say "Creating Python environment in $REPO_DIR/.venv"
python3 -m venv "$REPO_DIR/.venv"
"$REPO_DIR/.venv/bin/pip" install -q --upgrade pip
"$REPO_DIR/.venv/bin/pip" install -q -e "$REPO_DIR"

say "Preparing data folders"
mkdir -p "$REPO_DIR/journal/daily" "$REPO_DIR/inventory" "$REPO_DIR/comms" "$REPO_DIR/nav/gpx" "$REPO_DIR/state" "$REPO_DIR/logs"

say "Checking the display"
if grep -qs "pitft" /boot/firmware/config.txt; then
  echo "PiTFT overlay found in /boot/firmware/config.txt."
else
  echo "No PiTFT overlay in /boot/firmware/config.txt. AEGIS still runs over HDMI or SSH."
  echo "See docs/HARDWARE_GUIDE.md to enable the PiTFT."
fi

if [ "$NETTOOLS" -eq 1 ]; then
  say "Installing Net Tools programs"
  sudo apt-get install -y -qq nmap tcpdump traceroute bluez libcap2-bin
  # Raw-network privileges for these two programs only, so AEGIS never runs
  # as root. Any local user can then run nmap and tcpdump with them; see
  # SECURITY.md. Undo with: sudo setcap -r "$(command -v nmap)" (and tcpdump).
  sudo setcap cap_net_raw,cap_net_admin,cap_net_bind_service+eip "$(command -v nmap)"
  sudo setcap cap_net_raw,cap_net_admin+eip "$(command -v tcpdump)"
fi

if [ "$APPLIANCE" -eq 1 ]; then
  say "Installing the boot launcher for user $RUN_USER"
  # Generated from the reference scripts with this clone's path and user.
  # Bare "python" often does not exist on Raspberry Pi OS (only python3), which
  # silently skips the splash; the generated launcher uses the venv's Python.
  sed -e "s#$TEMPLATE_DIR#$REPO_DIR#g" \
      -e "s#^python #$REPO_DIR/.venv/bin/python #" \
      "$REPO_DIR/scripts/aegis-console.sh" | sudo tee "$LAUNCHER" >/dev/null
  sudo chmod 755 "$LAUNCHER"
  sed -e "s#$TEMPLATE_DIR#$REPO_DIR#g" \
      -e "s#^User=.*#User=$RUN_USER#" \
      -e "s#^ExecStart=.*#ExecStart=$LAUNCHER#" \
      "$REPO_DIR/systemd/aegis-console.service" | sudo tee "$UNIT" >/dev/null
  sudo systemctl daemon-reload
  sudo systemctl enable aegis-console.service
  echo "AEGIS will start on tty1 at the next boot."
  echo "If a login prompt competes for tty1, run: sudo systemctl disable getty@tty1"
else
  echo
  echo "Skipped boot setup. Re-run with --appliance to start AEGIS on boot."
fi

say "Done"
echo "Run now:      $REPO_DIR/.venv/bin/aegis"
echo "Run checks:   $REPO_DIR/.venv/bin/pip install -e '$REPO_DIR[dev]' && $REPO_DIR/.venv/bin/python -m pytest"
echo "Mesh radio:   $REPO_DIR/.venv/bin/pip install -e '$REPO_DIR[radio]'"
