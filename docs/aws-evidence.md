# Real AWS dev evidence — December 2026

The AWS development demonstration was completed in `ap-south-1` and torn down. [STATUS.md](STATUS.md) records the independently verified results and remaining limitations. Images are cropped and opaquely redacted copies of operator captures. The runtime response accurately shows unavailable optional instance and availability-zone fields. The ECR list includes two historical releases excluded from deployment; the two corrected releases passed the fixable-vulnerability gate in protected application CI. Actual spending is unverified because the IAM operator cannot access Billing.

## Infrastructure and access

| Screenshot | Evidence |
| --- | --- |
| [01a-state-properties.png](images/aws/01a-state-properties.png) | Versioned SSE-S3 state and project tags |
| [01b-state-permissions.png](images/aws/01b-state-permissions.png) | Public access blocking, TLS-only policy and bucket ownership |
| [02-plan.png](images/aws/02-plan.png) | Reviewed 47-addition dev plan summary |
| [03a-ecr-repository.png](images/aws/03a-ecr-repository.png) | Immutable private ECR repository |
| [03-ecr-verified-release-tags.png](images/aws/03-ecr-verified-release-tags.png) | Corrected and historical release tags |
| [04-vpc.png](images/aws/04-vpc.png) | Four-subnet network resource map |
| [05-asg.png](images/aws/05-asg.png) | Desired capacity one, Healthy and InService |
| [06-ec2-security.png](images/aws/06-ec2-security.png) | Private networking and required IMDSv2 |
| [07-security-groups.png](images/aws/07-security-groups.png) | Application ingress port 8080 from ALB group |
| [08-alb-targets.png](images/aws/08-alb-targets.png) | Healthy registered target |

## Application, delivery and operations

| Screenshot | Evidence |
| --- | --- |
| [09-app.png](images/aws/09-app.png) | Live application overview and health probes |
| [10a-version.png](images/aws/10a-version.png) | Initial immutable Release A |
| [10b-runtime.png](images/aws/10b-runtime.png) | Runtime response with explicitly unavailable placement fields |
| [11-ssm-ansible.png](images/aws/11-ssm-ansible.png) | Canonical SSM verification recap |
| [12-idempotency.png](images/aws/12-idempotency.png) | Repeat deployment with three reported changes and zero Terraform changes |
| [13-aws-cloudwatch.png](images/aws/13-aws-cloudwatch.png) | Native metrics dashboard |
| [14-alarm.png](images/aws/14-alarm.png) | Synthetic state transition from OK to ALARM to OK |
| [15a-release-B.png](images/aws/15a-release-B.png) | Promoted Release B |
| [15b-release-A-rollback.png](images/aws/15b-release-A-rollback.png) | Original Release A observed again |
| [16-instance-recovery.png](images/aws/16-instance-recovery.png) | Two successful instance refreshes |
| [17a-deploylab-ci-A.png](images/aws/17a-deploylab-ci-A.png) | Protected application CI and GHCR publication for A |
| [17b-deploylab-ci-B.png](images/aws/17b-deploylab-ci-B.png) | Protected application CI and GHCR publication for B |
| [18a-cleanup.png](images/aws/18a-cleanup.png) | 47 dev resources destroyed with empty state |
| [18b-final-cleanup.png](images/aws/18b-final-cleanup.png) | Final 67-resource cleanup audit |

App release CI and local operator-authorized AWS delivery were verified. The separate AWS OIDC workflow, production HA, zero-downtime behavior, automatic rollback, metric-triggered SNS delivery and billing acceptance remain outside this accepted demonstration. Original captures, state backups and raw receipts remain private.
