# Network architecture

The reusable VPC and security modules model the same intended network for Floci and AWS. Floci API acceptance is emulator behavior and does not prove that routes, NAT, flow logs, or security group semantics match real AWS. AWS behavior, costs, and connectivity require later approved runtime verification.

## Environment configuration

| Environment | VPC CIDR | Public subnets | Private subnets | NAT strategy | Flow logs |
|---|---|---|---|---|---|
| Dev | `10.20.0.0/16` | `10.20.0.0/24`, `10.20.1.0/24` | `10.20.10.0/24`, `10.20.11.0/24` | Single shared NAT | Enabled by default; configurable |
| Staging | `10.21.0.0/16` | `10.21.0.0/24`, `10.21.1.0/24` | `10.21.10.0/24`, `10.21.11.0/24` | Single shared NAT | Enabled by default; configurable |
| Prod | `10.22.0.0/16` | `10.22.0.0/24`, `10.22.1.0/24` | `10.22.10.0/24`, `10.22.11.0/24` | Per-AZ NAT | Enabled by default; configurable |

The module selects the first two available AZs by default, or accepts an explicit list of at least two unique AZ names. Supply one public and one private CIDR per selected AZ. CIDRs must be valid IPv4 ranges, contained in the VPC, and pairwise non-overlapping. No live AWS allocation or route check is implied by these static checks.

## Traffic paths and security boundaries

```mermaid
flowchart TB
  Client[Allowed ALB client CIDRs] -->|HTTP 80; HTTPS 443 only with certificate| ALB[Public ALB in public subnets]
  subgraph VPC[Environment VPC]
    ALB -->|Application port| App[Private EC2 instances]
    Public[Public subnet route table] -->|0.0.0.0/0| IGW[Internet Gateway]
    App --> PrivateRT[Private route table]
    PrivateRT -->|None: no default route| None[No external access]
    PrivateRT -->|Single: shared NAT| NAT1[NAT gateway in public subnet A]
    PrivateRT -->|Per-AZ: matching NAT| NATN[NAT gateway in each public AZ]
    NAT1 --> IGW
    NATN --> IGW
  end
```

The ALB is the only public application entry point. Its security group accepts the configured client CIDRs on HTTP and adds HTTPS only when a certificate ARN configures the HTTPS listener. The application group accepts the app port only from the ALB group. There is no SSH ingress or public IP assignment for application instances. App egress CIDRs are configurable; the default remains `0.0.0.0/0` to preserve external package, registry, and application dependency access through NAT.

## NAT and cost tradeoffs

- `none`: private subnets have no internet default route. Package installation, pulling from public/ECR endpoints, and external application dependencies will fail unless the required private service endpoints and package sources are separately provided. This repository does not currently configure those endpoints.
- `single`: one NAT and EIP serve all private AZs. It lowers fixed NAT cost but creates a single-AZ egress dependency and can incur cross-AZ data charges.
- `per_az`: a NAT and EIP in each AZ serve that AZ's private subnet. This improves egress availability and avoids cross-AZ NAT paths at higher hourly and data processing cost.

NAT gateways, public IPv4 addresses on ALB/NAT resources, ALB hourly/LCU usage, EC2 uptime, encrypted gp3 volumes/snapshots, flow-log ingestion/storage, CloudWatch application logging/custom metrics/alarms, KMS requests, and artifact storage can incur AWS charges. Dev and staging default to single NAT; prod defaults to per-AZ NAT. Flow logs can be disabled with `enable_flow_logs = false`; disabling them removes log delivery and must not be treated as equivalent observability. CloudWatch Agent logs, host metrics, detailed EC2 monitoring, alarms, dashboard, SNS, and Budgets are explicit opt-ins. See [operations and cost controls](operations.md) for environment retention, budget/tag activation, and cleanup preview. Confirm current regional prices and obtain budget approval before any deployment.

## Compatibility and migration risks

Floci is used for local API validation only. Availability-zone discovery, NAT gateway behavior, flow-log delivery/IAM, public reachability, and client CIDR enforcement have not been verified against real AWS. Do not infer production connectivity from a successful Floci plan or apply.

Existing public/private subnet Terraform keys `public_a`, `public_b`, `private_a`, and `private_b` are retained for the default two-AZ layout. Changing CIDRs or AZ placement can replace subnets and force replacement/reconfiguration of dependent instances, ALB attachments, and routes. Switching NAT strategy may add/remove NAT gateways, EIPs, private route tables, and route associations; `none` removes outbound paths. Flow-log resources were previously singleton addresses; module `moved` blocks map them to index zero when enabled. Turning logs off deletes those resources. Review a plan and preserve state backups before any eventual apply; none was run for this milestone.
