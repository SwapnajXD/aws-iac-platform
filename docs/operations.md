# Monitoring, cost, and cleanup safeguards

## Native AWS observability

Terraform reuses the app log group and creates sibling `bootstrap` and `deployment` groups with one configurable retention period: dev 7 days, staging 14 days, and prod 30 days. The same retention defaults apply to VPC Flow Logs. ALB access logs continue to use the existing private, encrypted S3 bucket and 90-day lifecycle.

Applying the shorter dev/staging retention setting updates existing CloudWatch log groups in place; older events beyond the new retention window may be expired by CloudWatch. Preserve or export incident/audit history before an authorized apply if it must outlive the new period.

CloudWatch log shipping and custom host metrics are opt-in per environment. `enable_cloudwatch_logs` configures Docker's `awslogs` driver for application stdout/stderr and CloudWatch Agent collection of `/var/log/user-data.log` plus sanitized `/var/log/ansible-deployment.log`. Application code must write operational logs to stdout/stderr and must never log credentials, tokens, secret values, or sensitive request data. Ansible secret retrieval and secret-consuming tasks remain `no_log`; deployment records contain only environment, release commit, image reference, and health result. Terraform creates the groups; the instance role cannot create groups or change retention.

The instance role can write only to the three Terraform-managed groups and its configured custom metric namespace. It cannot manage alarms, publish SNS notifications, or change budgets. The protected Terraform apply role—not EC2—must receive only the CloudWatch, SNS, and Budgets actions required by enabled options; verify resource-level support and account-wide Budgets API scope before adding permissions. Never attach observability administration to the instance profile.

`enable_host_metrics` installs the CloudWatch Agent for `mem_used_percent` and root filesystem `used_percent` at a 60-second interval. Collection is limited to two metrics, `/`, and an `InstanceId` dimension, so series scale with the bounded ASG instance count rather than disk devices or arbitrary tags. The instance role may publish only to the configured `AwsIacPlatform` namespace. Detailed EC2 monitoring, custom metrics, application/bootstrap/deployment log shipping, alarms, dashboard, SNS, and budgets can add AWS charges; each has an explicit input and defaults off. Existing VPC Flow Logs and ALB access logging remain configured.

`enable_alarms` creates alarms for EC2 CPU, EC2 status checks, in-service ASG capacity below desired, unhealthy blue targets, p95 target latency, ALB-generated HTTP 5xx, and target-generated HTTP 5xx. Period, evaluation count, and thresholds are environment inputs. ASG group metrics are enabled so capacity metrics are emitted; AWS documents these one-minute group metrics at no additional charge ([Auto Scaling metrics](https://docs.aws.amazon.com/autoscaling/ec2/userguide/ec2-auto-scaling-metrics.html)). `enable_dashboard` creates one native CloudWatch dashboard for compute, capacity, target health/latency, and HTTP errors. `enable_alarm_notifications` creates an SNS email topic/subscription; every recipient must confirm the email subscription. Alarms remain active without notifications if SNS is disabled.

`enable_budget` creates a monthly AWS Budget filtered by the `Environment` cost allocation tag and emails at configurable actual-spend percentages. The budget is an alert only: it does not stop resources or cap spending. The environment tag filter is account-wide for that environment; in a shared account, use the distinct `Environment` value and review which resources carry it. Charges without an activated environment tag may not be represented in this filtered budget. Budget data is not immediate and must not replace cost review.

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

Floci continues to validate the local AWS-compatible configuration and the existing Nginx path. The Terraform monitoring module is instantiated only for `target=aws`; Floci does not validate real CloudWatch Agent delivery, custom metric ingestion, alarm evaluation, SNS confirmation/delivery, AWS Budgets, cost allocation activation, public IPv4 billing, or S3/KMS charges. Real AWS acceptance must test agent package/network prerequisites, emitted log streams/metrics, alarm transitions and actions, dashboard data, confirmed SNS subscriptions, budget notifications/tag filtering, and the read-only cleanup preview against the intended account. Keep no-NAT endpoint/mirror requirements explicit before enabling the agent.

### Floci apply failure and compatibility boundary

The reviewed dev Floci apply failed when the AWS provider called Auto Scaling `EnableMetricsCollection`; Floci returned `UnsupportedOperation`. Before that failure, Terraform completed the Flow Log replacement, created bootstrap/deployment log groups, and updated log retention, instance-profile tags, the observability policy, ALB security-group rules, launch template, and ALB log-bucket lifecycle. The ASG update began but did not complete. Replacement instance `i-f8eea5eca2fffb335` was later reported InService and ASG Healthy, while its ALB target was unhealthy, Hermes HTTP returned 503, localhost:8080 refused connections, and Nginx was absent. User data reported exit 141 without captured output. The operator's post-failure state backup was valid (serial 6, 40 resources); it and the prior recovery plan are preserved outside the repository. That recovery plan is superseded by the current code and must not be applied.

Compatibility is intentionally scoped by `floci_mode`: omit ASG group metrics because Floci does not implement `EnableMetricsCollection`, while real AWS continues to collect all configured group metrics. Floci's `DescribeFlowLogs` readback left `iam_role_arn` unset after accepting a create request with the role, so the plan proposed replacing the Flow Log repeatedly. Floci mode now omits only that argument; real AWS continues to configure the scoped CloudWatch delivery role. Do not use lifecycle `ignore_changes`. Confirm Floci flow-log API/readback stability and actual delivery if the emulator claims to support it; real AWS delivery remains an acceptance gate.

The observed exit 141 means a process received SIGPIPE. Git history confirms the earlier working Floci branch used `nginx -t` and direct `nginx` startup. Commit `052a8b5` introduced `set -E`, the `tee | logger -s /dev/console` redirection, and `systemctl`. A closed emulator console pipe propagating through the logging pipeline to a command such as `dnf` is the leading cause hypothesis; the no-output report prevents identifying the exact failing process. `systemctl` may also be unsupported in the container-backed emulator, but would normally fail with a different status. The repeated `curl`/`curl-minimal` conflict is not established as causal because it also occurred on a previously successful instance. The updated template uses `tee --output-error=warn-nopipe`, removes the logger pipeline, keeps `set -Eeuo pipefail`, logs the failing line and command, writes Nginx configuration atomically, starts or reloads Nginx without systemd, and requires a successful localhost HTTP check on the application port. Focused shell/bootstrap regression tests and Terraform validation passed locally; runtime success remains unverified.

The compute module configures rolling instance refresh for launch-template changes. The failed apply did not confirm a successful refresh start or completion. The observed ASG replacement does not prove support for AWS `StartInstanceRefresh`, refresh health gates, or release consistency. Current evidence showed the ASG instance healthy but its ALB target unhealthy, so application health is not established. The Floci user-data branch installs Nginx in the container-backed EC2 emulator; it does not exercise Docker, SSM, or AWS release bootstrap. Verify these emulator behaviors with non-mutating API/runtime checks before another approved Floci apply. Real AWS must separately verify IAM-backed Flow Log delivery, ASG metrics, rolling replacement, health, and consistent release references.
