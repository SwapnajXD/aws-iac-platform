#!/usr/bin/env bash
source "$(dirname -- "$0")/common.sh"
[[ "$MODE" == rollback-firewall && ${6:-} == --restore-broader-network ]]
BACKUP=$(get backup)
case "$(get role)" in
  hermes) TABLE=floci_observer_guard; ! systemctl is-active --quiet floci-observability.service ;;
  athena) TABLE=floci_monitoring_guard ;;
  *) exit 1 ;;
esac
[[ -f "$BACKUP/firewall.created" && -f "$BACKUP/firewall.installed" ]]
cmp <(nft list table inet "$TABLE") "$BACKUP/firewall.installed"
systemctl disable --now floci-observability-firewall.service
nft delete table inet "$TABLE"
echo "Only the receipt-matched dedicated table removed; broader original access restored by explicit authorization."
