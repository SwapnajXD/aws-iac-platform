> Operational procedure with accepted execution recorded below. Original preparation/authorization gates remain historical; this document authorizes no new activation.

# Guarded Floci observability activation and recovery

The original preparation reused the 16-file implementation and 26 offline tests; separate authorized live acceptance is now complete as recorded below. This documentation closeout repeats no tests or live operations. Frozen kits contain source/assets, not private configuration, credentials, plans or evidence. SHA256SUMS and private profile hashes retain their approval boundaries; rendering or reading this procedure never authorizes activation.

## Three explicit authorization gates

1. **Prerequisite verification:** authorize only the read-only checks below. Confirm native validators, free storage/mounts, private routes/allowed source addresses, no name/UID collisions, real Grafana datasource/contact-point identities and effective SSH/PAM policy. Stop if unresolved. This does not authorize identity/config/firewall/service changes.
2. **Activation:** after privately rendering/reviewing full candidates and their diffs, separately authorize the exact kit and private profile hashes. This permits only the named receiver identity/key, observer/guard units, dedicated tables, additive Alloy/job integration and new dashboard/paused rules. Source restrictions must precede listeners. Existing apps, ASG, Terraform state, Floci, Docker, Kubernetes, Tailscale and shared volumes are untouched. The SSH policy reload is specific to the new receiver; monitoring uses reloads, not restarts.
3. **Alert enablement and demonstration:** separately authorize unpausing reviewed production rules and a temporary isolated synthetic demonstration. Do not inject failures/events into the real application/controller or trigger a deployment. Resolve/delete only demonstration objects. Confirm both firing and resolved delivery to the approved receiver. Synthetic evidence is separate from genuine controller acceptance.

A failed script stops with private backups/receipts retained. Do not blindly rerun activation after a partial failure. Check the actual reached phase and use scoped rollback or request a targeted recovery decision. No script automatically rolls back infrastructure or resumes ASG processes.

## Artemis — fish (preparation only)

Set paths from the reviewed local kit and private operator directory. These commands are prepared, not run by this task:

```fish
set -gx KIT "$HOME/Documents/Projects/aws-iac-platform/artifacts/floci-observability-activation/20261217T115804Z"
set -gx PRIVATE "$HOME/.local/state/aws-iac-platform/observability-activation/20261217T115804Z"
umask 077
mkdir -p "$PRIVATE"
cd "$KIT"
sha256sum -c SHA256SUMS; or exit 1
set -gx KIT_SHA (sha256sum SHA256SUMS | cut -d ' ' -f1)
```

### Gate 1: compact read-only server checks

Use the operator's existing trusted SSH configuration; do not accept new host keys automatically. Capture command output privately, not in Git/chat. These are metadata checks, not acceptance reruns:

```fish
ssh -t hermes 'free -m; df -h / /var/lib/alloy/data; id alloy; command -v aws docker python3 alloy nft setfacl; sudo -u alloy docker version --format "{{.Server.Version}}"; sudo stat -c "%a %U:%G %n" /etc/alloy/config.alloy /var/run/docker.sock; sudo ss -lnt; sudo nft list ruleset'
ssh -t athena 'free -m; df -h /; docker inspect prometheus loki grafana --format "{{.Name}} {{json .Mounts}} {{json .HostConfig.PortBindings}}"; docker stats --no-stream --format "{{.Name}} {{.CPUPerc}} {{.MemUsage}}"; docker exec prometheus promtool --version; sudo ss -lnt; sudo nft list ruleset'
```

Confirm actual volume backing capacity using each reported mount source (`df -h SOURCE`, `sudo du -sh SOURCE` on Athena); never guess it from the root filesystem or volume name. Confirm Loki readiness and its transient earlier 503 are understood. Retain existing targets, rules, data volumes and retention. Confirm Athena's observed source toward Hermes, Artemis's source toward the receiver, IPv6 status, and all legitimate existing Loki/Grafana/Alloy clients before tightening allowlists. Prometheus's existing source guard remains untouched.

For authenticated Grafana inventory, on Athena create a **private temporary** profile containing only `{"url":"http://127.0.0.1:3001"}`, mode 0600, and run the check command below after transferring the reviewed helper only. Transfer writes a new private kit directory, so perform that staging only after separately authorizing staging/activation; alternatively run the same GET-only API inspection from the existing trusted terminal/UI. The helper prompts for credentials and prints only selected identities/routing, never settings or passwords. Stop if legacy provisioning APIs are unavailable; do not substitute unreviewed API endpoints.

Obtain exact existing configuration snapshots without PTY prompts or CRLF contamination. The helper prompts for sudo password privately, sends it over SSH stdin, and saves only successful `cat` stdout locally:

```fish
python3 "$KIT/read-snapshot.py" hermes /etc/alloy/config.alloy "$PRIVATE/alloy.before" --ssh-config "$HOME/.ssh/config"
read -l -P 'Verified live Prometheus host bind source: ' prom_source
python3 "$KIT/read-snapshot.py" athena "$prom_source" "$PRIVATE/prometheus.before" --ssh-config "$HOME/.ssh/config"
```

### Private preparation after prerequisite review

Create a dedicated event key locally (no existing keys overwritten); keep its private half on Artemis. This is preparation, not permission to install its public key or modify a controller:

```fish
test ! -e "$PRIVATE/events_ed25519"; or exit 1
ssh-keygen -t ed25519 -f "$PRIVATE/events_ed25519" -N '' -C floci-events
cp "$KIT/plan.example.json" "$PRIVATE/plan.json"
chmod 600 "$PRIVATE/plan.json"
# Edit privately: replace all null/REPLACE fields using actual inventory.
# Set exact snapshot paths, public-key path, sources, bind/unused port, data sources and receiver.
python3 "$KIT/prepare.py" "$PRIVATE/plan.json" "$PRIVATE/inputs"; or exit 1
diff -u "$PRIVATE/alloy.before" "$PRIVATE/inputs/alloy.candidate"
diff -u "$PRIVATE/prometheus.before" "$PRIVATE/inputs/prometheus.candidate"
```

The renderer uses existing Artemis PyYAML, not a new server dependency. It preserves existing Prometheus jobs/top-level configuration and appends only this job; Alloy is appended without replacing the host Docker pipeline. Review every rendered firewall rule and Grafana request. Include legitimate existing clients; an empty IPv6 set intentionally denies that endpoint. The Grafana group is initially paused and binds notification settings directly to one existing reviewed contact point; no shared policy rewrite occurs. Source templates require real datasource IDs privately, never dummy values.

Choose unique `/var/lib/floci-observability-activation/NAME` backups per role. Review each generated profile; set `prerequisites_reviewed` to true **only after actual checks**. Pin resulting profile SHA256s; all input files are independently pinned inside them. Any edit requires new review and authorization. Profiles share the input folder and are mode 0600. Do not change them between activation/rollback.

### Gate 2: authorized transfer (still not an application deployment)

After explicit approval of kit/profile hashes, transfer only this reviewed kit and the private input directory, never controller state/plans/releases. Verify manifest hash against the approved value before executing remote scripts. Use a new exclusive remote directory; do not replace an existing kit:

```fish
ssh hermes 'umask 077; mkdir "$HOME/floci-observer-20261217T115804Z"'
ssh athena 'umask 077; mkdir "$HOME/floci-observer-20261217T115804Z"'
scp -r "$KIT" "$PRIVATE/inputs" hermes:floci-observer-20261217T115804Z/
scp -r "$KIT" "$PRIVATE/inputs" athena:floci-observer-20261217T115804Z/
```

Copying the `inputs` directory sends nonsecret private endpoint/datasource information and the **public key**, not the private key. No Grafana credentials are in inputs. If minimizing host inventory disclosure is required, send only each role's pinned files plus profile (Grafana requests on Athena only). The full helper kits have identical checksums across hosts.

## Hermes — Bash (Gate 2 only)

```bash
set -euo pipefail; umask 077
cd "$HOME/floci-observer-20261217T115804Z/20261217T115804Z"
sha256sum -c SHA256SUMS
read -r -p 'Approved kit SHA256: ' KIT_SHA
[[ $(sha256sum SHA256SUMS | cut -d' ' -f1) == "$KIT_SHA" ]]
PROFILE=../inputs/hermes.json
read -r -p 'Approved Hermes profile SHA256: ' PROFILE_SHA
sudo bash hermes.sh activate "$PROFILE" --execute "$KIT_SHA" "$PROFILE_SHA"
```

This creates dedicated persistent firewall and observer units, a root-controlled code prefix `/opt/floci-observability`, private collector configuration/spool and `floci-events` receiver account/inbox. Alloy retains existing Docker privilege; the receiver gets **none**. The receiver has only a source-restricted forced key, no password/interactive/forwarding access; its narrow SSH Match policy is syntax-checked before reload. The account/PAM policy may still refuse public keys: stop and diagnose, do not blindly unlock the account or weaken SSH. Root-owned public `authorized_keys` is readable but not writable by the receiver. Named/default ACLs give `alloy` only inbox read/traverse; verify inherited ACLs on the first genuine record.

Alloy's complete candidate is validated before installation, written in place to retain its inode, then reloaded through the current private `/-/reload` endpoint. The observer requires its guard at boot; no system or app Docker restart occurs. Dedicated guard tables add drops before existing permissive chains and never flush unrelated tables. Bridge identity must be rechecked if Docker networks are ever recreated. The new unit files are persistent; a real boot/recovery demonstration remains separately authorized and unverified.

## Athena — Bash (Gate 2 only)

Verify the same kit checksum/profile approvals, then:

```bash
set -euo pipefail; umask 077
cd "$HOME/floci-observer-20261217T115804Z/20261217T115804Z"
read -r -p 'Approved kit SHA256: ' KIT_SHA
[[ $(sha256sum SHA256SUMS | cut -d' ' -f1) == "$KIT_SHA" ]]
PROFILE=../inputs/athena.json
read -r -p 'Approved Athena profile SHA256: ' PROFILE_SHA
sudo bash athena.sh activate "$PROFILE" --execute "$KIT_SHA" "$PROFILE_SHA"
# Grafana authentication/inventory (GET only):
sudo python3 -B grafana.py check ../inputs/grafana.json
# Stop if IDs, receiver, API support or collision checks are unresolved.
read -r -p 'Approved Grafana profile SHA256: ' GRAFANA_SHA
sudo python3 -B grafana.py activate ../inputs/grafana.json --execute --approved-kit "$KIT_SHA" --approved-profile "$GRAFANA_SHA"
```

Athena script verifies the actual existing Prometheus bind source and its snapshot hash. It validates a candidate inside the existing container, installs only its dedicated source guard, writes the mounted config in place and sends **SIGHUP** to Prometheus (not a force-stop). No container/image/volume is replaced. A private `/ready` URL is checked. Native configuration checks are activation-specific prerequisites, not repeated application tests.

Grafana helper requires existing datasource/contact-point identities, refuses existing dashboard/group/rule UID collisions, creates only a dedicated folder if absent, dashboard and **paused** group. It records configuration receipts privately and confirms the shared notification tree is unchanged. Unsupported API/auth/schema errors stop with partial receipts preserved; inspect before retrying. No credentials are stored in profile/backup/arguments. The API token/password is not emitted in errors.

## Artemis event transport — after receiver setup

Create a private SSH config with a dedicated alias, existing verified host key, `User floci-events`, `IdentitiesOnly yes`, the new private key, BatchMode and StrictHostKeyChecking. Use an observed source-specific `from=` restriction. No remote Docker access or forwarding. The SSH config must be mode 0600.

A malformed payload checks authentication and the forced receiver **without creating any event file**. Expect exit 1 and the fixed rejection; exit 255 means transport/auth failure. Do not manufacture a deployment event to make dashboards green:

```fish
printf '{}\n' | ssh -F "$PRIVATE/events-ssh.conf" floci-events floci-event
```

Do not enable hooks or modify the published controller's private configuration until the implementation is reviewed/published and exact-source hosted CI passes for the clean controller checkout. No publication is performed by this procedure. Confirm no active maintenance/saved plan before adding `observability_events_outbox`; a config edit invalidates saved plans. Thereafter use an operator-owned timer/explicit delivery command against only genuine controller records:

```fish
python3 scripts/floci_controller_events.py deliver --outbox "$PRIVATE/controller-outbox" --ssh-config "$PRIVATE/events-ssh.conf" --host floci-events
```

No idle-controller heartbeat or automatic deployment is added. Live positive controller-event acceptance waits for the next separately authorized genuine operation; existing historical evidence must not be relabeled as a new controller run.

## Live metrics/log ingestion acceptance — no workload redeployment

- Existing eight shared targets remain healthy and shared dashboards/datasources/retention unchanged. New scrape is `up=1`; all five observer components are fresh/successful, target membership and single-instance scope valid, readiness 1. Compare sample count against its limit.
- Private ALB app series are present; never scrape a guest directly or infer multi-instance totals. Dashboard request/error/latency queries are sane; idle latency may be absent. Unknown deployment history is not fabricated as success.
- Sanitized app batches advance persistent cursors; source identity/offset and spool sizes are bounded. Loki has fresh `job="floci_deploylab",source="application"` JSON without raw messages/request IDs/secrets. Verify Alloy positions are persistent, and backlog/drop/eviction/gap counters are understood.
- Receiver account is not in Docker/Alloy groups, cannot alter its key/program or execute arbitrary commands, and Alloy ACLs allow only reading. Record acceptance of genuine controller delivery when available; no synthetic events in this inbox.
- Athena alone can reach the private collector. Unapproved sources/IPv6 are denied as reviewed; legitimate existing operators/producers remain functional. No endpoint has been publicly exposed. Do not mistake a loopback-only test for source-restriction acceptance.
- Check observer actual RSS/CPU, disk/spool growth and error counters. Systemd limits are configured budgets, not measured overhead. App source-file rotation/startup logging, terminal-write loss and long-term delivery/retention remain explicit gaps; initial Telegram firing/resolved delivery is accepted below.

## Scoped rollback — requires explicit recovery authorization

Stop delivery/unpause actions first. On Athena remove only receipt-matched Floci Grafana resources (unchanged shared notification tree); then restore the exact original Prometheus file and reload. On Hermes restore original Alloy and reload, disable the observer and its dedicated public credential. No data/cursors/positions/backups/accounts/images or shared services are deleted. Units/source files are retained disabled for evidence. Changed resources or missing receipts stop rollback for review.

```bash
# Athena, same reviewed kit/profiles/hashes:
sudo python3 -B grafana.py rollback ../inputs/grafana.json --execute --approved-kit "$KIT_SHA" --approved-profile "$GRAFANA_SHA"
sudo bash athena.sh rollback ../inputs/athena.json --execute "$KIT_SHA" "$PROFILE_SHA"
# Hermes, use its own PROFILE_SHA:
sudo bash hermes.sh rollback ../inputs/hermes.json --execute "$KIT_SHA" "$PROFILE_SHA"
```

Rollback keeps the restrictive persistent firewall **enabled**. To restore broader prior access, obtain separate network-recovery authorization, confirm the collector is disabled/stopped, then invoke only the dedicated table rollback; it checks the exact installed table receipt and never restores an entire ruleset:

```bash
sudo bash firewall-rollback.sh rollback-firewall ../inputs/ROLE.json --execute "$KIT_SHA" "$PROFILE_SHA" --restore-broader-network
```

No full-volume/whole-config/ruleset restoration, app restart, ASG mutation or automatic infrastructure rollback is included. If a crash occurred before a receipt was captured or a concurrent edit changed a resource, stop for explicit diagnosis. Preserve private input and backup directories.

## Gate 3 — alert enablement/testing (not authorized by Gate 2)

**Accepted execution record — 2026-12-17:** the operator reported final guarded `SUMMARY PASS` after source/CI and telemetry/definition/routing/policy guards. The owned resolved test was removed, only the overdue expression was corrected while paused, and all eleven rules were then enabled and freshly healthy/normal. Updated receipts remain private; original receipts and the original synthetic helper FAIL are preserved. Shared policies, receiver routing and unrelated alerts are unchanged. Do not rerun activation or the synthetic demonstration for this documentation closeout. See [acceptance and remaining limits](floci-observability.md#live-activation-acceptance--2026-12-17).

The preparation instructions below describe historical authorization boundaries, not outstanding work or authorization for another mutation. Future rule changes require their own review and current receipts; original creation-only rollback guards must not be bypassed after enablement.

### Published overdue correction — accepted execution

Only `floci-deployment-overdue.data[0].model.expr` changes: boolean comparisons multiplied together return zero for idle/within-deadline operation and one for an overdue active deployment. Missing either required series remains absent, preserving `noDataState: NoData`. Six real-engine query cases passed; the affected asset regression passed. No Telegram demonstration is repeated.

Original activated kit manifest `e1609d3a83df4b326ddde3f3b786da50e98f06f18a81a05c6627e757507e5e3f` remains immutable. The derivative local package `artifacts/floci-observability-activation/20261217T161821Z` has manifest **`4e3426acf24d1ba69cd0116f7044c750bc91ec3333debb34d6eeed3dcc48af6d`**. Its 23 entries differ only in the canonical alert asset, `SOURCE.json` and provenance note in `README.md`. The private corrected request retains all eleven `isPaused: true`; it does not overwrite original inputs, pins or live receipts. Generated kits/requests and evidence are excluded from Git.

Publish only the canonical alert, focused query-check script and reviewed documentation. Require successful hosted CI for the exact merged main SHA using the controller's existing CI verifier before any live update. Then compare the live rule against the original receipt, change only the approved expression while paused, preserve routing and all other definitions, and retain a new receipt. Do not rerun Hermes/Athena activation or the creation-only Grafana helper: these services already exist. Unpausing remains a subsequent authorized operation with healthy expression/evaluation, receiver and shared-policy guards; no live update is performed by this preparation.

Once data/queries and receiver routing are accepted, separately review unpausing the production Floci group. For a controlled demonstration, create a distinct temporary folder/group/job with cloned expressions against synthetic metric inputs and a labeled test route/receiver; never inject fabricated records into the genuine inbox or fail the app. Observe pending → firing → delivered → recovered/resolved, measure times and remove only test resources. Unpausing/editing provisioned rules changes their receipts: re-record their approved configuration before any later scoped rollback. A real application-failure exercise is separate scope.

## Documentation references

- Alloy reload: https://grafana.com/docs/alloy/latest/reference/http/
- Grafana legacy alert provisioning (API support is a prerequisite): https://grafana.com/docs/grafana/latest/developer-resources/api-reference/http-api/api-legacy/alerting_provisioning/

The original 26 observer tests are offline evidence, not proof of runtime behavior. Separately authorized live activation and final alert enablement are now accepted as recorded above; long-term operational gates remain open. No tests or live operations were repeated for this documentation closeout.

## Publishing operational source

The source companions under `scripts/floci-observability-activation/` must first be assembled into a fresh private kit; do not run them directly from the source directory. Copy those ten files to the new kit root, the three observer/event/probe helpers to `source/scripts`, the eight reviewed assets to `source/observability/floci`, and this guide to `README.md`. Generate a new SHA256SUMS for that package. Keep runtime inputs, private configuration, inventory, old manifests and evidence outside Git. The new package requires its own review/hash authorization; preserve the original approved kit unchanged. Activation is blocked until ACL utilities, authenticated Grafana identities/routing, exact live configuration hashes/storage and source restrictions are confirmed.
