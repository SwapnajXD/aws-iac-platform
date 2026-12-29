# Short-lived real AWS demonstration

The agreed Floci scope is already accepted. This is a separate dev-only AWS acceptance window in `ap-south-1`. The operator executes every approved Terraform apply and destroy. Keep the existing Floci backend and existing unrelated AWS resources intact. The 2026-12-29 AWS dev exercise passed its bounded lifecycle and residual cleanup audit. Its state backend was intentionally removed; this is a future execution runbook. See [AWS evidence](aws-evidence.md).

## Before the window

- Confirm the AWS account via `aws sts get-caller-identity --profile default --region ap-south-1`, using the approved short-lived identity. Record the initial inventory privately, including existing resources belonging to other projects. Confirm the Free Tier/credits status in Billing and the estimated total cost in AWS Pricing Calculator. Agree an out-of-pocket budget and a deadline for cleanup. Create a billing alert and confirm delivery before deployment. Alerts may be delayed.
- Estimate a single `t3.micro`, encrypted 8 GiB gp3 root volume, one NAT gateway, one internet-facing ALB, public IPv4 addresses, NAT/ALB traffic, CloudWatch custom metrics/logs/alarms, S3 and ECR for the full test and cleanup window, including possible overlapping replacement instances. Review [AWS pricing](https://aws.amazon.com/pricing/) and actual account credits. The TTL tag records the cleanup date and does not delete anything automatically.
- Confirm the controller has Terraform, AWS CLI, Session Manager plugin, pinned Ansible dependencies and Galaxy collections, Docker for publishing the separately validated DeployLab image, and an available browser for screenshots. Establish the two approved immutable DeployLab releases (A and B) before creating the application stack. The AWS GitHub OIDC workflow is a separate external prerequisite with reviewed scoped roles and protected environment settings; see [CI/CD](ci-cd.md). The operator-controlled local AWS path can verify the runtime without that external workflow, and must be reported as such.
- Prepare a private, fresh working directory with a reviewed commit and isolated `TF_DATA_DIR` values. Explicitly select real AWS, set `AWS_PROFILE=default`, `AWS_REGION=ap-south-1`, `AWS_DEFAULT_REGION=ap-south-1`, and clear any Floci credentials or endpoint overrides. Verify the selected account again. If the default CLI authentication uses the newer AWS console login flow, use a private credential-process profile that invokes `aws configure export-credentials --profile default --format process` against the original CLI configuration. Select that profile for Terraform and Ansible, verify the account with both the CLI and pinned boto3, and keep the configuration private. Keep local bootstrap state, backend configuration, saved plans, manifests, outputs and raw evidence private.

## Illustrative four-hour cost review

On 2026-12-28 the AWS Price List API returned these Mumbai on-demand rates:
Linux t3.micro $0.0112/hour, NAT $0.056/hour and $0.056/GB processed,
ALB $0.0239/hour and $0.008/LCU-hour, public IPv4 $0.005/address-hour,
and gp3 storage $0.0912/GB-month. With one instance, 8 GiB gp3, one NAT,
one ALB, three public IPv4 addresses and one LCU, the approximate base is
$0.115/hour, or $0.46 for four hours. Four GB of NAT-processed traffic adds
$0.224. Replacement overlap, additional public addresses, traffic, CloudWatch,
S3, ECR, taxes and any partial-hour rounding are additional. This is an
illustrative USD subtotal before credits, not the approved maximum cost or
an all-inclusive estimate. Verify credit eligibility in Billing and agree the
complete budget before any resource creation. [AWS Pricing Calculator](https://calculator.aws/).

## Deployment sequence

1. Initialize `bootstrap/aws` with a fresh local data directory and local state. Supply `expected_account_id` and `ttl` in a private variable file. Review a saved bootstrap plan, then the operator applies that exact plan. Record secure S3 settings and ECR repository configuration. The original Floci root is never used for this step.
2. Prepare the separate DeployLab image using its documented build/test/scan/publish contract. Publish A and B into the new dedicated ECR repository and retain the full source commit and matching digest for each. Publish the pinned Ansible package using `scripts/package-ansible-artifact.sh` and its verified SHA-256, into the dedicated artifact bucket. Confirm the object key and checksum independently. Use the manifest schema and validation script for both releases. The publishing identity must have only the required registry and artifact permissions. Do not introduce static AWS keys.
3. Copy `environments/dev/backend.aws.hcl.example` to a private file and supply the new state bucket. Independently confirm native locking and absence of Floci overrides. Initialize the dev root using a fresh data directory and `-reconfigure -backend-config=<private AWS backend file>`. Never use state migration. Copy `environments/dev/aws-demo.tfvars.json.example` into a private JSON input file and set the approved TTL. Review optional monitoring flags and budget against the estimate. Use `scripts/render-release-tfvars.py` with the validated release A manifest and `ANSIBLE_ARTIFACT_BUCKET` to generate the full dev AWS input file. Always pass that explicit var file during real AWS operations to override the tracked Floci defaults.
4. Review a saved dev plan for the correct account, region, resources, replacement counts and costs. Operator applies the approved plan. Wait for the ASG instance to be SSM online and the ALB target healthy. Run the canonical Ansible deployment and verification playbooks with the same release/env/monitoring arguments as the AWS workflow, using the dedicated SSM transfer bucket. Repeat deployment for idempotency and check Terraform convergence. Verify five ALB endpoints, exact release and runtime identities, private instance address, restricted security groups, required IMDSv2 and encrypted volume. Verify the container cannot access instance credentials. Capture baseline evidence.
5. Perform the approved A → B → A immutable release change and rollback using separate reviewed plans. Record exact release/runtime identities and recovery durations. Verify controlled disposable-instance replacement, including automatic bootstrap, SSM and ALB recovery. Test failure detection and CloudWatch metrics, logs and alarm recovery, including SNS delivery if enabled and confirmed. Never claim production HA from this single-instance exercise. Stop and initiate cleanup at the agreed deadline, including if validation fails.

## Screenshot checklist

Save private originals under ignored `ss/aws/`. Capture cropped, redacted copies for the portfolio. Hide account IDs, ARN/account substrings, console identity, IP addresses, resource IDs, ALB hostname, tokens, raw state, secrets and unrelated project data, while preserving timestamps, statuses and sanitized release hashes. Capture only views that demonstrate successful acceptance; document failures separately. Do not delay cleanup for optional screenshots.

| File | Screen / evidence | Capture when |
| --- | --- | --- |
| 01-state-security.png | S3 state bucket Properties/Permissions showing versioning, encryption and public-access block, plus TLS-only policy excerpt | After bootstrap |
| 02-plan.png | Sanitized Terraform plan action counts and reviewed commit | Before dev deployment |
| 03-ecr.png | ECR image list with immutable A/B release tags and scan status | After publication |
| 04-vpc.png | VPC resource map showing two public and two private subnets, NAT and internet gateway | Baseline |
| 05-asg.png | EC2 Auto Scaling group, desired capacity and InService/Healthy membership | Baseline |
| 06-ec2-security.png | EC2 networking and security details, private IP only, IMDSv2 required and encrypted root volume (crop identifiers) | Baseline |
| 07-security-groups.png | ALB and app ingress rules, app port from ALB security group | Baseline |
| 08-alb-targets.png | Public ALB listener, target group and Healthy target | Baseline |
| 09-app.png | DeployLab browser overview through the ALB | Baseline |
| 10-release-runtime.png | Sanitized `/version` and `/api/runtime` response; five endpoint status summary | Baseline |
| 11-ssm-ansible.png | SSM managed-node Online status and canonical Ansible verification recap | Baseline |
| 12-idempotency.png | Second Ansible deployment recap and zero-change Terraform plan | Baseline |
| 13-aws-cloudwatch.png | CloudWatch dashboard with ALB/ASG/EC2 metrics and app log events | After traffic |
| 14-alarm.png | Controlled alarm change and recovery, SNS notification if configured | During test |
| 15-release-rollback.png | Timestamped A → B → A release changes, ALB health verification and durations | After rollback |
| 16-instance-recovery.png | Replacement instance/target health and recovery measurement | After recovery |
| 17-ci-cd.png | Successful protected AWS build/publication and plan/deploy run, if actual OIDC path accepted | After workflow |
| 18-cleanup.png | Sanitized destroy summary and project-specific resource inventory showing zero residual infrastructure | After cleanup |
| 19-billing.png | Billing/Cost Explorer showing project-related charges/credits after billing records update | After cleanup |

## Cleanup and acceptance

- Review a saved teardown plan for the dev environment using its exact AWS backend, state, identity and release inputs. Operator applies the reviewed teardown plan. Check remote state is empty and its lock has cleared. Preserve encrypted private state/version backups and evidence outside AWS before removing bootstrap storage.
- Independently inventory project-owned EC2/ASG/launch templates, EBS volumes/snapshots, ALB and target groups, NAT gateways, Elastic IPs, VPC/subnets/security groups/endpoints/network interfaces, IAM roles/profiles, CloudWatch logs/alarms/dashboards, SNS topics, budgets, S3 buckets and ECR images/repository. Include untaggable dependencies and resources that were created outside Terraform. Compare against the starting inventory. Wait for asynchronous deletion and retry failed cleanup within the maintenance window. The tag-only cleanup preview is supplementary evidence, because some resources may not be discoverable by tags.
- After the application environment is empty, separately review all dedicated bootstrap ECR images and S3 objects, versions, delete markers and incomplete multipart uploads. Operator empties only the dedicated demo stores, then reviews and executes bootstrap teardown. The root intentionally refuses forced bucket/repository deletion. Remove any separately created demo OIDC roles, plan/transfer storage, KMS keys or budget only if ownership and dependencies have been reviewed. Preserve unrelated account resources. Check all demo resources again, and retain only private local backups/evidence.
- Recheck Billing/Cost Explorer once usage records have updated. Confirm no continuing usage attributable to this project. Record actual net charges and credit coverage if available. Deletion ends future resource usage charges but cannot reverse charges already incurred.
