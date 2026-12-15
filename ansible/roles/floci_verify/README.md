# Floci controller verification

Run `playbooks/verify-floci.yml` with explicit localhost inventory. No guest configuration is performed; AWS SSM roles and deployment plays are unchanged. Requires controller Python, AWS CLI, existing authorized host SSH and host-local Docker access. No remote Docker API/socket, guest SSH, installation or privilege changes are used.

Supply a private JSON extra-vars file (outside Git) with `floci_endpoint`, `floci_region`, `floci_asg_name`, `floci_alb_name`, `floci_controller_container`, `floci_alb_connect_ip` (persistent emulator's private helper-network address), `floci_ssh_host`, `floci_release_file`, `floci_image_manifest_file`, and a **new** `floci_acceptance_directory`. Use the accepted release bundle's files, never invented metadata. Explicitly set `floci_verify_read_only_ssh_authorized: true`; optionally set `floci_verify_ssh_config_file` to the approved controller SSH config. Environment defaults to dev; other environments are rejected. The ALB request uses its actual DNS Host header and listener via the emulator's private helper-network address on the SSH host.

From the repository root:

```bash
export ANSIBLE_CONFIG="$PWD/ansible/ansible.cfg"
ansible-playbook ansible/playbooks/verify-floci.yml -i localhost, -e @/private/path/floci-verification.json
```

APIs use only explicit Floci endpoints, literal dummy credentials and disabled ambient credential/config discovery. Host SSH requires existing host keys and batch authentication; authorization permits only inspect/describe, fixed ALB GETs and non-root guest reads. The probe is sent through stdin without remote installation. Guest `docker exec --user 10001:10001` reads process identity/environment and the application log; it never starts/stops the app or writes guest files. Process credential *names* are checked without exporting values. Unknown names are omitted.

`acceptance.json` contains status, checks, release/instance identity, HTTP statuses and bounded diagnostics. Output is private (directory 0700/file 0600), never overwritten and must remain ignored. Logs are sanitized **on Hermes before transport**: at most the last 16 KiB / 40 events per instance, fixed known event/level/method/route values, numeric status/duration and restricted timestamps only. Arbitrary messages, exceptions, headers and unknown keys/values are omitted. Activities/refresh diagnostics contain at most five known statuses each; raw API/Docker/SSH error text is not published. Log collection failure fails acceptance. This is a bounded snapshot, not durable logging or CloudWatch delivery.

Verifier exit codes: 0 accepted; 2 invalid/missing inputs or malformed responses; 3 API/transport unavailable; 4 deployment/release/security mismatch; 5 incomplete/oversized diagnostics. Ansible reports a failed task/nonzero exit and the underlying verifier code; the private JSON retains that code and phase. No-change verification does not prove AWS bootstrap/configuration idempotence or emulator security equivalence to AWS. The Floci tail PID 1 crash/lifecycle and IMDS isolation limitations remain.

Offline checks: `python3 scripts/test-floci-controller.py`, targeted Ansible lint/syntax. Live verification is operator-authorized only; PR CI never connects to the emulator or host.
