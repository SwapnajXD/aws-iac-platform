# AWS Infrastructure Automation Platform

**A Terraform and Ansible delivery platform for containerized applications on an EC2 Auto Scaling Group behind an Application Load Balancer.** Built to make releases repeatable, rollback deliberate, and recovery measurable.

The end-to-end development lifecycle was validated with **Floci** and deployed temporarily on **real AWS in ap-south-1 (Mumbai)**. The AWS environment passed application verification, controlled promotion and rollback, monitoring and full teardown. All 67 demo Terraform resource instances were destroyed and independently audited for residual resources.

## What this project solves

Deploying a container is only part of operating an application. This project connects infrastructure ownership, immutable release identity, deployment verification, monitoring and recovery. Terraform owns the desired infrastructure and release; Ansible verifies the running application; a trusted controller applies reviewed saved plans and retains maintenance ownership until acceptance.

The application is built in the separate [DeployLab repository](https://github.com/SwapnajXD/DeployLab). This repository consumes its release metadata rather than rebuilding application images.

## Verified AWS dev results

| Capability | Real AWS result |
| --- | --- |
| Infrastructure | 47 dev resources, two public and two private subnets, public ALB, private EC2 ASG and one NAT gateway |
| State and identity | Native S3 locking, versioned encrypted private backend, required IMDSv2, SSM-only management |
| Application | All five ALB endpoints returned HTTP 200; canonical Ansible SSM verification passed with 16 successful tasks and zero failures |
| Repeat deployment | Terraform zero-change convergence; no application container recreation; Ansible reported three changes |
| Monitoring | Real CloudWatch logs, memory/disk metrics and ALB request data; 180 controlled GET requests returned HTTP 200; synthetic alarm OK → ALARM → OK |
| Release lifecycle | Two validated immutable ECR releases, successful A → B → A instance refreshes, each about 16 minutes including warm-up and retirement |
| Cleanup | 47 dev + 20 bootstrap resources destroyed; independent audit found zero remaining active project resources |

![VPC resource map with four subnets and NAT routing](docs/images/aws/04-vpc.png)

![DeployLab dashboard served from the verified AWS ALB](docs/images/aws/09-app.png)

![Native AWS CloudWatch operations dashboard](docs/images/aws/13-aws-cloudwatch.png)

![Final verified AWS cleanup audit](docs/images/aws/18b-final-cleanup.png)

[View the AWS screenshot evidence and acceptance boundaries](docs/aws-evidence.md).

## Verified Floci results

| Capability | Floci-validated result |
| --- | --- |
| Deployment and rollback | Automated **Release A → B → A**, using immutable image references and verified runtime identity |
| State safety | Preserved lineage, matching backend checksums, locking and final **zero-change Terraform convergence** |
| Observability | Prometheus metrics, Grafana dashboards, sanitized Loki logs and operator-confirmed Telegram firing/resolved notifications |
| Persistent infrastructure | Systemd supervision of the existing Floci container; Docker restart policy **`no`**; bounded retries and Docker/Tailscale readiness gates |
| Controlled recovery | Application recovered in **39.729 seconds** against a **300-second budget** |
| Lifecycle completion | Scoped application ASG cleanup/redeployment; backend/history and unrelated resources preserved; maintenance lease archived and released |

![Grafana overview showing ALB availability, demonstration throughput, 4xx and 5xx ratios, latency and target capacity](docs/images/portfolio/03-observability.png)

*Controlled demonstration workload through the existing Floci ALB: varying throughput and 4xx responses, zero 5xx in the displayed window, and one healthy target. Rate and latency panels use the existing five-minute queries.*

<details>
<summary>Supporting evidence: operational observability, notifications and recovery</summary>

![Grafana collector health, deployment state, cumulative log counters and sanitized application records](docs/images/portfolio/04-collector-and-logs.png)

*Collector and log view from the same demonstration. The cumulative evicted-batches counter is visible; this screenshot does not establish loss-free ingestion or long-term retention.*

![Redacted Telegram firing and resolved notifications from a synthetic end-to-end delivery test](docs/images/portfolio/05b-telegram-firing-resolved.png)

*Synthetic end-to-end Telegram delivery test, not an actual application failure. Firing/resolved states and timestamps are preserved; internal links, unique test identifiers and the avatar are redacted or cropped out.*

![Formatted retained supervisor acceptance summary showing uninterrupted adoption and a later controlled restart with 39.729-second application recovery](docs/images/portfolio/06-supervisor-recovery.png)

*Formatted summary derived from retained supervision acceptance receipts. Adoption was uninterrupted; the subsequent controlled restart recovered the application in **39.729s against 300s**. These are separate events, not a claim of zero-downtime restart.*

</details>

Results come from retained acceptance evidence, not assumptions based on a successful Terraform apply. See the [acceptance summary](docs/floci-acceptance.md) and [final project status](docs/STATUS.md).

## Architecture

```mermaid
flowchart LR
    CI[Protected application CI] --> ECR[Private ECR]
    Operator[Operator reviewed Terraform plan] --> AWS[AWS dev VPC]
    AWS --> ALB[Public ALB in two AZs]
    ALB --> ASG[Private EC2 Auto Scaling Group]
    ASG --> Docker[DeployLab Docker container]
    ECR --> Docker
    Operator --> SSM[SSM Session Manager and Ansible]
    SSM --> ASG
    ASG --> CW[CloudWatch logs and metrics]
    CW --> Dash[Dashboard and alarms]
    Operator --> State[Versioned S3 state and native lockfile]
```

### Local Floci validation architecture

```mermaid
flowchart LR
    TF[Terraform modules] --> API[Floci AWS-compatible APIs]
    API --> ALB[Modeled public ALB]
    API --> ASG[EC2 Auto Scaling Group]
    ALB --> ASG
    ASG --> App[Private application guests]
    App --> Metrics[Prometheus and Grafana]
    App --> Logs[Sanitized logs via Alloy to Loki]
    Metrics --> Alerts[Grafana alerting to Telegram]
    Systemd[Systemd supervisor] --> Floci[Persistent Floci Docker container]
    Floci -. provides .-> API
```

Floci models the AWS resources; its EC2 guests are backed by containers. The ALB/VPC/ASG diagram represents that modeled infrastructure, not an Internet-exposed AWS deployment. The verified AWS path uses private EC2 instances, Docker and Ansible over **SSM Session Manager** without SSH ingress or bastions. [Architecture and decisions →](docs/architecture.md)

## Delivery flow

```mermaid
flowchart LR
    CI[Credential-free GitHub CI] --> Source[Reviewed source and qualified release]
    Source --> Plan[Trusted local controller creates saved plan]
    Plan --> Review[Operator authorizes exact plan hash]
    Review --> Apply[Apply saved plan with locking]
    Apply --> Verify[Ansible and application verification]
    Verify --> Converge[State integrity and zero-change plan]
    Converge --> Release[Release maintenance ownership]
    Previous[Previous immutable release] -. same workflow for rollback .-> Plan
```

Hosted CI and local operator-authorized CD are accepted. **Independent reviewer approval and GitHub-executed Floci CD are not claimed.** Protected DeployLab CI published two validated GHCR releases; the operator copied the exact immutable images to ECR and used reviewed saved Terraform plans for AWS deployment. The separate AWS OIDC delivery workflows remain unverified.

![Formatted retained Floci deployment and rollback summary showing successful A-to-B and B-to-A transitions within the recovery budget](docs/images/portfolio/02-release-rollback.png)

*Formatted summary derived from retained Floci deployment/rollback acceptance receipts: A → B → A through the trusted local, operator-authorized controller, with five ALB endpoints accepted and zero final Terraform changes on each leg.*

## Technology and engineering decisions

| Area | Implementation |
| --- | --- |
| Infrastructure | Terraform, standard HashiCorp AWS provider, shared VPC/security/IAM/ALB/compute/monitoring modules; dev, staging and prod roots |
| Configuration | Ansible roles for base configuration, Docker and application deployment; separate read-only Floci verification |
| Release safety | Immutable image digest and source commit, qualified A/B releases, saved-plan SHA256 authorization, state freshness and maintenance ownership |
| State | Versioned S3-compatible backend and DynamoDB-compatible locking in Floci; native S3 locking verified on AWS |
| CI/CD | GitHub Actions checks and trusted local deployment controller; rollback through the same release path |
| Operations | AWS CloudWatch; local Prometheus, Grafana, Loki, Alloy, Telegram and [guarded systemd supervision](supervision/floci/) |

The ASG/ALB architecture is intentional; ECS and blue/green delivery are outside this project. Terraform owns resource changes, Ansible owns configuration/verification, and systemd is the sole Floci container lifecycle supervisor.

![Formatted retained Floci lifecycle acceptance summary showing Release A restored at state serial 14 with unrelated resources and supervision preserved](docs/images/portfolio/07-lifecycle-closure.png)

*Formatted summary derived from retained Floci lifecycle acceptance receipts. Release A was restored with state, unrelated resources and supervision preserved. The [final acceptance record](docs/floci-acceptance.md) also records zero-change convergence, state/history integrity, unlocked backend and archived/released maintenance ownership.*

## Explore or reproduce

Start with the [local setup and operations runbook](docs/runbook.md) or the [AWS demonstration runbook](docs/aws-demonstration.md). Select the intended target explicitly before initialization. Private endpoint/backend configuration, qualified release bundles and root-owned inventory profiles are operator inputs and are intentionally not shipped.

For a source-only review, inspect the configuration without contacting an account:

```bash
terraform fmt -check -recursive
# Backend-free initialization/validation procedure: docs/runbook.md
```

No deployment runs merely by cloning or opening a PR. The runbook covers setup, deployment, rollback, recovery and scoped cleanup; destructive commands require a fresh reviewed maintenance window. Historical accepted execution kits must not be replayed.

## Repository guide

- [Terraform modules](modules/) and [environment roots](environments/): reusable infrastructure and environment-specific inputs.
- [Ansible automation](ansible/README.md): roles, bootstrap artifacts, SSM design and Floci verification boundary.
- [CI/CD](docs/ci-cd.md) and [local deployment controller](docs/floci-private-cicd.md): release/plan contracts and authorization.
- [Observability](docs/floci-observability.md): collector, dashboards, log handling and alert acceptance.
- [Supervisor source](supervision/floci/): accepted implementation with synthetic examples.
- [Portfolio material](docs/portfolio.md): GitHub/LinkedIn/resume copy and demonstration evidence.
- [Screenshot collection guide](docs/screenshots.md): existing views/receipts, redaction and README placement.
- [Status](docs/STATUS.md), [acceptance](docs/floci-acceptance.md) and [publication review](docs/publication-review.md): final results and their limits.

## Validation boundaries

The bounded **Floci dev** and **real AWS dev** lifecycles are accepted. Staging/prod, independent AWS OIDC delivery, container credential-isolation testing, metric-triggered SNS notification delivery and actual credit-adjusted spending remain unverified. CI pins Terraform 1.10.5; final local lifecycle acceptance used 1.15.9. The AWS provider is locked at 5.100.0 under `~> 5.0`.

Floci releases had measurable interruption. AWS refresh durations include warm-up and retirement; application outage duration was not measured. Automatic application rollback/self-healing and host reboot acceptance are not established by the controlled restart. A separate historical catalog-maintenance window exceeded its recovery budget; long-term retention/resource soak and startup/controller telemetry remain deferred limitations. See [status](docs/STATUS.md) for the precise boundary.

Credentials, real inventory, private profiles, state, plans, backups and diagnostic evidence are excluded from publication. The demonstration environment has been fully removed. The final billing audit remains unavailable to the IAM operator identity.
