# Trusted private Floci deployment

Implementation: [manual workflow](../.github/workflows/floci-private-deploy.yml) and [controller driver](../scripts/floci-private-deploy.py). **Artemis controller CI/CD is live accepted** on exact source `168179ec436506bdabf51eebb7bcc04068424936`, hosted CI [49804051179](https://github.com/SwapnajXD/aws-iac-platform/actions/runs/49804051179). Final A: template v8, state serial 12, convergence 0/0/0, all nine processes resumed and lease cleared. Hosted GitHub executes credential-free CI; Artemis executes CD. The optional protected Actions deployment has not been live accepted. See [transition results and boundaries](floci-acceptance.md#accepted-artemis-cicd-transitions-2026-12-16).

The [operations runbook](runbook.md) provides the current Bash command reference. The accepted A → B → A and final lifecycle results are complete; these instructions describe future separately authorized runs. Use a Bash terminal for Bash examples, not fish. Publication is separate from deployment; see the [review procedure](floci-publication-plan.md).

## Execution boundary and prerequisites

**Primary path: hosted credential-free CI + Artemis local deployment controller.** Keep the personally owned repository private. No self-hosted runner, repository transfer, subscription purchase or GitHub environment is required for this path. Artemis executes only a clean, operator-reviewed source commit after its hosted main-push checks succeed; no PR code is executed on Artemis or Hermes. The controller needs private Floci reachability and the existing authorized host SSH transport; neither Floci nor Docker is exposed publicly.

A reviewed PR and successful hosted CI are source-quality gates. Where GitHub cannot enforce private branch/reviewer protection, source review is an operator responsibility. **Local operator authorization is not independent reviewer approval.** The same operator may review and authorize; the driver makes no independent-review claim. If independent enforcement is required later, use the optional eligible Enterprise path below instead of pretending the local prompt supplies it.

The driver requires `--ci-run` for plan and revalidates that same run/attempt before apply through read-only GitHub APIs. It pins repository `SwapnajXD/aws-iac-platform`, `.github/workflows/pull-request.yml`, the exact checkout SHA, main-push event, successful completed run and the successful hosted `checks` job. PR merge-ref runs, other commits/workflows/repos, missing or failed/skipped CI, changed rerun attempts, self-hosted jobs and unavailable API evidence fail closed. [GitHub run/job API evidence](https://docs.github.com/en/rest/actions/workflow-runs#get-a-workflow-run) is queried through the operator's existing authenticated `gh`; access needs only read permission for this private repository and its Actions evidence. Tokens never enter deployment subprocesses, Terraform inputs or guest environments. There is no skip-CI flag or locally supplied success JSON.

Preinstall approved, pinned Terraform/AWS CLI/GitHub CLI/Ansible/Python requirements and existing provider cache. The same Terraform executable version must be used for plan/apply, recorded in metadata; the existing dev provider lockfile is read-only. Local offline validation used Terraform 1.15.9. Do not upgrade tools as part of deployment. All stages must use the same Artemis checkout path and private filesystem. Keep the clean reviewed checkout fixed through B and A acceptance; state, plans and the durable lease remain outside it.

Set the local `FLOCI_PRIVATE_CONFIG` environment variable to an operator-managed JSON file (0600) **outside the checkout**, and provision its `workspace` directory mode 0700 outside the checkout. Never put plans/state/raw logs or this config in Git or GitHub artifacts. The config schema is:

```text
target: "floci"
endpoint: explicit private Floci URL, port 4566 (never an AWS service URL)
region: "ap-south-1"
bucket: existing Floci state bucket
key: "aws-iac-platform/dev/terraform.tfstate"
lock_table: existing DynamoDB-compatible state lock table
workspace: absolute private persistent directory
asg, alb, controller: existing resource/container names
alb_connect_ip: persistent emulator's private helper-network IPv4 address
ssh_host, ssh_config: approved existing host alias and absolute SSH config path
read_only_ssh_authorized: true
releases:
  A:
    bundle: absolute accepted original A bundle directory
    checksums_sha256: independently reviewed SHA256 of its SHA256SUMS file
    qualification_evidence: absolute genuine historical qualification evidence file
    qualification_sha256: independently reviewed SHA256 of that evidence file
  B:
    (same fields for qualified B)
```

Use existing accepted bundles/evidence, not regenerated metadata or a mutable image tag. Obtain pins with `sha256sum /private/accepted/bundle/SHA256SUMS /private/genuine/qualification-evidence`. The private registry is the release authorization boundary: a checksum generated from arbitrary new files is **not** proof of publication or qualification. The driver checks every bundle checksum, manifest digest, release/AMI contract and qualification-file pin; it does not independently requery GitHub or rerun qualification. Both immutable catalog mappings must already be active. No publication, image pull, catalog activation, Floci restart or state migration is performed.

## Stage sequencing

1. **Plan:** require explicit `--authorize-maintenance` and successful hosted CI for the exact reviewed checkout commit before any Floci command or lease creation; acquire a nonblocking local lock and durable deployment lease; initialize isolated `TF_DATA_DIR` against explicitly generated Floci-only backend settings, literal dummy credentials, DynamoDB locking and the existing key. Verify no active lock, raw object MD5 against the checksum record, state serial/lineage and a matching Terraform snapshot. Discover the current qualified release from the numeric template, require baseline convergence and controller acceptance, then suspend all nine processes. Save the candidate plan retaining those nine suspensions. Reject every managed-resource action except in-place updates to the existing compute launch template/ASG. Check exact accepted startup adapter, AMI and absence of profile. Emit only sanitized counts and the plan hash; keep the full review material private.
2. **Local operator authorization:** inspect `review-sanitized.json`, `metadata.private.json`, private plan JSON/log and intended release. Explicitly type the reviewed saved-plan SHA256 into the apply invocation within **30 minutes**. This is a separate action after plan, not automatic approval by plan generation. It is not independent review and never renews an expired plan. Pending authorization leaves ASG processes suspended; cancellation/timeout requires operator diagnosis and controlled lease recovery, not an automatic resume.
3. **Exact apply:** recheck the same successful exact-commit CI run/attempt, then release/config/source/input/backend-cache hashes, plan SHA256/expiry, state freshness and checksum/no lock, live ASG identity/membership and retained suspensions. Apply only the saved plan with locking enabled and fail immediately if locked. Terraform additionally rejects stale saved state. Check unchanged managed-resource IDs/lineage, persisted state/checksum/unlocked backend, exact numeric launch-template AMI/user data/no profile/IMDS controls. Only then resume all nine processes, using the accepted API sequencing. No fresh plan is substituted and no explicit second refresh or unmanaged instance is started.
4. **Verify:** wait for healthy managed membership **on the selected numeric template**, exact healthy target membership and removal of old targets. Run existing controller Ansible verification once for image/release/runtime identity, all five actual ALB endpoints, isolation and host-sanitized bounded logs. Verify replaced old instances are terminated. Generate an empty-maintenance convergence plan; require zero actions, no state change, valid checksum and no lock. Do not apply that convergence plan: refreshing the resumed API state with `floci_suspended_processes=[]` is expected to converge without a second refresh/state edit. The next run rediscovers the selected release, so both deployment and rollback use the same path.

For Artemis, a filesystem lock serializes each stage, while `active.json` prevents any other controller plan/workflow from taking ownership throughout the operator authorization window. The optional workflow additionally uses GitHub concurrency. Successful verification releases the durable lease. All failure/cancellation cases retain it. Never remove another operation's Terraform lock or lease just to rerun a job. The lock controls this driver; other operators/tools must honor the same maintenance window. No software can exclude an uncooperative independent operator with equivalent access.

Raw logs/state/plans stay private. `acceptance/acceptance.json` contains bounded sanitized application diagnostics; `failure-sanitized.json` contains at most five known activity/refresh statuses per category, four member/target states, recognized suspension names and an availability marker. Raw exceptions/command output are withheld from controller console/workflow logs. `operator-authorization.private.json` records the supplied plan hash, source SHA, CI run/attempt and timestamp, explicitly without an independent-review claim. Failures return nonzero, leave a phase marker, and do not automatically resume, retry apply, refresh, rollback, terminate or remove the lease. Diagnose activities/refresh/target health and actual process state before a separately approved recovery. If apply completed but a later gate failed, never rerun apply blindly. Expired/abandoned maintenance requires explicit operator verification of the current release, backend locks and suspension state before controlled resumption/lease archival and a new run.

The 300-second deadline starts before resumption and includes any delay before verification. Functional success and a deadline breach are recorded separately; a breach still fails the workflow. The driver does **not** sample ALB outage duration. Live acceptance used a separate bounded private ALB readiness sampler, started before apply, and retained its raw samples separately; measured results are in the acceptance record. Tail PID 1, emulator IMDS/network enforcement and AWS security differences remain unchanged. Local metrics/logging and Telegram alert delivery subsequently passed; long-term retention and genuine controller-event delivery remain deferred limits. See [final status](STATUS.md).

## Shortest Artemis A → B → A acceptance (future authorization required)

This repeatable procedure is now accepted; each future execution still requires new maintenance and exact-plan authorizations. This documentation closeout authorizes no rerun.

Publish through the reviewed PR instructions, inspect source and use the successful **post-merge main push** CI run, not the PR merge-ref run. The commands below are prepared only; no deployment is authorized by this document. On Artemis, select the exact reviewed merged SHA and CI run from genuine GitHub output:

```bash
cd "$HOME/Documents/Projects/aws-iac-platform"
set -euo pipefail
export REPO=SwapnajXD/aws-iac-platform
test -z "$(git status --porcelain)"
git fetch origin
export REVIEWED_SOURCE_COMMIT=$(git rev-parse origin/main)
gh run list --repo "$REPO" --workflow pull-request.yml --branch main --event push \
  --commit "$REVIEWED_SOURCE_COMMIT" --json databaseId,headSha,status,conclusion,url
# Review that exact source and select its genuine successful CI run.
read -r -p 'Reviewed source SHA: ' CONFIRMED_SOURCE_COMMIT
test "$CONFIRMED_SOURCE_COMMIT" = "$REVIEWED_SOURCE_COMMIT"
read -r -p 'Successful hosted CI run ID: ' CI_RUN
export CI_RUN
git switch --detach "$REVIEWED_SOURCE_COMMIT"
# Use the existing prepared private config; no release metadata is generated here.
export FLOCI_PRIVATE_CONFIG=/private/operator/floci-deploy.json
```

Before each leg, explicitly authorize maintenance for that selected release, then review the resulting saved plan. Do not run both legs blindly in a loop:

```bash
# Leg 1: existing healthy A -> already qualified B.
export RELEASE=B
export RUN_ID="$(date -u +%s)-1"
python3 scripts/floci-private-deploy.py plan --config "$FLOCI_PRIVATE_CONFIG" --run "$RUN_ID" \
  --release "$RELEASE" --ci-run "$CI_RUN" --authorize-maintenance
# Stop and review private plan: zero add/delete/replace, only intended compute
# updates, all nine suspensions retained, accepted digest/AMI/startup/no profile.
read -r -p 'Locally authorized exact saved-plan SHA256: ' APPROVED_SHA256
python3 scripts/floci-private-deploy.py apply --config "$FLOCI_PRIVATE_CONFIG" --run "$RUN_ID" \
  --release "$RELEASE" --approved-sha256 "$APPROVED_SHA256"
python3 scripts/floci-private-deploy.py verify --config "$FLOCI_PRIVATE_CONFIG" --run "$RUN_ID" --release "$RELEASE"
```

Require a new ASG-managed B instance on the numeric B template, old A termination/target removal, healthy B target, all five actual ALB endpoints, exact digest/commit/runtime identity and unchanged isolation/security. Require sanitized acceptance, persisted checksum/unlocked state and zero-action convergence with empty maintenance inputs. Stop on any failure; no automatic rollback or lease deletion. Record functional recovery and its 300-second result separately; this driver does not sample application outage.

Only after B passes and the operator authorizes rollback, use the same reviewed source and CI evidence for original A:

```bash
export RELEASE=A
export RUN_ID="$(date -u +%s)-1"
python3 scripts/floci-private-deploy.py plan --config "$FLOCI_PRIVATE_CONFIG" --run "$RUN_ID" \
  --release "$RELEASE" --ci-run "$CI_RUN" --authorize-maintenance
# Stop: inspect this new rollback plan and explicitly authorize its own hash.
read -r -p 'Locally authorized exact rollback-plan SHA256: ' APPROVED_SHA256
python3 scripts/floci-private-deploy.py apply --config "$FLOCI_PRIVATE_CONFIG" --run "$RUN_ID" \
  --release "$RELEASE" --approved-sha256 "$APPROVED_SHA256"
python3 scripts/floci-private-deploy.py verify --config "$FLOCI_PRIVATE_CONFIG" --run "$RUN_ID" --release "$RELEASE"
```

Require equivalent new managed A/release/target/ALB/security/convergence checks; retain both private acceptance directories, CI binding and authorization records. Reuse existing authentic bundles/catalog mappings and isolated evidence; no qualification rerun, build, restart or catalog change. Retain newly sampled outage evidence separately from historical results when a future run is authorized; catalog maintenance's 457.1-second breach remains open.

### Negative-path acceptance without live mutations

Use the hosted test result for this exact source: it already exercises the offline private-deployment suite. Its CI-gate cases cover wrong/failed/pending/missing CI, other SHA/workflow/branch/repository, changed attempts and non-hosted/skipped jobs; maintenance/CI failure is proved to occur before any Floci command or lease creation. Existing cases cover expired/tampered plans, changed state/lineage/config, invalid release evidence, missing hash authorization, failed template gate and failed verification. All transports/deployments are mocked. Do not deliberately age a live suspended plan, alter live state/evidence, inject an application failure or submit bad plans against the persistent ASG just to repeat these checks.

If isolated reproduction is required for review, this offline command selects only the relevant negative cases and does not touch Hermes/GitHub/Floci:

```bash
python3 scripts/test-floci-private-deploy.py \
  PrivateDeploymentTests.test_hosted_ci_exact_source_and_success \
  PrivateDeploymentTests.test_hosted_ci_attempt_and_hosted_job_binding \
  PrivateDeploymentTests.test_missing_maintenance_or_ci_fails_before_floci_or_lease \
  PrivateDeploymentTests.test_integrity_approval_and_freshness \
  PrivateDeploymentTests.test_invalid_release_before_any_live_operation \
  PrivateDeploymentTests.test_failed_verification_is_not_success
```

## Optional Enterprise-capable Actions deployment

The separate [manual protected workflow](../.github/workflows/floci-private-deploy.yml) remains available only with an eligible organization/runner-group/private-environment arrangement. It retains main-only dispatch, explicit maintenance input, independent required reviewers with self-review prevented, protected environment, exact-plan apply and concurrency. It now also takes the successful hosted `ci_run` and revalidates it before apply with Actions read/Contents read; verify retains Contents read only. No fallback skips its environment checks.

Those Enterprise/organization/manual protection prerequisites apply only to this optional path, not Artemis local deployment. If ownership ever changes, review the pinned source repository in the driver and exact runner-workflow/ref policy as part of that separately approved change. This task does not transfer the repository, register runners, configure protections or purchase entitlement. Local typed-hash authorization is never represented as independent approval, and the driver records no independent-review claim even when invoked by a separately protected workflow.

## Accepted fixes and failure recovery

The controller's successful-empty-response handling for ASG suspend/resume is live accepted on both legs. Nonzero exits and API error envelopes fail; operations needing structured replies still require valid JSON objects. Describe-based suspension checks remain mandatory. Hosted negative-path tests establish guard behavior without mutating the persistent environment.

On a failed/interrupted stage, preserve the durable maintenance lease, private plan/input/authorization records and bounded diagnostics. Determine whether apply completed, the selected numeric template/AMI, actual member/target health, suspension set, persisted state/checksum and backend lock before any action. Do not blindly rerun apply, clear locks/leases or resume processes; never reuse an expired authorization or substitute a newly generated plan. Controlled recovery/resumption or rollback requires explicit operator authorization and the documented guards. Archive a stale lease only after ownership and healthy-state/lock/suspension reconciliation; successful normal verification clears its own lease. No failure-triggered automatic rollback is claimed.

Earlier Floci recovery retained existing data/backups and recovered A through the ASG; it does not prove unattended host restart recovery. Exit code 255 alone does not establish reboot or OOM. Persistent restart policy review, interruption/recovery hardening, durable observability, catalog-maintenance budget remediation, disposable lifecycle acceptance and mandatory real AWS acceptance remain open. Application tail PID 1 lifecycle and emulator IMDS/security limitations remain as documented in the [acceptance boundaries](floci-acceptance.md#security-verification-and-validation-boundaries).

## Documentation closeout PR (fish)

Run from the checkout containing these reviewed documentation changes. This publishes documentation only; do not stage private evidence or run deployment commands. The accepted implementation SHA/CI above remains historical evidence; the new documentation commit requires its own hosted checks.

```fish
cd ~/Documents/Projects/aws-iac-platform
set -l repo SwapnajXD/aws-iac-platform
set -l branch docs/close-floci-cicd
# Inspect first; stop if unrelated changes or an existing branch need reconciliation.
git status --short
git diff -- README.md docs/STATUS.md docs/floci-acceptance.md docs/floci-private-cicd.md docs/publication-review.md
git switch -c $branch; or exit 1
git diff --check; or exit 1
git add -- README.md docs/STATUS.md docs/floci-acceptance.md docs/floci-private-cicd.md docs/publication-review.md; or exit 1
git diff --cached --check; or exit 1
git diff --cached --stat
# Confirm the staged diff contains only the five reviewed documents.
git diff --cached
git commit -m 'docs: close accepted Artemis Floci CI/CD milestone'; or exit 1
git push -u origin $branch; or exit 1
gh pr create --repo $repo --base main --head $branch --title 'docs: close accepted Artemis Floci CI/CD milestone' --body 'Record exact-source hosted CI and Artemis-executed A → B → A acceptance, authorization and recovery gates, measured outage and final convergence. Preserve operational, observability, disposable lifecycle and real AWS gaps. Validation: documentation diff, local links and sensitive-data checks only; existing private runtime evidence reused.'; or exit 1
set -l pr (gh pr view $branch --repo $repo --json number --jq .number); or exit 1
gh pr checks $pr --repo $repo --watch; or exit 1
gh pr diff $pr --repo $repo
# Stop here for source review. Merge only after reviewing the exact current PR head.
set -l reviewed_head (gh pr view $pr --repo $repo --json headRefOid --jq .headRefOid); or exit 1
gh pr merge $pr --repo $repo --squash --match-head-commit $reviewed_head; or exit 1
git fetch origin main; or exit 1
set -l main_sha (git rev-parse origin/main); or exit 1
# Wait for the resulting main-push run to appear; select its run ID from this output.
gh run list --repo $repo --workflow pull-request.yml --branch main --event push --commit $main_sha --json databaseId,headSha,status,conclusion,url
read -l -P 'Main-push CI run ID for the exact SHA above: ' run_id; or exit 1
gh run watch $run_id --repo $repo --exit-status; or exit 1
set -l checked_sha (gh run view $run_id --repo $repo --json headSha --jq .headSha); or exit 1
test "$checked_sha" = "$main_sha"; or exit 1
gh run view $run_id --repo $repo --json headSha,headBranch,event,workflowName,status,conclusion,url
# Confirm main / push / Pull request checks / completed / success; no CD dispatch.
```
