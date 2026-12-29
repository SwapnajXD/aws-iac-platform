# Architecture and engineering decisions

The platform separates infrastructure state, immutable application releases,
configuration and verification. Both the **Floci dev runtime** and the bounded **real AWS dev lifecycle** were
verified. The AWS demonstration has been torn down; see [AWS evidence](aws-evidence.md).

## Infrastructure model

```mermaid
flowchart TB
    Client[Application client] --> ALB[Public ALB model]
    subgraph VPC[VPC modeled through AWS-compatible APIs]
        subgraph Public[Public subnets]
            ALB
            NAT[NAT configuration]
        end
        subgraph Private[Private subnets]
            ASG[EC2 Auto Scaling Group]
            App[Immutable application release]
        end
        ALB -->|Application port and health checks| ASG
        ASG --> App
        ASG -. outbound egress model .-> NAT
    end
    TF[Terraform shared modules] --> VPC
    TF --> Backend[Separate versioned remote state]
    Backend --> Lock[DynamoDB-compatible locking in Floci]
```

The public/private labels are properties of the AWS model. The local emulator
does not prove Internet routing, real VPC isolation, IAM policy enforcement or
production availability. Dev runs one application member. Configuration exists
for dev, staging and prod, with distinct state keys; staging/prod are not runtime
accepted environments.

## Actual local execution

```mermaid
flowchart LR
    CI[GitHub-hosted credential-free CI] --> Controller[Trusted operator controller]
    Controller -->|Explicit Floci endpoint| Emulator
    Controller -->|Read-only verification| Ansible[Ansible Floci verifier]
    subgraph EmulatorHost[Local emulator host]
        Docker[Docker service]
        Tail[Tailscale readiness]
        Guard[Existing access guards]
        Supervisor[Systemd lifecycle supervisor]
        Emulator[Persistent Floci container]
        Storage[Persistent data and read-only image catalog]
        Guests[ASG-managed container-backed guests]
        Docker --> Supervisor
        Tail --> Supervisor
        Guard --> Supervisor
        Supervisor --> Emulator
        Emulator --> Storage
        Emulator --> Guests
    end
    Ansible -->|Authorized host inspection| Guests
    Observer[Private observer and Alloy] -->|Read-only collection| Guests
    Observer --> Prom[Prometheus]
    Observer --> Loki[Loki]
    Prom --> Grafana[Grafana dashboards and alerting]
    Loki --> Grafana
    Grafana --> Telegram[Telegram notifications]
```

The canonical AWS path instead uses EC2 hosts running Docker and Ansible roles
over SSM Session Manager. Floci's unprivileged guest startup adapter cannot run
that host configuration path; a separate Ansible role verifies the local runtime.
Host SSH is authorized only for emulator inspection. It is not guest SSH, an AWS
bastion or a change to the intended SSM-only access model.

## Delivery and ownership

1. The application repository produces immutable image/release metadata. Local
   Floci acceptance used qualified GHCR releases; the intended AWS handoff uses
   ECR and a checksummed Ansible artifact.
2. Credential-free hosted CI checks platform source. A trusted local controller
   binds reviewed source, qualified release, backend identity and private inputs
   to a saved Terraform plan.
3. The operator authorizes the exact plan SHA256. A durable maintenance lease and
   filesystem lock prevent overlapping controller runs. Terraform backend
   locking protects state writes.
4. The controller applies only the saved plan, verifies the numeric launch
   template, then allows ASG-managed replacement and checks actual ALB responses.
5. Ansible verifies image/release/instance identity, health, guest isolation and
   bounded sanitized logs. Final checksum/unlocked state and a zero-change plan
   precede maintenance release. Rollback selects the previous release through
   the same path; it is not failure-triggered automatic rollback.

## Decisions and tradeoffs

| Decision | Reason and boundary |
| --- | --- |
| EC2 ASG behind ALB | Demonstrates networking, instance lifecycle and configuration management; ECS is intentionally excluded |
| Shared modules, separate roots/keys | Reuse infrastructure while keeping environment state separate |
| Standard AWS provider | Exercises provider/API contracts locally; emulator behavior is not evidence of AWS equivalence |
| Immutable release references | Replacement instances and rollback use the same selected digest/commit, avoiding mutable tags |
| Terraform vs Ansible ownership | Terraform owns resources and desired release; Ansible owns host configuration on AWS and verifies the Floci runtime |
| Versioned remote backend | Supports history/recovery; Floci retains DynamoDB locking while AWS is designed for native S3 locking with Terraform >=1.10 |
| One lifecycle supervisor | Systemd owns Floci recovery, Docker restart stays `no`; bounded retries avoid competing restart loops |
| Readiness and preservation guards | Running is insufficient: verify actual health, identity, data/catalog, network and security configuration |
| Private observability | Collect useful metrics and allowlisted logs without exposing management endpoints or raw diagnostics |
| Local operator-authorized CD | Works with the available lab and repository setup; does not imply independent reviewer approval |
| Scoped ASG cleanup | Demonstrates teardown/redeployment without deleting backend/history, catalog, ALB, supervisor or shared services |

The complete [acceptance record](floci-acceptance.md) separates measured outcomes
from design intent. [STATUS.md](STATUS.md) lists deferred AWS, uptime and soak
claims; no blue/green or zero-downtime release is presented.
