# Portfolio presentation

## GitHub description

Terraform and Ansible platform for EC2 ASG/ALB application delivery, validated locally with Floci and on AWS dev: immutable A→B→A rollback, native S3 locking, SSM, CloudWatch and verified teardown of 67 AWS resources.

Suggested topics: `terraform`, `ansible`, `devops`, `infrastructure-as-code`,
`github-actions`, `docker`, `prometheus`, `grafana`, `loki`, `floci`.

## LinkedIn project description

Built an infrastructure and delivery platform for a containerized application
using Terraform, Ansible and GitHub Actions. The design uses an EC2 Auto Scaling
Group in private subnets behind an ALB, with immutable image references and
reviewed saved-plan deployment.

Validated the complete local lifecycle with Floci: automated Release A → B → A
deployment/rollback, state integrity and locking, Prometheus/Grafana dashboards,
sanitized Loki logs, and Telegram alert delivery. Added persistent systemd
supervision with Docker/Tailscale readiness gates and a single restart owner.
A controlled restart recovered the application in **39.729 seconds against a
300-second budget**. Scoped application cleanup/redeployment passed while
preserving backend history and unrelated resources; maintenance ownership was
released only after final acceptance.

The real AWS dev demonstration also verified ECR publication, native state locking,
private EC2/SSM deployment, CloudWatch telemetry, immutable promotion and rollback,
and complete teardown of 67 Terraform resource instances. All five ALB endpoints
returned HTTP 200 after each completed transition. Production deployment, HA,
zero downtime and independently approved CD remain outside the accepted scope.

## Resume entry

**Infrastructure Automation Platform — Terraform, Ansible, GitHub Actions, Docker, Floci**

- Built modular EC2 ASG/ALB infrastructure and automated immutable Release A → B → A deployment/rollback in Floci, with saved-plan authorization and verified state locking/convergence.
- Integrated Prometheus, Grafana, sanitized Loki logs and Telegram alerting; implemented guarded systemd supervision with one restart owner and bounded recovery.
- Verified local application recovery in **39.729s against a 300s budget**; deployed real AWS dev, exercised immutable release promotion and rollback, and verified cleanup of **67 Terraform resources** with zero active project resources remaining.

## Real AWS demonstration evidence

See the [AWS screenshot and acceptance index](aws-evidence.md) for the live dev
network, application, SSM, CloudWatch, deployment and cleanup evidence.

## Integrated Floci demonstration evidence

Use the [final screenshot collection guide](screenshots.md) for URLs, navigation,
read-only receipt commands, filenames, redaction and exact README placement.

Use the existing accepted evidence. A new destructive demo or repeated test is
not required. No screenshots are fabricated or treated as runtime proof.

| Priority | Screenshot or exhibit | What it demonstrates | Publication treatment |
| --- | --- | --- | --- |
| 1 | Architecture and delivery diagrams from the README | Ownership and end-to-end design | Already generic; suitable for GitHub and slides |
| 2 | Existing A → B → A acceptance summaries and release view | Real release change and return to A, not merely a successful job | Show A/B labels and aggregate results; remove registry/account details, hosts and runtime IDs |
| 3 | Grafana application overview with accepted metrics | Observability beyond provisioning | Crop navigation/address bar; hide instance labels, datasource identities and unrelated services |
| 4 | Loki application query plus Telegram firing/resolved pair | Useful sanitized logs and delivered alerts | Remove chat/user IDs, bot tokens, message links, private hosts and unrelated log records |
| 5 | Supervisor/recovery summary: active/enabled, restart `no`, **39.729s / 300s** | Measured lifecycle ownership and recovery | Prefer a small redacted excerpt; do not publish `docker inspect`, journals or profile contents |
| 6 | Final lifecycle summary: GO, zero-change convergence, state/history/unlocked, lease archived | Completion and controlled cleanup/redeployment | Aggregate PASS fields only; exclude paths, backend names, IDs, hashes identifying private profiles and raw state/plan JSON |

Private evidence supporting these exhibits includes controller A/B acceptance
and outage samples, observability/notification receipts, the supervisor restart
summary, final lifecycle acceptance, Ansible verification, a no-change plan and
the archived original lease. Their locations and contents are not public assets.
The [acceptance record](floci-acceptance.md) is the public evidence summary.

Keep original screenshots privately. Export **redacted copies**, inspect both
image content and filename/metadata, and publish only the copies. If a suitable
existing screenshot is unavailable, use the diagram and a clearly labeled
summary of retained evidence; do not rerun infrastructure to create one. No
private screenshots or diagnostic exports are included in this PR.

All six supplied Floci captures are integrated: three primary images and three
supporting images. See the [final export inventory](screenshots.md#final-integrated-exports).
Grafana shows a controlled demonstration workload; terminal images are formatted
retained-receipt summaries; Telegram shows a synthetic delivery test. Supervisor
adoption and its later controlled restart are distinct. These images add no new
AWS, independent-approval, lossless-logging or zero-downtime claim.

## Three-minute walkthrough

1. **Problem and design (45s):** explain why infrastructure, immutable releases,
   verification and recovery need one ownership model; show the architecture.
2. **Delivery (60s):** show the existing A → B → A result and saved-plan flow.
   Explain that CI is hosted and CD was locally operator-authorized.
3. **Operations (45s):** show metrics/logs/alert evidence and the 39.729s recovery
   result; distinguish systemd recovery from Docker's disabled restart policy.
4. **Closure and limits (30s):** show successful cleanup/redeployment and released
   ownership, then show the real AWS final cleanup audit. Production HA and zero
   downtime remain unvalidated. Describe a measured limitation rather than hiding it.

Link the repository and README in GitHub/LinkedIn/resume entries. Keep raw audit
records out of the recruiter path; [STATUS.md](STATUS.md) and the diagrams provide
the concise explanation, with technical runbooks available for deeper review.
