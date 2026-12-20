# Floci 2.6.0 DeployLab adapter

This is the temporary dev integration path. Both isolated releases and persistent ASG/ALB A → B → A deployment/rollback are accepted with strict Terraform convergence. See the [sanitized acceptance record](floci-acceptance.md) for release identities, measurements and boundaries. Catalog maintenance recovered functionally but breached its 300-second budget at 457.1 seconds. Real AWS deployment and acceptance remain mandatory once account access is available. Operational instructions below require their own explicit authorization.

## Release evidence and catalog generation

The generator works offline. Supply the authentic DeployLab GHCR publisher `release.json`, a saved `docker image inspect` result for that exact digest, and the reviewed successful main-push GitHub CI run JSON. Required run fields are `id`, `status`, `conclusion`, `event`, `head_branch`, `head_sha`, `repository.full_name` and `path`. This must identify `SwapnajXD/DeployLab`, `.github/workflows/ci.yml`, and the selected source commit. Files must come from trusted retrieval and operator review; JSON assertions are consistency checks, not signatures or independent attestation of CI/scanning. Do not reconstruct missing publication evidence from historical digest strings.

The official publisher record supplies `image_digest`, `source_commit`, `version`, `build_time` and `image_id`. Image inspect must establish the matching repo digest/configuration ID, OCI labels, baked environment, Linux/amd64, `/app`, UID/GID 10001 and `python -m deploylab` CMD. The first adapter supports the published amd64 image on t3 only. Registry credentials stay on the emulator/controller, never in the application.

With the reviewed evidence already available locally:

```bash
python3 scripts/generate-floci-catalog.py --initial-catalog \
  --release /absolute/evidence/release.json \
  --image-inspect /absolute/evidence/image-inspect.json \
  --image-manifest /absolute/evidence/image-manifest.json \
  --ci-run /absolute/evidence/ci-run.json \
  --region ap-south-1 \
  --output-dir /absolute/releases/deploylab-release-1
```

For every subsequent release, replace `--initial-catalog` with:

```bash
--previous-catalog /absolute/releases/deploylab-release-1/image-catalog.yaml
```

Use a new output directory each time. The generator preserves all entries from the exact vendored 2.6.0 catalog, its default and public parameter aliases. It retains prior immutable release mappings, rejects collisions/tampering, and assigns `ami-<17 hex>` from SHA-256 of `<GHCR URI>|linux/amd64`. No existing ID is repointed. Outputs are `image-catalog.yaml`, selected `release.json`, `dev.tfvars.json`, rendered `user-data.py` and `SHA256SUMS`. Equal inputs produce equal output bytes. The image manifest digest and Docker configuration ID are distinct and both verified. Docker may report either configuration-based or manifest-based image IDs. For manifest-based IDs, supply unaltered registry manifest bytes with `--image-manifest`: their SHA-256 must equal the pinned GHCR digest, their config digest must equal the publisher image ID, and Docker Descriptor/ID must match that verified manifest. The original publisher record and Docker inspection are never rewritten. The manifest is retained in the checksummed bundle. Runtime verification uses `scripts/floci_image_evidence.py` to resolve the actual local engine ID on either image store.

Retain each complete bundle and evidence for rollback. Activate a newer catalog containing both releases and select the prior bundle's release object/AMI to roll back; do not replace the catalog with an older file that removes newer entries. Mount the selected catalog read-only with `FLOCI_SERVICES_EC2_IMAGE_CATALOG_PATH`. Floci caches it; activation/restart is a separately approved operation, not hot reload.

## Terraform selection and application startup

`environments/dev` alone exposes nullable `floci_deploylab`. Null preserves Nginx. After isolated runtime acceptance, supply the generated `dev.tfvars.json` explicitly alongside `target=floci`, `floci_mode=true` and `floci_unprivileged_guests_confirmed=true`. The attestation defaults false and must reflect verified runtime configuration, not an assumption. Persistent ALB deployment also requires the helper-network `/32` input documented below. These instructions authorize no init, plan or apply against the existing environment.

The release selects its deterministic AMI, overrides the ordinary AL2023 fallback selection, and omits the launch-template instance profile. Existing local IAM resources can remain modeled, but the application guest receives no role. Conflicting AWS image/revision/ECR/artifact/secret/agent/monitoring inputs are rejected. `app_port` is fixed at 8080; `/` remains compatible with ALB readiness. Staging/prod have no application adapter input. Their example Windows AMI references and dev's actual fallback reference are corrected to Floci AL2023 `ami-0abcdef1234567891`; these IDs must never be used as real AWS AMIs.

User data runs through `/usr/local/bin/python`, retains UID/GID 10001, and rejects effective capabilities or mismatched baked `APP_VERSION`, `GIT_SHA` and `BUILD_TIME`. It launches `python -m deploylab` in `/app`, detached from the user-data exec stream, on `PORT=8080`. There is no Docker port-80 mapping in this mode. Startup uses only the existing image and Python standard library, never package managers, systemd, nested Docker or an application Docker socket.

The child environment is an explicit allowlist. Credentials, endpoint overrides, proxies, Python hooks and experiment tokens are removed; experiments are forced off. The digest suffix is injected as `IMAGE_DIGEST`. `AWS_REGION` describes the selected configuration. A syntactically valid Floci-provided `AWS_EC2_INSTANCE_ID` becomes `EC2_INSTANCE_ID`; no ID or AZ is constructed. DeployLab may discover genuine emulator placement through its existing bounded IMDSv2 path.

Only `/tmp/deploylab` is used for startup state/logs (0700, same owner); application files stay read-only to UID 10001. Startup checks `/`, `/healthz`, `/readyz` and exact `/version`, fails on unhealthy/mismatched releases, and terminates a newly started unhealthy process. Repeated healthy startup retains the same process; changing releases requires replacing the instance.

## Persistent ALB connectivity adapter

For Terraform-managed dev DeployLab behind the existing ALB, set `floci_alb_source_cidr` to the **persistent Floci process's actual helper-network IPv4 address with `/32`**. Select/reserve that address only after Hermes network inventory. No IP is hardcoded in dev configuration. Use the source address used by Floci's ALB proxy/health checks, not the guest address, host gateway, isolated smoke address or entire Docker subnet.

The input must be one canonical private RFC1918 IPv4 `/32`. The dev root enables the adapter only for `target=floci`, `floci_mode=true` and a selected `floci_deploylab` release. The security module retains the original ALB-SG ingress and adds one TCP 8080 rule from the supplied host. It rejects public addresses, wildcard/subnet allowances, IPv6, lists, malformed/noncanonical values and non-dev/non-8080 usage. Missing sources fail when this deployment is selected. AWS and Nginx configurations must leave the input empty and receive no additional ingress.

After inventory, add this input to the separately reviewed future Terraform invocation:

```bash
: "${FLOCI_HELPER_IPV4:?Select the persistent control-plane IPv4 after network inventory}"
# Additional Terraform CLI input, alongside the approved release var-file:
# -var="floci_alb_source_cidr=${FLOCI_HELPER_IPV4}/32"
```

This is an emulator-only connectivity exception, not a change to the AWS/ECR contract. Reserve the selected address across persistent emulator recreation. ALB target health and exact application release through the ALB still require runtime acceptance; no ingress has been changed on Hermes by this implementation. The previously accepted smoke kit remains unchanged and is not regenerated for this Terraform adapter.

## Paused persistent-dev deployment

`floci_suspended_processes` is an explicit dev-only maintenance input, defaulting to `[]` (normal operation). Nonempty values require `target=floci`, `floci_mode=true` and `environment=dev`; AWS rejects the override. Only the nine named ASG processes are accepted. Staging/prod do not expose it. Existing Nginx, AWS bootstrap, backends and rolling refresh settings are unchanged.

For the paused persistent ASG, retain **all nine** processes in a private maintenance var-file alongside the accepted release bundle:

```json
{
  "floci_suspended_processes": [
    "Launch", "Terminate", "AddToLoadBalancer", "AlarmNotification", "AZRebalance",
    "HealthCheck", "InstanceRefresh", "ReplaceUnhealthy", "ScheduledActions"
  ]
}
```

Pass that file using `-var-file=/absolute/private/maintenance.tfvars.json`, the selected accepted bundle's `dev.tfvars.json`, `floci_unprivileged_guests_confirmed=true` and `floci_alb_source_cidr=${FLOCI_HELPER_IPV4}/32` using the privately recorded, verified persistent controller address. The CIDR remains an input, never a hardcoded Terraform default. Keep desired/min/max capacity unchanged while paused; changing desired/min can invoke the provider's capacity waiter while Launch is suspended.

1. Review a fresh saved plan: no additions/deletions/replacements, all nine suspensions retained, new DeployLab AMI, no instance profile, and only the intended helper `/32` ingress addition. Apply only after separate approval; do not resume anything before that configuration update.
2. After the approved apply, read the ASG and resolve its **numeric** launch-template version with DescribeLaunchTemplateVersions. Verify that exact version selects the **selected bundle's AMI**, its accepted release/startup metadata, private networking and no instance profile. A and B identifiers are recorded in the acceptance summary. Checking only the template's latest/default version is insufficient. Keep Launch suspended until this proof succeeds; an old ASG reference may still select the Windows AMI.
3. After the numeric template gate and explicit runtime approval, resume all nine retained maintenance processes. For an existing guest refresh, leaving `Terminate` or `InstanceRefresh` suspended would pause replacement. Verify a new ASG-owned instance, old-target removal, healthy target registration and all five actual ALB endpoints with the selected release and actual identity. Filling an empty group requires no extra refresh; release changes already trigger the configured refresh. Diagnose a stall before supported API reconciliation; never launch an unmanaged instance.

The pinned AWS provider v5.100.0 still issues StartInstanceRefresh when the launch-template reference changes; the maintenance input does not disable or rewrite refresh configuration. Floci 2.6.0 reports an empty-ASG refresh as Successful immediately, even with Launch suspended. That result is not application acceptance.

**Reconcile inputs after each resumption:** remove the resumed process names from the maintenance var-file before the next plan; once all processes are enabled, remove the override or set it to `[]`. Keep the same release, CIDR and other deployment inputs. A refresh-enabled plan reads the live suspension set; with matching inputs there is no suspension change. Do not reuse the saved maintenance plan after any manual resumption: it can re-suspend processes. The [pinned provider](https://github.com/hashicorp/terraform-provider-aws/blob/v5.100.0/internal/service/autoscaling/group.go) excludes suspension-only changes from UpdateAutoScalingGroup and its default refresh triggers; clearing this input alone does not change launch-template/user-data or initiate another refresh. Investigate any new launch-template/refresh-trigger change rather than applying it as maintenance reconciliation.

## Security and lifecycle boundaries

Floci 2.6.0 defaults security-group enforcement off and then runs EC2 containers privileged. This is unacceptable for the adapter. Require `FLOCI_NETWORK_SECURITY_GROUP_ENFORCEMENT_ENABLED=true` with a compatible installed helper image. Source uses an unprivileged workload and drops `NET_ADMIN`/`NET_RAW`; a separate network helper receives `NET_ADMIN`. This helper privilege is outside the application guest. Confirm Docker inspect before accepting any runtime result. Do not compensate with root, extra capabilities or a custom Floci fork.

App-as-guest is a different boundary from AWS host plus bridged Docker. Hop limit 1 does not prove IMDS isolation here. No profile is attached, child credentials are absent, and the smoke test checks that the metadata credential endpoint is denied/absent when reachable. Metadata identity can still be reachable and must be reported honestly. This does not establish AWS IAM or credential isolation; future AWS tests must prove the original boundary.

Floci overrides CMD with `tail -f /dev/null`, which remains PID 1. The application is a background process; PID 1 neither supervises it nor guarantees Gunicorn SIGTERM forwarding/reaping. An app crash can leave EC2 marked running. Test ALB/ASG failure detection separately before integration acceptance; do not claim graceful container shutdown, self-healing or zero drift from initial readiness. Replace a failed guest rather than treating user-data as a process supervisor. Floci may attempt its own SSH setup; non-root permissions must prevent installation, no SSH rules/keys are configured, and the smoke test rejects a listener.

The AWS ECR schema/validators, saved-plan/OIDC workflows, SSM/Ansible bootstrap, profile, Docker security and S3 native locking remain unchanged. The Floci backend still uses S3-compatible storage plus DynamoDB locks; this smoke test uses neither existing Terraform state nor the existing ASG. CloudWatch/SSM/ECR runtime acceptance is not established. Blue/green remains deferred.

## Exact isolated smoke-test commands on Hermes (separate approval required)

Do not run these as part of PR CI or this implementation task. Use a trusted operator-controlled private host. Obtain the reviewed bundle and actual installed image IDs through the approved local workflow; do not guess IDs, rebuild images or fabricate evidence. Install/pull prerequisites only through separately approved operator actions. Floci may access GHCR to resolve the pinned image even when cached.

After reviewing the installed Floci image as version 2.6.0 and the matching network helper, set their Docker image IDs and the absolute reviewed bundle path:

```bash
export FLOCI_IMAGE='sha256:REPLACE_WITH_INSTALLED_FLOCI_2_6_0_IMAGE_ID'
export FLOCI_NETWORK_HELPER_IMAGE='sha256:REPLACE_WITH_COMPATIBLE_INSTALLED_HELPER_IMAGE_ID'
bash scripts/floci-deploylab-smoke.sh --execute /absolute/releases/deploylab-release-1
```

The placeholders deliberately fail validation. Transfer the complete revised kit, including `floci-deploylab-smoke.sh`, `floci-deploylab-cleanup.sh`, `floci_image_evidence.py` and `floci_smoke_isolation.py` in its `scripts` directory. The prior unnamespaced kit is NO-GO and must not be executed. The script accepts only explicit local image IDs, verifies bundle checksums and the locally installed GHCR image, generates a fresh UUID4 resource namespace on every execution, and records it with the emulator/network IDs. It creates a dedicated bridge with `com.docker.network.bridge.host_binding_ipv4=127.0.0.1`, explicitly selects it via `FLOCI_SERVICES_DOCKER_NETWORK`, and keeps security-group enforcement enabled. The separate memory-backed emulator publishes its API at **127.0.0.1:14566** and receives the Docker socket; application guests do not. It never exposes the API publicly. All CLI calls explicitly target this endpoint with dummy credentials. It creates only its own VPC/subnet/security group and one EC2 guest, with no ingress rules, public IP, profile, SSH, ALB, ASG or Terraform operations. Floci still automatically publishes the helper's SSH port despite absent ingress/key/public IP. The bridge default must restrict it to loopback; the isolation guard inspects effective bindings rather than assuming this is true.

The test verifies guest image ID, user, privileges, dropped capabilities, mounts, health/version/runtime identity, child credential sanitization, metadata credential denial/absence, no SSH listener and repeated startup with the same PID. It records evidence under `/tmp/deploylab-smoke-results.*`. The guest is t3.micro (1 GiB, up to 2 vCPUs with 2.6.0 resource limits enabled); Floci itself and its network/DNS helpers add overhead and have no aggregate cap in this script. No application host port or ALB is requested. The SSH helper must publish only on loopback, and no application host ports are accepted. Every namespaced child must carry `floci_namespace=<UUID namespace>` and `io.floci.owner=<namespace>/4566`; the guest/helper resource ID and shared-namespace relationship must match. Control-plane identity, network labels/options and effective port bindings are checked before resource creation, then helper isolation is checked before application probes and again before success. Unknown, missing, wildcard or non-loopback bindings abort the test. No isolation failure is converted to success or triggers broad automatic deletion. Initial container readiness and later app readiness are checked separately. It intentionally retains isolated resources and prints the evidence directory on success. On failure, preserve logs and inspect only this emulator; do not repair the existing ASG.

For scoped cleanup after review, use the exact evidence directory printed by this execution. The following command is **not executed here**:

```bash
bash scripts/floci-deploylab-cleanup.sh --execute /tmp/deploylab-smoke-results.REPLACE
```

The cleanup script first verifies the recorded emulator/network IDs, UUID namespace markers, configured namespace/bridge/enforcement and loopback control endpoint. Before the first mutation it re-inspects the guest/helper/all namespaced children, requires exact owner/resource labels, and describes the recorded instance, VPC, subnet and security group. Every control-plane resource must carry this run's `SmokeNamespace` tag and all VPC/subnet/security-group relationships must match. Only after all proofs pass are the recorded EC2 resources deleted through this isolated API. Any remaining namespaced child stops cleanup; no discovered container is blindly deleted. Control ownership is checked again before stopping/removing the recorded emulator ID and recorded dedicated-network ID.

A helper with a bad binding can be cleaned up only when namespace, owner and resource identity still prove it belongs to this run; cleanup never relaxes ownership checks. Missing evidence, partial runs, stale/replaced objects, foreign owners, altered tags or old unnamespaced-kit results are refused before deletion and require separate manual review. Do not invent namespace files/tags to bypass refusal. Evidence and release bundles are retained.

## Replace the superseded kit safely

Use the fresh `deploylab-floci-smoke-kit-isolated-v2` directory; never overwrite or execute the old unnamespaced kit. No existing containers, networks or infrastructure should be removed as part of this file transfer. These commands are provided for the operator and were not executed against Hermes.

Artemis:

```bash
: "${PROJECT_ROOT:?Set the project checkout path}"
cd "$PROJECT_ROOT/artifacts/floci-smoke-preparation"
sha256sum --check deploylab-floci-smoke-kit-isolated-v2.tar.gz.sha256
scp deploylab-floci-smoke-kit-isolated-v2.tar.gz \
    deploylab-floci-smoke-kit-isolated-v2.tar.gz.sha256 hermes:
```

Hermes (verify and unpack only):

```bash
set -euo pipefail
cd "$HOME"
sha256sum --check deploylab-floci-smoke-kit-isolated-v2.tar.gz.sha256
test ! -e deploylab-floci-smoke-kit-isolated-v2
tar -xzf deploylab-floci-smoke-kit-isolated-v2.tar.gz
cd deploylab-floci-smoke-kit-isolated-v2
sha256sum --check KIT-SHA256SUMS
(cd bundle && sha256sum --check SHA256SUMS)
export DEPLOYLAB_SMOKE_KIT="$PWD"
```

Use the existing approved Hermes SSH destination instead of `hermes` if your SSH configuration requires a different destination. The regenerated kit retains the same GHCR digest, AMI `ami-b31ea5936cd4a61b1` and bundled/prior catalog mappings. Its guards have offline fixture coverage; actual Docker loopback bindings/labels remain runtime acceptance checks. No runtime execution is authorized by these transfer commands.

Retain evidence and release bundles. Confirm that this emulator's labeled guest/helpers/networks are gone; do not use Docker prune or remove unrelated project containers. No scheduled cleanup or public/self-hosted PR runner is added. Only after this isolated result passes should a separately reviewed plan propose updating the existing dev ASG and later testing replacement/rollback. Real AWS acceptance remains a future mandatory milestone.


## Accepted lifecycle and remaining gates

Both A/B isolated runs and persistent release replacement/rollback are complete; these instructions describe future authorized runs, not pending acceptance for those exact releases. The final lifecycle result is Release A on template v8, state serial 14, maintenance=[] and strict 0/0/0 convergence; scoped cleanup/redeployment and lease archival/release passed. Earlier v6/serial-10 values describe historical runs. Keep release bundles, raw evidence and the private environment inventory outside Git; publish only the [sanitized result](floci-acceptance.md).

Catalog activation is a separate maintenance operation. Graceful Floci shutdown stops running guests and persists them as stopped; startup ASG reconciliation can prune their membership/targets even with all nine processes paused. Preserve controller/data/network/ownership configuration, take a fresh logical and cold backup, and explicitly permit ASG-managed replacement. Verify A is still selected before resumption. Use a graceful stop without timeout-triggered force kill; protected data can be read through Docker's archive API without weakening permissions. Never edit emulator storage or Terraform state to keep an obsolete instance record alive. The measured 457.1-second maintenance outage remains a failed 300-second budget criterion; prepared gates must be streamlined and remeasured before declaring that criterion passed.

Application rollback selects the original accepted release inputs through a new reviewed plan; retain the combined catalog and both immutable mappings. A previous-catalog fallback is only for failed catalog activation before B has ever been deployed, with reviewed prerequisites. It is not the current A/B application rollback method. Historical private scripts/backup paths must be reviewed against the current baseline before reuse.

Private local CI/CD, log shipping/monitoring, systemd recovery and scoped lifecycle acceptance subsequently passed as recorded in [STATUS.md](STATUS.md). The canonical AWS Ansible host/Docker/SSM path, application failure-triggered recovery and real AWS acceptance remain unverified. The successful manual release loop does not prove tail-PID-1 app supervision or real AWS instance-refresh health semantics.
