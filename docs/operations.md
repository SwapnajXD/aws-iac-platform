# Monitoring, cost, and cleanup safeguards

## Native AWS observability

Terraform reuses the app log group and creates sibling `bootstrap` and `deployment` groups with one configurable retention period: dev 7 days, staging 14 days, and prod 30 days. The same retention defaults apply to VPC Flow Logs. ALB access logs continue to use the existing private, encrypted S3 bucket and 90-day lifecycle.

Applying the shorter dev/staging retention setting updates existing CloudWatch log groups in place; older events beyond the new retention window may be expired by CloudWatch. Preserve or export incident/audit history before an authorized apply if it must outlive the new period.

CloudWatch log shipping and custom host metrics are opt-in per environment. `enable_cloudwatch_logs` configures Docker's `awslogs` driver for application stdout/stderr and CloudWatch Agent collection of `/var/log/user-data.log` plus sanitized `/var/log/ansible-deployment.log`. Application code must write operational logs to stdout/stderr and must never log credentials, tokens, secret values, or sensitive request data. Ansible secret retrieval and secret-consuming tasks remain `no_log`; deployment records contain only environment, release commit, image reference, and health result. Terraform creates the groups; the instance role cannot create groups or change retention.

The instance role can write only to the three Terraform-managed groups and its configured custom metric namespace. It cannot manage alarms, publish SNS notifications, or change budgets. The protected Terraform apply role—not EC2—must receive only the CloudWatch, SNS, and Budgets actions required by enabled options; verify resource-level support and account-wide Budgets API scope before adding permissions. Never attach observability administration to the instance profile.

`enable_host_metrics` installs the CloudWatch Agent for `mem_used_percent` and root filesystem `used_percent` at a 60-second interval. Collection is limited to two metrics, `/`, and an `InstanceId` dimension, so series scale with the bounded ASG instance count rather than disk devices or arbitrary tags. The instance role may publish only to the configured `AwsIacPlatform` namespace. Detailed EC2 monitoring, custom metrics, application/bootstrap/deployment log shipping, alarms, dashboard, SNS, and budgets can add AWS charges; each has an explicit input and defaults off. Existing VPC Flow Logs and ALB access logging remain configured.

`enable_alarms` creates alarms for EC2 CPU, EC2 status checks, in-service ASG capacity below desired, unhealthy blue targets, p95 target latency, ALB-generated HTTP 5xx, and target-generated HTTP 5xx. Period, evaluation count, and thresholds are environment inputs. ASG group metrics are enabled so capacity metrics are emitted; AWS documents these one-minute group metrics at no additional charge ([Auto Scaling metrics](https://docs.aws.amazon.com/autoscaling/ec2/userguide/ec2-auto-scaling-metrics.html)). `enable_dashboard` creates one native CloudWatch dashboard for compute, capacity, target health/latency, and HTTP errors. `enable_alarm_notifications` creates an SNS email topic/subscription; every recipient must confirm the email subscription. Alarms remain active without notifications if SNS is disabled.

`enable_budget` creates a monthly AWS Budget filtered by the `Environment` cost allocation tag and emails at configurable actual-spend percentages. The budget is an alert only: it does not stop resources or cap spending. The environment tag filter is account-wide for that environment; in a shared account, use the distinct `Environment` value and review which resources carry it. Charges without an activated environment tag may not be represented in this filtered budget. Budget data is not immediate and must not replace cost review.

## DeployLab runtime and release verification

The AWS image contract is host port `8080` to container port `80`, with `PORT=80`. Terraform derives the same non-secret DeployLab settings for launch-template bootstrap and controller SSM deployment: `APP_ENV`, configured `AWS_REGION`, `LOG_LEVEL=info`, `ENABLE_EXPERIMENTS=false`, `APP_VERSION=v0.0.0-sha.<source_commit>`, full `GIT_SHA`, and the bare `IMAGE_DIGEST=sha256:<digest>`. `APP_VERSION` is the DeployLab publisher's commit-derived release version; `BUILD_TIME` remains baked into the validated image. The ECR digest and commit come from the approved release manifest. The application environment is exposed as a Terraform output for the protected workflow; it contains no secret values. Replacement instances read the same immutable image/artifact and environment from Terraform's desired release.

Ansible obtains a short-lived IMDSv2 token from the host with a two-second timeout, proxy use disabled, and redirects disabled. It reads the identity document only when token acquisition succeeds, validates the region, AZ, and instance-ID formats, suppresses raw metadata/token output, and treats failure as optional. Only supported `AWS_REGION`, `AVAILABILITY_ZONE` and `EC2_INSTANCE_ID` fields are passed to the container; discovered region takes precedence over the trusted configured region. The launch template continues to require IMDSv2 with hop limit 1. Docker is explicitly attached to bridge networking, intended to isolate container access to host IMDS and instance-profile credentials; the actual AWS isolation boundary still requires runtime verification. Do not raise the hop limit to expose metadata to the application.

DeployLab already accepts validated `EC2_INSTANCE_ID`; runtime identity gives that value precedence over optional container metadata discovery. The host passes only validated `AWS_REGION`, `AVAILABILITY_ZONE` and `EC2_INSTANCE_ID`. Missing or malformed optional metadata is omitted; verification expects the same values or null. A valid discovered region must match the selected deployment region. No upstream application change is needed.

The SSM verification playbook checks HTTP 200 from `/`, `/healthz`, and `/readyz`, then checks `/version` for exact `APP_VERSION`, `GIT_SHA`, `IMAGE_DIGEST`, and `APP_ENV` matches to the Terraform release/environment output. The same settings file is passed to deploy and verification. Rollback selects a previous immutable manifest, so Terraform bootstrap, SSM redeployment, and replacement instances converge on that prior release's identical settings. The Floci DeployLab path uses its native non-root guest startup adapter and genuine emulator placement/identity; Nginx remains the fallback. Neither path validates the canonical AWS Docker/SSM/IMDS boundary.

Application logs continue through the configured Docker `awslogs` driver with structured JSON stdout; runtime metadata, IMDS tokens, and secret values must not be logged. `EXPERIMENT_TOKEN` remains in the existing optional Secrets Manager path with `no_log`; experiments remain disabled unless explicitly configured and reviewed. DeployLab `/metrics` is not scraped by CloudWatch and requires an access decision before exposing it through the public ALB.

## Cost allocation and major drivers

Resources carry `Project`, `Environment`, and `ManagedBy=terraform`; dev resources also have `TTL`. In the AWS Billing and Cost Management console, activate the user-defined `Project` and `Environment` cost allocation tags before relying on Cost Explorer or the budget filter. Activation is not retroactive and billing views can take time to reflect newly activated tags. `ManagedBy` is for inventory/ownership and need not be activated unless reporting by manager is useful.

Review current regional pricing and workload estimates for these drivers before any billable deployment:

- NAT gateways: hourly availability plus processed data and cross-AZ/data-transfer charges. The current defaults are one NAT in dev/staging and one per selected AZ in prod.
- Public IPv4 addresses: internet-facing ALB addresses and NAT gateway Elastic IPs incur address-hour charges; the app instances have no public IPv4 addresses.
- ALB: hourly load balancer and capacity-unit charges, data transfer, and public IPv4 addresses. ALB S3 access-log storage and requests scale with traffic and the 90-day lifecycle.
- EC2 and EBS: ASG instance uptime/capacity and instance family; encrypted gp3 root volumes default to 8 GiB per instance. Snapshots add storage charges.
- CloudWatch: log ingestion and retained bytes (application/bootstrap/deployment and VPC Flow Logs), custom memory/disk metric series, detailed monitoring, alarms, and any dashboard beyond included account allowances.
- KMS and storage: KMS request charges for encrypted S3/plan/artifact objects; S3 storage, requests, and version retention for ALB logs, Ansible releases, SSM transfers, and Terraform plans. Keep short-lived transfer/plan data on short lifecycle and retain release artifacts for the approved rollback window.
- Notifications and budgets: SNS delivery and AWS Budgets features may add smaller usage charges depending on account/service terms.

No cost amount is asserted here; rates vary by region, account, instance runtime, traffic, NAT bytes, log volume, alarm count, metric series, and retention. Use the AWS Pricing Calculator or billing estimate before an approved plan. Official references: [VPC and public IPv4 pricing](https://aws.amazon.com/vpc/pricing/), [ALB pricing](https://aws.amazon.com/elasticloadbalancing/pricing/), [EC2 pricing](https://aws.amazon.com/ec2/pricing/on-demand/), [CloudWatch pricing](https://aws.amazon.com/cloudwatch/pricing/), [S3 pricing](https://aws.amazon.com/s3/pricing/), and [KMS pricing](https://aws.amazon.com/kms/pricing/).

## Read-only disposable dev cleanup preview

The preview inventories only resources discoverable through Resource Groups Tagging API with exact `Project`, `Environment=dev`, `ManagedBy=terraform`, and `TTL` filters. It verifies the expected AWS account, rejects endpoint overrides, checks that the initialized dev backend is S3 with native locking and no Floci endpoint, then reads Terraform state and shows exact ARN/id ownership matches. It does not create a plan, write state, notify, delete, or modify resources. Untagged resources and resource types not exposed by the tagging API may not appear.

After explicitly selecting the approved AWS profile/account and region, run:

```bash
python3 scripts/dev-cleanup-preview.py \
  --target aws \
  --expected-account-id "$APPROVED_AWS_ACCOUNT_ID" \
  --region "$AWS_REGION" \
  --ttl "$DEV_TTL"
```

The identity needs `sts:GetCallerIdentity`, `tag:GetResources`, and read access to the selected Terraform state. The script is inventory-only. Any cleanup remains a separate manual action: review each resource and dependency, verify the Terraform state owner, check retained logs/artifacts and cost consequences, obtain explicit operator approval, then use the normal environment-specific Terraform change/review process. Never manually delete a Terraform-managed resource behind its state, automatically expire resources from `TTL`, or clean staging/prod through this preview.

## Floci and real AWS acceptance

The persistent Floci infrastructure/deployment/rollback submilestone is closed: both qualified GHCR releases completed A → B → A, actual ALB endpoints/release/runtime identity passed, and final Terraform convergence is 0/0/0 at state serial 10. See [exact identities and timing](floci-acceptance.md). Application outage was approximately 10 seconds per transition, sampled upper bound 11 seconds and functional recovery approximately 19.5 seconds; both passed the 300-second budget.

Catalog activation was a distinct maintenance window. Functional A recovery passed, but **457.1 seconds of application outage breached the 300-second budget by 157.1 seconds** (458.1-second sampled bound). Count paused verification/resumption time in the outage. Reduce handoffs only within a pre-reviewed execution window, retain graceful shutdown and fresh consistent backups, then remeasure. Do not label this maintenance budget passed because release rollback succeeded.

Graceful shutdown stops EC2 guests. Startup prunes stale membership/targets independently of Launch/Terminate suspension; resumption lets the same ASG recover the selected release. Exact instance preservation is not required. Old stopped records can remain legitimately retained; never prune arbitrary containers or edit emulator state. Validate template AMI/startup/profile, old-target removal, actual new identity and ALB release before acceptance. Preserve the combined immutable release catalog during application rollback.

Raw logs, controller environment, plans/state, backup archives/TLS and live resource/network inventories stay private and ignored by Git. The publication record deliberately redacts operational IDs/addresses and paths. Recover sensitive evidence through the operator ledger, not a public workflow artifact or pasted controller dump.

### Observability still to implement/accept

The [private Floci observability implementation and activation checklist](floci-observability.md) adds a local single-instance collector, incremental sanitized log spool, event-driven Artemis records and additive Athena assets. It is offline validated, **not activated/live accepted**. Continuous collection health is separate from controller activity; idle controllers do not need heartbeats. Startup adapter changes and AWS observability remain deferred. Existing bounded verification below remains accepted historical evidence.

The current Floci DeployLab adapter rejects AWS log/agent inputs; dev `enable_cloudwatch_logs`, host metrics, alarms and dashboards remain off, and the monitoring module is instantiated only for AWS. The application writes structured output through the guest adapter's private process log; its presence is not CloudWatch delivery. Controller-only Ansible now accepts bounded host-sanitized application log snapshots and deployment diagnostics; no durable log/alert pipeline has been accepted. No durable retention/rotation, controlled alarm/detection or failure-path recovery acceptance is claimed.

The controller verification path already collects bounded sanitized application snapshots and ASG/target/ALB acceptance. Remaining emulator work is durable application/user-data/controller retention and alert/failure reporting. Keep secrets/metadata tokens/state out, restrict retention/access, and wire failure/timeout reporting into the trusted manual controller job. `/metrics` collection and exposure need an explicit access decision; do not publicly expose emulator management or experiment endpoints. Floci API metric/log emulation, if used later, is a separate acceptance scope.

The tail PID 1 does not supervise the application. InService or refresh Successful can precede readiness; a crashed app can leave the container running. Successful release replacement does not prove app-crash self-healing or automatic rollback. A separately approved negative-path exercise and recovery remains required.

### Compatibility history and AWS gates

Earlier Nginx bootstrap failures and SG/tag convergence discrepancies predate the current accepted release loop. The bootstrap SIGPIPE fix and Floci-only omission of unsupported ASG metrics/Flow Log role readback remain intentional compatibility code. Current strict convergence passed without `ignore_changes`; historical four-update plans are superseded and must not be reused.

Floci does not validate real CloudWatch Agent installation/delivery, custom metric ingestion, AWS alarm evaluation, SNS confirmation/actions, Budgets, cost-allocation activation or billing. Real AWS must prove those paths, actual Flow Log delivery, SSM/ECR/bootstrap, IAM/credential isolation and ASG health/warmup behavior. Preserve NAT/endpoint/package-mirror prerequisites and the existing cost/cleanup gates above. Budgets are alerts, TTL is only a tag, and no teardown/cleanup was authorized by the documentation closeout.
