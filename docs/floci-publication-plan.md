# Publication and private CI/CD readiness — 2026-12-16

**GO for a reviewed source PR; Artemis local-controller live acceptance pending exact-commit hosted CI and explicit operator authorization.** The Enterprise-capable Actions deployment is optional and remains blocked by its existing external prerequisites. Current local branch is `main` at `3362408`, with accumulated implementation/docs and no staged files. None of the commands below were executed by this review. No commit, push, runner registration, deployment dispatch or infrastructure operation was performed.

## Focused publication/security findings

- Reviewed accumulated source groups: deterministic/vendored Floci catalog and native non-root startup, Terraform release/SG/suspension controls and three Linux AMI corrections, isolated ownership cleanup, controller-only Ansible, private deployment workflow and acceptance/docs. Default Nginx, real AWS/ECR/SSM behavior and native AWS S3 locking remain intact. Bundled Windows descriptors are upstream source and intentionally preserved, not additional incorrect deployment AMIs.
- Gitleaks scanned tracked + nonignored source candidates with full redaction: no findings. Filename/known live inventory checks found no state, saved plans, generated evidence, keys, credentials, operator paths or actual management/helper addresses among candidates. Private `artifacts/` and initialized provider/state data remain excluded. This is a focused working-tree publication scan, not a claim about every Git object/history or absence of all possible secrets.
- `http://hermes:4566` is an intentional named emulator default/example required by project rules; synthetic CIDRs/account ARNs in tests are fixtures. No live IPs, instance/container IDs, state lineage or private backend inventory are published. Public release digests/commits and derived emulator AMIs are intentional provenance.
- Hosted PR/main checks are `ubuntu-24.04`, `contents: read`, backend-free validation and mocked plan tests, Ansible syntax only and offline Python/shell checks. They have no OIDC, deployment credentials, live transport execution, apply, image publication or emulator startup. New mock test files explicitly use `mock_provider "aws"` and plan-only runs. Hosted credential-free CI cannot provision project infrastructure through these checked-in steps. Arbitrary PR code is not trusted with private runner access.
- AWS publication/deployment workflow files are unchanged and manual-dispatch only. A PR/push cannot automatically invoke them. Their future real AWS OIDC/environment protections are separate external requirements and were not validated here.
- The optional Enterprise-capable Floci live workflow is dispatch-only, all jobs require `refs/heads/main`, requires explicit maintenance authorization, uses one restricted runner group/label, global concurrency and a private durable lease. Apply depends on plan + protected environment and exact SHA approval; verify depends on apply. Private plans/backend/state/TF_DATA_DIR never become GitHub artifacts. Summary output is restricted to hashes and sanitized action counts. Failures retain the lease and stop automatic recovery.
- Two publication review fixes were necessary: the optional workflow plan job gained **Actions read + Contents read** for its private environment preflight; the later exact-commit CI gate also requires Actions read on apply (verify retains Contents read only); checkout remote configuration is idempotent across jobs on the same persistent runner. The publication review suite had 13 passing tests. The subsequent Artemis/CI adaptation has **17 passing tests**, adding exact-commit hosted-CI and no-Floci-before-authorization gates; existing controller/suspension runtime acceptance is reused.

### Read-only GitHub findings

Verified using GitHub API: repository `SwapnajXD/aws-iac-platform` is **private**, owner type **User**, default branch **main**, viewer permission ADMIN. There are **zero configured environments**; main branch protection GET returned **404 / Branch not protected**. Actions default token permissions are **read**, and Actions cannot approve PRs. The authenticated user's `plan` field was null, so the paid tier was **not established**. No GitHub settings were changed.

Private environment availability is not the same as independent deployment approval: GitHub Pro/Team allow private environments, but required reviewers/wait timers on Free/Pro/Team are public-repository-only. The current workflow's private required-reviewer gate therefore needs a supported **Enterprise** arrangement. Do not assume buying Pro or Team alone unlocks it. See [GitHub environment plan restrictions](https://docs.github.com/en/actions/how-tos/deploy/configure-and-manage-deployments/manage-environments).

The checked-in runner selector requires an organization/enterprise runner group. A personally owned repository cannot use the requested organization group as-is. Establish an approved organization ownership/runner arrangement and verify exact workflow/ref restrictions are available; that is a separate administrative decision. Do not silently replace the group with a broadly accessible label. See [organization/enterprise runner-group policies](https://docs.github.com/en/enterprise-cloud@latest/actions/how-tos/manage-runners/self-hosted-runners/manage-access). A branch `if` condition alone does not isolate a runner from malicious workflow edits.

The current source is safe to review/publish with these optional workflow gates pending. **Primary acceptance uses hosted credential-free CI and Artemis**, preserving personal ownership and the existing subscription. No runner group, GitHub deployment environment, transfer or purchase is needed. The controller now requires a successful hosted main-push run for the exact reviewed source commit and explicit saved-plan hash authorization before apply. Operator authorization is not independent reviewer approval; the optional workflow's independent environment gate is not bypassed or relabeled.

## Minimum local-controller configuration before live acceptance

1. Publish the reviewed source through the PR below; require successful hosted credential-free checks. Review the final merged source SHA as well as the PR. Use its successful **post-merge main push** CI run, not a PR merge-ref run. If branch protection/peer review is unavailable, document actual operator source review; do not claim GitHub enforces independent approval. Prefer protected branches/eligible peer review where available without making either an invented prerequisite.
2. On Artemis, use the clean exact reviewed checkout, existing pinned tools/cache, private Floci route and existing authorized host SSH with verified keys. Do not register a runner or execute PR/feature code on Artemis/Hermes. Existing transport performs only fixed host-local Docker inspection and non-root guest reads; no remotely exposed Docker socket or guest SSH is added.
3. Provision the existing private deployment config (0600) and workspace (0700) outside checkout. Reuse authentic A/B bundles and qualification pins, existing backend/key/lock table, explicit Floci endpoint, dummy credentials and helper route. Authenticate `gh` for read-only access to private Actions evidence; no cloud identity is provided. [Config and exact A → B → A procedure](floci-private-cicd.md).
4. Set `FLOCI_PRIVATE_CONFIG` **locally**, not as a repository variable for this primary path. Supply the genuine hosted CI run to plan and explicitly authorize maintenance. Review the saved plan and type its SHA256 to authorize exact apply; metadata records source SHA, CI run/attempt and local hash authorization with **no independent-review claim**. Lease, locking, freshness, numeric-template, resumption and Ansible gates are reused unchanged.
5. After separate live authorization, execute B once, require acceptance/convergence, then explicitly authorize a fresh A rollback plan/hash and require final acceptance. Negative paths are covered offline with mocked transports; do not inject faults or retry old smoke acceptance on the live ASG.

Optional Enterprise setup remains as documented in [the optional workflow section](floci-private-cicd.md#optional-enterprise-capable-actions-deployment). Its organization runner restriction, protected environment and independent-review entitlement are not requirements for Artemis and are never silently weakened.

## Final fish-compatible Artemis commands

All blocks below are **fish**, not Bash. Functions stop on errors using `or return`; there are no Bash heredocs, `export`, `set -e` or Bash command substitutions. Copy/run each phase only after reviewing it. None was executed during preparation. The six commits include the latest exact-commit hosted-CI gate, explicit maintenance/hash authorization, private authorization record and optional Enterprise workflow. The same 51 source/doc paths are assigned once; no blanket/force staging is used.

### 1. Prepare the publication branch

Stop if the audited base changed, existing staged work is present or origin/main advanced. Do not reset, stash away evidence or automatically rebase; review those changes separately.

```fish
function publication_prepare
    cd "$HOME/Documents/Projects/aws-iac-platform"; or return
    set -g REPO SwapnajXD/aws-iac-platform
    set -g PUBLICATION_BRANCH feat/floci-private-cicd-acceptance
    test (git branch --show-current) = main; or return
    test (count (git diff --cached --name-only)) -eq 0; or return
    test (git rev-parse HEAD) = (git rev-parse 3362408); or return
    gh auth status; or return
    git fetch origin; or return
    test (git rev-parse origin/main) = (git rev-parse HEAD); or return
    git switch -c "$PUBLICATION_BRANCH"
end
publication_prepare
```

### Commit 1: `chore: exclude private infrastructure artifacts from version control`

```fish
function publication_commit_1
    test (count (git diff --cached --name-only)) -eq 0; or return
    git add -- \
        .gitignore; or return
    git diff --cached --check; or return
    git diff --cached --stat; or return
    git commit -m "chore: exclude private infrastructure artifacts from version control"
end
publication_commit_1
```

### Commit 2: `feat: add immutable Floci DeployLab infrastructure adapters`

```fish
function publication_commit_2
    test (count (git diff --cached --name-only)) -eq 0; or return
    git add -- \
        environments/dev/main.tf \
        environments/dev/variables.tf \
        environments/dev/terraform.tfvars \
        environments/dev/tests/floci_deploylab.tftest.hcl \
        environments/dev/tests/floci_suspensions.tftest.hcl \
        environments/staging/terraform.tfvars.example \
        environments/prod/terraform.tfvars.example \
        modules/compute/main.tf \
        modules/compute/variables.tf \
        modules/compute/README.md \
        modules/compute/floci_deploylab.py.tftpl \
        modules/compute/tests/floci_deploylab.tftest.hcl \
        modules/compute/tests/floci_suspensions.tftest.hcl \
        modules/security/main.tf \
        modules/security/variables.tf \
        modules/security/README.md \
        floci/2.6.0/LICENSE \
        floci/2.6.0/README.md \
        floci/2.6.0/image-catalog.yaml \
        scripts/generate-floci-catalog.py \
        scripts/floci_image_evidence.py \
        scripts/test-floci-deploylab.py \
        scripts/test-floci-alb.py \
        scripts/fixtures/floci_alb.tftest.hcl \
        docs/floci-deploylab.md; or return
    git diff --cached --check; or return
    git diff --cached --stat; or return
    git commit -m "feat: add immutable Floci DeployLab infrastructure adapters"
end
publication_commit_2
```

### Commit 3: `test: add ownership-guarded isolated Floci runtime qualification`

```fish
function publication_commit_3
    test (count (git diff --cached --name-only)) -eq 0; or return
    git add -- \
        scripts/floci-deploylab-smoke.sh \
        scripts/floci-deploylab-cleanup.sh \
        scripts/floci_smoke_isolation.py \
        scripts/test-floci-smoke-isolation.py; or return
    git diff --cached --check; or return
    git diff --cached --stat; or return
    git commit -m "test: add ownership-guarded isolated Floci runtime qualification"
end
publication_commit_3
```

### Commit 4: `feat: add controller-only Floci Ansible acceptance verification`

```fish
function publication_commit_4
    test (count (git diff --cached --name-only)) -eq 0; or return
    git add -- \
        ansible/playbooks/verify-floci.yml \
        ansible/roles/floci_verify/defaults/main.yml \
        ansible/roles/floci_verify/tasks/main.yml \
        ansible/roles/floci_verify/README.md \
        ansible/README.md \
        scripts/floci_controller_probe.py \
        scripts/verify-floci-controller.py \
        scripts/test-floci-controller.py; or return
    git diff --cached --check; or return
    git diff --cached --stat; or return
    git commit -m "feat: add controller-only Floci Ansible acceptance verification"
end
publication_commit_4
```

### Commit 5: `feat: add CI-gated Artemis deployment controller`

```fish
function publication_commit_5
    test (count (git diff --cached --name-only)) -eq 0; or return
    git add -- \
        .github/workflows/floci-private-deploy.yml \
        .github/workflows/pull-request.yml \
        scripts/floci-private-deploy.py \
        scripts/test-floci-private-deploy.py \
        docs/floci-private-cicd.md; or return
    git diff --cached --check; or return
    git diff --cached --stat; or return
    git commit -m "feat: add CI-gated Artemis deployment controller"
end
publication_commit_5
```

### Commit 6: `docs: record Floci acceptance and fish publication procedure`

```fish
function publication_commit_6
    test (count (git diff --cached --name-only)) -eq 0; or return
    git add -- \
        README.md \
        PROJECT_SPEC.md \
        docs/STATUS.md \
        docs/operations.md \
        docs/ci-cd.md \
        docs/floci-acceptance.md \
        docs/publication-review.md \
        docs/floci-publication-plan.md; or return
    git diff --cached --check; or return
    git diff --cached --stat; or return
    git commit -m "docs: record Floci acceptance and fish publication procedure"
end
publication_commit_6
```

### 2. Review, push and create the draft PR

This publishes source only; hosted CI cannot deploy from these checked-in steps. No deployment workflow is dispatched. The PR body is created locally with fish-compatible `printf`, contains no raw evidence and is passed using `--body-file`.

```fish
function publication_open_pr
    test (count (git status --porcelain)) -eq 0; or return
    test (git rev-list --count origin/main..HEAD) -eq 6; or return
    git log --oneline origin/main..HEAD; or return
    git diff --check origin/main...HEAD; or return
    git diff --stat origin/main...HEAD; or return
    git diff origin/main...HEAD; or return
    git push --set-upstream origin "$PUBLICATION_BRANCH"; or return
    set -l pr_body (mktemp /tmp/floci-publication-pr.XXXXXX.md); or return
    chmod 600 "$pr_body"; or return
    printf '%s\n' \
        'Adds immutable dev-only Floci DeployLab guests, safe ASG maintenance controls and controller-only Ansible verification.' \
        '' \
        'Artemis is the primary deployment controller. Hosted credential-free CI must pass for the exact reviewed main source commit; exact saved-plan apply requires separate local operator hash authorization. This does not claim independent reviewer approval. The Enterprise-capable protected Actions workflow remains optional.' \
        '' \
        'Reuses accepted isolated A/B and persistent A -> B -> A evidence. The affected private controller suite has 17 passing offline tests; prior controller/suspension checks, security scans and validation are reused. No new live acceptance is claimed.' \
        '' \
        'Raw evidence, private configuration, state, plans and credentials are excluded. Catalog maintenance recovery exceeded its 300-second budget at 457.1 seconds and remains open. AWS deployment/publication behavior is unchanged; real AWS acceptance remains mandatory.' \
        > "$pr_body"; or return
    gh pr create --repo "$REPO" --base main --head "$PUBLICATION_BRANCH" --draft \
        --title 'feat: finalize Floci DeployLab lifecycle with Artemis deployment control' \
        --body-file "$pr_body"; or return
    set -g PR_NUMBER (gh pr view "$PUBLICATION_BRANCH" --repo "$REPO" --json number --jq '.number'); or return
    string match --quiet --regex '^[0-9]+$' -- "$PR_NUMBER"; or return
    gh pr checks "$PR_NUMBER" --repo "$REPO" --watch --fail-fast
end
publication_open_pr
```

If checks have not registered yet, rerun only the read-only `gh pr checks` command once they appear. Fix failed checks through reviewed source changes; do not proceed on missing/skipped/failing checks. If the PR already exists, recover `PR_NUMBER` with the read-only `gh pr view` command rather than pushing/creating it again.

### 3. Review and explicitly merge the checked PR head

This is an operator-executed merge, not auto-merge or an admin bypass. Commands preserve the six logical commits via a merge commit; stop if repository policy disallows that strategy. Request peer review if an eligible reviewer exists; otherwise record actual operator review without claiming independent approval.

```fish
# Optional peer-review request; not a substitute for review completion.
function publication_request_peer_review
    read --local --prompt-str 'Eligible reviewer login: ' reviewer; or return
    test -n "$reviewer"; or return
    test "$reviewer" != (gh api user --jq '.login'); or return
    gh pr edit "$PR_NUMBER" --repo "$REPO" --add-reviewer "$reviewer"
end
# Invoke publication_request_peer_review only if an eligible reviewer is available.

function publication_review_and_merge
    set -g REVIEWED_PR_HEAD (gh pr view "$PR_NUMBER" --repo "$REPO" --json headRefOid --jq '.headRefOid'); or return
    string match --quiet --regex '^[0-9a-f]{40}$' -- "$REVIEWED_PR_HEAD"; or return
    gh pr diff "$PR_NUMBER" --repo "$REPO"; or return
    gh pr checks "$PR_NUMBER" --repo "$REPO" --watch --fail-fast; or return
    set -l checks_passed (gh pr checks "$PR_NUMBER" --repo "$REPO" --json name,bucket,workflow \
        --jq 'any(.[]; .workflow == "Pull request checks" and .name == "checks" and .bucket == "pass")'); or return
    test "$checks_passed" = true; or return
    if test (gh pr view "$PR_NUMBER" --repo "$REPO" --json isDraft --jq '.isDraft') = true
        gh pr ready "$PR_NUMBER" --repo "$REPO"; or return
    end
    gh pr view "$PR_NUMBER" --repo "$REPO" --json url,headRefOid,reviewDecision,statusCheckRollup; or return
    echo "Reviewed PR head: $REVIEWED_PR_HEAD"
    read --local --prompt-str 'Type that reviewed PR head SHA to authorize merging it: ' confirmed_head; or return
    test "$confirmed_head" = "$REVIEWED_PR_HEAD"; or return
    gh pr merge "$PR_NUMBER" --repo "$REPO" --merge --match-head-commit "$REVIEWED_PR_HEAD"; or return
    test (gh pr view "$PR_NUMBER" --repo "$REPO" --json state --jq '.state') = MERGED
end
publication_review_and_merge
```

If policy places the PR in a merge queue, stop until GitHub reports `MERGED`; do not use `--admin` or weaken protections. `--match-head-commit` stops a changed PR head from being silently merged. Source merge authorization is distinct from later deployment-plan authorization.

### 4. Verify hosted CI for the exact resulting main SHA

The final merge SHA differs from the PR head/merge-ref SHA. Capture the actual merged commit from GitHub, require the fetched main pointer to match it, then use its genuine main-push CI run. If another main commit arrived, stop and review that newer source instead of silently substituting it. This function reads GitHub and switches the clean local checkout; it does not contact Floci or deploy.

```fish
function publication_confirm_main_ci
    test (count (git status --porcelain)) -eq 0; or return
    set -g REVIEWED_SOURCE_COMMIT (gh pr view "$PR_NUMBER" --repo "$REPO" --json mergeCommit --jq '.mergeCommit.oid'); or return
    string match --quiet --regex '^[0-9a-f]{40}$' -- "$REVIEWED_SOURCE_COMMIT"; or return
    git fetch origin; or return
    test (git rev-parse origin/main) = "$REVIEWED_SOURCE_COMMIT"; or return
    git switch --detach "$REVIEWED_SOURCE_COMMIT"; or return
    git diff "$REVIEWED_PR_HEAD" "$REVIEWED_SOURCE_COMMIT"; or return
    echo "Resulting main source: $REVIEWED_SOURCE_COMMIT"
    read --local --prompt-str 'Confirm the reviewed resulting main SHA: ' confirmed_main; or return
    test "$confirmed_main" = "$REVIEWED_SOURCE_COMMIT"; or return
    gh run list --repo "$REPO" --workflow pull-request.yml --branch main --event push \
        --commit "$REVIEWED_SOURCE_COMMIT" --json databaseId,headSha,status,conclusion,url; or return
    read --global --prompt-str 'Genuine hosted CI run ID for that exact main SHA: ' CI_RUN; or return
    string match --quiet --regex '^[0-9]+$' -- "$CI_RUN"; or return
    gh run watch "$CI_RUN" --repo "$REPO" --exit-status; or return
    python3 -c '
import importlib.util, json, sys
sys.path.insert(0, "scripts")
spec = importlib.util.spec_from_file_location("deploy", "scripts/floci-private-deploy.py")
module = importlib.util.module_from_spec(spec)
spec.loader.exec_module(module)
print(json.dumps(module.verify_hosted_ci(sys.argv[1], sys.argv[2]), sort_keys=True))
' "$REVIEWED_SOURCE_COMMIT" "$CI_RUN"
end
publication_confirm_main_ci
```

If the main-push run has not appeared, rerun the read-only listing after it appears; do not dispatch a deployment or substitute the PR run. The shared CI gate verifies repository, workflow path, main-push event, exact source SHA, successful run/attempt and successful hosted `checks` job. Plan records that evidence and apply rechecks it; unavailable CI fails closed. No manual success JSON is accepted.

## Minimal private Artemis configuration

Reuse an existing approved driver config if present. It must have mode 0600 and a 0700 workspace **outside the checkout**, genuine accepted A/B bundle and qualification pins, the existing remote state/key/lock table and explicit Floci-only inputs. The driver supplies literal dummy credentials internally; do not add real credentials. `gh` needs only read access to private repository/Actions evidence. Existing approved Terraform/AWS CLI/GitHub CLI/Ansible tooling, provider cache, private connectivity and strict host-key SSH are prerequisites; no runner is needed.

If that config already exists, select it without overwriting it:

```fish
read --global --prompt-str 'Absolute existing approved driver config path: ' FLOCI_PRIVATE_CONFIG
```

Otherwise, the following optional local-file setup constructs only references/pins to **already accepted** evidence. It does not create release metadata or resources. Review the genuine files first: hashing arbitrary files is not proof of publisher/runtime acceptance. All operational names/addresses are entered privately, not embedded in this runbook.

```fish
function prepare_private_controller_config
    umask 077
    set -l private_dir "$HOME/.local/state/aws-iac-platform/floci-controller"
    mkdir -p "$private_dir"; or return
    chmod 700 "$private_dir"; or return
    set -g FLOCI_PRIVATE_CONFIG "$private_dir/controller.json"
    test ! -e "$FLOCI_PRIVATE_CONFIG"; or return
    read --local --export --prompt-str 'Existing Floci state bucket: ' FLOCI_STATE_BUCKET; or return
    read --local --export --prompt-str 'Existing Floci lock table: ' FLOCI_LOCK_TABLE; or return
    read --local --export --prompt-str 'Existing dev ASG name: ' FLOCI_ASG; or return
    read --local --export --prompt-str 'Existing ALB name: ' FLOCI_ALB; or return
    read --local --export --prompt-str 'Existing persistent emulator container name: ' FLOCI_CONTROLLER; or return
    read --local --export --prompt-str 'Existing private helper-network controller IPv4 (without /32): ' FLOCI_ALB_IP; or return
    read --local --export --prompt-str 'Absolute accepted original A bundle directory: ' FLOCI_A_BUNDLE; or return
    read --local --export --prompt-str 'Absolute genuine A qualification evidence file: ' FLOCI_A_EVIDENCE; or return
    read --local --export --prompt-str 'Absolute accepted B bundle directory: ' FLOCI_B_BUNDLE; or return
    read --local --export --prompt-str 'Absolute genuine B qualification evidence file: ' FLOCI_B_EVIDENCE; or return
    python3 -c '
import importlib.util, json, os, sys
from pathlib import Path
sys.path.insert(0, "scripts")
spec = importlib.util.spec_from_file_location("deploy", "scripts/floci-private-deploy.py")
module = importlib.util.module_from_spec(spec)
spec.loader.exec_module(module)
path = Path(sys.argv[1])
workspace = path.parent / "work"
workspace.mkdir(mode=0o700, exist_ok=True)
workspace.chmod(0o700)
config = dict(target="floci", endpoint="http://hermes:4566", region="ap-south-1",
    bucket=os.environ["FLOCI_STATE_BUCKET"], key="aws-iac-platform/dev/terraform.tfstate",
    lock_table=os.environ["FLOCI_LOCK_TABLE"], workspace=str(workspace),
    asg=os.environ["FLOCI_ASG"], alb=os.environ["FLOCI_ALB"], controller=os.environ["FLOCI_CONTROLLER"],
    alb_connect_ip=os.environ["FLOCI_ALB_IP"], ssh_host="hermes", ssh_config=str(Path.home()/".ssh/config"),
    read_only_ssh_authorized=True, releases={})
for alias, expected_ami in [("A", "ami-b31ea5936cd4a61b1"), ("B", "ami-403381ee7522bdc13")]:
    bundle = Path(os.environ["FLOCI_"+alias+"_BUNDLE"]).resolve(strict=True)
    evidence = Path(os.environ["FLOCI_"+alias+"_EVIDENCE"]).resolve(strict=True)
    entry = dict(bundle=str(bundle), checksums_sha256=module.sha(bundle/"SHA256SUMS"),
                 qualification_evidence=str(evidence), qualification_sha256=module.sha(evidence))
    _, release = module.check_bundle(entry, config)
    module.require(release["ami_id"] == expected_ami, "Accepted release alias mismatch")
    config["releases"][alias] = entry
with path.open("x") as out:
    json.dump(config, out, indent=2)
    out.write("\n")
path.chmod(0o600)
print("Private controller configuration created; no live operation performed")
' "$FLOCI_PRIVATE_CONFIG"
end
```

Only if no approved config exists and the genuine evidence paths have been reviewed, invoke:

```fish
prepare_private_controller_config
```

The generated private config is outside Git. Existing `hermes` SSH alias/config and named `http://hermes:4566` endpoint are reused; adjust only in the private file if your approved controller settings differ. Do not publish its contents, environment, qualification evidence or workspace. No real AWS identity is used; existing DynamoDB locking is retained and no backend migration occurs.

## Subsequent live A → B → A acceptance — separate operator authorization required

These commands are prepared for a later approved maintenance window. Keep the same clean reviewed checkout, `CI_RUN` and private config. A new plan suspends all nine ASG processes, so do not invoke it merely to test publication. Existing private lease ownership and state locks must be clear. Existing A/B isolated qualifications and earlier live acceptance are reused; do not rebuild, restart Floci, alter catalogs or repeat smoke qualification.

Define the common exact-plan authorization/apply/verification function once:

```fish
function authorize_apply_and_verify
    test (git rev-parse HEAD) = "$REVIEWED_SOURCE_COMMIT"; or return
    read --local --prompt-str 'After private plan review, type the exact authorized saved-plan SHA256: ' authorized_sha; or return
    string match --quiet --regex '^[0-9a-f]{64}$' -- "$authorized_sha"; or return
    python3 scripts/floci-private-deploy.py apply --config "$FLOCI_PRIVATE_CONFIG" --run "$RUN_ID" \
        --release "$RELEASE" --approved-sha256 "$authorized_sha"; or return
    python3 scripts/floci-private-deploy.py verify --config "$FLOCI_PRIVATE_CONFIG" --run "$RUN_ID" --release "$RELEASE"
end
```

**First B:** invoke only after explicitly authorizing maintenance for the qualified B release.

```fish
function plan_qualified_b
    test (git rev-parse HEAD) = "$REVIEWED_SOURCE_COMMIT"; or return
    set -g RELEASE B
    set -g RUN_ID (date -u +%s)-1
    python3 scripts/floci-private-deploy.py plan --config "$FLOCI_PRIVATE_CONFIG" --run "$RUN_ID" \
        --release "$RELEASE" --ci-run "$CI_RUN" --authorize-maintenance
end
```

Only during the separately approved B maintenance window:

```fish
plan_qualified_b
```

Stop and inspect the new private saved plan: correct immutable B digest/AMI/startup, no profile, all nine suspensions retained, zero infrastructure additions/deletions/replacements and only intended compute updates. Then explicitly invoke:

```fish
authorize_apply_and_verify
```

Require a new managed B instance on its numeric template, old A termination/target removal, healthy target, all five actual ALB endpoints, exact release/runtime identity, unchanged isolation/security, persisted checksum/unlocked state and empty-maintenance 0/0/0 convergence. Keep private sanitized acceptance and source/CI/hash authorization records. Stop on any failure; do not blindly rerun apply, clear the lease, resume processes or roll back.

**Then original A:** only after B passes and the operator separately authorizes rollback maintenance, generate a new plan and authorize its own hash.

```fish
function plan_original_a
    test (git rev-parse HEAD) = "$REVIEWED_SOURCE_COMMIT"; or return
    set -g RELEASE A
    set -g RUN_ID (date -u +%s)-1
    python3 scripts/floci-private-deploy.py plan --config "$FLOCI_PRIVATE_CONFIG" --run "$RUN_ID" \
        --release "$RELEASE" --ci-run "$CI_RUN" --authorize-maintenance
end
```

After B acceptance and separate rollback maintenance authorization:

```fish
plan_original_a
```

Stop for original A plan review, then separately authorize its own hash:

```fish
authorize_apply_and_verify
```

Require equivalent new managed A/target/ALB/release/security acceptance and final convergence. The functional 300-second budget result is separate from functional success; this driver does not sample application outage and does not replace previous measured evidence. The catalog-maintenance 457.1-second breach remains open. Local operator authorization is **not independent reviewer approval**; the optional Enterprise workflow is not used or bypassed.

Use the exact hosted CI report for mocked negative-path results (CI/state/hash/evidence/authorization/verification failures). Do not run another full suite or inject live faults for publication; the existing 17 affected offline tests and 24 controller/suspension evidence are reused. No runner registration, workflow dispatch, repository migration or subscription purchase is part of this procedure.
