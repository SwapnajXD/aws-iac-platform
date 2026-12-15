# CI/CD workflows and operator setup

## Workflow boundaries

- `.github/workflows/pull-request.yml` runs without AWS credentials or `id-token: write`: Terraform format/backend-free validation, Ansible lint/syntax, manifest/config tests, and Checkov Terraform scanning. Fork PRs get no cloud identity. The PR workflow uses no GitHub Actions (`uses:` steps); all third-party action SHAs are therefore inapplicable. If an action is introduced later, verify its full commit SHA from the upstream repository and record the source/release checked; do not substitute a tag or guessed SHA.
- `.github/workflows/ansible-artifact.yml` is `workflow_dispatch` only. It accepts the immutable ECR digest and full source commit published by the separate DeployLab repository, packages the pinned Ansible release, and publishes an immutable artifact plus release manifest to private S3 after approval of the `ansible-artifact-publication` environment.
- `.github/workflows/terraform-deploy.yml` is `workflow_dispatch` only for dev, staging, or prod. The operator supplies an immutable manifest key and cost-review confirmation/reference. It creates and stores a sensitive Terraform plan, then pauses at the protected environment before applying that exact plan. After apply, it reads Terraform's non-secret `application_environment` output, passes the same map to SSM deploy and verify playbooks, checks local and ALB health, and reports the previous manifest as the manual rollback reference. ASG bootstrap derives the equivalent map from the same Terraform release inputs. A failed deployment does not silently mutate back; dispatch the prior immutable manifest for an approved rollback.

No scheduled provisioning, automatic apply, destroy, or cleanup workflow exists. Blue/green deployment remains deferred. Floci validation stays local; GitHub AWS workflows never use Hermes endpoints or dummy credentials.

## Release manifest contract

`schemas/release-manifest.schema.json` defines a strict JSON object with no extra keys:

- `schema_version`: integer `1`.
- `source_commit`: 40-character DeployLab commit associated with the image digest.
- `ansible_source_commit`: 40-character platform commit used to build the Ansible artifact.
- `image_digest`: immutable private ECR `repository@sha256:...` reference in the selected environment region.
- `ansible_artifact_key`: immutable `releases/ansible/vN/ansible.tar.gz` key.
- `ansible_artifact_sha256`: 64-character SHA-256.

Both publication and deployment validate the manifest. The deployment also downloads and checksums the Ansible artifact before controller execution. Terraform receives the digest, its ECR registry/repository scope, source commit, artifact key, checksum, and artifact bucket as generated non-secret JSON tfvars. New ASG instances receive those same references from the launch template and run the packaged canonical roles at boot. The Docker container is labeled with the source commit and image digest.

DeployLab remains a separate repository and its build-once test, scan, GHCR, and approved ECR workflows are consumed as-is; the platform does not recreate those jobs or modify DeployLab. Its ECR `aws-handoff.json` supplies the exact digest and corresponding full source commit. Preserve that digest across environment promotion. The manifest records the DeployLab source commit and the distinct platform commit used for the Ansible artifact.

## Protected GitHub environment configuration

Create environments `dev-plan`, `staging-plan`, `prod-plan`, `dev`, `staging`, `prod`, and `ansible-artifact-publication`. Configure each apply environment with required reviewers, prevent self-review where available, and restrict deployment branches/tags to the protected release branch. Require approval for every apply environment, including dev. The artifact publication environment also requires reviewers. Plan environments may restrict branches and expose only their plan role variables; no approval is needed to create a plan. Configure no untrusted PR secrets.

Required environment variables (values must be independently reviewed):

- `AWS_ACCOUNT_ID`, `AWS_REGION` (currently `ap-south-1`). Trusted jobs install pinned AWS CLI 1.36.2.
- `TERRAFORM_PLAN_ROLE_ARN`, `TERRAFORM_APPLY_ROLE_ARN`, `ANSIBLE_ARTIFACT_PUBLISH_ROLE_ARN` in their respective environments.
- `TERRAFORM_STATE_BUCKET`, `TERRAFORM_PLAN_BUCKET`, `PLAN_KMS_KEY_ARN`.
- `ANSIBLE_ARTIFACT_BUCKET` (stores immutable artifacts and manifests), `ANSIBLE_ARTIFACT_KMS_KEY_ARN`, and `ANSIBLE_SSM_TRANSFER_BUCKET`.
- `TERRAFORM_INPUTS_JSON`: complete non-secret environment-specific JSON variable map, including `target: aws`, `floci_mode: false`, matching `environment` and `aws_region`, capacity/network/AMI/certificate settings, and any non-secret secret identifier (`secret_arn`). It must contain no secret values, access keys, passwords, or tokens.
The application health path and optional secret ARN are read from the same `TERRAFORM_INPUTS_JSON` used to create the plan, keeping Terraform and Ansible inputs aligned. Terraform derives `PORT=80`, `APP_ENV`, `AWS_REGION`, `LOG_LEVEL`, `ENABLE_EXPERIMENTS=false`, the commit-derived DeployLab `APP_VERSION`, full `GIT_SHA`, and bare `IMAGE_DIGEST` from the approved environment/release values. Host-discovered region/AZ are added by Ansible after bounded IMDSv2 calls; secrets are excluded from this map.

No long-lived AWS access key is required. GitHub secrets should remain empty unless a separate reviewed notification/integrity mechanism is introduced. Application secret values remain in Secrets Manager and are fetched at runtime by the scoped EC2 role.

## External AWS prerequisites and least privilege

Create and verify these resources outside this repository's automated workflows before enabling them:

1. A GitHub OIDC provider for `https://token.actions.githubusercontent.com`, audience `sts.amazonaws.com`.
2. Separate plan, apply, and artifact-publisher roles. Trust only this repository and the exact GitHub environment subject (`repo:OWNER/REPO:environment:dev-plan`, etc.); never reuse the Floci roles in `bootstrap/oidc.tf`.
3. Plan role: read selected environment state, read/write/delete only that environment's S3 native `.tflock`, read required AWS metadata, read the selected release manifest/artifact, write plan/metadata objects under its environment/run prefix, and use the plan KMS key. Terraform plan permissions may need API-specific read actions; review them against providers and resource types rather than attaching `ReadOnlyAccess` by default.
4. Apply role: same environment state/lock access, decrypt its saved plan, and narrowly scoped resource mutation permissions with only required `iam:PassRole`. It also needs SSM `StartSession` restricted to project/environment-tagged instances, `ssm:DescribeInstanceInformation`/EC2 inventory reads, and S3 transfer-prefix access for `amazon.aws.aws_ssm`.
5. Artifact publisher role: conditional create-only writes to `releases/ansible/*` and `releases/manifests/*`, plus KMS data-key/encrypt permissions. It must not write Terraform state or plans.
6. EC2 instance role: read-only `GetObject` for the artifact prefix, scoped ECR pull, scoped runtime secret access, and existing SSM/observability permissions. It does not write to either artifact bucket.
7. State bucket: versioning, encryption, Block Public Access, TLS-only bucket policy, narrow state and `.tflock` access. Real AWS initializes with S3 native locking on Terraform >=1.10; AWS backend examples set `dynamodb_table=""` and the workflow also passes `dynamodb_table=` to override the static Floci-compatible backend setting.
8. Artifact bucket: versioning, SSE-KMS, Block Public Access, TLS-only policy, create-only release paths, publisher/reader scopes, and retention for rollback. SSM transfer bucket is separate, encrypted, private, prefix-scoped, and lifecycle-managed.
9. Plan bucket: SSE-KMS, Block Public Access, TLS-only, separate plan/apply access, and lifecycle expiration no later than 24 hours. The workflow additionally rejects plans older than 30 minutes. Do not expose plan objects through PR artifacts or logs.

Protect each KMS key with corresponding narrowly scoped key policies. Verify IAM, bucket policies, environment subjects, account ID and caller identity before enabling any workflow. Existing bootstrap IAM emulation includes broad placeholder permissions and is not a real AWS setup template.

## Plan integrity, approval, and cost controls

The plan job is started only by explicit dispatch and requires cost-review confirmation/reference. It checks the selected account, environment, state bucket/key identity, release manifest, and artifact hash. The Terraform plan is written to a private KMS-encrypted S3 prefix with metadata binding workflow commit, environment, backend identity, release manifest key and checksum, plan checksum, cost-review reference, and a 30-minute expiry. Logs show only aggregate create/update/delete/replace counts; raw plan output is not printed or uploaded to GitHub artifacts. The apply job is serialized with planning by environment, runs only after the protected environment reviewer approves, downloads the exact object, checks metadata and hashes, initializes the same backend, and applies the saved binary plan. Terraform itself rejects a stale state snapshot; expired approval windows require a new plan and review.

Review the sanitized counts and cost estimate/reference before approval. These workflows do not estimate regional price or enforce a spending cap. Optional AWS Budgets are alerts, not spending caps. Keep cost review and actual spend monitoring as operator requirements. No workflow automatically applies changes, destroys resources, or cleans up environments. Use [operations and cost controls](operations.md) for cost allocation tag activation and the read-only dev cleanup preview; cleanup remains manually approved and Terraform-aware.

## Deployment verification and rollback

Ansible deploys the image digest in the manifest over SSM. Verification requires HTTP 200 from `/`, `/healthz`, and `/readyz`, matches `/version` release/version/commit/digest/environment to Terraform output, and checks `/api/runtime` region/AZ. Runtime region, availability zone and instance ID must match the sanitized host values; unavailable optional values remain null. DeployLab already supports host-provided `EC2_INSTANCE_ID`. If health or release evidence fails, stop and dispatch the previous manifest through the same reviewed process. That restores the previous Terraform release references, lets ASG refresh use the previous artifact/image, and has the canonical Ansible artifact deploy the previous image and environment to running instances. Keep prior manifests and artifacts for the approved rollback window. Do not alter blue/green weights or listeners.

## Local Floci path

Use local Terraform with explicit `target=floci`, `floci_mode=true`, Hermes `http://hermes:4566`, region `ap-south-1`, and dummy credentials only from the local Floci configuration. The opt-in native DeployLab path passed persistent ASG/ALB A → B → A and strict convergence as recorded in [acceptance](floci-acceptance.md); Nginx remains the fallback. Neither path validates GitHub OIDC, real S3 locking, ECR, SSM, AWS launch-template replacement semantics or AWS IAM. Never run the real AWS workflow against Floci or allow a Floci endpoint in AWS-mode provider configuration.

Release validation rejects missing or malformed digest/commit/version, inconsistent region/environment, and static per-instance placement before pulling an image. Runtime secrets cannot override release, placement or AWS credential fields. Identity equality is an application contract check; actual container IMDS/credential isolation still requires real AWS runtime verification.

The primary [private deployment strategy](floci-private-cicd.md) uses credential-free hosted CI and Artemis as the trusted local controller. Before any Floci planning, require successful hosted main-push CI for the exact reviewed source SHA and explicit maintenance authorization. Exact saved-plan apply requires separately supplied local operator hash authorization, revalidates the same CI attempt and retains all existing release/state/lock/numeric-template/Ansible gates. Local operator authorization is not independent reviewer approval. The personal repository needs no subscription purchase, ownership migration or runner registration. Private plans, config, state and reports remain on Artemis.

The optional Enterprise-capable Actions workflow retains its protected independent environment approval, runner-group restrictions, main-only dispatch and concurrency; it has no fallback that skips those controls. Untrusted PRs remain hosted/offline and have no route or credentials to Hermes/Floci. AWS workflows are unchanged. Existing live operator A → B → A and controller verification are reused evidence; live acceptance of the newly CI-gated driver remains pending.
