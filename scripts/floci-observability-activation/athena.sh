#!/usr/bin/env bash
source "$(dirname -- "$0")/common.sh"
[[ $(get role) == athena ]]
PROM=$(get prometheus_source)
if [[ "$MODE" == check ]]; then
  free -m; df -h /
  docker inspect prometheus loki grafana --format '{{.Name}} {{json .Mounts}} {{json .HostConfig.PortBindings}}'
  docker stats --no-stream --format '{{.Name}} {{.CPUPerc}} {{.MemUsage}}'
  docker exec prometheus promtool --version
  stat -c '%a %U:%G %n' "$PROM"
  sudo -n ss -lnt; sudo -n nft list ruleset
  exit
fi
GUARD=$(file firewall); CANDIDATE=$(file prometheus_candidate)
if [[ "$MODE" == activate ]]; then
  require_hash "$PROM" "$(get prometheus_expected_sha256)"
  # Verify source really is the existing bind, not a guessed path.
  docker inspect prometheus --format '{{json .Mounts}}' | python3 -c 'import json,sys; p=sys.argv[1]; assert any(x["Source"]==p and x["Destination"]=="/etc/prometheus/prometheus.yml" for x in json.load(sys.stdin))' "$PROM"
  ! nft list table inet floci_monitoring_guard >/dev/null 2>&1
  nft -c -f "$GUARD"
  backup_start
  cp -a "$PROM" "$BACKUP/prometheus.before"
  cp "$CANDIDATE" "$BACKUP/prometheus.candidate"
  # Temporary candidate inside existing container; no image/container recreation.
  docker exec prometheus test ! -e /etc/prometheus/floci-observer-candidate.yml
  docker cp "$CANDIDATE" prometheus:/etc/prometheus/floci-observer-candidate.yml
  docker exec --user 0 prometheus promtool check config /etc/prometheus/floci-observer-candidate.yml
  # Keep candidate as diagnostics; never prune arbitrary container files.
  install_guard
  nft list table inet floci_monitoring_guard > "$BACKUP/firewall.installed"
  cat "$CANDIDATE" > "$PROM"; touch "$BACKUP/prometheus.changed"
  docker kill --signal=HUP prometheus >/dev/null
  curl --fail --silent --show-error --max-time 10 "$(get prometheus_ready_url)" >/dev/null
  touch "$BACKUP/activated"
  echo "Athena scrape activated. Existing data/targets/rules/receivers retained."
elif [[ "$MODE" == rollback ]]; then
  BACKUP=$(get backup); [[ -f "$BACKUP/profile.json" ]]; cmp "$PROFILE" "$BACKUP/profile.json"
  if [[ -f "$BACKUP/prometheus.changed" ]]; then
    restore_file "$PROM" "$BACKUP/prometheus.before" "$BACKUP/prometheus.candidate"
    docker kill --signal=HUP prometheus >/dev/null
  fi
  echo "Scoped scrape rollback complete; restrictive firewall and volumes retained."
else exit 1; fi
