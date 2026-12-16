# Project status

Updated: 2026-12-16. Source of scope: `PROJECT_SPEC.md` and `AGENTS.md`. Runtime acceptance occurred on 2026-12-15 UTC; closeout reused that evidence. Controller-only Ansible acceptance was added on 2026-12-16 with one read-only live verification and focused offline checks; no infrastructure changes or builds.

## Current milestone decision

The primary CI/CD acceptance path is hosted credential-free CI plus Artemis local exact-plan authorization. No Enterprise entitlement, repository migration or runner registration is needed; independent reviewer approval is not claimed. The protected Actions deployment remains optional.

**Persistent Floci infrastructure, deployment and rollback milestone: CLOSED for functional acceptance.** Both qualified immutable DeployLab releases completed A → B → original A through the existing ASG/ALB. Final A is healthy on numeric launch-template version **6**; state serial **10**, lineage preserved, backend checksum valid and no active lock. Maintenance inputs are `[]`; final convergence is **0 add / 0 change / 0 destroy / 0 replace**. No actionable emulator drift remains in that plan.

**Application recovery budget: PASS on both legs. Catalog maintenance recovery budget: FAILED and open for remediation.** Application outages were approximately 10 seconds each, with 11-second sampled upper bounds and approximately 19.5-second functional recovery. Catalog maintenance outage was **457.1 seconds** (458.1-second sampled bound), exceeding 300 seconds by **157.1 seconds**. Functional catalog activation/recovery passed; its budget failure is not hidden by the application results.

The full project is not complete. Live acceptance of trusted private CI/CD, durable monitoring/logging and remaining demonstration evidence are open. Real AWS deployment/acceptance is a mandatory future milestone. Blue/green remains deferred.

See [sanitized acceptance and exact release identities](floci-acceptance.md), [operator adapter guide](floci-deploylab.md), and [publication review](publication-review.md).

Convergence used the original accepted A release var-file plus empty maintenance inputs. Committed dev defaults intentionally retain Nginx; every future native DeployLab plan must explicitly supply the trusted release bundle. Keep that operational input and its provenance private.

## Milestone checklist

| Milestone | Local implementation | Floci runtime | Remaining boundary |
| --- | --- | --- | --- |
| 0 — architecture/audit | Accepted | Target and dev scope explicit | Real AWS account/region/cost approval before AWS work |
| 1 — identity/state/environment roots | Accepted | Existing remote state, DynamoDB lock/checksum and separate target selection verified | Real IAM/OIDC and secured AWS S3 native locking unverified |
| 2 — network/security | Accepted | Existing private ASG/ALB connectivity and SG/helper enforcement accepted | AWS routing/NAT/ENI behavior and Flow Log delivery unverified |
| 3 — compute/ALB | Accepted | Qualified guests, managed replacement, healthy actual ALB traffic accepted | Real AWS AMI/ECR/SSM and health/warmup semantics pending |
| 4 — Ansible/application | Accepted locally | Native adapter and controller verification accepted; canonical Ansible/SSM path not exercised | Controller verification accepted; AWS bootstrap/idempotence gate remains |
| 5 — CI/CD | Offline workflow implementation accepted | Operator-run exact-plan deployments accepted; no trusted Floci workflow runtime yet | Trusted private workflow implemented; live/hosted acceptance and AWS protections/OIDC/publication pending |
| 6 — monitoring/cost/operations | Accepted locally | Release rollback and measured outages accepted; logging/alert path incomplete | Bounded redacted snapshots accepted; durable logs, negative-path detection, budget remediation and AWS metrics/billing pending |
| 7 — final demonstration | Partial | Infrastructure + deployment + rollback submilestone closed | Failure/recovery automation, observability, fresh/disposable lifecycle and cleanup/recreate acceptance remain |
| 8 — advanced | Deferred | No blue/green switch performed | HA, automatic rollback and extra environments require separate scope |

### Closed Floci submilestone

- [x] Authentic A/B publisher and security evidence, immutable digest/manifest/configuration and genuine Docker inspection verified; no fabricated ECR publication evidence.
- [x] Both releases qualified with accepted isolated-v2 tooling; UUID ownership, loopback publication, fail-closed checks and scoped cleanup passed.
- [x] Combined 33-entry catalog preserves exact bundled entries/default/aliases plus immutable A/B mappings.
- [x] Persistent Terraform dev ASG/ALB/state reused; numeric template and startup/no-profile checks precede explicit process resumption.
- [x] A → B → A applied only reviewed plans: each 0 add, 2 in-place updates, 0 delete/replace.
- [x] New ASG-owned instances and old-target removal verified; no unmanaged launch, security weakening or catalog change during releases.
- [x] `/`, `/healthz`, `/readyz`, `/version`, `/api/runtime` passed through the actual ALB with matching release and real emulator placement/identity.
- [x] Original A restored on template v6; all nine processes resumed, desired/min/max unchanged at 1/1/2.
- [x] Maintenance inputs reconciled to `[]`, strict convergence 0/0/0, state serial 10, checksum valid, unlocked.
- [x] Application transition budget accepted separately from functional acceptance; exact public releases and sanitized evidence consolidated.
- [x] Catalog maintenance functional recovery and private logical/cold backups verified.
- [ ] Catalog maintenance <=300-second recovery acceptance: **failed at 457.1 seconds**, must be improved and remeasured.

### Remaining Floci project work

- [x] Controller-only Ansible verification implemented and live-accepted: `ok=3 changed=0 failed=0`, final A/template v6, all five actual ALB endpoints HTTP 200; immutable image, ASG/target health, runtime placement/identity, non-root execution, credential isolation, SG enforcement and loopback helpers passed. Collected 40 sanitized application log events and bounded deployment status diagnostics. Private JSON evidence is ignored; no state/backend changes were made or claimed by this verifier.
- [x] Wire all 11 root/compute suspension tests into credential-free PR CI. Focused local run: 5 dev + 6 compute passed; hosted CI execution remains unverified.
- [x] New controller tests: 13 passed; targeted Ansible syntax/lint passed. Backend-free dev/compute Terraform validation and repository fmt check passed. Local Ansible core 2.22.1 / lint 26.11.1 differ from CI pins 2.17.6 / 24.10.0; hosted pinned-tool validation remains pending.
- [x] Implement manual trusted private Floci CI/CD: separate saved-plan/protected approval/exact apply/Ansible verification, durable maintenance lease + concurrency, state/checksum/lock and release-evidence gates, retained suspensions, numeric-template verification before resume, rollback selection and empty-maintenance convergence. See [private CI/CD prerequisites and procedure](floci-private-cicd.md).
- [ ] Live-accept that automation after reviewed publication, hosted checks, private controller/runner restrictions, independent environment approval and private registry provisioning. No runner registration, deployment or live acceptance was performed in this implementation task.
- [ ] Add durable application/user-data/controller log retention and alerting. Bounded sanitized application snapshots, ASG activities/refresh statuses and target-health acceptance are implemented; this does not prove CloudWatch ingestion.
- [ ] Exercise a separately approved negative readiness/deployment failure and recovery with detection/timeout evidence. Successful A/B replacement does not prove failure-triggered rollback or app-crash self-healing under tail PID 1.
- [ ] Shorten catalog maintenance's paused handoffs using pre-reviewed uninterrupted gates; preserve graceful shutdown, cold backup, identities/state and security. Remeasure, do not assume the budget is fixed.
- [ ] Complete any still-required fresh/disposable provision, cleanup ownership preview and approved teardown/recreate demonstration before declaring the whole Floci project complete. No teardown is authorized by this closeout.
- [ ] Review and publish only approved source/documentation; current uncommitted changes have no newly verified hosted CI result. No commit/push performed here.

## Existing validation evidence reused

| Area | Existing evidence |
| --- | --- |
| Milestones 1–6 | Local implementation accepted; pinned dependency lockfiles; prior backend-free init/validate, module mocks, Ansible syntax/lint/contracts, workflow/manifest and cleanup-preview checks retained as historical evidence |
| DeployLab AWS contract | 29 focused Ansible release/metadata/secret/runtime scenarios; 15 root input scenarios; affected environment validation, bootstrap/config/lint/syntax checks passed locally |
| Floci adapter | Offline catalog/startup/input tests, 10 compute mocks and 2 dev-root release-map mocks; affected dev/compute validation; AWS release/backend contract files unchanged in that implementation |
| SG adapter | 19 SG cases, 2 dev-root release cases and 20 input scenarios; security/dev/staging/prod backend-free validation passed |
| Isolated-v2 guards | 11 isolation regression checks and shell/documented-command validation; later actual A/B smoke and ownership cleanup accepted |
| Maintenance suspension input | 6 compute + 5 dev-root mock cases; compute/dev/staging/prod validation, formatting and diff checks passed |
| Persistent emulator acceptance | Saved-plan applies, numeric template/image/startup guards, actual ALB release/identity, security, outage samples and final strict convergence accepted; see the consolidated record |

These categories are not one newly executed test suite. The documentation closeout reran none of those historical suites; later focused verification and private CI/CD checks are recorded separately above/below. Historical reports of Nginx-only acceptance, Windows AMI failure, unresolved SG/tag readback and four-change convergence predate the accepted DeployLab work; they are superseded for current dev acceptance, not proof of AWS behavior. Earlier detailed status and raw provenance remain in private ignored evidence.

## Mandatory future AWS acceptance

- [ ] Approve short-lived identity, separately reviewed least-privilege OIDC roles/trust subjects and required GitHub environment protections; never reuse broad Floci IAM scaffolding.
- [ ] Provision/verify secured state, plan, release and SSM transfer buckets: encryption, versioning, public access blocking, TLS-only access, scoped permissions, retention and recovery. Real AWS uses native S3 locks and Terraform >=1.10; Floci retains DynamoDB locking. No migration is authorized here.
- [ ] Obtain a verified private ECR `aws-handoff.json` (`image_digest`, `source_commit`) and immutable Ansible artifact/manifest publication evidence. Existing GHCR success is not ECR evidence.
- [ ] Prove SSM agent/instance role/controller/plugin/network prerequisites, host Docker/Ansible bootstrap, second-run idempotence, secret isolation, actual IMDS boundary and release consistency.
- [ ] Prove real ASG replacement/health/warmup, ALB/TLS/traffic, Flow Logs and real CloudWatch logs/metrics/alarms/notifications.
- [ ] Review real regional costs, cost allocation, budget alert delivery and lifecycle/cleanup. Budgets alert; TTL tags do not delete resources or cap spending.

## Shortest remaining implementation sequence

1. **Hosted offline checks:** run the updated credential-free PR workflow with pinned tools; controller verification and the 11 suspension checks are now implemented and locally accepted. Keep live verification operator-authorized on the private network.
2. **Private CI/CD acceptance:** the minimal workflow/driver is implemented. Use hosted CI for the exact reviewed merged commit and Artemis local operator hash authorization/private storage, then authorize one B deployment and a separate A rollback. The Enterprise workflow is optional. New offline negative tests cover stale/tampered plans, release evidence, missing approval and verification failure; no live fault injection or repeated isolated A/B tests are needed.
3. **Operational demonstration closeout:** remove unnecessary human handoffs from the approved maintenance window, remeasure catalog recovery, verify log/failure reporting and the separately authorized disposable cleanup/recreate requirements. Then close the broader Floci project with stated emulator limits. Real AWS remains its own mandatory acceptance milestone.

## Private CI/CD implementation validation (2026-12-16)

12 new offline tests passed, including approval/expiry/state/hash/evidence rejection, constrained plan actions, failed verification, apply-before-resume guards, credential isolation and workflow trust/syntax. Python compilation, Terraform formatting, cached backend-free dev validation and diff checks passed. Existing 24 controller/suspension tests and completed live acceptance were reused, not rerun. AWS workflow files and Terraform configuration are unchanged by this task. New CI/CD live runtime, GitHub protection settings and hosted execution remain unverified. The driver records functional recovery/deadline separately and does not measure application outage.

## Publication readiness (2026-12-16)

Reviewed all accumulated source changes and prepared [six selective commit groups and exact PR commands](floci-publication-plan.md). Secret/private-inventory/generated-file checks passed. Two private-workflow review fixes: plan-only Actions read permission for the private environment API and repeatable same-runner checkout setup. Affected private CI/CD suite: **13 passed**, including the new checkout regression; existing 24 controller/suspension checks and runtime acceptance were reused. Source publication via reviewed PR is prepared; no commit/push was performed.

The optional protected Actions path was **NO-GO** at publication review: GitHub confirms a private personal repository, zero environments and unprotected main. Subscription tier was unavailable. The requested runner group requires an approved organization arrangement; independent required reviewers for private repositories require supported Enterprise entitlement (Pro/Team alone is insufficient). Manual branch/environment protection, independent reviewer, private runner/controller registry/storage and current hosted CI remain prerequisites. No settings, runners or infrastructure were modified.

## Personally owned repository strategy (2026-12-16)

Primary acceptance now uses **credential-free hosted CI + Artemis local deployment controller**, without Enterprise entitlement, runner registration, subscription purchase or repository transfer. Require successful hosted main-push checks for the exact clean reviewed source commit; the driver verifies genuine GitHub run/job metadata, binds run ID/attempt to the plan and rechecks before apply. Failed/unavailable CI, different commits/branches/workflows/repos or changed attempts fail closed. Planning also requires explicit maintenance authorization before any Floci call or lease creation.

Apply retains explicit saved-plan SHA256 authorization, source/config/release hashes, state freshness/checksum/locking, durable maintenance lease, concurrency, all-nine suspensions, numeric-template/startup/no-profile checks, safe resumption, controller Ansible acceptance and empty-maintenance convergence. Private authorization records explicitly claim **no independent review**. The optional Enterprise workflow retains its separate environment/runner protections; no approval bypass was added.

**17 affected offline tests passed**, including the four new CI/authorization boundary tests, plus compilation, affected workflow/documented command syntax and diff checks. Prior 24 controller/suspension tests and completed emulator acceptance are reused, not rerun. No live acceptance, deployment, infrastructure change, commit or push occurred. Remaining prerequisites: reviewed publication, successful hosted CI for the final exact source, existing Artemis private registry/config/tooling/transport and explicit operator authorization of each B/A plan. Exact [A → B → A and mocked negative-path procedure](floci-private-cicd.md#shortest-artemis-a--b--a-acceptance-future-authorization-required) is prepared. Enterprise/organization/independent environment approval are prerequisites only for the optional Actions deployment path.

## Final fish publication procedure (2026-12-16)

The [six selective commit groups](floci-publication-plan.md#final-fish-compatible-artemis-commands) now explicitly include all latest Artemis controller/hosted-CI/authorization changes. The prepared fish commands cover staging, commits, push, draft PR/checks, explicit checked-head merge, exact resulting-main CI verification, private configuration outside checkout and separately authorized B/A acceptance. Existing 17 controller-driver, 24 controller/suspension, security-scan and Terraform validation evidence is reused; no full tests, builds or live acceptance were repeated. Only new documentation commands/embedded Python, group coverage, changed-doc security and diff checks were performed. Index remains empty; no publication, merge or live operation was executed.

## ASG void-response controller fix (2026-12-16)

Recovered baseline remains original A on numeric template **v6**, Terraform state **serial 10** byte-identical to its recovery backup, backend checksum valid and unlocked. The earlier failed pre-maintenance lease was archived only after guarded recovery and one successful controller Ansible verification. Instance identity and raw recovery/backups remain in private operator evidence, not Git.

The controller now accepts successful empty/whitespace-only AWS CLI replies specifically for `autoscaling suspend-processes` and `resume-processes`, alongside the existing missing-item `dynamodb get-item` exception. CLI exit status is checked first. Other operations still require JSON objects; malformed JSON, scalar/array/null responses and API error envelopes fail. Both mutations retain immediate describe-based verification of the actual expected suspension set; a post-resume mismatch fails, preserves the lease and does not write an apply-success record.

Adjacent-call review: these are the only AWS CLI mutations in the published controller API wrapper. S3 `get-object` and describe operations retain structured-response checks. Isolated cleanup deletes, historical supported deregistration and AWS publication commands already check CLI exit status without forcing void replies through JSON decoding; no unrelated changes were needed.

Validation: **6 affected offline tests passed** (four new response/postcondition cases plus the DynamoDB lock regression and extended apply-stage failure test), Python syntax and diff checks passed. Existing hosted controller/suspension and live A recovery acceptance are reused; no live suspend/resume, B deployment, Terraform apply, restart-policy change, rebuild, real AWS calls, commits or pushes occurred. The fix is **not yet live accepted**. Publish the small reviewed three-file PR, then require successful hosted main-push CI for the **exact resulting main SHA** through the existing controller CI gate before authorizing any live deployment. Passing CI for old `c47b3fa` or only the PR merge-ref is insufficient.
