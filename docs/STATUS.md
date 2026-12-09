# Project status

Audit and implementation date: 2026-12-09
Source of truth: `PROJECT_SPEC.md` and `AGENTS.md`.
Scope: Milestones 1–5 local implementation and focused validation are accepted as complete. Milestone 6 monitoring/cost/operations is audit only. Real AWS runtime verification remains outstanding. No Terraform apply/destroy, live AWS provisioning, or state migration was performed.

## Current milestone

**Milestone 6 — Monitoring, cost and operational safeguards audit.** Milestone 5 local workflow implementation and focused validation are accepted complete. Milestone 6 implementation has not started.

## Milestone 4 — Ansible and application deployment

### Local implementation evidence

- Added pinned Ansible controller and collection dependencies, dynamic EC2 inventory filtered by project, selected environment, and running state, and the `amazon.aws.aws_ssm` connection path. No SSH access was added.
- Added shared base, Docker, and application roles with bootstrap, controller deployment, and health verification playbooks. Runtime secret retrieval is optional and task output is suppressed with `no_log`; only secret identifiers are Terraform inputs.
- AWS user data now downloads an immutable release artifact, verifies its SHA-256 before extraction, and runs the canonical roles locally. Bootstrap failures exit non-zero, are written to `/var/log/user-data.log`, and attempt a CloudWatch failure metric. Floci retains its separate direct Nginx path.
- Added separate artifact packaging and publication scripts. Packaging vendors pinned collections and computes a checksum. Publication verifies the checksum before upload; it was not executed. Terraform roots carry artifact bucket/key/checksum inputs, and IAM scopes instance reads to the release prefix and optional secret reads to a selected ARN.
- Documented artifact bucket controls, separate SSM transfer bucket/controller IAM requirements, SSM/network prerequisites, no-NAT limits, deploy/verify/rollback procedures, ownership boundaries, and Floci boundaries in `ansible/README.md`.
- User reports Hermes host HTTP moved to port 8081 and is operational; API 4566 and S3 bucket visibility remain operational. No ALB listener port was changed.
- Local validation is accepted complete based on operator workstation evidence: dev, staging, and prod backend-free init/validate passed with `hashicorp/aws` 5.100.0 and readonly lockfiles. Operator reports disk-backed `TMPDIR` and shared provider cache resolved sandbox quota constraints.
- Operator reports Floci API 4566 and HTTP 8081 operational, correct region `ap-south-1`, active dev ALB, both target groups present, and replacement instance `i-2b083bd8132523922` healthy in the blue target group on port 8080.
- The reported healthy instance confirms existing emulator runtime behavior. It does not verify updated Terraform runtime behavior: the existing emulator ASG still reports `$Latest` and optional IMDS tokens, while the updated unapplied configuration uses an explicit launch-template version and requires IMDSv2 tokens.
- No AWS artifact publication, infrastructure provisioning, remote playbook execution, apply, destroy, or state migration was performed.

### Remaining runtime acceptance criteria

- [x] Operator reports existing Floci runtime verification succeeded: dev blue target group has replacement instance `i-2b083bd8132523922` Healthy on port 8080. The observed ASG `$Latest` and optional IMDS tokens are existing emulator state, not the unapplied Terraform settings.
- [ ] Verify artifact and SSM transfer buckets in real AWS: encryption, versioning, public access block, TLS-only policy, lifecycle cleanup, and scoped publisher/controller/instance permissions.
- [ ] Verify controller SSM connectivity and file transfer to private instances, plus instance SSM agent, IAM, and network prerequisites.
- [ ] Verify artifact download/checksum/bootstrap behavior, CloudWatch failure observability, ALB readiness gating, and ASG replacement/instance refresh in AWS.
- [ ] Verify ECR pull, runtime secret access/no leakage, application health, rollback, and no-NAT endpoint/private mirror behavior in the target environment.
- [x] Operator reports Hermes port 8081 and API 4566 operational; correct Floci region is `ap-south-1`.

## Milestone 5 — CI/CD automation

### Local implementation evidence

- Added unprivileged PR checks for Terraform fmt/backend-free validation, Ansible lint/syntax, release/workflow configuration tests, and Checkov Terraform scanning. PR permissions are limited to `contents: read`; there are no AWS credentials or OIDC token permissions.
- Added no third-party GitHub Actions (`uses:` steps). Full action SHAs were therefore not applicable or invented. If actions are introduced later, verify and record their upstream full commit SHAs before use.
- Added strict release manifest schema and validator for app source commit, platform/Ansible source commit, immutable ECR digest, versioned Ansible artifact key, and SHA-256. Manifest conversion supplies Terraform the same image, artifact, checksum, source revision, and derived ECR repository scope used by deployment and ASG bootstrap.
- Added manual Ansible artifact publication workflow. It packages pinned Ansible dependencies, verifies input digest/source commit, publishes the artifact and manifest with conditional create-only S3 writes and SSE-KMS after protected environment approval. It was not triggered.
- Added manual Terraform deployment workflow with explicit environment and cost-review inputs, per-environment concurrency, OIDC plan/apply identities, saved-plan S3 storage, sanitized counts, and an approval-protected apply job in the same run. Apply verifies workflow commit, AWS account, environment, backend identity, release manifest digest, plan checksum, cost-review reference, and 30-minute freshness before applying the exact plan. It then downloads the same manifest's Ansible artifact, verifies SHA-256, deploys over SSM, and checks local plus ALB health.
- Documented required GitHub environments/variables, external IAM trust and policies, state/plan/release/SSM bucket controls, KMS and retention, separate `demo-web-app` release coordination, rollback by prior manifest, manual cleanup, cost review, and Floci/AWS separation in `docs/ci-cd.md`.
- Focused checks passed: `yamllint` on all workflows; static workflow assertions and `bash -n` for every workflow shell block; saved-plan metadata/checksum/freshness assertions; six release-manifest/renderer tests; Python bytecode compilation; shell syntax for package/publish/install/OIDC scripts; Terraform formatting and diff checks; Ansible syntax and lint. No workflow was dispatched, no artifact published, no resource provisioned, no plan/apply/destroy/migration run, and no remote playbook executed.

### External setup and acceptance still required

- [ ] Create protected GitHub environments and configure reviewers/branch restrictions for dev, staging, prod, plan, and artifact publication.
- [ ] Provision and review separate real AWS OIDC plan/apply/publisher roles, OIDC trust subjects, least-privilege policies, expected account IDs, and KMS key policies. Do not reuse Floci bootstrap roles.
- [ ] Verify private state, plan, release, and SSM transfer buckets, encryption, versioning, Block Public Access, TLS-only access, prefixes, and lifecycle retention (plan objects no more than 24 hours).
- [ ] Configure each protected environment's non-secret `TERRAFORM_INPUTS_JSON` and required role/bucket/KMS variables; confirm no secret values are present.
- [ ] Coordinate a tested and vulnerability-scanned immutable image digest plus source commit from the separate `demo-web-app` repository. That repository was not available or modified here.
- [ ] Confirm the application exposes a stable revision endpoint before adding commit-aware ALB response verification. Current workflow verifies local readiness and successful ALB HTTP response.
- [ ] Run authorized runtime verification for OIDC identity, protected plan/apply gating, exact-plan handling, SSM deployment, artifact/bootstrap and ASG replacement behavior in real AWS. Real AWS acceptance remains outstanding.

## Milestone 6 — Monitoring, cost and operational safeguards audit

### Existing capabilities

- `modules/iam/main.tf` creates `/aws/ec2/<project>/<environment>/app` with 30-day default retention and scoped CloudWatch Logs/metric permissions. No Docker log driver, CloudWatch Agent, or Ansible log forwarding currently sends application logs to that group. Docker uses its default local logging behavior.
- AWS user data redirects output to `/var/log/user-data.log` and syslog, and attempts a `BootstrapFailure` metric on failure. The instance role can publish only in the configured `AwsIacPlatform` namespace. No agent ships the file or host logs to CloudWatch; the metric attempt itself has not been verified in AWS.
- VPC Flow Logs are configurable, enabled in the environment examples, and delivered to CloudWatch Logs with 30-day default retention and a separate narrowly scoped delivery role.
- The ALB writes access logs to an encrypted, public-blocked S3 bucket with a 90-day default expiry. Dev and staging set `force_destroy_logs = true` and disable ALB deletion protection; prod sets `force_destroy_logs = false` and enables deletion protection. This affects future cleanup risk, not current runtime monitoring.
- EC2 basic CPU/status metrics are available from AWS, detailed monitoring is an input defaulting to false. The ASG has configurable min/desired/max, ELB health checks, grace period and rolling refresh. There are no ASG capacity or instance status alarms.
- No CloudWatch Agent configuration, CloudWatch alarms, dashboard, SNS topic/subscription integration, or AWS Budgets resource exists. Alarm thresholds and application log retention are not environment inputs. VPC retention is configurable but currently set to 30 days in the examples; ALB S3 log expiration defaults to 90 days.
- Project and environment tags are present throughout the Terraform modules; dev additionally tags resources with TTL. AWS cost allocation tag activation and per-environment budget alerts are not configured. No cleanup workflow exists. `docs/ci-cd.md` describes manual cleanup, but there is no explicit approval-gated disposable-dev cleanup process.
- Existing IAM uses namespace-conditioned `cloudwatch:PutMetricData` with `Resource = "*"` because the API does not support resource scoping. The app log policy scopes `PutLogEvents` to the app log group, but `CreateLogStream` currently uses the group ARN rather than a stream ARN and should be checked during implementation. Do not attach broad managed CloudWatch policies; scope agent writes to named log groups and the project metric namespace.

### Relative cost drivers (not a price quote)

- **Highest recurring network baseline:** NAT gateways and data processing. Dev/staging examples use one NAT each; prod uses one per selected AZ. `none` avoids NAT charge but needs private endpoints/mirrors for package, ECR, SSM and app dependencies.
- **Load balancing:** one public ALB per environment incurs hourly and capacity-unit charges. ALB access-log S3 storage/requests add a smaller usage-dependent cost; retention defaults to 90 days.
- **Compute/storage:** EC2 hours are driven by desired capacity (dev/staging examples 1, prod 2), instance type, and uptime. Each instance has an encrypted 8 GiB gp3 root volume by default; snapshots, larger volumes, and optional detailed monitoring add costs.
- **Logging/metrics:** Flow-log and application log ingestion/retention scale with traffic and verbosity. CloudWatch Agent memory/disk metrics add custom metric charges. Avoid duplicate app log ingestion through both Docker `awslogs` and an Agent tail.
- **Artifacts/notifications:** ALB logs, immutable Ansible releases, SSM transfer objects, plan artifacts, and ECR images consume storage/requests; KMS requests and SNS notifications are additional smaller usage drivers. Apply short plan/transfer retention while retaining release artifacts for the approved rollback window.
- Exact regional cost requires instance uptime/type, AZ count, NAT/data volume, ALB traffic/LCUs, log volume/retention, and storage lifecycle. Review an up-to-date estimate before any billable apply; this audit does not assert prices or savings.

### Floci versus AWS evidence

- The operator reports the current Floci dev blue target is healthy and Hermes HTTP/API are operational. That verifies the existing emulator application path only.
- Terraform models CloudWatch log groups, flow logs, IAM, and ALB access-log resources, but no Floci runtime evidence verifies log delivery, metric publication, alarm evaluation, SNS notifications, dashboard behavior, or billing semantics.
- CloudWatch Agent host metrics/log shipping, AWS Budgets, real S3 lifecycle/KMS costs, SNS delivery, EC2/ASG/ALB alarm evaluation, and actual AWS billing are real AWS acceptance items. Floci schema/API acceptance must not be reported as operational monitoring verification.

### Minimal implementation plan

1. Add a small reusable native CloudWatch observability module for environment-tagged alarms and one dashboard. Start with EC2 CPU/status check, ASG in-service below desired, ALB unhealthy hosts, target/ALB 5xx, and target response-time thresholds. Make thresholds and log retention environment inputs; keep low-cost defaults and allow notification ARN to be unset.
2. Add an idempotent Ansible CloudWatch Agent role for memory/disk metrics and host/bootstrap logs. Record a sanitized deployment event (release commit, workflow run ID, result) on the host for Agent shipping; keep detailed Ansible stdout in protected GitHub workflow logs. Use the native Docker `awslogs` driver or Agent for app logs, not both. Validate agent connectivity under no-NAT configurations.
3. Scope instance IAM to the named app/bootstrap/deployment log groups and the project metric namespace. Correct the `CreateLogStream` resource scope, avoid `CreateLogGroup` when Terraform owns groups, and do not grant alarm/SNS administration to EC2 roles.
4. Add optional SNS email notification integration with explicit subscription confirmation. Add per-environment AWS Budget alerts and document cost allocation tag activation; neither budget alerts nor alarms are hard spending caps.
5. Add an explicit `workflow_dispatch` cleanup path only for disposable dev resources: dry-run first, TTL/tag allowlist, cost review, protected environment reviewer, exact reviewed cleanup plan, and post-cleanup inventory. Never auto-clean staging/prod, shared state, release artifacts, or arbitrary account resources.
6. Run focused mocked config checks, then separately authorized real AWS verification for agent delivery, alarm transitions, SNS confirmation, dashboard data, budget notifications, and cleanup safeguards. Keep Floci status clearly labeled as emulated/API-only.

No Milestone 6 implementation, provisioning, workflow trigger, apply, destroy, or cost estimate execution was performed. Milestone 5 real AWS OIDC, protected environments, saved-plan security, artifact/bucket/KMS policy verification, and `demo-web-app` image release integration remain outstanding.

## Milestone 1 — local implementation and validation

Closed based on user-reported workstation results: backend-free initialization and validation passed for bootstrap, dev, staging, and prod. Staging/prod lockfiles pin `hashicorp/aws` 5.100.0 and are tracked in Git. Before real AWS deployment, least-privilege IAM, secured backend verification, caller identity/target verification, and S3 native locking compatibility remain mandatory gates.

## Milestone 2 — VPC and networking

Local implementation and focused validation are complete; the user accepted this milestone. Runtime verification remains outstanding.

| Requirement | Status | Evidence |
|---|---|---|
| Preserve reusable VPC/security modules and validate subnet CIDRs | Complete | `modules/vpc/variables.tf`, `modules/vpc/main.tf`; validates IPv4 syntax, VPC containment, and subnet non-overlap at plan-time preconditions |
| Configure AZ selection and guard minimum two AZs | Complete | `modules/vpc/variables.tf`, `modules/vpc/main.tf`; optional unique AZ list, automatic two-AZ default, minimum-two-AZ and subnet-count preconditions |
| NAT strategies and environment defaults | Complete | `modules/vpc/main.tf`; `nat_strategy` supports none/single/per_az; environment roots/default examples choose single for dev/staging and per_az for prod |
| Flow logs optional | Complete | `modules/vpc/variables.tf`, `modules/vpc/main.tf`; defaults enabled and retains prior addresses with moved blocks |
| Route, subnet, AZ, and NAT outputs | Complete | `modules/vpc/outputs.tf`, `environments/{dev,staging,prod}/outputs.tf` |
| ALB client CIDRs, conditional HTTPS, app egress | Complete | `modules/security/*`, environment roots; HTTPS ingress/listener requires a configured certificate; app ingress remains ALB-only |
| Document no-NAT limitations, traffic/security boundaries, costs, Floci vs AWS behavior, and migration risk | Complete | `docs/network-architecture.md`, `modules/vpc/README.md`, `modules/security/README.md` |
| Remove staging TTL configuration | Complete | `environments/staging/variables.tf`, `environments/staging/terraform.tfvars.example` |
| Focused network validation tests | Passed | `modules/vpc/tests/network_validation.tftest.hcl`; 4 mocked validation tests passed |
| Targeted backend-free validation | Passed | Final `terraform init -backend=false -input=false -lockfile=readonly` and `terraform validate` passed for dev, staging, and prod with AWS provider 5.100.0 |

## Remaining runtime verification and risks

- Floci is an API emulator. AZ discovery, NAT behavior, route propagation, flow-log delivery/IAM, public ALB reachability, and security group enforcement have not been verified at runtime in Floci or real AWS.
- Real AWS deployment remains gated on least-privilege IAM, secured state backend verification, caller identity/target selection, and S3 native-lock compatibility from Milestone 1.
- `nat_strategy = "none"` gives private instances no default internet route. Package installation, container registry pulls, and external app dependencies require separately configured VPC endpoints/private mirrors; none are included here.
- NAT gateways, EIPs, ALB, and flow-log ingestion/storage incur AWS costs. Single NAT has a shared egress failure domain and possible cross-AZ charges; per-AZ NAT costs more but keeps egress in each AZ.
- Changing subnet CIDRs or AZ placement can replace subnets and require dependent instance/ALB/route updates. Switching NAT strategies can add/remove NAT gateways, EIPs, private route tables, and associations; none deletes private default routes. Disabling flow logs deletes delivery resources. Flow-log state address moves are declared for the enabled case. Review a future plan and state backup before any apply.
- The current public ALB client default remains `0.0.0.0/0` for demo compatibility. Restrict `allowed_client_cidrs` for deployments that require limited client access. Application egress defaults to `0.0.0.0/0` to preserve existing dependencies and can be narrowed by environment.

## Acceptance criteria

- [x] CIDR containment/non-overlap checks and minimum-two-AZ guard implemented.
- [x] NAT none/single/per-AZ strategies and requested environment defaults implemented.
- [x] AZ, subnet CIDR, route table, NAT strategy/gateway, and flow-log outputs exposed.
- [x] Flow logs configurable; ALB client CIDRs configurable; HTTPS ingress conditional on certificate; application ingress remains ALB-only; no SSH ingress added.
- [x] App egress configurable with existing broad dependency access preserved by default; staging TTL removed.
- [x] Network traffic, security boundaries, costs, Floci/AWS behavior distinction, and resource replacement risks documented.
- [x] Four mocked CIDR/AZ validation tests passed.
- [x] `terraform fmt -check -recursive`, `git diff --check`, and final backend-free init/validate for dev, staging, prod passed with AWS provider 5.100.0.
- [ ] Runtime verification of Floci and real AWS networking remains outstanding and requires a separately authorized provisioning/verification step.

No plan, apply, destroy, state migration, or resource provisioning was performed during Milestone 2.

## Milestone 3 — EC2 compute and ALB

| Requirement | Status | Evidence |
|---|---|---|
| Environment inputs for instance sizing, AMI, and ASG capacity | Complete | `environments/{dev,staging,prod}/variables.tf`, `main.tf`, and tfvars examples; current defaults preserved |
| Capacity relationship validation | Passed | Root and compute module validate whole-number `0 <= min <= desired <= max`; `modules/compute/tests/compute_validation.tftest.hcl` |
| Explicit AMI with documented SSM fallback | Complete | `modules/compute/main.tf`, module README, environment `ami_id` inputs |
| Explicit launch-template version and rolling refresh | Complete in configuration | ASG references `aws_launch_template.this.latest_version`; provider automatically refreshes when launch template changes; warmup is set from ASG grace period |
| Private placement, no public IP, IMDSv2, encrypted gp3 | Preserved and tested | `modules/compute/main.tf`; mocked assertions in compute tests |
| Optional private ECR auth and scoped repository pull IAM | Complete in configuration | Root ECR registry/ARN inputs wire to compute user data and existing IAM module; public registry remains default when inputs are empty |
| ALB target health and grace settings configurable | Complete | ALB path/threshold/interval/timeout and ASG grace inputs wired from each environment root |
| HTTP/HTTPS behavior, ALB-only ingress, blue/green scaffold | Preserved | Listener ports and weights unchanged; ASG remains attached to blue; no rollout/rollback added |
| SSM Ansible connectivity and no-NAT limitations documented | Complete | `docs/compute-alb.md`; implementation details completed in Milestone 4 |
| Floci/AWS distinction, replacement risks, Hermes port task | Complete | `docs/compute-alb.md`; Floci API 4566 and ALB listener ports unchanged |
| Focused mocked tests | Passed | Compute: 3 passed; ALB health validation: 1 passed |
| Formatting and targeted validation | Passed | `terraform fmt -check -recursive`, `git diff --check`; backend-free init/validate passed for dev/staging/prod with AWS provider 5.100.0 |

### Remaining runtime acceptance

- [x] Operator reports the dev blue target group is healthy for replacement instance `i-2b083bd8132523922` on port 8080; existing emulator runtime check succeeded. This does not verify unapplied Terraform configuration.
- [ ] Before real AWS deployment, pass Milestone 1 gates: least-privilege IAM review, secured state backend verification, caller identity/target confirmation, and S3 native-lock compatibility.
- [ ] Verify approved AMI selection, ECR access, ALB listener/certificate behavior, health checks, access logs, and instance refresh in real AWS after explicit deployment authorization.
- [x] Operator reports Hermes host HTTP on port 8081 and API port 4566 operational. No Floci endpoint or ALB listener port was changed in this repository.

No plan, apply, destroy, state migration, or provisioning was performed during Milestone 3. Operator reports current emulator ASG uses `$Latest` and optional IMDS tokens; these describe existing emulator state, not the updated unapplied launch-template configuration. Milestone 4 local implementation and validation are accepted complete; real AWS runtime acceptance remains open.

Validation evidence: backend-free init/validate passed for dev, staging, and prod using AWS provider 5.100.0. Mocked tests passed: compute 3/3 (explicit AMI/hardening, SSM AMI fallback, invalid capacity); ALB 1/1 (timeout/interval validation). Formatting and diff checks passed. Temporary module lockfiles/provider data were kept outside tracked configuration or removed afterward; tracked root lockfiles and backend/state files were preserved.

## Milestone 2 acceptance

The user accepted Milestone 2 local implementation and validation as complete. All implementation checks listed above remain satisfied. Runtime verification in Floci and real AWS remains an explicit outstanding requirement.

Validation evidence: `terraform fmt -recursive`; `terraform fmt -check -recursive`; `git diff --check`; targeted backend-free init/validate for each affected root; `terraform test` in `modules/vpc` reported 4 passed, 0 failed. The mocked tests cover invalid CIDR syntax, out-of-VPC subnets, overlapping subnets, and fewer than two explicitly selected AZs. Provider package and test data were kept in temporary directories; repository state, backend configuration, and tracked root lockfiles were preserved.

## Milestone 1 historical evidence

The Milestone 1 implementation and user-reported workstation validation remain closed. Earlier sandbox DNS/provider failures are recorded in the validation history below; the user's workstation verification superseded them for the local completion decision.

## Completed work and evidence

| Requirement | Status | Evidence |
|---|---|---|
| Align project instructions with the approved Floci/AWS distinction and defer blue/green | Complete | `AGENTS.md`, `PROJECT_SPEC.md` |
| Separate Floci DynamoDB-lock and AWS S3-native-lock backend examples | Complete | `environments/{dev,staging,prod}/backend.{floci,aws}.hcl.example`; existing backend blocks retain unique per-environment keys and DynamoDB locking for Floci |
| Prevent provider endpoint overrides in AWS target mode | Complete in configuration | `environments/{dev,staging,prod}/provider.tf`; `target` is explicit and endpoint blocks/dummy credentials are conditional on `target = "floci"` |
| Define state bucket controls and least-privilege access expectations | Complete in configuration/docs | `bootstrap/main.tf`, `bootstrap/README.md`; versioning, AES256 encryption, public access block, TLS-only denial; AWS bucket setup requirements and permissions documented |
| Align staging/prod roots with dev while reusing modules | Complete structurally | `environments/staging/*`, `environments/prod/*`; both roots include versions, provider, variables, root modules, outputs, and environment-specific tfvars examples |
| Document init, lock, migration, and recovery procedures | Complete | `bootstrap/README.md` |
| Review bootstrap IAM posture | Partial; AWS readiness blocked | `bootstrap/oidc.tf`, `bootstrap/README.md`; OIDC is Floci-only scaffolding; broad `ReadOnlyAccess` attachment remains unsuitable for AWS and must be replaced before real CI access |
| Backend-free initialization and validation | Complete (user-reported) | Workstation verification: bootstrap, dev, staging, and prod init/validate passed; all use AWS provider 5.100.0. Staging/prod lockfiles generated and retained. Existing state and backend configs preserved. |

## Unresolved issues and limitations

- Real AWS state bucket, IAM policies, identity, and provider behavior are not provisioned or verified. This is intentional for this milestone.
- Floci IAM/OIDC emulation includes placeholder deployment roles and a broad plan `ReadOnlyAccess` attachment. No real AWS role should reuse these policies; scope plan/apply roles to environment resources, state keys, lock objects, and any specifically required `iam:PassRole`.
- Backend configuration blocks still declare DynamoDB locking because this supports Floci. Real AWS S3 locking is selected through `backend.aws.hcl.example` (`use_lockfile = true`); initialization must use that file explicitly.
- A real AWS deployment must set `target = "aws"`, use an approved short-lived identity, a secured bucket, and a compatible Terraform version (>= 1.10). No migration is authorized or performed.
- Staging/prod values are examples only. CIDRs, AMI IDs, cost choices, and application settings require operator review before any plan against real AWS.
- Blue/green remains deferred until the standard EC2/Docker/Ansible/ALB deployment lifecycle has been verified.

## Acceptance criteria

- [x] Floci and AWS backend examples are separate, with DynamoDB locking for Floci and S3 native locking for AWS.
- [x] Dev, staging, and prod have distinct state keys and environment-specific roots/config examples.
- [x] Provider configuration only uses Floci endpoints and dummy credentials when `target = "floci"`.
- [x] State bucket versioning, encryption, public access blocking, TLS-only access, and access scope are defined/documented.
- [x] Staging and prod use existing reusable modules and structurally match the dev root.
- [x] Initialization, locking, migration, and recovery procedures are documented.
- [x] `terraform fmt -recursive` completes successfully.
- [x] Backend-free `terraform init` and `terraform validate` succeed for bootstrap and all environment roots (workstation verification reported by user).
- [x] Staging and production have dependency lockfiles pinning `hashicorp/aws` 5.100.0, retained for Git tracking.
- [ ] Mandatory before real AWS deployment: approve least-privilege AWS IAM, provision and verify the secured state bucket, verify caller identity/target selection, and confirm S3 native locking compatibility. These gates do not block the local implementation/validation milestone.

## Next action

Milestone 6 audit is complete; its implementation has not started. Preserve Milestone 5 real AWS acceptance gates. Present the minimal Milestone 6 implementation plan for approval before coding.

## Validation evidence

- `terraform version` — Terraform v1.15.9, linux_amd64.
- Lockfiles: bootstrap and dev pin `hashicorp/aws` v5.100.0, constraint `~> 5.0`; SHA-256 unchanged and equal: `4c666089f19251c562fa001bab814535a963b8b27f2cafe0f5a91506e99afdd8`.
- Cached dev provider: executable, x86-64, statically linked; direct invocation prints the provider startup banner and exits as expected for a plugin. Terraform `validate` nevertheless reports “Failed to read any lines from plugin's stdout” during schema handshake.
- `terraform init -backend=false -input=false -lockfile=readonly` with fresh `/tmp` `TF_DATA_DIR` was attempted in bootstrap, dev, staging, and prod. All failed before validation because `registry.terraform.io` DNS lookup failed. Staging/prod module initialization succeeded before provider resolution.
- A fresh `TF_DATA_DIR` bypassed dev's ignored local `backend.hcl`; no S3 state listing was attempted in that isolated run. The earlier attempt without isolation did contact `http://hermes:4566` because local backend metadata/config remained active.
- Read-only `getent hosts` and `curl` checks in this sandbox: both `registry.terraform.io` and `hermes` failed DNS resolution. User-provided workstation evidence (2026-12-09): SSH to Hermes succeeds; Floci is running and healthy; `http://hermes:4566` returns an S3 bucket listing containing `swapnajxd-aws-iac-platform-tfstate` and `aws-iac-platform-dev-alb-logs-000000000000`; an emulated EC2 container is running; Terraform Registry discovery is accessible. This is reported evidence, not independently checked here, and no infrastructure changes were made.
- Static provider review: all three roots use a dynamic `endpoints` block only when `target == "floci"`; dummy `test` credentials and path-style mode are conditional on the same target. For `target = "aws"`, the endpoints block is absent and credentials are null so the normal short-lived provider identity chain applies. This is a configuration review, not runtime validation.
- `terraform fmt -check -recursive` and `git diff --check` — passed. No plans, applies, destroys, live API mutations, or state migration were run. Lockfiles and state were preserved.
- User-reported workstation validation: backend-free init and validate passed for bootstrap, dev, staging, and prod. Staging and prod generated dependency lockfiles, each pinning `hashicorp/aws` v5.100.0. User confirms existing state/backend configuration was preserved and no plan/apply/destroy/migration was performed. This is user-provided evidence, not rerun in this sandbox.
