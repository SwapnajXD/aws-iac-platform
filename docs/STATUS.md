# Project status

**Final decision: GO — bounded Floci and real AWS dev lifecycle demonstrations complete.**

Current closeout: 2026-12-29. The real AWS dev deployment, promotion, rollback and complete cleanup passed. The reviewed AWS screenshot collection is linked in [AWS evidence](aws-evidence.md). Actual spending remains unverified.

Local Floci closeout, 2026-12-20. The final cleanup/redeployment receipt, application acceptance
and archived maintenance lease were reviewed locally. No live operation or
completed acceptance test was repeated for documentation closure.

## Completed scope

| Milestone | Accepted result |
| --- | --- |
| Terraform infrastructure | Persistent Floci dev VPC, private ASG guests and ALB; shared modules and separate environment roots |
| Deployment and rollback | Qualified immutable Release A → B → original A; actual ALB health and release/runtime identity verified |
| Ansible | Read-only Floci controller verification passed; canonical AWS configuration roles implemented separately |
| CI/CD | Credential-free hosted CI plus trusted local, operator-authorized saved-plan deployment and rollback |
| Observability | Prometheus/Grafana metrics and dashboards, sanitized Loki logs, eleven enabled alert rules, operator-confirmed Telegram firing/resolved delivery |
| Guarded recovery | Verified cold backup before one existing-container start; state, release, application, guest isolation and preservation checks passed |
| Persistent supervision | Existing container adopted without interruption/recreation; systemd active/enabled, dependency ordering verified, Docker restart policy `no` |
| Controlled restart | One controlled restart; application recovery **39.729s / 300s**; same Floci container and unrelated resources preserved |
| Scoped cleanup/redeployment | Exactly one application ASG deletion, then exactly one ASG creation with Release A; no other managed resource actions |
| Final acceptance | All five ALB endpoints, release/runtime identity, healthy membership/targets, isolation, logs, zero-change convergence, backend checksum/history and unlocked state passed |
| Maintenance ownership | Original lease archived and released after final acceptance; no active lease remains |

Final Terraform state serial: **14**. Lineage is unchanged; state contents,
lineage value, object identifiers and raw diagnostics remain private. The
launch template stayed at numeric version **8**; all other managed resource
identities were preserved during the ASG lifecycle cycle.

## Measurements and their scope

| Exercise | Result | Meaning |
| --- | --- | --- |
| Controller A → B | 30.529s functional recovery; sampled outage 10.002s, upper bound 11.002s | Passed 300s recovery budget; not zero downtime |
| Controller B → A | 27.830s functional recovery; sampled outage 10.002s, upper bound 11.002s | Rollback passed through the same controlled path |
| Systemd controlled restart | **39.729s** application recovery | Passed 300s budget; not a host reboot or outage-duration measurement |
| Earlier catalog maintenance | 457.1s application outage, sampled bound 458.1s | Historical budget breach remains a limitation; later results do not erase it |

The local scope was deliberately closed after recovery, supervisor/restart
acceptance, scoped cleanup/redeployment and documentation. Historical audit
threads and earlier failed checker attempts are retained privately; they are
not additional portfolio milestones.

## Real AWS preparation (2026-12-28)

The operator has an AWS account. Read-only STS verification succeeded with the
configured default profile in `ap-south-1`. No ECR repository or resource with the
exact platform Project tag was returned by the initial regional inventory.
The separate `bootstrap/aws` root and dev AWS demonstration inputs are prepared.
The [AWS demonstration runbook](aws-demonstration.md) records the required
screenshots, acceptance gates and full dependency cleanup. The initial preparation
phase did not create, change or delete AWS resources. All five Terraform roots passed backend-free
validation and recursive formatting checks. The pinned Ansible controller SDK
was installed privately and authenticated through the short-lived CLI credential
process; Session Manager plugin 1.2.936.0 was verified against the AWS signing
key and extracted locally. Galaxy returned HTTP 503 for the required pinned
collections despite retry and direct artifact checks. The subsequent bootstrap and
publication phase resolved the packaging blocker as described below. The operator
authorized a $5 estimated demonstration budget.

### AWS demonstration bootstrap and publication

The operator applied the reviewed isolated bootstrap plan with 20 additions,
zero changes and zero deletions. Read-only AWS checks independently verified all
three buckets have versioning, SSE-S3, public access blocking, TLS-only policies,
owner enforcement and project tags. The transfer lifecycle expires current and
noncurrent objects after one day. The ECR repository is immutable, AES256 encrypted
and scans images on push. Both previously qualified DeployLab GHCR releases were
copied to this ECR repository with unchanged manifest digests and image configuration
IDs. This is operator-controlled registry publication, not GitHub OIDC acceptance.
Both AWS basic scans completed and report two critical, six high and seven medium
findings per image. A refreshed Trivy 0.77.0 vulnerability database returned two
fixable high findings per release (`CVE-2026-150246`, `login.defs` and `passwd`,
fixed version `1:4.17.5-0+deb13u1`). Both fail the existing release scan gate.
The older releases remain ineligible for deployment. DeployLab [PR #4](https://github.com/SwapnajXD/DeployLab/pull/4)
updated the pinned Python base to the fixed Debian package version. Local pytest
(26 tests), JavaScript syntax, both container smoke tests and the refreshed Trivy
fixable HIGH/CRITICAL gate passed. Protected main [run 52337225097](https://github.com/SwapnajXD/DeployLab/actions/runs/52337225097)
passed validation and GHCR publication for `ecc5552d8e9e3cdf445d3555cf28ac2e1d22c952`.
Its immutable manifest digest `sha256:6240d4d5ac4fea897d84e7c7b515d815f0963bf663234533600452ad8ba8722a`
was copied to the dedicated ECR repository with matching configuration/digest.
The new ECR basic scan reports two critical, five high and six medium findings;
the configured fixable-vulnerability gate passes. The old releases cannot be
used for rollback. DeployLab [PR #5](https://github.com/SwapnajXD/DeployLab/pull/5)
records the correction. Protected main [run 52338133339](https://github.com/SwapnajXD/DeployLab/actions/runs/52338133339)
passed validation and GHCR publication for commit `345ea7e2785d2f81c5523ede385a0b56318f3580`,
with manifest digest `sha256:49f0d7612098b56b49789714930782a4835af5230ff31eaee840326f3a7c59ec`.
Its gated report contains zero fixable HIGH/CRITICAL findings, and the exact
manifest and configuration digests were verified after copying to ECR. The
second ECR basic scan reports the same severity counts as the first corrected
release. These two new releases have the same patched runtime and distinct
release metadata for the promotion/rollback exercise. Their validated AWS
inputs differ only in application image digest and source commit.

Galaxy continued to return HTTP 503. The private bootstrap archive was instead
built from the official upstream exact release commits for `amazon.aws` 10.3.2
(`f1a17b50392933d06958a417297e412ee958e625`), `community.docker` 4.1.0
(`c294fa4063de3d4ffca4e43cb7978b61214fc07e`) and its dependency
`community.library_inventory_filtering_v1` 1.1.5
(`5f70dd8678885157cb186e8b64382a30cab3e12f`). All vendored versions and four
playbook syntax checks passed. The archive was uploaded with a create-only
condition and verified by version ID and checksum after download. Dev AWS release
inputs were prepared with a 600-second initial health grace period to allow
package installation; isolated AWS backend initialization and validation passed
with S3 native locking configured. The controller role was corrected to avoid
unconditional Docker container recreation on each run; 11 configuration checks,
29 offline release/metadata/secret/runtime scenarios and all four playbook syntax
checks passed. The corrected package was published under a new immutable v3 key
and independently verified by download and checksum. The explicitly authorized
AWS dev Release A plan succeeded with 47 additions, zero changes and zero
deletions. Review confirmed four subnets, one NAT gateway, a public ALB and one
desired private EC2 instance with required IMDSv2 and encrypted gp3 storage.
Native S3 lock acquisition and release were verified via retained version and
delete-marker metadata. The operator must apply the exact saved plan; runtime
acceptance, teardown and billing audit remain pending.

### AWS dev partial apply, recovery and out-of-band deletion

On 2026-12-28 the operator applied the reviewed 47-addition dev plan. AWS
created 39 managed resource instances before the ASG capacity waiter failed
on a newly created Auto Scaling service-linked role. AWS subsequently created
one InService private instance. Read-only AWS and Terraform-state comparison
verified the existing ASG configuration; Terraform untaint cleared only that
instance's taint metadata, retaining the remote state lineage and all resource
identities. The initial cloud-init run encountered the Amazon Linux 2023
`curl-minimal` package conflict. Canonical SSM deployment also exposed
constructed-inventory literal/lookup and session temporary-directory issues.
The corrected roles, inventory, explicit playbook defaults and CloudWatch Agent
schema fixes were committed, tested and packaged as immutable Ansible v5.
Validation against the installed AWS CloudWatch Agent JSON schema passed all
four monitoring flag combinations. The corrected canonical deployment recap
was `ok=24 changed=3 unreachable=0 failed=0`; verification was
`ok=16 changed=0 unreachable=0 failed=0`. All five ALB endpoints returned 200
before the final CloudWatch correction. No second-run idempotency, rollout or
rollback acceptance is claimed. The final recovery plan was reviewed with eight
additions, two updates and zero deletions, but no operator apply was recorded.

On 2026-12-29 the read-only resume check found the remote S3 state bucket missing.
CloudTrail recorded successful `DeleteLoadBalancer`, `DeleteRepository`,
`DeleteBucket`, `DeleteNatGateway` and `DeleteVpc` management calls from an IAM
user identity on the previous evening (22:36–23:16 IST). The operator has not
yet confirmed their origin. ECR, S3 demo buckets, ALB, target groups, VPC, NAT,
EC2, EBS, public Elastic IPs, and the checked CloudWatch resources were absent
from the current regional inventory. One orphaned ASG with desired capacity one
and zero instances, two project IAM roles and one instance profile remain. ASG
activities fail because the target groups no longer exist. The unrelated
IceLedger bucket remains present. Local private state backups and sanitized
acceptance evidence are retained; the old recovery plan cannot be applied with
the backend gone. No state reconstruction, resource recreation or cleanup of the
remaining objects occurred during this resume check. Full cleanup acceptance
and the billing audit remain pending.

### AWS dev rebuild, lifecycle verification and teardown (2026-12-29)

The operator confirmed the previous out-of-band deletion. The authorized orphan
ASG (zero instances), two IAM roles and instance profile were removed. The
operator applied a fresh isolated bootstrap plan (20 additions) and dev plan
(47 additions), using the original two security-gated releases and checksum-
verified Ansible v5 artifact. Terraform state had 47 managed instances and no
taint. The private ASG instance became a healthy ALB target; all five endpoints
returned HTTP 200 and the expected Release A commit. Live canonical SSM
verification passed (`ok=16 changed=0 unreachable=0 failed=0`). A repeated
Ansible deployment passed (`ok=24 changed=3 unreachable=0 failed=0`), without
recreating the application container. Changes were CloudWatch configuration,
ECR authentication and sanitized deployment-event recording. Terraform
convergence returned zero additions, changes and deletions.

180 bounded GET requests returned HTTP 200; real ALB request datapoints,
application/bootstrap/deployment log stream events and memory/disk metrics
were confirmed. A deliberate synthetic ALB 5xx alarm state test recorded
OK → ALARM → OK without inducing an application fault or sending notifications.
The operator applied reviewed two-update Release B and rollback A plans. Both
ASG instance refreshes completed successfully (959.445s and 957.764s respectively,
including configured warm-up and old-instance retirement); all five ALB
endpoints returned HTTP 200 with each exact intended commit after completion.
Release A → B → A used separately validated immutable image digests; B was a
release-metadata-only change. These are complete refresh durations, not measured
outage durations or a zero-downtime claim.

The operator applied the reviewed dev teardown (47 destroyed). Remote state was
verified empty and state history backed up privately before the dedicated S3
stores and ECR images were emptied. The operator applied the bootstrap teardown
(20 destroyed). Final service-specific inventory verified zero active project
EC2 instances, ASGs, ALBs, NAT gateways, EIPs, EBS volumes/snapshots, VPCs,
endpoints, network interfaces, launch templates, target groups, demo S3 buckets,
ECR repositories, CloudWatch logs/alarms/dashboards and project IAM roles/profiles.
Nine historical entries remained in the tagging index; direct lookup confirmed
each is terminated, deleted or absent. The existing IceLedger bucket remains.
The 67-resource teardown and residual-resource audit passed. Billing records
and final actual credit-adjusted spending remain pending. The operator supplied
27 screenshots; 24 distinct reviewed exports are integrated in the
[AWS evidence index](aws-evidence.md). Originals and three historical/duplicate
captures remain private.

## Deferred and unverified

- **Real AWS:** bounded dev infrastructure, state locking, ECR publication,
  canonical SSM verification, Terraform convergence, repeat deployment, native
  metrics/logs, synthetic alarm transition, A → B → A replacement/rollback and
  residual cleanup passed as described above. Billing audit, independent AWS
  OIDC deployment workflow acceptance, container credential-isolation test,
  natural metric-triggered alarm/SNS delivery, production HA and production
  deployment remain unverified.
- **Delivery model:** local operator authorization is not independent approval.
  GitHub-executed Floci CD and protected environment settings are not accepted
  by the local controller result. Blue/green remains deferred.
- **Availability:** single-instance Floci behavior, application crashes, host
  reboot/shutdown, dependency recovery and automatic rollback are not established
  by the controlled restart. No production HA or zero-downtime claim.
- **Monitoring:** long-term retention/resource soak, complete terminal/startup
  logs, genuine controller-event delivery acceptance and catalog-maintenance
  timing remediation are deferred; existing alert delivery remains accepted.

See [acceptance](floci-acceptance.md) for release identities, [operations](runbook.md)
for future procedures and [portfolio copy](portfolio.md) for the concise public
presentation. [Publication boundaries](publication-review.md) apply to every
export, screenshot and PR.
