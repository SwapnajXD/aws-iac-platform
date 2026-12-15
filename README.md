# AWS Infrastructure Automation Platform

Terraform provisions reusable dev, staging and prod infrastructure: private EC2 Auto Scaling Groups, Docker and Ansible behind a public ALB. Hosts use SSM Session Manager; no SSH or bastion is required. DeployLab is the separate application repository; this repository consumes its immutable ECR image digest and source commit.

## Targets and setup order

Select the target explicitly before initialization. The region defaults to `ap-south-1`.

- **Floci:** `target=floci`, `floci_mode=true`, endpoint `http://hermes:4566` from Artemis, literal dummy credentials `test`, S3-compatible state and DynamoDB-compatible locking. Operational values belong in ignored configuration. Nginx remains the default; the opt-in [dev-only DeployLab adapter](docs/floci-deploylab.md) passed isolated qualification and persistent ASG/ALB A → B → A acceptance. Final convergence is 0/0/0. This does not validate the AWS Docker/ECR/SSM/IAM path.
- **AWS:** `target=aws`, `floci_mode=false`, approved short-lived identity, no emulator endpoints or dummy credentials. Environment roots require Terraform >=1.10; workflows install pinned 1.10.5. Lockfiles pin AWS provider 5.100.0 (`~> 5.0`). Native S3 state locking uses `use_lockfile=true`; AWS backend examples explicitly clear the inherited Floci DynamoDB table.

Before real AWS initialization, review account/region, IAM/OIDC, protected GitHub environments, private encrypted state/plan/artifact/SSM-transfer buckets, ECR access, SSM connectivity, network egress and cost approval. See [bootstrap and recovery](bootstrap/README.md), [workflow setup](docs/ci-cd.md), and [network architecture](docs/network-architecture.md). State migration requires separate approval.

## Release contract

DeployLab builds/tests/scans the application separately. Its ECR `aws-handoff.json` contains `image_digest` (`repository@sha256:...`) and `source_commit` (full lowercase Git SHA). A GHCR digest alone is not an ECR handoff. The platform publication workflow adds the Ansible source commit, immutable artifact key and checksum to the release manifest.

Terraform supplies the same release version, source commit, digest and environment to ASG bootstrap and controller deployment. In the AWS path, Ansible discovers sanitized placement on the host through bounded IMDSv2 requests and injects DeployLab-supported region, availability zone and `EC2_INSTANCE_ID`. Containers use bridge networking; IMDSv2 remains required with response hop limit 1. Credentials and metadata tokens are not injected.

Malformed or inconsistent release metadata fails before image pull. Deployment verifies readiness, `/version` and `/api/runtime`. Unavailable optional placement remains absent. Runtime secrets cannot override trusted release or placement fields. See [Ansible deployment](ansible/README.md) and [operations, rollback and cleanup](docs/operations.md).

## Progress and validation boundaries

| Milestone | Current status |
|---|---|
| 1–3: state, network, compute/ALB | Local implementation accepted; AWS runtime pending |
| 4–6: Ansible, CI/CD, operations | Controller verification accepted; private CI/CD live acceptance, durable logging and real AWS runtime pending |
| 7: integration and demonstration | Persistent Floci infrastructure/deployment/rollback submilestone closed; broader demonstration remains partial |
| Advanced delivery | Blue/green deferred until the standard lifecycle is verified |

See [acceptance evidence](docs/floci-acceptance.md) for exact public release identities and [STATUS.md](docs/STATUS.md) for the remaining checklist. Both application transitions had about 10 seconds of outage (11-second sampled bounds), about 19.5 seconds of functional recovery, and passed the 300-second budget. Catalog maintenance recovered functionally but breached that budget at 457.1 seconds; its remediation remains open. Historical infrastructure CI success is operator-reported; the current uncommitted changes have no newly verified hosted result. ECR publication and real AWS acceptance remain unverified. Budgets alert rather than cap spending; dev TTL does not automatically delete resources. See [publication boundaries](docs/publication-review.md) before staging files.

Workflows are manually dispatched for artifact publication and reviewed saved-plan deployment. Production protection and external prerequisite configuration must be verified before use. No infrastructure action is authorized by these instructions.
