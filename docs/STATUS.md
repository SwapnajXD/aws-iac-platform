# Project status

Audit and implementation date: 2026-12-11
Source of truth: `PROJECT_SPEC.md` and `AGENTS.md`.
Scope: Milestones 1–6 local implementation and focused validation are accepted as complete. Milestone 7 Floci functional recovery is accepted with documented emulator limitations; strict zero-change convergence remains unverified. Operator reports hosted CI passed for pushed AWS infrastructure changes. External application release integration and real AWS runtime acceptance remain outstanding. No real AWS provisioning, destroy, workflow dispatch, notification, artifact publication, or state migration was performed.

## Current milestone

**Milestone 7 — Final integration and acceptance.** Floci functional runtime and recovery acceptance is complete with limitations. The fresh read-only plan found four residual updates; strict zero-change convergence is unverified and the launch-template security-group readback discrepancy remains unresolved. Hosted CI is operator-reported successful for pushed infrastructure changes. This update covers application release readiness only. Real AWS acceptance remains outstanding.

### Floci dev apply follow-up (2026-12-10)

- Initial operator-applied Floci plan failed at `EnableMetricsCollection` (`UnsupportedOperation`). Before failure, the Flow Log replacement, two log groups, log retention, instance profile, observability policy, ALB security group, launch template, and ALB log lifecycle updates completed. ASG update partially progressed.
- Operator runtime checks found the former instance terminated and replacement `i-f8eea5eca2fffb335` InService/ASG Healthy, but the ALB target unhealthy and HTTP returning 503. User data reported exit 141 with no captured output; Nginx was absent and localhost:8080 refused connections. The recurring `curl`/`curl-minimal` package conflict was also seen on a prior successful instance, so it is not established as the cause.
- Operator captured post-failure state at serial 6 with 40 resources and verified its checksum. The prior recovery plan is superseded by the compatibility changes below and must not be applied.
- ASG metrics are omitted only in Floci; real AWS retains all eight metrics. The Flow Log IAM role is omitted only in Floci because Flow Log readback returns it unset after create; real AWS still configures the delivery role. No broad lifecycle ignore rule was added. Floci flow-log delivery without the role remains unverified.
- Git history shows the previously working Floci bootstrap used `nginx -t` and direct `nginx` startup. Commit `052a8b5` introduced `set -E`, the `tee | logger -s /dev/console` redirection, and `systemctl`. Exit 141 confirms SIGPIPE; the new logging pipeline is the leading cause hypothesis, but absent output prevents identifying the exact process. The systemd dependency is an additional emulator risk, but alone would normally fail with another status. The repeated curl package conflict is not established as causal because it also occurred on a successful instance.
- Floci user-data uses a broken-pipe-tolerant logger while retaining `set -Eeuo pipefail`, records the failing line/command, installs and configures Nginx idempotently without systemd, and requires a successful localhost HTTP check on the configured port before success.
- The recovery apply completed with 0 additions, 4 changes, and 0 destructions. ASG instance refresh `266de66f-e601-4959-8957-fc587df9a875` succeeded. Replacement `i-a7f0947098939faf7` is InService/ASG Healthy; corrected Nginx serves the app; the blue ALB target is healthy on port 8080, path `/`, matcher `200-399`; Hermes HTTP `:8081` is operational.
- Floci refresh behavior is demonstrated for this dev replacement only. Its container-backed EC2 path still does not validate AWS Docker, SSM, or real release consistency. Flow Log IAM delivery without the role remains unverified.
- Focused validation passed: bootstrap regression tests 4/4, compute tests 4/4, VPC tests 7/7, backend-free init/validate for dev/staging/prod with AWS provider v5.100.0, shell syntax for Floci/AWS-rendered templates, Terraform formatting, and diff checks. All earlier saved plans are superseded. The fresh plan below is read-only and is not approved for apply. No further apply, destroy, state edit, migration, manual instance repair, or Floci restart is authorized.

### Floci convergence review (2026-12-10)

- Fresh read-only plan: `/home/swapnaj/.local/state/aws-iac-platform/dev-convergence-20261210T155758Z.tfplan`; source commit `408e7a067b5dc0f46bb912a7113aefe8fe2944f6`; plan SHA-256 `73dc128139012582393d01d4432f7a7013058197475214d50d96b7a94b7b2f29` (checksum verified). State read serial 7, 36 resources.
- Backend metadata matched Floci exclusively: S3-compatible bucket `swapnajxd-aws-iac-platform-tfstate`, key `aws-iac-platform/dev/terraform.tfstate`, region `ap-south-1`, DynamoDB-compatible lock table `aws-iac-platform-terraform-locks`, and both endpoints `http://hermes:4566`. Dev inputs select `target=floci`, `floci_mode=true`; provider endpoint overrides and literal dummy credentials are conditional on Floci. Plan is read-only and not approved for apply.
- Plan result: **0 add, 4 change, 0 replace, 0 destroy**. Changes: ASG launch-template version follows the planned LT update; launch template proposes attaching desired app SG `sg-3eb03f7b382248442` (state readback has an empty SG list); instance-profile tags; Flow Log tags. LT `user_data` hash is unchanged. ASG group metrics are empty before and after. Flow Log has no planned IAM-role change/replacement; the prior recurring role replacement is eliminated.
- The ASG version change is dependent on the new LT version and is planned as unknown until apply. The empty LT security-group readback is an unresolved configuration/API discrepancy: it may be Floci readback behavior or real drift, and runtime target health does not prove SG correctness. Instance-profile and Flow Log `tags_all` read back empty while configuration expects standard dev tags; likely emulator tag-readback limitations, but actual drift cannot be ruled out. No differences were automatically fixed.
- Floci functional recovery is accepted with the limitations recorded below; strict zero-change convergence is unverified. Do not add a Floci workaround or `ignore_changes`. Hosted CI for current local commits, external demo-web-app release integration, and all real AWS acceptance gates remain outstanding.

### Floci read-only convergence investigation

- Configuration and Terraform state both specify app security group `sg-3eb03f7b382248442`. The active ASG points to launch-template version 3. Floci `DescribeLaunchTemplateVersions` reports no network-interface groups for v3, but `DescribeInstances` reports the running `i-a7f0947098939faf7` attached to `sg-3eb03f7b382248442`. This is confirmed disagreement between Floci API readbacks; the live instance attachment is correct, but the template's underlying stored security-group setting remains unresolved. No security change is recommended from this evidence alone.
- Instance-profile tags are present in Terraform state/configuration, but Floci `GetInstanceProfile` returns `Tags: null`; `ListInstanceProfileTags` returns `UnsupportedOperation`. Flow Log tags are present in state/configuration, while `DescribeFlowLogs` returns `Tags: null` and `IamRoleArn: null`; Resource Groups Tagging API returned no mappings for either resource type. These are confirmed emulator readback/API limitations. They prevent confirming remote tag application; do not treat empty `tags_all` alone as proven drift. Flow Log status is `ACTIVE`; delivery is still unverified.
- The ASG's current launch-template version is `3`, matching Terraform state. The planned ASG version becomes unknown only because Terraform plans a new launch-template version after the security-group diff; it is a dependent update, not an independent version discrepancy. The saved plan reports user data unchanged. ASG metrics are empty in both plan state and configuration for Floci.
- The state backup at serial 6 had 40 resource entries; current serial 7 has 36. The four absent addresses are `module.alb.aws_lb_listener.http_redirect`, `module.alb.aws_lb_listener.https`, `module.compute.data.aws_ssm_parameter.amazon_linux_2023`, and `module.vpc.aws_default_security_group.this`. The first two have count zero because dev has no certificate; Floci currently reports only the HTTP/80 listener. The AMI data source is unused because dev supplies a Floci AMI override. Default-SG management is intentionally disabled for Floci; the default group itself still exists, with no ingress and open egress. These explain the state-entry count/configuration conditions; the recovery apply reported zero destroyed resources, so no physical deletion is attributed to that apply.
- Recommendation: no implementation or state change now. Treat profile/Flow Log tag readbacks as emulator limitations, and the launch-template discrepancy as unresolved Floci API behavior despite the correct running-instance SG. Preserve real AWS launch-template security-group configuration, tag requirements, Flow Log IAM role, ASG metrics, and default-SG hardening. Revisit only with Floci provider/API evidence that resolves the launch-template readback, followed by a separately reviewed plan.

### Milestone 6 completion record

Milestone 6 was pushed in three commits. Before this Milestone 7 documentation update, the worktree was clean at `bb33141`:

- `5c77f0c feat(monitoring): add optional AWS alarms and budgets`
- `fef4a0c feat(ansible): ship application and deployment logs`
- `bb33141 feat(ops): add safe cleanup preview and cost guidance`

The unprivileged PR workflow is configured for pushes to `main`. User-provided hosted CI output first showed Ansible role discovery failing because CI did not load `ansible/ansible.cfg`; the workflow now sets `ANSIBLE_CONFIG` explicitly, with a regression assertion. The supplied hosted Checkov 3.2.342 run failed with 34 findings; the user later reported CI green. Neither report included a run URL and exact SHA. This session could not independently retrieve the run; see the Milestone 7 readiness audit below.

## Milestone 7 — final integration and acceptance plan

The operator completed the reviewed Floci dev recovery apply and runtime verification. Functional acceptance is complete with limitations; strict zero-change convergence remains unverified as detailed above. This section records the CI/release readiness audit, not deployment authorization. No real AWS deployment, workflow dispatch, artifact publication, remote playbook, or state migration was performed. Keep separate approval gates for later live or billable actions.

### Acceptance matrix

| Acceptance category | Current status and evidence | Remaining acceptance evidence |
|---|---|---|
| Implemented and locally validated | M1–M6 local work accepted. Evidence and focused checks are recorded above; M6 Terraform roots/tests, Ansible syntax/lint, workflow/config checks and cleanup-preview tests passed. | No repeat of completed local checks unless relevant code changes. |
| Verified against existing Floci infrastructure | Operator verified Hermes API `:4566`, HTTP `:8081`, state bucket access, and the applied dev recovery. Refresh `266de66f-e601-4959-8957-fc587df9a875` succeeded; replacement `i-a7f0947098939faf7` is InService/ASG Healthy; Nginx responds and blue target health is healthy on port 8080, `/`, matcher `200-399`. | Floci Flow Log delivery without an IAM role is not verified. |
| Floci functional acceptance (complete with limitations) | Recovery apply/refresh and application/ALB health are verified. | Strict zero-change convergence remains unverified. Preserve unresolved launch-template SG discrepancy; no workaround or `ignore_changes`. Floci does not prove AWS Docker/SSM/ECR, IAM-backed Flow Log delivery, CloudWatch/billing, or real AWS release consistency. |
| Hosted GitHub workflow verification required | Operator reports hosted CI passed for the pushed AWS infrastructure changes. Current local tracking refs are synchronized at `4af2ce29494c3d136b1b09f78dbc9b0c44b461a8`; no run URL/ID was supplied. | Dispatch-only artifact/deploy workflows remain unrun; verify protected environments/OIDC/saved-plan controls before their use. No infrastructure CI was repeated in this release-preparation audit. |
| Real AWS verification required | Real AWS is the final target; no AWS runtime acceptance is claimed. M1 state/IAM, M3 compute/ALB, M4 Ansible, M5 workflows and M6 observability gates remain open. | Verify secured backend and locking, IAM/OIDC, SSM/artifacts/ECR, launch-template refresh, application, observability, cost controls and cleanup as staged below. |
| Deferred or unsupported | Blue/green and staging/prod demonstrations remain deferred. Floci cannot verify AWS-only SSM, private ECR, CloudWatch delivery/alarms, SNS, Budgets, OIDC or billing. | Keep blue/green deferred until the standard lifecycle is accepted. Do not deploy staging or production merely for demonstration. |

### Hosted CI and external application release readiness audit (2026-12-10)

- **Git state:** At audit start, worktree was clean, `main` was 5 commits ahead and 0 behind `origin/main`; live remote `main` was confirmed by read-only `git ls-remote` at `0d16cfd58b91d2099a7422d2def93f8ad2012f85`. The five local commits include the Floci compatibility implementation and recovery documentation. This audit adds one status-only commit, leaving six local commits ahead. No push was performed. The operator's earlier “CI is green” report is retained, but no SHA/run URL was supplied; these local commits have no verified hosted result.
- **Workflow posture:** PR checks declare only `contents: read`, with no AWS credentials or OIDC permission. Trusted dispatch workflows separately declare `id-token: write`, explicit environment selection, and per-environment concurrency. No third-party `uses:` actions are present, so there are no action SHAs to verify. Artifact publication and Terraform deploy workflows were not run.
- **GitHub settings evidence:** `gh` is unavailable. Unauthenticated GitHub REST requests returned 404 for repository, Actions runs, and environments; SSH `ls-remote` proves read access only, not write/admin permission or protection configuration. Required environment names are `dev-plan`, `staging-plan`, `prod-plan`, `dev`, `staging`, `prod`, and `ansible-artifact-publication`. Apply and publication environments need reviewers (including dev), self-review prevention where available, and branch/tag restrictions; plan environments need branch restrictions and plan-only variables. Configure the exact environment-subject OIDC trust and required non-secret variables listed in `docs/ci-cd.md`.
- **External app repository:** `SwapnajXD/demo-web-app` returned 404 from unauthenticated REST and `git ls-remote` reported Repository not found. It is not available to this audit identity; that may mean the path is wrong or access is missing. It was not modified. Operator must provide the correct repository and grant/coordinate access with its owner.
- **Release contract:** This repository does not build or scan application code. The app repository must run tests, vulnerability scanning (including the required Trivy gate), publish once to ECR, and provide an immutable `repository@sha256:...` digest bound to the full source commit. Verify ECR immutability/lifecycle and a stable health/version endpoint. The platform artifact workflow validates the supplied digest/commit, packages Ansible, and create-only publishes the checksummed artifact and release manifest; it does not prove the image was tested or that the source commit produced that digest. Do not publish until app CI evidence is reviewed.
- **External dependencies before real AWS workflows:** Configure protected GitHub environments and non-secret variables; provision the real AWS OIDC provider and separate narrowly scoped plan/apply/artifact-publisher roles; secure S3 state (native lockfile), plan, artifact, and SSM transfer buckets with KMS, public access blocking, TLS-only policies, scoped prefixes and lifecycle; configure ECR push/pull permissions; and verify instance/runner SSM IAM and network paths. Required variable names and role boundaries are in `docs/ci-cd.md`. No long-lived AWS keys are needed.
- **Minimal operator sequence:** (1) confirm the exact demo-web-app URL/access and provide tested/scanned digest plus source commit; (2) approve pushing the six local commits, then verify PR CI green for that exact SHA; (3) configure/review GitHub environment protection and AWS OIDC/IAM/bucket/KMS/ECR/SSM prerequisites; (4) only after separate approval, publish the immutable Ansible artifact/manifest; (5) run a time-limited dev workflow with explicit cost approval, then verify app health, idempotency, ASG replacement, rollback, observability and approved cleanup. No staging/prod demonstration; blue/green remains deferred.
- **Real AWS gates still open:** secured backend and S3 lock verification; caller/account identity and IAM/OIDC; ECR and immutable application release; SSM/artifact bootstrap; AWS launch-template/ASG refresh and ALB health; CloudWatch/logs/alarms/budgets/cost tags; rollback/recovery and residual-resource cleanup. Floci recovery is functionally accepted but does not close these gates.

### External demo application release preparation (2026-12-11)

- **Hosted CI evidence:** Operator reports hosted CI passed for the pushed AWS infrastructure changes. The checkout and `origin/main` tracking ref are synchronized at `4af2ce29494c3d136b1b09f78dbc9b0c44b461a8`; no run URL or run ID was supplied. No infrastructure validation was repeated for this report.
- **Application repository:** The earlier read-only availability check for `SwapnajXD/demo-web-app` returned “Repository not found.” The app source and its actual endpoints/environment keys remain unavailable here; confirm the exact repository and access with its owner. No app repo was modified.
- **Current port and health contract:** Terraform defaults the host/ALB target port to `8080`; the compute module's container-port default is `80`, and the environment root does not currently expose that container port as an input. The container must listen on port 80 and the instance publishes it at 8080 unless a reviewed interface change is made. `health_check_path` defaults to `/` and feeds the ALB, bootstrap readiness, and controller Ansible path. ALB accepts `200-399`; Ansible and the deployment workflow require `200`. The final workflow also smoke-checks `/`. `PROJECT_SPEC.md` calls for `/healthz`, `/readyz`, and `/version`; these are not currently verified or enforced. Confirm app routes, choose a readiness path, and keep ALB, bootstrap, Ansible, and workflow checks aligned. `/version` should report the release source commit (and preferably the image digest) for release verification.
- **Runtime configuration and secrets:** No application-specific environment variable names are defined in this repository. The application role accepts an optional Ansible `app_environment` map, defaulting to `{}`, but the Terraform inputs and deployment workflow do not currently pass that map. This is an integration gap to resolve after the app owner supplies the contract, with the same non-secret configuration reaching both ASG bootstrap and controller deployment. Optional secrets use `secret_arn`; the role retrieves a JSON `SecretString` from Secrets Manager with `no_log`. Secret values must stay out of Terraform inputs/state, user data, manifests, images, and logs.
- **Image contract:** Current `app_image` default is the public Nginx placeholder `nginx:1.27.5-alpine`, not the final app release. Terraform accepts an explicit non-`latest` tag or a private ECR digest when the matching `ecr_registry` and `ecr_repository_arn` are set. The release manifest is stricter: `image_digest` must be an ECR `repository@sha256:<64 hex>` reference and is paired with the full 40-character app source commit and the Ansible artifact key/SHA-256. Production release input should use the manifest digest, not a mutable tag. Images should use a pinned base, run non-root, handle termination gracefully, and send structured, secret-free logs to stdout/stderr.
- **Minimum application CI:** On pull requests, run unit/integration tests, build the container without publishing, run a local-container smoke test for readiness/version behavior, and fail a Trivy scan at an explicitly selected severity threshold. On a trusted protected main/tag release, build once, scan that exact image, publish to ECR using OIDC, resolve and verify the registry digest, and associate that digest with the exact source commit. Retain prior digests for rollback. The current platform workflows consume this release data; they do not build, test, or scan application code.
- **Terraform/Ansible fit:** `validate-release-manifest.py` converts the manifest into Terraform's image, source-commit, ECR registry/repository, artifact key, and checksum inputs. AWS launch-template bootstrap downloads and verifies the versioned Ansible artifact, then runs the canonical roles; the protected deployment workflow applies Terraform's saved plan and deploys the same manifest through SSM. Terraform's instance role already scopes ECR layer/image pulls to `ecr_repository_arn`; `ecr:GetAuthorizationToken` uses `Resource="*"` as required. Floci Nginx does not test this AWS Docker/ECR path. There is no ECR repository resource in the Terraform modules; the repository and publishing identity are external prerequisites.
- **ECR/OIDC prerequisites:** Create or select a private ECR repository in the deployment account/region; enable immutable tags, encryption, image scan policy, and lifecycle retention that preserves rollback versions. In the external app repository, grant the trusted release workflow `id-token: write`; provision an AWS OIDC provider and a dedicated push role whose trust is limited to that repository and protected branch/environment. Scope push operations to the single repository; keep `ecr:GetAuthorizationToken` separate at its required wildcard resource scope. This app role must not access Terraform state, platform plans, or Ansible artifacts. Configure the platform's instance pull role with the matching registry hostname and repository ARN.
- **Minimal plan and operator actions:** (1) provide the correct app repository URL/access and a release contract listing endpoints, required non-secret variables, secret identifiers, build/test commands, and container listener port; (2) agree whether the app supports the existing `GET /` HTTP-200 contract or align all readiness checks on `/readyz`, and define `/version`; (3) implement app PR/release CI with tests, build, Trivy gate, OIDC ECR push, digest capture, and source-commit association; (4) provision/review the ECR repository and narrowly scoped OIDC role; (5) after that CI passes, provide the immutable digest and source commit to the existing Ansible artifact publication process. No image was built or published, no workflow was dispatched, and no AWS resource was provisioned here.

### Staged execution plan

| Order | Stage, prerequisites and action | Expected evidence | Cost risk and rollback point |
|---|---|---|---|
| 1 | **Floci backup and read-only dev plan.** Recovery backup and plan were used for the approved recovery. A fresh post-recovery plan was generated with explicit Floci target, `ap-south-1`, Hermes `:4566`, and dev state key/lock table. | Fresh plan checksum and provenance are recorded above; it shows 0 add, 4 change, 0 replace, 0 destroy. | Read-only; no intended resource change. Do not expose/commit backup or plan contents. |
| 2 | **Review plan before apply.** Recovery plan was reviewed and applied; post-recovery convergence plan is reviewed here. | Four residual updates are identified above; no additional apply is authorized by this record. | No mutation. Do not migrate or hand-edit state. |
| 3 | **Updated Floci deployment and runtime checks.** Completed: apply succeeded; refresh succeeded; replacement is InService/ASG Healthy; Nginx response and ALB target health verified. | Retain runtime evidence and the four residual plan differences; no zero-change claim. | Floci only. Runtime does not establish AWS SSM/Docker/CloudWatch or production refresh behavior. |
| 4 | **External demo-web-app release prerequisites.** Coordinate with that repository owner. Require tests, vulnerability scan, immutable ECR digest, full source commit, stable health/readiness/version contract, and successful image pull permissions. Produce the release manifest and Ansible artifact through their separately approved publication path. | App CI evidence, digest/source mapping, manifest validation, artifact checksum and bucket policy review. | Publication and ECR/S3 storage can incur charges; retain prior known-good manifest/artifact. No repo access or publication is assumed here. |
| 5 | **GitHub workflow security.** First inspect the hosted unprivileged CI run for the pushed SHA. Before any dispatch workflow, configure protected environments/reviewers, required variables, narrow environment-subject OIDC roles, and private encrypted state/plan/release/SSM buckets and KMS policies. Review sensitive-plan access/retention, exact-plan metadata/checksum/freshness, concurrency, account binding and sanitized logs. | Hosted CI URL/SHA/results; environment settings evidence; IAM trust/policy review; test evidence for plan/apply separation without exposing plan contents. | No billable deployment yet. Abort before dispatch if any trust, approval, storage, account or saved-plan binding is unclear. |
| 6 | **Real AWS bootstrap and identity prerequisites.** Obtain approved account/region, quotas, short-lived operator identity and verified caller identity. Separately provision/review versioned, encrypted, public-blocked, TLS-only state bucket and S3 native lockfile support with Terraform >=1.10; define unique dev state key. Review least-privilege plan/apply/publisher/instance roles and `iam:PassRole`, OIDC provider/trust, KMS, artifact, plan and SSM transfer policies. Activate `Project`/`Environment` cost tags. | Caller/account/region confirmation, backend controls and lock test evidence, role policy/trust review, bucket/KMS policy review, approved cost estimate. | Bootstrap itself may incur storage/KMS charges. Keep Floci DynamoDB backend untouched; no state migration. Do not continue without explicit approval. |
| 7 | **Minimal-cost, time-limited real AWS dev.** After separate approval, run the explicitly dispatched protected dev workflow only. Review exact saved plan and cost reference before the protected apply. Use dev capacity and single-NAT defaults; enable only necessary log/metric/alarm features, set a short TTL/maintenance window, and schedule operator cleanup. Budget alerts are not spending caps. | Exact workflow/plan IDs and approval trail; resource inventory/tags; realized cost check and expiry/cleanup time. | Main risk: NAT, public IPv4, ALB/LCU, EC2/EBS, logs/metrics/KMS/S3. Stop on unexpected scale/resources; use reviewed Terraform rollback and cleanup, never manual deletion of managed resources. |
| 8 | **Application health, idempotency, ASG replacement and release consistency.** Verify SSM inventory filters and connectivity; confirm bootstrap artifact checksum and exact release manifest; deploy the digest; check local and ALB health plus app revision endpoint. Rerun Ansible and verify no unexpected changes. Exercise one controlled ASG replacement and confirm it bootstraps the same artifact/image release and becomes healthy. | SSM session/deploy logs without secrets, healthy target, revision/digest match, idempotency output, launch-template/refresh events and replacement health. | Replacement can temporarily reduce capacity and incur instance time. Preserve one known-good healthy target and previous immutable release; abort refresh on health regression. |
| 9 | **Failed deployment, rollback and recovery demonstration.** In disposable dev only, use a separately approved, bounded failure test with a retained prior manifest and recovery operator ready. Prove failure is surfaced, unhealthy capacity is not accepted, and rollback through the normal reviewed release/ASG process restores the prior digest and health. Exercise state recovery procedure only as a documented tabletop unless separately approved. | Failure event, alarms/log trail, blocked/unhealthy readiness, rollback approval, prior digest restored and healthy target; recovery checklist outcome. | Highest service risk in single-instance dev. Do not inject failure into an unisolated customer-facing target; stop if healthy capacity cannot be preserved. No force-unlock or state edits. |
| 10 | **CloudWatch and budget verification.** With selected options approved, verify application/bootstrap/deployment logs, Agent memory/disk metrics, EC2/ASG/ALB metric dimensions, alarm transitions, dashboard data, confirmed SNS delivery, budget tag filtering and billing tag activation. | Timestamped metric/alarm/dashboard evidence, sanitized log samples, notification confirmation and budget configuration/alert evidence. | Ingestion, custom metrics, alarms, dashboard, SNS, KMS and retention cost; budget alerts do not cap spend. Disable optional features through reviewed Terraform changes if costs or data exposure exceed limits. |
| 11 | **Approved cleanup and residual check.** Run the read-only cleanup preview against the exact approved AWS account/backend. Reconcile tagged inventory to Terraform state; obtain explicit cleanup approval; use reviewed Terraform operations only. Verify remaining billable resources and retained logs/artifacts/state against an explicit keep/delete list. | Preview report, approval record, Terraform cleanup result if authorized, post-cleanup AWS inventory/cost check and preserved state/artifacts evidence. | Never auto-delete by TTL or delete resources behind state. Preserve backend, logs, release rollback window and required evidence; cleanup is a separate approval gate. |
| 12 | **Portfolio README, architecture and reproducible evidence.** Correct stale README claims (including blue/green wording), align it with the accepted single-lifecycle architecture, add/update architecture diagram, and publish sanitized commands/evidence showing prerequisites, Floci vs AWS boundaries, validated commit IDs and demo results. | README/diagram review; reproducible, secret-free evidence bundle tied to source commits and workflow runs. | No infrastructure cost. Do not include state, credentials, sensitive plans, account identifiers or unredacted logs. |

Staging and production remain out of the demonstration scope. Blue/green remains deferred. Any live stage requires explicit operator approval; this plan itself authorizes no infrastructure or workflow action.

### CI remediation evidence

- Added target-gated default security-group rule removal for real AWS roots; Floci leaves its emulated default group untouched. Added S3 cleanup for incomplete ALB log uploads, a TLS 1.2+ policy for configured HTTPS listeners, and AWS-managed encryption for optional SNS alarm topics.
- Added resource-scoped Checkov explanations for accepted choices: short environment log retention, SSE-S3/AWS-managed encryption, no optional WAF or cross-region replication, temporary HTTP when no certificate is configured, internal HTTP target traffic, disposable dev/staging ALBs, configurable application egress, state recovery retention, and module-boundary attachment checks. The Checkov gate remains active for all other checks.
- Pinned Checkov 3.2.342 local run: 146 passed, 0 failed, 53 skipped, 0 parsing errors. The tool could not retrieve optional Prisma guideline metadata in this sandbox; CKV policy checks completed.
- `terraform fmt -check -recursive` and `git diff --check` passed. Backend-free `terraform init` and `validate` passed for dev, staging, and prod with AWS provider 5.100.0 and existing readonly lockfiles. VPC mocked Terraform tests passed 5/5, including the new default-security-group assertion.
- No plan, apply, destroy, state migration, Floci mutation, or AWS resource change was run. Before any future AWS apply, inspect the plan and audit use of each VPC's default security group: enabling the AWS-only resource adopts the VPC default group and removes all its ingress and egress rules. The ALB lifecycle and TLS policy updates are in-place configuration changes; review them in the normal plan gate.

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

## Milestone 6 — Monitoring, cost and operational safeguards

### Local implementation evidence

- Added `modules/monitoring`, instantiated only when `target = "aws"`. CloudWatch alarms, dashboard, SNS, and Budgets are opt-in and default off. Floci does not create these AWS-only resources.
- Extended the existing IAM module with Terraform-managed app, bootstrap, and deployment log groups. Retention defaults are dev 7 days, staging 14, prod 30; VPC Flow Logs use the same environment defaults. ALB access logs retain the existing encrypted S3 bucket and 90-day lifecycle.
- Applying shorter dev/staging retention updates existing log groups in place; older CloudWatch events beyond the new window may expire. Preserve required incident/audit history before a future approved apply.
- Added an idempotent base-role CloudWatch Agent configuration. Optional logging ships user-data output and sanitized deployment events; Docker `awslogs` handles application stdout/stderr. Optional metrics publish only memory and root filesystem usage at 60-second intervals, with `InstanceId` as the sole dimension. Application secrets remain excluded by Ansible `no_log`; app code must not emit secret values to logs.
- Scoped instance log-write permissions to Terraform-owned groups and stream ARNs. `CreateLogGroup` and retention changes are not granted. The existing namespace-conditioned `PutMetricData` remains for bootstrap failures and optional Agent metrics.
- Enabled Auto Scaling group metrics needed by capacity alarms. Configurable alarms cover EC2 CPU/status checks, in-service capacity below desired, unhealthy blue targets, p95 latency, ALB-generated 5xx, and target-generated 5xx. The optional dashboard includes compute, capacity, target health/latency, 5xx, and Agent memory/disk metrics.
- Added optional SNS email notification subscriptions and monthly AWS Budgets with configurable amounts, thresholds, and recipients. Budgets filter by the `Environment` cost allocation tag and do not cap spending. `Project` and `Environment` tag activation is documented as an AWS Billing console prerequisite.
- Added `scripts/dev-cleanup-preview.py`: read-only tagged dev inventory, expected-account check, endpoint override rejection, S3/native-lock backend check, and comparison against Terraform state IDs/ARNs. It performs no plan, notification, or mutation; cleanup stays manual, explicitly approved, and Terraform-aware.
- Documented operational signals, retention, permissions, Floci/AWS boundaries, no-NAT requirements, cost drivers, tag activation, and cleanup safeguards in `docs/operations.md`, with cross-links from Ansible, networking, and CI/CD docs.

### Validation evidence

- `terraform fmt -check -recursive` and `git diff --check` passed. The `.tfvars.example` files were separately formatted because Terraform's recursive formatter ignores that suffix.
- Backend-free init and validation passed for dev, staging, and prod using isolated `/tmp/tfdata-m6-*` directories, readonly root lockfiles, the existing cached `hashicorp/aws` v5.100.0 provider, and no backend or AWS credentials.
- Mocked Terraform tests passed: monitoring 4/4 (flags, recipient requirements, threshold validation), IAM observability policy 2/2 (stream/resource scope, namespace condition, no log permissions when disabled), and compute 3/3 (existing capacity/hardening coverage plus ASG group-metric configuration validation via the module test run).
- Ansible syntax checks passed for bootstrap, deploy, and verify playbooks. `ansible-lint` passed with zero violations; `yamllint` passed for workflows and Ansible YAML. Seven Ansible configuration checks and three cleanup-preview helper tests passed. The Agent Jinja template rendered to valid JSON for enabled and disabled options. Workflow shell/config assertions passed.
- Provider schema startup required elevated execution because the sandbox could not start the cached plugin; successful init/validate and tests used the same cached provider in isolated local data/test directories. No registry troubleshooting or live AWS API calls were performed.
- No plan, apply, destroy, state migration, live alarm/topic/budget creation, notification, workflow dispatch, remote playbook, artifact publication, or resource provisioning was performed. Existing state, backend configuration, and tracked provider lockfiles were preserved.

### Cost implications

- Main fixed/usage drivers remain NAT gateway hours and processed bytes, public IPv4 hours for internet-facing ALBs and NAT EIPs, ALB hours/LCUs, EC2 uptime/capacity, and gp3 EBS/snapshots.
- Optional CloudWatch log ingestion/retention, custom memory/disk metrics, detailed monitoring, alarms, dashboards, SNS, Budgets, KMS requests, and S3/plan/artifact/SSM storage add usage-dependent charges. 7/14/30-day log retention limits log storage; ALB S3 logs remain 90 days.
- Exact prices depend on region, runtime, request/traffic volume, metric/alarm count, log volume, and retention. `docs/operations.md` links to current AWS pricing pages; no price estimate was generated.

### Outstanding runtime acceptance

- [ ] Verify CloudWatch Agent package availability, endpoint reachability, IAM, app/bootstrap/deployment log delivery, memory/disk metrics, and retention in real AWS. Confirm no-NAT environments have the required package source and CloudWatch connectivity.
- [ ] Verify AWS CPU/status and ASG capacity metrics, ALB unhealthy/latency/5xx metric dimensions, alarm evaluation and state transitions, and dashboard data for each enabled environment.
- [ ] Confirm SNS recipients and delivery; verify monthly Budget tag filtering, email thresholds, and activated `Environment` cost allocation tag. Budget alerts are not spending controls.
- [ ] Run the cleanup preview against the approved AWS account/backend, verify tag inventory coverage and Terraform ownership matches, and keep any actual cleanup separately approved and performed through Terraform.
- [ ] Review actual regional cost estimates before enabling paid monitoring options or changing capacity/networking.
- [ ] Preserve Milestone 5 gates: real AWS OIDC roles, GitHub protected environments, saved-plan security, artifact publication, S3 bucket/KMS policies, and `demo-web-app` image release integration remain unverified.
- [ ] Preserve earlier real AWS state/IAM/backend, SSM, AMI/ECR, ALB, instance refresh, and application runtime acceptance requirements.

Floci checks remain limited to local provider/API configuration and the existing Nginx app path. Successful Floci behavior does not verify CloudWatch Agent delivery, alarms, dashboard, SNS, budgets, cost allocation, AWS billing, or cleanup inventory. Milestone 7 acceptance planning is recorded above; execution has not started.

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

Operator actions: confirm the exact demo-web-app repository/access and provide its application interface and runtime configuration contract. The pushed infrastructure CI is reported green; artifact publication and real AWS deployment gates remain open. Strict Floci convergence remains unverified, and the launch-template security-group discrepancy remains unresolved.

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
