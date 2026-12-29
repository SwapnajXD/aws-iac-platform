# Monitoring, cost, and cleanup safeguards

Current local operations and command reference: [runbook](runbook.md). The agreed
Floci lifecycle and the bounded AWS dev demonstration are complete;
[STATUS.md](STATUS.md) is authoritative. The following configuration and future
operating prerequisites apply to any new approved deployment.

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

The SSM verification playbook checks HTTP 200 from `/`, `/healthz`, and `/readyz`, then checks `/version` for exact `APP_VERSION`, `GIT_SHA`, `IMAGE_DIGEST`, and `APP_ENV` matches to the Terraform release/environment output. The same settings file is passed to deploy and verification. Rollback selects a previous immutable manifest, so Terraform bootstrap, SSM redeployment, and replacement instances converge on that prior release's identical settings. The Floci DeployLab path uses its native non-root guest startup adapter and genuine emulator placement/identity; Nginx remains the fallback. The real AWS dev exercise subsequently verified Docker deployment and canonical SSM operation; container credential isolation remains unverified.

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

## Floci lifecycle acceptance and limits

The agreed Floci scope is complete: A → B → A delivery/rollback, live local
observability, guarded persistent supervision, controlled restart and scoped
application cleanup/redeployment. Final A uses template version 8; state serial
14, lineage/checksum/history preserved, backend unlocked and full convergence
zero. The original lease is archived and released. See the
[acceptance record](floci-acceptance.md) and [future operations runbook](runbook.md).

The controlled systemd restart recovered the application in **39.729s / 300s**.
That is separate from earlier A/B transitions and the historical **457.1s**
catalog-maintenance outage, which breached its budget. No later result erases
that limit. Running Floci or ASG InService alone does not establish application
readiness; graceful emulator shutdown may require natural managed guest replacement.

Prometheus/Grafana metrics, sanitized Loki logs and operator-confirmed Telegram
firing/resolved delivery are accepted. Long-term retention/resource soak,
startup/controller telemetry, host reboot/shutdown and automatic application
self-healing/rollback are not claimed. Systemd supervises Floci, not every guest
application process. Keep private management endpoints and monitoring restricted.

Real AWS dev deployment, native state locking, ECR, SSM/Ansible, ASG refresh,
CloudWatch log/metric delivery, a synthetic alarm transition and full cleanup
were verified. Container credential isolation, metric-triggered SNS delivery,
AWS Budgets and final actual spend remain unverified. The cost and cleanup
safeguards above apply to future authorized demonstrations.
