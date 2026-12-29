# AWS Infrastructure as Code & Deployment Automation

## 1. Project mandate
Priority: VERY HIGH. Build a reusable, auditable AWS infrastructure system that provisions networking, compute, load balancing, IAM and monitoring; configures hosts and deploys a containerized application; supports controlled changes, recovery and teardown. Focus on infrastructure lifecycle and operations, not Cloud Sentinel-style security scanning as a product.

## 2. Instructions for Codex
This is a target specification, not an assertion of existing progress. Inspect current repository tree, README, Git status, Terraform modules/state configuration, Ansible, workflows and application deployment. Report a gap matrix (complete / partial / missing / unverified, evidence path, next action). Preserve existing code and uncommitted changes; adapt the proposed structure. Identify architectural conflicts before changes. Wait for approval of the first milestone. Implement incrementally with targeted validation; full checks at integration boundaries. Never apply Terraform, provision billable resources, destroy resources, alter IAM trust or push commits without explicit authorization. Do not print secrets, state contents or credentials. Keep docs/STATUS.md updated with verified evidence and next action. Never invent deployment results.

## 3. Architecture decisions
Default implementation: EC2 + Docker + Ansible + public ALB, with private application instances across two availability zones for the production-style environment. This makes Ansible meaningful. ECS is an optional alternative, not a parallel mandatory implementation; ECS tasks do not need host configuration with Ansible on Fargate. Choose one AWS region based on operator preference, service availability and cost; parameterize it. Development may use one instance and a cost-conscious network, with tradeoffs documented. No always-on NAT/ALB resources without cost approval. This project does not require Kubernetes.

Floci is the local AWS development and validation environment. Real AWS is the final deployment and verification target. Use separate backend configurations and explicitly select the intended target. Floci state uses DynamoDB-compatible locking; real AWS environments use S3 native state locking (`use_lockfile = true`) with Terraform >= 1.10. Both require versioning, encryption, public access blocking, TLS-only access, and narrowly scoped access. Floci provider endpoints must never appear in real AWS configuration. EC2, Docker, Ansible, and ALB remain primary; defer blue/green until the standard deployment lifecycle is verified.

```mermaid
flowchart TD
  U[Client] --> L[Public ALB in two AZs]
  L --> A[Private EC2 Docker app AZ A]
  L --> B[Private EC2 Docker app AZ B]
  A --> R[ECR or approved registry]
  B --> R
  A --> C[CloudWatch]
  B --> C
  G[GitHub Actions OIDC] --> T[Terraform plan/apply]
  T --> S[S3 state and lockfile]
  T --> L
  G --> M[Ansible via approved management path]
  M --> A
  M --> B
```

## 4. Proposed repository layout
```text
bootstrap/state/            # separately managed S3 backend
modules/network/            # VPC, subnets, routes, gateways
modules/security/           # security groups and IAM roles
modules/compute/            # EC2, launch template or ASG
modules/load-balancer/      # ALB, target group, listeners
modules/registry/           # ECR if chosen
modules/observability/      # logs, alarms, dashboard, SNS
modules/endpoints/          # optional VPC endpoints
environments/dev/           # root module, backend, tfvars example
environments/prod/
ansible/inventory/          # dynamic inventory config
ansible/roles/              # base, docker, app, cloudwatch
ansible/playbooks/          # configure, deploy, rollback
app/                        # reference service and tests
.github/workflows/          # CI, plan, apply, deploy, destroy
scripts/                    # smoke tests, cost and cleanup checks
docs/                       # architecture, ADRs, runbooks, STATUS
```

## 5. AWS prerequisites and identity
Use a sandbox account or approved account boundary; verify caller identity, region, quotas and existing resources before deployment. Root MFA, no root access keys. Local authentication via AWS CLI SSO/profile or short-lived credentials. GitHub Actions uses OIDC federation, not long-lived AWS keys. Restrict trust by repository and branch or GitHub environment subject, audience sts.amazonaws.com. Separate plan/apply/deploy roles where practical; grant only required actions and resources, including scoped iam:PassRole. Protect production environment and require review. EC2 instance profile for registry pulls, CloudWatch and SSM only as required; require IMDSv2, encrypted EBS and no public SSH by default. Use tags Project, Environment, Owner and ManagedBy; avoid personal sensitive values. Document permissions and any unavoidable wildcard actions.

## 6. Terraform standards and state
Pin Terraform and AWS provider compatible versions; commit .terraform.lock.hcl; use typed variables, validation, locals, outputs, consistent names/tags and module READMEs. Separate root modules and state keys for dev/staging/prod; avoid relying on workspace names as security boundaries. Use S3 backend with encryption, versioning, public access block, TLS-only bucket policy and narrowly scoped IAM. Bootstrap bucket separately; migrate state deliberately with backup and explicit approval. Floci uses DynamoDB locking for compatibility; real AWS uses S3 native locking (`use_lockfile = true`) with Terraform >= 1.10 and required lockfile object permissions. Never commit state, plan binaries, real tfvars or credentials. Treat state and saved plans as sensitive even when outputs are marked sensitive. Restrict state access and CI artifacts. Document lock recovery (force-unlock only after confirming no active operation), state recovery and import procedures. Do not hand-edit state. Use moved blocks for safe refactors. Avoid provisioners for host configuration; use Ansible.

## 7. Networking module
- Parameterized non-overlapping VPC CIDR (example 10.20.0.0/16), DNS support/hostnames enabled. Two AZs, public and private subnets (example public 10.20.0.0/24, 10.20.1.0/24; private 10.20.10.0/24, 10.20.11.0/24). Validate CIDRs and AZ availability.
- Internet Gateway and public route table default route to IGW; private route tables use NAT or selected VPC endpoints as needed. Public ALB subnets across two AZs with adequate IP capacity. Private instances have no public IP in production-style configuration.
- NAT Gateway per AZ for resilient egress when justified; single NAT for dev only with documented failure/cross-AZ tradeoffs. NAT incurs hourly and data costs. Endpoint-only design requires all needed service endpoints (ECR API/DKR, S3 gateway, SSM/ssmmessages, CloudWatch Logs as applicable) and a solution for OS/package downloads. Interface endpoints also cost money. Do not assume private instances can access public registries or package mirrors without egress.
- ALB security group permits approved HTTP/HTTPS clients; app security group permits app port only from ALB SG. Management via SSM or explicitly approved private access path. Restrict egress to practical dependencies; document exceptions. Avoid public app port and SSH ingress. Default NACLs unless specific requirement; document stateless behavior if customized. Optional VPC Flow Logs with retention and cost consideration.
- Outputs: VPC ID, subnet IDs, security group IDs, route strategy. Diagram CIDRs, AZs, route tables and traffic paths. Validate route associations and reachability.

## 8. Compute, registry and load balancer
Use pinned or approved Amazon Linux/Ubuntu AMI selection, configurable instance type and encrypted gp3 root volume. Use launch template and optionally ASG with desired/min/max capacity; if ASG used, replacement instances must receive configuration automatically via baked AMI, SSM automation or approved bootstrap, not depend on manual Ansible runs. Initial simple implementation can use explicitly managed EC2 instances and document replacement workflow. Require IMDSv2, instance role, tags and no secrets in user data. Dev one instance; production-style two instances across AZs, subject to budget.

ECR: private repository, immutable tags where appropriate, encryption, lifecycle policy retaining rollback images, least-privilege push/pull. Alternatively existing registry with secure auth and network path. Build once, deploy exact digest. Use app `/healthz`, `/readyz`, `/version`, structured stdout logs and graceful shutdown. Non-root Docker image, pinned base, tests, Trivy scan and documented severity gate. Docker Compose or systemd-managed container lifecycle with restart policy; avoid exposing app port beyond ALB access.

ALB: internet-facing in two public subnets, target group with correct protocol/port, readiness health path, thresholds and deregistration delay. HTTPS with ACM certificate and validated domain when available; redirect HTTP to HTTPS. If no domain, temporary HTTP demo only with no sensitive traffic and explicit limitation. ALB access logs optional with secure S3 policy and lifecycle. Outputs ALB DNS and target group ARN. Verify target health and endpoint response. Do not claim HA from a single instance.

## 9. Ansible configuration and deployment
Pin ansible-core and collection dependencies. Use dynamic AWS inventory filtered by project/environment tags; verify target list before running. Use SSM connection plugin with documented prerequisites (SSM agent, IAM, connectivity, controller plugin and any required secure transfer bucket) or approved private SSH path. No broad inbound SSH. Roles: base OS packages/time sync, Docker installation, application configuration, CloudWatch agent if required. Use idempotent modules, handlers and privilege escalation only where necessary. Check mode where supported; second run should have no unexpected changes. Store sensitive values in SSM Parameter Store/Secrets Manager or Ansible Vault with keys outside Git; never output secret tasks (`no_log`). Use instance role for runtime retrieval where practical.

Deployment playbook: validate image digest, authenticate to registry with short-lived credentials, pull image, retain prior digest, render configuration, start/restart service, wait for local readiness and ALB target health, verify `/version`. For multiple hosts use serial rollout and maintain at least one healthy target; explicitly drain/deregister and re-register when needed, abort on failure. Restore prior digest on failed health check, verify and report. Single-host deployment may have downtime. Document how new/replaced instances receive the desired release. Keep infrastructure changes and application releases independently runnable.

## 10. GitHub Actions workflows
PR: terraform fmt -check -recursive, init -backend=false where suitable, validate each changed root, TFLint, IaC scan (Trivy config or Checkov), Ansible lint/syntax, app tests. No cloud credentials for untrusted forks. Pin actions to reviewed SHAs; least privilege and path filters.

Plan: authenticated trusted workflow using OIDC; select environment explicitly; initialize correct backend; terraform plan -out; publish sanitized summary (add/change/destroy), retain sensitive plan only with restricted access and short retention. Handle detailed exit code correctly (0 no changes, 2 changes, 1 error). Highlight replacements/deletions. No apply on PR. Serialize per environment to avoid concurrent state changes.

Apply: protected environment approval, same commit, environment, Terraform/provider versions and reviewed plan artifact; verify artifact integrity and reject stale plan. Apply exact saved plan, not an unrelated newly generated plan. If plan is stale, regenerate and reapprove. Record run ID and outputs without secrets. Avoid automatic cancellation of in-progress apply. Document GitHub plan limitations and manual approval fallback.

App release: tests, image build, Trivy scan gate, publish digest to ECR; deploy workflow takes environment and digest, uses scoped role and Ansible, runs smoke tests. Promote same digest to prod after review. Failed scan/test must not deploy. Destroy workflow: manual dispatch only, explicit environment and confirmation, reviewed destroy plan, protected approval, no automatic production destroy. Never destroy state bootstrap as part of application environment teardown.

## 11. Monitoring and security
CloudWatch log groups with configurable retention and encryption where required; collect app/container logs via supported Docker logging driver or agent, avoid duplicate ingestion. EC2 CPU, status checks, memory/disk via agent, ALB healthy host count, target 5xx, response time and request count. Define alarms with meaningful periods, thresholds and missing-data behavior; SNS notifications to verified receiver, confirm subscription and test. Dashboard per environment. Distinguish ALB 5xx from target 5xx. Add billing budget notifications (not hard spending caps); monitor NAT, ALB, EC2, EBS, ECR, endpoints and log ingestion. Optional CloudTrail audit configuration only if not already centrally managed. IAM least privilege, encryption, secret rotation, no public state bucket, dependency/image/IaC scanning. Document security exceptions and remediation. Do not build a separate security-scanning product.

## 12. Cost controls and cleanup
Before apply estimate region-specific hourly/monthly costs using current pricing and expected runtime; obtain budget approval. No assumption of free-tier eligibility. Prefer short-lived demonstration environments; stop/terminate resources as appropriate (stopping EC2 does not stop ALB/NAT/EBS charges). Tag all supported resources. Provide manual cleanup workflow and optional opt-in scheduled cleanup for explicitly tagged disposable dev resources only, with dry run, allowlist and approval policy. Never delete arbitrary account resources. After destroy verify no project-owned EC2, ALB, NAT, EIP, EBS, endpoints or unexpected log groups remain; retained ECR/state/log resources must be documented with cost implications. State bucket lifecycle separate; preserve state backups. Record actual spend if available, not invented savings.

## 13. Testing and demonstrations
| Scenario | Required evidence |
|---|---|
| Fresh provision | Approved plan/apply, VPC/subnets/routes, EC2 and ALB healthy |
| Idempotency | Second Terraform plan no unexpected changes; second Ansible run no unexpected changes |
| Application release | CI scan passes, registry digest, endpoint reports matching revision |
| Controlled change | PR plan summary, approval, exact plan apply, expected resource changes |
| Security | App not directly public, SSM access works, scoped IAM and encrypted storage verified |
| Failed deployment | Bad digest or failing readiness in dev; failure detected, prior version restored |
| Instance recovery | Approved disposable instance replacement, configuration restored and ALB healthy |
| Monitoring | Real logs/metrics and controlled alarm delivery/recovery |
| Environment isolation | Separate state keys, resource names and deployment controls |
| Teardown/recreate | Approved destroy, residual-resource audit, recreate and smoke test |

Run local fmt/validate/lint/tests before cloud work; use Terraform test with mocks where appropriate, not as substitute for real integration. Record timestamps, commit, run IDs, sanitized outputs and actual recovery/deployment times. Test failures only in dev. Diagnose ALB target health, security groups, routes, SSM connectivity, Docker logs, CloudWatch and Terraform drift. Never claim zero downtime without measurement.

## 14. Milestones and acceptance criteria
0. Audit current implementation; agree architecture, region, budget and next milestone.
1. Bootstrap identity/state: secure S3 backend, locking, OIDC and separate environment roots; validate without unauthorized apply.
2. Network: reusable VPC module, two AZs, routing/security, documented cost strategy; approved live verification.
3. Compute/ALB: healthy target(s), IAM/SSM, secure volumes and endpoint.
4. Ansible/app: idempotent configuration, immutable image deployment and health/version verification.
5. CI/CD: PR checks, approved plan/apply, image release and controlled deployment; no long-lived keys.
6. Operations: real logs/metrics/alarms, cost visibility, rollback and cleanup runbooks.
7. Demonstration: verified provision/change/failure/recovery/teardown/recreate evidence.
8. Optional advanced: ASG automatic bootstrap, blue/green via separate target groups and controlled listener switch, automated health-based rollback, additional environments, cost estimation in PRs. Implement only after core works. Blue/green must account for duplicate capacity costs and data compatibility.

### Milestone checklist — 2026-12-16 closeout

This checklist tracks the bounded Floci submilestone without closing the full definition of done or substituting emulator results for real AWS acceptance. Details: [status](docs/STATUS.md) and [sanitized acceptance](docs/floci-acceptance.md).

- [x] Milestones 0–3 local implementation/validation and persistent Floci infrastructure/ASG/ALB acceptance.
- [x] Milestone 4 immutable native Floci guest deployment and real application release/runtime identity through the ALB; canonical AWS Ansible/SSM execution is a separate open gate.
- [x] Milestone 7 persistent infrastructure, reviewed A → B → original A deployment/rollback and strict Terraform convergence submilestone. Both application transitions passed the 300-second recovery budget.
- [x] Milestone 4 Floci controller-only read-only verification accepted; this does not prove guest configuration idempotence.
- [ ] Mandatory real AWS host configuration/SSM/Docker runtime and second-run idempotence acceptance.
- [ ] Milestone 5 trusted private Floci CI/CD runtime, current-source hosted checks, external protected-environment/OIDC/publication acceptance.
- [ ] Milestone 6 runtime log/monitoring/failure detection and catalog-maintenance budget remediation: measured 457.1s against 300s, a breach.
- [ ] Milestone 7 remaining failed-deployment/recovery, fresh/disposable lifecycle and separately authorized cleanup/teardown/recreate evidence.
- [ ] Mandatory final real AWS deployment, state/IAM/identity/SSM/ECR/observability/cost/recovery acceptance once account access is available.
- [ ] Milestone 8 advanced blue/green, HA and automatic rollback: deferred, not implied by successful standard ASG release replacement.

## 15. Documentation and definition of done
README with objective, architecture, prerequisites, setup order, workflows, deployment and teardown. Include architecture/network diagrams, module inputs/outputs, environment matrix, IAM trust/permissions, state bootstrap and recovery, cost estimates with date/region, ADRs, troubleshooting, incident/rollback and cleanup runbooks, evidence directory and limitations. Provide example tfvars and inventory without secrets. Reproducible from clean checkout with documented external prerequisites; actual infrastructure and app verified; repeatable changes; no unexpected drift; alerts tested; cleanup verified; no credentials tracked. Final positioning: AWS Infrastructure as Code & Deployment Automation.

### Floci controller verification acceptance (2026-12-16)

- [x] Controller-only Ansible read-only ASG/AMI/immutable release/target-health and five-endpoint actual ALB verification; bounded host-sanitized logs and machine-readable failure results. One live run: changed=0, failed=0.
- [x] Wire all 11 mocked suspension-control tests into credential-free PR CI; focused local tests passed. Hosted execution pending.
- [ ] Canonical real AWS SSM/bootstrap/configuration idempotence, durable logs/alerts and private trusted deployment CI remain separate acceptance gates.

- [x] Implement minimal trusted private Floci plan/approval/exact apply/verification automation and offline failure guards (2026-12-16).
- [ ] Accept that automation live after exact reviewed-source hosted CI, Artemis private registry and explicit local operator plan-hash authorization; existing manual A → B → A evidence is not a workflow runtime result.


### Real AWS dev closeout — 2026-12-29

- [x] Real AWS dev state with native S3 locking, private EC2 ASG, public ALB, ECR and canonical SSM/Ansible deployment and verification.
- [x] Zero-change Terraform convergence and repeat Ansible deployment without forced container recreation (three other tasks reported changes).
- [x] Native CloudWatch logs/metrics, 180 successful demonstration requests and synthetic alarm-state transitions.
- [x] Immutable application promotion and rollback with two successful ASG instance refreshes.
- [x] Operator-approved teardown of 47 dev and 20 bootstrap resources; independent residual-resource audit passed.
- [ ] Actual credit-adjusted spend (IAM operator has no Billing access), separately reviewed AWS OIDC workflow acceptance, container credential-isolation testing, natural metric-triggered SNS delivery, deliberate failed-readiness rollback and production/staging HA/advanced lifecycle tests.

The bounded portfolio demonstration is complete. Remaining specification gates are recorded as deferred or unverified in [STATUS.md](docs/STATUS.md); see [AWS evidence](docs/aws-evidence.md).
