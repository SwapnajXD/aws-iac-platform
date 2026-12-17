#!/usr/bin/env bash
source "$(dirname -- "$0")/common.sh"
[[ $(get role) == hermes ]]
ALLOY=/etc/alloy/config.alloy
if [[ "$MODE" == check ]]; then
  free -m; df -h / /var/lib/alloy/data
  command -v aws docker python3 alloy nft setfacl getfacl
  systemctl is-active alloy
  id alloy; stat -c '%a %U:%G %n' "$ALLOY" /var/run/docker.sock /var/lib/alloy/data
  sudo -n -u alloy docker version --format '{{.Server.Version}}'
  sudo -n ss -lnt; sudo -n nft list ruleset
  exit
fi
GUARD=$(file firewall); CANDIDATE=$(file alloy_candidate)
if [[ "$MODE" == activate ]]; then
  require_hash "$ALLOY" "$(get alloy_expected_sha256)"
  ! getent passwd floci-events >/dev/null
  [[ ! -e /opt/floci-observability && ! -e /etc/floci-observability && ! -e /var/lib/floci-events ]]
  [[ ! -e /var/lib/floci-observability && ! -e /var/lib/floci-event-login ]]
  ! systemctl cat floci-observability.service >/dev/null 2>&1
  PYTHONPATH="$KIT/source/scripts" python3 -B -c 'import json,sys;from floci_observability import configuration;c=configuration(json.load(open(sys.argv[1])));assert c["state_directory"]=="/var/lib/floci-observability" and c["event_inbox"]=="/var/lib/floci-events"' "$(file collector_config)"
  PORT=$(python3 -c 'import json,sys;print(json.load(open(sys.argv[1]))["bind_port"])' "$(file collector_config)")
  [[ -z $(ss -H -lnt "sport = :$PORT") ]]
  ! nft list table inet floci_observer_guard >/dev/null 2>&1
  nft -c -f "$GUARD"
  alloy validate "$CANDIDATE"
  python3 -c 'import ipaddress,sys;ipaddress.ip_address(sys.argv[1])' "$(get receiver_source)"
  [[ ! -e /etc/ssh/sshd_config.d/90-floci-event-receiver.conf ]]
  KEY=$(cat "$(file receiver_public_key)")
  [[ "$KEY" =~ ^ssh-ed25519\ [A-Za-z0-9+/=]+(\ .*)?$ ]]
  backup_start
  cp -a "$ALLOY" "$BACKUP/alloy.before"
  cp "$CANDIDATE" "$BACKUP/alloy.candidate"
  nft list table inet floci_observer_guard > /dev/null 2>&1 && exit 1
  install_guard
  nft list table inet floci_observer_guard > "$BACKUP/firewall.installed"
  install -d -m 0755 /opt/floci-observability/scripts
  cp "$KIT/source/scripts/"*.py /opt/floci-observability/scripts/
  chmod 0644 /opt/floci-observability/scripts/*.py
  install -d -m 0755 /etc/floci-observability
  install -o alloy -g alloy -m 0600 "$(file collector_config)" /etc/floci-observability/collector.json
  install -d -o alloy -g alloy -m 0750 /var/lib/floci-observability
  # Non-login password authentication must already be prohibited by reviewed SSH policy.
  useradd --system --home-dir /var/lib/floci-event-login --shell /bin/sh floci-events
  touch "$BACKUP/account.created"
  cat > /etc/ssh/sshd_config.d/90-floci-event-receiver.conf <<'SSH_POLICY'
Match User floci-events
    PasswordAuthentication no
    KbdInteractiveAuthentication no
    PermitTTY no
    AllowTcpForwarding no
    AllowAgentForwarding no
    X11Forwarding no
    PermitTunnel no
Match all
SSH_POLICY
  /usr/sbin/sshd -t
  cp /etc/ssh/sshd_config.d/90-floci-event-receiver.conf "$BACKUP/ssh-policy.installed"
  systemctl reload ssh
  # If account/PAM policy refuses public keys, STOP; never unlock it blindly.

  install -d -o root -g root -m 0755 /var/lib/floci-event-login
  install -d -o root -g root -m 0755 /var/lib/floci-event-login/.ssh
  printf 'from="%s",restrict,command="/usr/bin/python3 -B /opt/floci-observability/scripts/floci_controller_events.py receive --inbox /var/lib/floci-events" %s
' "$(get receiver_source)" "$KEY" > /var/lib/floci-event-login/.ssh/authorized_keys
  chmod 0644 /var/lib/floci-event-login/.ssh/authorized_keys
  # Root-owned public authorized_keys is readable during user-context SSH checks; receiver cannot change it.
  install -d -o floci-events -g floci-events -m 0750 /var/lib/floci-events
  setfacl -m u:alloy:rx,d:u:alloy:rx /var/lib/floci-events
  install -m 0644 "$KIT/source/observability/floci/floci-observability.service" /etc/systemd/system/floci-observability.service
  # Dedicated install prefix avoids collisions with any existing checkout.
  sed -i 's@/opt/aws-iac-platform@/opt/floci-observability@g' /etc/systemd/system/floci-observability.service
  install -d -m 0755 /etc/systemd/system/floci-observability.service.d
  printf '[Unit]\nRequires=floci-observability-firewall.service\nAfter=floci-observability-firewall.service\n' > /etc/systemd/system/floci-observability.service.d/10-firewall.conf
  cp /etc/systemd/system/floci-observability.service "$BACKUP/unit.installed"
  systemd-analyze verify /etc/systemd/system/floci-observability.service
  systemctl daemon-reload
  systemctl enable --now floci-observability.service
  systemctl is-active floci-observability.service
  cat "$CANDIDATE" > "$ALLOY"; touch "$BACKUP/alloy.changed"
  curl --fail --silent --show-error --max-time 10 -X POST "$(get alloy_reload_url)" >/dev/null
  touch "$BACKUP/activated"
  echo "Hermes activated. Verify receiver login/ACLs and data before proceeding."
elif [[ "$MODE" == rollback ]]; then
  BACKUP=$(get backup); [[ -f "$BACKUP/profile.json" ]]
  cmp "$PROFILE" "$BACKUP/profile.json"
  if [[ -f "$BACKUP/alloy.changed" ]]; then
    restore_file "$ALLOY" "$BACKUP/alloy.before" "$BACKUP/alloy.candidate"
    curl --fail --silent --show-error --max-time 10 -X POST "$(get alloy_reload_url)" >/dev/null
  fi
  if [[ -f "$BACKUP/unit.installed" ]]; then
    require_hash /etc/systemd/system/floci-observability.service "$(hash "$BACKUP/unit.installed")"
    systemctl disable --now floci-observability.service
  fi
  if [[ -f "$BACKUP/account.created" ]]; then
    # Disable only this kit-created credential; preserve account and all evidence.
    mv /var/lib/floci-event-login/.ssh/authorized_keys "$BACKUP/authorized_keys.disabled"
  fi
  # Keep restrictive firewall in place by default. Removing it restores broader access.
  echo "Scoped rollback complete; data, account, restrictive guard and backups retained."
else exit 1; fi
