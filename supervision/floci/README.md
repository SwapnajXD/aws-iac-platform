# Guarded supervision of an existing Floci container

This is the reusable source of the accepted local supervisor. The Python helper,
systemd unit and unit-syntax validator are byte-for-byte copies of the validated
implementation. The profile example and one test address are **synthetic**;
actual inventory, private profiles and site-specific recovery/orchestration kits
are deliberately excluded.

## Accepted behavior

| Condition | Behavior |
| --- | --- |
| First adoption | Existing container must already be running; adopt without start/stop/recreation |
| Dependencies | Verify Docker, Tailscale, expected private bind and preservation guards within 120 seconds |
| Startup health | Bounded HTTP readiness, expected version/status, then systemd READY notification |
| Unexpected exit | Recover only the same verified stopped container, with fixed 15-second backoff |
| Retry budget | At most three supervisor starts per 1,800-second window per boot; systemd rate limit also applies |
| Permanent mismatch or health exhaustion | Exit 78; latch for diagnosis rather than restart indefinitely |
| Running but unhealthy container | Leave running for diagnosis; no health-triggered container restart |
| Maintenance stop | Explicit durable maintenance latch, guarded graceful stop, explicit resume |
| Detach rollback | Invocation-bound one-use token allows stopping supervision while leaving Floci running |

Docker restart policy must remain `no`. This helper never creates/pulls/removes a
container or changes ASG resources, Terraform state, network rules or catalog.
Docker access is powerful; the service sandbox does not turn it into an
unprivileged security boundary.

Live adoption and one controlled restart passed. Application recovery measured
**39.729s against 300s**; persistent state and unrelated resources were preserved.
The emulator readiness timeout is separate from the end-to-end application
measurement. A host reboot, application crash or automatic rollback is not
proved by that acceptance.

## Files and private configuration

- `floci-persistent.py`: profile/identity checks, guarded lifecycle and health.
- `floci-persistent.service`: systemd dependency, retry and shutdown ownership.
- `profile.spec.example.json`: synthetic inventory inputs, deliberately
  `security_reviewed=false` with no guard selectors; it cannot be activated as-is.
- `test_floci_persistent.py`: mocked failure-path/lifecycle tests.
- `verify_unit.py`: syntax validation using an inert temporary root.
- `SHA256SUMS`: publication checksums, distinct from the historical private kit.

The installed paths are `/usr/local/libexec/floci-persistent.py`,
`/etc/floci-persistent/profile.json` and
`/etc/systemd/system/floci-persistent.service`. A real profile must remain
root-owned, private and outside Git. The unit also depends on the site's existing
`floci-observability-firewall.service`; this folder does not provision it.

For a new installation, first verify the existing container, inventory, effective
guards, dependencies and cold backup. Privately replace every synthetic anchor
and select the actual stable guard tables. Do not simply flip the review flag.
Snapshot/check commands do not certify that an operator selected complete guards:

```bash
# Preparation only, after private inventory review; run on the emulator host.
sudo python3 -B floci-persistent.py snapshot --spec "$PRIVATE_SPEC" --output "$PRIVATE_PROFILE"
sudo python3 -B floci-persistent.py check --profile "$PRIVATE_PROFILE"
```

An installation/adoption needs a separately reviewed maintenance procedure. Do
not install this example over the accepted running system. Operational commands
for the existing service are in the [runbook](../../docs/runbook.md).

## Retained verification

The accepted implementation passed **32 mocked tests** and systemd syntax
validation. Coverage includes adoption, timeouts, unexpected exit, retry
exhaustion, intentional maintenance, identity/configuration drift and detach.
Those completed tests were reused for portfolio closure, not rerun. The published
synthetic fixture is not a fresh live acceptance result.

For future source work, the affected offline commands are:

```bash
python3 -B supervision/floci/test_floci_persistent.py
python3 -B supervision/floci/verify_unit.py
```

Neither command installs a unit or operates live containers. The syntax validator
does not establish the target host's dependency or boot/shutdown behavior.
