# Setup, deployment, rollback and recovery

**Current lifecycle acceptance is complete and the original lease is released.**
Commands below document future authorized operations; they are not instructions
to replay the completed recovery or lifecycle cycle. Select Floci explicitly.
Do not run these examples against a real AWS account.

## Prerequisites and source review

The local path needs Terraform, Python, AWS CLI, Ansible and the existing trusted
host SSH configuration. The emulator host needs Docker, Tailscale, the existing
access guards and the accepted persistent Floci container/data/catalog. Monitoring
uses the existing private Prometheus/Grafana/Loki/Alloy installation.

CI pins Terraform 1.10.5 and AWS provider 5.100.0. Final local lifecycle acceptance
used Terraform **1.15.9** with the same provider; use that version for the retained
local state/workflow. Ansible/controller dependencies are pinned in
`ansible/requirements.txt`, `ansible/requirements.yml` and lint requirements. No real cloud credentials are
needed for backend-free source validation:

```bash
terraform fmt -check -recursive
review_data=$(mktemp -d)
TF_DATA_DIR="$review_data" terraform -chdir=environments/dev init -backend=false -input=false -lockfile=readonly
TF_DATA_DIR="$review_data" terraform -chdir=environments/dev validate
```

Repeat the backend-free procedure for another root only when changing it.
These are setup/reference commands; completed validation was reused at closeout.
Do not turn a documentation review into another runtime acceptance exercise.

## Select and initialize the Floci backend

Bootstrap resources are separate from application environment state. For a new
lab, review [bootstrap setup](../bootstrap/README.md) first; never initialize it
against AWS. For the accepted existing lab, reuse its versioned backend, state
key and lock table. Do not recreate the backend or migrate state.

Privately configure `FLOCI_BACKEND_CONFIG` from
`environments/dev/backend.floci.hcl.example`, with the intended Floci endpoint,
bucket and DynamoDB table. Endpoint reachability must be established from the
machine running each command; do not substitute a real AWS endpoint. The local
alias in the example is operator configuration, not a public service.

```bash
set -euo pipefail
umask 077
: "${FLOCI_BACKEND_CONFIG:?Private reviewed Floci backend file required}"
: "${FLOCI_TF_DATA_DIR:?Private isolated Terraform working directory required}"
export AWS_ACCESS_KEY_ID=test AWS_SECRET_ACCESS_KEY=test AWS_SESSION_TOKEN=test
export AWS_CONFIG_FILE=/dev/null AWS_SHARED_CREDENTIALS_FILE=/dev/null
export AWS_EC2_METADATA_DISABLED=true AWS_PAGER=''
export TF_DATA_DIR="$FLOCI_TF_DATA_DIR"
terraform -chdir=environments/dev init -input=false -lockfile=readonly -backend-config="$FLOCI_BACKEND_CONFIG"
```

The literal `test` values are emulator-only placeholders. Private release inputs
must set `target=floci`, `floci_mode=true`, `environment=dev`, region
`ap-south-1`, the Floci endpoint and the qualified release. Dev defaults alone
select the Nginx fallback, not accepted Release A. Use qualified immutable bundle
inputs; do not invent digests, AMIs or source commits.

## Deploy a qualified release

Use a clean reviewed source checkout and its successful exact-main hosted CI
run. The private controller configuration references existing qualified A/B
bundles, endpoint, backend and authorized verification access. Its release and
qualification hashes are checked; the normal driver creates its own maintenance
lease and refuses another active owner. Raw plans/state remain private.

```bash
set -euo pipefail
: "${FLOCI_PRIVATE_CONFIG:?Reviewed private controller configuration required}"
: "${CI_RUN:?Successful CI run for the exact reviewed main commit required}"
RELEASE=B
RUN_ID="$(date -u +%s)-1"
python3 scripts/floci-private-deploy.py plan --config "$FLOCI_PRIVATE_CONFIG" \
  --run "$RUN_ID" --release "$RELEASE" --ci-run "$CI_RUN" --authorize-maintenance
# STOP: inspect the private plan and printed summary before authorization.
read -r -p 'Reviewed saved-plan SHA256: ' APPROVED_SHA256
python3 scripts/floci-private-deploy.py apply --config "$FLOCI_PRIVATE_CONFIG" \
  --run "$RUN_ID" --release "$RELEASE" --approved-sha256 "$APPROVED_SHA256"
python3 scripts/floci-private-deploy.py verify --config "$FLOCI_PRIVATE_CONFIG" \
  --run "$RUN_ID" --release "$RELEASE"
```

For release changes, the controller permits only intended launch-template/ASG
updates, not resource creation/deletion/replacement. It retains all nine ASG
maintenance suspensions until the numeric template/image/startup checks pass,
then verifies managed replacement, target registration, application identity and
strict convergence. Plans expire; failed/stale operations retain ownership and
require reconciliation, not a blind retry. [Full controller contract →](floci-private-cicd.md)

## Roll back

Select the previous accepted immutable release, for example `RELEASE=A`, with a
**new** run ID. Run the same plan → inspect/authorize → apply → verify sequence.
Retain the combined image catalog and both qualified release mappings. Rollback
changes desired release configuration; it does not restore old Terraform state,
overwrite the catalog, manually start an instance or reuse an old plan.

## Read-only application verification

The existing private extra-vars file supplies explicit endpoint, ASG/ALB/release
and authorized host inspection inputs. Choose a fresh private acceptance output
directory. This verifies Floci, not canonical AWS configuration over SSM:

```bash
ANSIBLE_CONFIG="$PWD/ansible/ansible.cfg" \
  ansible-playbook ansible/playbooks/verify-floci.yml -i localhost, -e "@$FLOCI_VERIFY_VARS"
```

Require all five actual ALB endpoints (`/`, `/healthz`, `/readyz`, `/version`,
`/api/runtime`), matching release/runtime identity, healthy managed membership
and targets, guest isolation and bounded sanitized logs. A running container or
successful ASG refresh alone is insufficient. [Verifier inputs →](../ansible/roles/floci_verify/README.md)

## Floci maintenance, backup and recovery

Use the installed supervisor as the sole lifecycle owner. Docker restart remains
`no`. Before planned shutdown, establish a fresh controller maintenance window,
record the accepted release/backend identity and verify no competing operation.
Do not copy the archived lease from the completed cycle.

On the emulator host, the read-only guard check and intentional maintenance stop
are:

```bash
sudo python3 -B /usr/local/libexec/floci-persistent.py check
sudo python3 -B /usr/local/libexec/floci-persistent.py maintenance
sudo systemctl stop floci-persistent.service
```

Confirm the pinned existing container is stopped before a cold backup. A timeout
does not prove shutdown; do not force-kill or repeat stop/start. Using privately
verified paths and the pinned container ID, the backup portion is:

```bash
set -euo pipefail
umask 077
: "${FLOCI_CONTAINER_ID:?Pinned existing container ID required}"
: "${FLOCI_DATA_DIR:?Verified persistent data mount source required}"
: "${FLOCI_CATALOG_FILE:?Verified read-only catalog source required}"
: "${BACKUP_DIR:?New private backup directory required}"
test "$(sudo docker inspect --format '{{.State.Running}}' "$FLOCI_CONTAINER_ID")" = false
mkdir -m 0700 "$BACKUP_DIR"
sudo tar --numeric-owner -cpf "$BACKUP_DIR/data.tar" -C "$FLOCI_DATA_DIR" .
sudo install -m 0600 "$FLOCI_CATALOG_FILE" "$BACKUP_DIR/catalog.yaml"
sudo install -m 0600 /etc/floci-persistent/profile.json "$BACKUP_DIR/profile.json"
sudo chmod 0600 "$BACKUP_DIR/data.tar"
sudo tar -tf "$BACKUP_DIR/data.tar" >/dev/null
sudo sha256sum "$BACKUP_DIR/data.tar" "$BACKUP_DIR/catalog.yaml" "$BACKUP_DIR/profile.json" > "$BACKUP_DIR/SHA256SUMS"
sudo sha256sum -c "$BACKUP_DIR/SHA256SUMS"
```

Retain the checksum/backup receipt privately. This verifies archive readability
and checksums; it does not establish an untested full-host disaster restore.
Resume only after preservation checks and backup acceptance:

```bash
sudo python3 -B /usr/local/libexec/floci-persistent.py resume
sudo systemctl start floci-persistent.service
sudo systemctl is-active floci-persistent.service
sudo systemctl is-enabled floci-persistent.service
```

Startup may replace stopped ASG guests. Verify the current managed member against
the selected release/template, target registration and actual application, then
state lineage/checksum/unlocked backend and unrelated resources. Preserve the
emulator container/data; do not require obsolete guest instance IDs. Release the
new maintenance owner only after its own acceptance. Do not edit emulator storage
or Terraform state to force a match. Backend recovery/migration is a separate
approved procedure in [bootstrap recovery](../bootstrap/README.md#state-operations-and-recovery).

### Detach supervision without stopping Floci

For an explicitly authorized detach rollback, arm the invocation-bound token
immediately before stopping the unit:

```bash
sudo python3 -B /usr/local/libexec/floci-persistent.py detach
sudo systemctl disable floci-persistent.service
sudo systemctl stop floci-persistent.service
```

The token expires after 120 seconds. Verify the same container remains running
with unchanged start time/restart count and policy `no`. A bare unit stop without
detach is a graceful container shutdown, not a detach rollback. Do not use these
commands as a demonstration on the accepted system. [Supervisor behavior →](../supervision/floci/README.md)

## Scoped application cleanup/redeployment

The completed cycle deleted only `module.compute.aws_autoscaling_group.this`,
then recreated it with Release A. The launch template, ALB, backend/history,
catalog/data, supervisor and observability remained intact. **A full environment
destroy is not an equivalent cleanup** and can remove logs or shared resources.

For a future approved cycle, first establish fresh exclusive controller ownership
using the site's reviewed maintenance procedure. The normal release-update driver
rejects creations/deletions; do not bypass that guard. These commands show the
Terraform portion of the scoped procedure, not lease acquisition/release:

```bash
# Use the initialized Floci-only TF_DATA_DIR/backend above and private Release A inputs.
set -euo pipefail
umask 077
: "${RELEASE_A_VARS:?Reviewed qualified Release A variable file required}"
: "${PRIVATE_PLAN_DIR:?New private plan/evidence directory required}"
mkdir -m 0700 "$PRIVATE_PLAN_DIR"
terraform -chdir=environments/dev plan -input=false -lock=true -lock-timeout=0s \
  -destroy -target=module.compute.aws_autoscaling_group.this \
  -var-file="$RELEASE_A_VARS" -out="$PRIVATE_PLAN_DIR/cleanup.tfplan"
terraform -chdir=environments/dev show -json "$PRIVATE_PLAN_DIR/cleanup.tfplan" > "$PRIVATE_PLAN_DIR/cleanup.json"
sha256sum "$PRIVATE_PLAN_DIR/cleanup.tfplan"
# STOP: inspect the private plan; authorize only exactly one ASG deletion.
read -r -p 'Approved cleanup plan SHA256: ' CLEANUP_SHA
test "$(sha256sum "$PRIVATE_PLAN_DIR/cleanup.tfplan" | cut -d ' ' -f 1)" = "$CLEANUP_SHA"
# Only after approval, apply that exact saved plan, never a newly generated plan.
terraform -chdir=environments/dev apply -input=false -lock=true -lock-timeout=0s "$PRIVATE_PLAN_DIR/cleanup.tfplan"

# After cleanup/state acceptance, create a NEW FULL plan, not another targeted plan.
terraform -chdir=environments/dev plan -input=false -lock=true -lock-timeout=0s \
  -var-file="$RELEASE_A_VARS" -out="$PRIVATE_PLAN_DIR/redeploy.tfplan"
terraform -chdir=environments/dev show -json "$PRIVATE_PLAN_DIR/redeploy.tfplan" > "$PRIVATE_PLAN_DIR/redeploy.json"
sha256sum "$PRIVATE_PLAN_DIR/redeploy.tfplan"
# STOP: require only one ASG creation, no update/delete/replace or deferred actions.
read -r -p 'Approved redeployment plan SHA256: ' REDEPLOY_SHA
test "$(sha256sum "$PRIVATE_PLAN_DIR/redeploy.tfplan" | cut -d ' ' -f 1)" = "$REDEPLOY_SHA"
terraform -chdir=environments/dev apply -input=false -lock=true -lock-timeout=0s "$PRIVATE_PLAN_DIR/redeploy.tfplan"
```

Review uses the **exact binary plan hash**, qualified release, source/input/backend
identity and current state. Retain a checksummed pre-change state snapshot and
versioned object identity privately. Plans must be fresh; keep locking enabled.
Never use `state rm/push`, Terraform apply on bootstrap, Docker prune, manual
resource deletion or an old state restore as application rollback.

Final acceptance requires application verification, a **full non-target plan
with zero resource actions**, same lineage, advanced serial, matching DynamoDB
checksum, unlocked backend, retained original object version, and unchanged other
resource identities. Verify the same running Floci container, active/enabled
supervisor, Docker restart `no`, data/catalog/networks and unrelated services.
Only then archive/release the matching maintenance lease under its controller
lock. Any failure retains the lease/evidence; reconcile actual state before retry.

## AWS boundary

Real AWS dev deployment and teardown were verified on 2026-12-29. Use a fresh
approved maintenance window and the [AWS demonstration runbook](aws-demonstration.md)
for any future execution. The demo state backend was intentionally removed after
backup; historical saved plans must not be replayed. AWS uses approved short-lived
identities, immutable ECR images, SSM and S3 native locking. Select the AWS target
explicitly before initialization. The [AWS CI/CD workflow design](ci-cd.md) still
requires separately reviewed OIDC trust and protected environments. See the
[accepted evidence](aws-evidence.md) and [project status](STATUS.md).
