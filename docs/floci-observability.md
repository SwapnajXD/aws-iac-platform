# Private Floci observability

Locally implemented; **not activated or live accepted**. Existing CI/CD A → B → A acceptance remains closed on source `168179ec436506bdabf51eebb7bcc04068424936`; documentation main `f9003792252ec13d85b8ff37851fa92bda8a5262` passed hosted CI 49821172303. No release/deployment/rollback test needs repeating for this implementation. AWS CloudWatch acceptance remains separate.

## Topology and trust

Athena's existing Prometheus scrapes a private native Hermes observer. The observer uses explicit private Floci 2.6.0 HTTP endpoints and literal dummy credentials, a fixed allowlist of **describe-only** AWS CLI operations, and the actual ALB Host/listener for `/readyz` and `/metrics`. No public bind, remote Docker socket, guest SSH, guest mount, instance role, experiment endpoint or startup adapter change is introduced. Prometheus remote-write stays disabled. No second Prometheus/Grafana/Loki/Alloy/Alertmanager is needed.

Application samples have `scope="single_instance"` and the `floci_deploylab_` prefix. Desired capacity and actual membership must both equal one; otherwise app samples are absent and scope validity is zero. This is not per-instance or aggregate multi-replica visibility. Request health/metrics probes are excluded by DeployLab itself; p95 has no meaningful value while idle. Application counters reset on guest replacement; Prometheus rate functions handle resets. A metrics collection failure does not manufacture a readiness failure. Samples expire after 60s, including if the collection thread stalls; failed collection clears prior app samples immediately.

Continuous collector component health/freshness is distinct from event-driven controller state. **Never alert on the age of the controller's last event.** An accepted, idle controller remains idle indefinitely. An unknown history has last-event timestamp zero; it is not evidence of a completed deployment. Alert only on an explicit failure or an active operation passing its recorded deadline. The verify event retains the original pre-resumption 300-second deadline, rather than extending it. No automatic rollback or lease recovery is added.

## Local components and private configuration

- [Collector](../scripts/floci_observability.py): Python standard library plus existing AWS CLI and Docker CLI. Reuses [sanitization](../scripts/floci_controller_probe.py), fixed non-root guest reader and ownership labels.
- [Controller event transport](../scripts/floci_controller_events.py): standard-library outbox, content-addressed inbox and exact-ACK SSH delivery. Optional `observability_events_outbox` in the existing private controller JSON enables hooks; default behavior without this field is unchanged. Outbox must be absolute and outside the checkout. Changing private configuration invalidates any existing saved plan; never edit it mid-maintenance.
- [Assets](../observability/floci/): dedicated dashboard/alert definitions, one scrape job, additive Alloy file components, systemd unit and **unapplied** IPv4/IPv6 firewall templates.

Copy [collector.example.json](../observability/floci/collector.example.json) to a private operator file and replace every null with inventory-confirmed values. It is intentionally not runnable as committed. Endpoint must be an explicit private IP on HTTP port 4566; region defaults to the project's region. Bind to a chosen private Hermes address and unused unprivileged port, with Athena-only source access. Keep addresses, resource names, datasource IDs, receiver settings, keys and rendered files outside Git. Install service/config paths only in an approved activation window; config should be owned by the service account, mode 0600, under a root-controlled directory.

The [unit](../observability/floci/floci-observability.service) uses the existing trusted `alloy` identity, writes only its state directory, has no capabilities, and limits memory to 256 MiB (192 MiB high), CPU to 25%, tasks to 32 and descriptors to 256. Docker socket access is **host-root-equivalent despite these systemd restrictions**; it is already held by native Alloy. Do not extend that access to an event receiver, application guest or remote client. Files under `/opt/aws-iac-platform` must be root-owned and immutable to the service. Confirm actual tools/group access and unit compatibility before activation; do not upgrade packages implicitly.

## Application log durability and bounds

The source is the existing private guest file `/tmp/deploylab/application.log`, not Docker stdout. The observer discovers only ASG members, verifies emulator owner/namespace/region/resource labels and unprivileged guest settings, then executes a fixed reader as UID/GID 10001. The reader permits only that regular, non-symlink, correctly owned file. It returns at most 64 KiB per member/poll, using device/inode identity and byte offset.

Each complete record is field/event-allowlisted **before** persistent host storage. Messages, exception text, arbitrary paths/headers, request IDs and credentials are never forwarded. Incomplete lines wait for the next read; lines over 8 KiB are discarded with byte accounting. Only sanitized content goes into immutable content-addressed JSONL batches. Batch files are fsynced and published before the cursor is atomically persisted. Crash replay reuses the same batch without rewriting it, so Alloy's persistent positions do not see a new duplicate file. This prevents collector replay duplicates; it does not promise exactly-once delivery through Loki retries or lost Alloy position state.

State must never be silently reset on corruption. A process lock prevents competing collectors. Up to 64 source cursors are retained. Spool defaults: **32 MiB, 2,048 batches, seven days**, whichever limit comes first. Rotation removes only recognized files; sanitized interrupted-writer temporary batches are cleaned during rotation. Preserve persistent Alloy positions. Monitor `log_gaps_total`, `log_dropped_bytes_total`, `log_evicted_batches_total`, backlog and source size. Evictions can be normal retention or potential loss if Alloy is behind; they are not proof of ingestion. Maintain filesystem headroom for state, temporary batches and Alloy buffers.

Replacement/truncation changes are reported as gaps. When a guest disappears, unknown terminal-write loss is reported once even if its previously observed EOF was collected. The design makes **collected** logs durable; it cannot guarantee complete pre-removal collection from an ephemeral guest. The existing application file remains unrotated because startup changes are deferred: source-size monitoring and bounded host spooling do not fix that guest-disk growth. Do not claim startup logs or complete log-loss prevention accepted.

## Event delivery without a new Alloy service

Artemis records only schema/run/release-slot/source-commit/stage/status/time/deadline. No saved-plan hash, backend state, config, raw errors or credentials enter this stream. Hooks queue started/planned/applied/accepted/failed events without performing SSH inside the deployment operation. Telemetry failure prints a fixed warning and cannot bypass deployment guards, change its exit status, resume processes or clear a lease. An unavailable/full outbox is an operational fault, not proof events were delivered.

After private setup, a bounded operator timer can run:

```text
python3 scripts/floci_controller_events.py deliver --outbox PRIVATE_OUTBOX --ssh-config PRIVATE_SSH_CONFIG --host DEDICATED_EVENT_ALIAS
```

Provision a **separate non-Docker receiver account/key**. Its authorized-key entry must use `restrict` and this fixed forced command, with no PTY, forwarding or arbitrary shell:

```text
/usr/bin/python3 -B /opt/aws-iac-platform/scripts/floci_controller_events.py receive --inbox /var/lib/floci-events
```

The receiver requires `SSH_ORIGINAL_COMMAND=floci-event`, accepts at most 2 KiB of strict JSON, uses a fixed inbox and acknowledges its canonical hash. Outbox deletion requires exit zero and the exact ACK; retries preserve the same immutable receiver file. Keep the account's home/authorized_keys and program root-controlled; give it write access only to its inbox. Give `alloy` **read/traverse ACLs** on the inbox/files, including inherited ACLs for new files; do not grant the receiver membership in Alloy/Docker groups or access to controller configuration. Validate ACL inheritance after atomic file publication.

Outbox/inbox stop accepting new records at 1,024 files rather than silently evicting undelivered events. Monitor sender failures locally; retain records until exact ACK. Explicitly archive acknowledged inbox events older than the seven-day window with ownership checks after Loki/Alloy positions are confirmed. The collector persists the latest valid status independently and never replaces it with an older replay. No periodic idle-controller heartbeat is required. Raw controller evidence stays in its existing private store.

## Additive activation checklist — separate authorization required

1. Authenticate to existing Grafana; confirm Prometheus/Loki datasource UIDs, folder/dashboard UID availability, built-in alerting and an approved contact point. Import the new dashboard using its two datasource inputs; privately render `__PROMETHEUS_UID__` and the correct org before provisioning the new alert group. Preserve existing dashboards/rules. Notification policy is intentionally omitted: add a project-label route without replacing the shared policy; confirm firing **and resolved** delivery routing.
2. Confirm existing Prometheus/Grafana/Loki/Alloy volumes and mounts, free bytes, permissions and backups. Preserve Prometheus 15-day/7-GiB and Loki seven-day retention. The inventory showed approximately 16 GB free on Athena root, but did not establish each volume's usage. Investigate the observed transient Loki 503 before claiming sustained delivery. Measure resource impact; no capacity benchmark is claimed.
3. Review/render [Hermes](../observability/floci/hermes-firewall.nft.tmpl) and [Athena](../observability/floci/athena-firewall.nft.tmpl) guards privately. Keep existing `prometheus_guard`, Docker/Tailscale/Kubernetes chains and legitimate operators/producers. Drop unapproved sources before permissive chains; cover native INPUT and Docker-forwarded DNAT paths, including Grafana host/container port translation and IPv6. IPv6 source sets may remain empty to deny it. Templates never flush rules or grant overriding accepts; review bridge names, existing-table collisions, boot persistence and local/remote recovery access before any separately approved firewall action. No firewall changes were applied locally.
4. Create private state/inbox/outbox paths and ACLs; verify existing Alloy persistent positions and Docker access. Validate the candidate full Alloy configuration and Prometheus job with installed tools before an approved reload. Merge the fragment, not the shared configuration file. Keep the native collector endpoint private and source-restricted before starting it.
5. In an approved activation, verify fresh single-instance samples, sane idle panels, sanitized logs/cursors/retry behavior and bounded resources without rerunning A/B acceptance. Record any loss window. Confirm an idle controller never triggers a heartbeat/stale-controller alarm. All data and rendered configuration remain private.
6. Separately authorize a temporary synthetic alert group/source, isolated from production workload control, to demonstrate readiness/target/deployment failure firing, receiver delivery and recovery/resolution. Remove only those test objects afterward. Actual application-failure/recovery demonstration requires separate authorization. No ASG, Terraform, Floci, release or startup modification is required by this local implementation.

## Validation boundaries

Run only `python3 scripts/test-floci-observability.py` for new observer/event cases. These offline tests mock external transport; they do not prove actual Grafana expression evaluation, nftables installation, Alloy ingestion/positions, notification delivery, systemd sandbox behavior or runtime overhead. Hosted credential-free CI includes them; the changed source needs its own successful exact-source hosted CI before future CD. Existing CI/CD and real AWS workflows retain their guards. Real CloudWatch Agent/log/metric/alarm/SNS/IAM/cost acceptance remains mandatory future work.
