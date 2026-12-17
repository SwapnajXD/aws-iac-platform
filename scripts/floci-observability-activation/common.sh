#!/usr/bin/env bash
set -euo pipefail
umask 077
KIT=$(cd -- "$(dirname -- "${BASH_SOURCE[0]}")" && pwd)
MODE=${1:?check, activate or rollback}; PROFILE=${2:?private profile JSON required}
get() { python3 -B "$KIT/guard.py" get "$PROFILE" "$1"; }
file() { python3 -B "$KIT/guard.py" file "$PROFILE" "$1"; }
verify_input() { python3 -B "$KIT/guard.py" pins "$PROFILE"; }
if [[ "$MODE" != check ]]; then
  [[ ${3:-} == --execute && ${4:-} == "$(sha256sum "$KIT/SHA256SUMS" | cut -d' ' -f1)" ]]
  [[ ${5:-} == "$(sha256sum "$PROFILE" | cut -d' ' -f1)" ]]
  [[ $EUID == 0 ]]
  (cd "$KIT" && sha256sum -c SHA256SUMS >/dev/null)
  verify_input
fi
hash() { sha256sum "$1" | cut -d' ' -f1; }
require_hash() { [[ $(hash "$1") == "$2" ]] || { echo "Live configuration changed; stop" >&2; exit 1; }; }
backup_start() {
  BACKUP=$(get backup)
  python3 -c 'from pathlib import Path;import sys;p=Path(sys.argv[1]);assert p.parent==Path("/var/lib/floci-observability-activation") and not p.exists()' "$BACKUP"
  install -d -m 0700 "$BACKUP"
  cp "$PROFILE" "$BACKUP/profile.json"
  cp "$KIT/SHA256SUMS" "$BACKUP/kit-sha256sums"
}
restore_file() {
  local live=$1 saved=$2 candidate=$3
  require_hash "$live" "$(hash "$candidate")"
  # Keep existing bind-mount inode. Restore content only; metadata was preserved.
  cat "$saved" > "$live"
}

install_guard() {
  [[ ! -e /etc/floci-observability-firewall && ! -e /etc/systemd/system/floci-observability-firewall.service ]]
  install -d -m 0700 /etc/floci-observability-firewall
  install -m 0600 "$GUARD" /etc/floci-observability-firewall/guard.nft
  install -m 0644 "$KIT/firewall.service" /etc/systemd/system/floci-observability-firewall.service
  systemd-analyze verify /etc/systemd/system/floci-observability-firewall.service
  systemctl daemon-reload
  systemctl enable --now floci-observability-firewall.service
  touch "$BACKUP/firewall.created"
}
