# Project status

**Final decision: GO — agreed Floci infrastructure and lifecycle scope complete.**

Updated 2026-12-20. The final cleanup/redeployment receipt, application acceptance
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
The latest upstream main release is A, so deployment is paused for separate
DeployLab remediation and renewed release validation.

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
with S3 native locking configured. Live lock acquisition, dev deployment, runtime
acceptance, teardown and billing audit remain pending.

## Deferred and unverified

- **Real AWS:** account access is now verified; live acceptance remains pending. No production deployment,
  canonical SSM execution, AWS IAM/IMDS enforcement, CloudWatch delivery, live
  native state locking, costs or AWS cleanup acceptance is claimed. ECR publication
  and AWS bucket protections have been verified as described above.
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
