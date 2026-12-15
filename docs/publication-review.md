# Publication review — 2026-12-16

Focused review of the existing uncommitted Floci work and documentation closeout. No files were staged, committed or pushed. No build, runtime test, Terraform plan/apply or remote operation was performed for this review. Runtime/test evidence is reused, not rerun.

## Publication candidates

These groups are suitable for selective review/staging after the normal code-review/CI gate; this is not a blanket approval of every untracked file.

| Group | Reviewed source paths | Finding |
| --- | --- | --- |
| Documentation and boundaries | `.gitignore`, `README.md`, `PROJECT_SPEC.md`, `docs/STATUS.md`, `docs/floci-acceptance.md`, `docs/floci-deploylab.md`, `docs/operations.md`, `docs/ci-cd.md`, this review, `ansible/README.md` | Current acceptance, exact public release identities, budget breach, deferred work and private-data boundaries documented |
| Dev selection and inputs | `environments/dev/main.tf`, `variables.tf`, reviewed non-secret `terraform.tfvars`; `environments/dev/tests/*.tftest.hcl` | Opt-in release path, fail-closed metadata, private /32 and maintenance guards; default Nginx preserved |
| Linux fallback examples | `environments/staging/terraform.tfvars.example`, `environments/prod/terraform.tfvars.example` | Only emulator Windows-to-AL2023 reference correction; no staging/prod deployment acceptance |
| Compute adapter | `modules/compute/{main.tf,variables.tf,README.md,floci_deploylab.py.tftpl}`, `tests/floci_deploylab.tftest.hcl`, `tests/floci_suspensions.tftest.hcl` | Non-root native guest startup; no profile, credentials, Docker/socket/systemd requirement; AWS path and empty suspension default preserved |
| ALB adapter | `modules/security/{main.tf,variables.tf,README.md}`, `scripts/fixtures/floci_alb.tftest.hcl` | Existing ALB SG rule retained; opt-in dev-only TCP 8080 from one private /32; no public/subnet exception |
| Catalog provenance | `floci/2.6.0/{image-catalog.yaml,LICENSE,README.md}` | Exact reviewed upstream source, MIT license/provenance; distinct from generated release catalogs |
| Offline tooling and runtime guards | `scripts/generate-floci-catalog.py`, `floci_image_evidence.py`, `floci_smoke_isolation.py`, `floci-deploylab-smoke.sh`, `floci-deploylab-cleanup.sh`, `test-floci-deploylab.py`, `test-floci-alb.py`, `test-floci-smoke-isolation.py` | Trusted evidence consistency checks, deterministic catalog, UUID/ownership/loopback guards and scoped cleanup; live execution is explicit, not a PR side effect |
| PR validation | `.github/workflows/pull-request.yml` | Added offline/mocked adapter/SG/isolation checks and shell syntax only; no AWS credentials/OIDC or live emulator startup |

Terraform runtime/backend/IAM changes outside these existing reviewed adapters were not introduced by documentation closeout. The already tracked AWS native S3 locking/backend, real AWS roles and canonical Ansible execution were not changed. No dependency upgrade or new test run is implied by this review.

## Keep out of Git

- **All `artifacts/`:** downloaded CI archives, Docker inspection, raw API output, generated A/B release bundles/catalogs, transfer/smoke/activation kits, operator scripts containing real private paths/addresses, acceptance JSON/logs, private provenance and local status history.
- **State and plans:** raw state JSON, state lineage/bucket/backend inventories, `.tfstate*`, saved binary plans, plan JSON/text/logs, initialized provider/module data, `tfdata`, local `backend.hcl` and generated variable files.
- **Sensitive operational material:** TLS/private keys, credentials/tokens, `.aws`/`.ssh`, controller environment, full instance/container/network/ARN/bucket inventories and cold/logical backups.
- **Other generated data:** archive/image bundles, bytecode/cache, editor/assistant local configuration and logs.

`.gitignore` now covers these paths/file types, including JSON state snapshots that do not end in `.tfstate`. No generated artifact/state/plan/credential file was tracked at review time; adding ignore rules does not remove already tracked data, so that tracked-file check remains part of future publication review. Do not use `git add -f` for ignored operational material or a blanket `git add .`. Keep the tracked root provider lockfiles and licensed upstream catalog tracked.

Private `.tfvars`/`.tfvars.json` overrides are ignored by default; the reviewed non-secret dev defaults have an explicit exception. Example files remain source. The live release is supplied through the accepted private bundle, so future plans must explicitly select it; the committed default remains Nginx.

The public acceptance record contains exact application commits/digests/versions/build times, derived Floci AMIs, numeric template versions, state serial and aggregate results. It deliberately omits live EC2/container IDs, actual helper/management addresses, state lineage, bucket/ARN identifiers, controller environment and operator home/backup paths. Raw provenance and checksums stay in the private evidence ledger. Synthetic test IDs/private-address examples are fixtures; literal dummy `test` credentials in Floci-only code are not real AWS credentials.

## Review findings and remaining publication gates

1. **Correctness boundaries:** root and compute defaults retain no maintenance suspensions; nonempty overrides reject AWS/non-dev use. Release validation fails closed, private /32 rule preserves AWS ALB-SG ingress, and the guest gets no profile or added privileges. ASG refresh configuration remains present; emulator timing is not represented as AWS semantics. These findings combine source review and existing focused/runtime evidence, not a new full security audit.
2. **Workflow exposure:** PR/push checks are unprivileged/offline. AWS artifact publication is manual dispatch with a main/tag guard; Terraform deployment is manual dispatch and relies on configured protected environments/OIDC restrictions. Those external settings were not reverified. A branch/PR does not automatically publish or apply via these workflows. Do not point them at Floci.
3. **Coverage boundary:** all 11 suspension cases passed locally and their root/compute filters are now explicitly selected by PR YAML, alongside offline controller tests. Controller play/role and helper scripts are suitable for publication; private inputs/reports remain excluded. The current diff has no newly verified hosted run; prior operator-reported green CI does not validate this uncommitted revision.
4. **Operational gap:** maintenance recovered functionally but exceeded its budget; raw scripts were revised during execution to read protected backup data through Docker. Publish a reviewed generic runbook, not those private generated scripts or a claim that every maintenance guard has a hosted runtime test.
5. **Completion boundary:** canonical AWS Ansible/SSM deployment, live acceptance of private Floci CI/CD, durable logs/monitoring/failure detection and remaining disposable lifecycle acceptance are open. Successful manual releases do not close them. See [the ordered implementation sequence](STATUS.md#shortest-remaining-implementation-sequence).

Before any later publication, review the exact candidate diff, run the newly affected checks only when code/CI changes warrant them, obtain the applicable hosted CI result, and stage the intended source/docs selectively. Commit/push are not authorized by this closeout.

Closeout checks: `git diff --check` passed; local relative documentation links resolve; focused credential/private-key signature review found no matches in the tracked and nonignored source candidates; no generated state/plan/identity files are tracked. Known live inventory identifiers/addresses/operator paths were removed from the reviewed public documents. Ignore checks cover real generated evidence plus representative state, plan, private-key, credential, archive and variable paths; the reviewed dev defaults, upstream catalog/license and root lockfiles remain eligible for tracking. This is a focused repository/publication review, not a new scanner, runtime test or full security audit.

Private CI/CD addition: `.github/workflows/floci-private-deploy.yml`, `scripts/floci-private-deploy.py`, `scripts/test-floci-private-deploy.py` and `docs/floci-private-cicd.md` are publishable source after review. The existing hosted PR workflow adds only the new offline test invocation. Private controller configuration, qualification pins/registry, deployment workspace, leases, backend snapshots, saved plans and raw/sanitized acceptance reports must remain outside the checkout and GitHub artifacts. AWS deployment/publication workflows are unchanged by this addition. Live private CI/CD acceptance is pending.

## Final publication preparation

[Publication plan](floci-publication-plan.md) assigns all 51 accumulated changed files to six explicit commit groups and provides guarded Artemis Git/PR commands plus manual runner/approval setup. Source secret scan: 168 final tracked/nonignored candidates, zero Gitleaks findings; generated evidence/state/plans/private inventory remain excluded. Read-only GitHub inspection confirmed a private personal repository, no environments, unprotected main and read-only default Actions permissions. Actual subscription tier was unavailable. Organization runner-group access and private required-reviewer entitlement are live blockers, alongside external protections/controller provisioning and hosted CI. Do not assume Pro/Team alone supplies private required reviewers.

The review fixed only private-workflow publication issues: Actions read permission for its private environment preflight and repeatable checkout remote configuration. All 13 affected private deployment tests passed; prior controller/suspension and runtime acceptance were reused. No commits, pushes, runner registration, live dispatch or infrastructure operations occurred. A reviewed source PR is the next action; live acceptance remains NO-GO until manual prerequisites pass.

The later personally owned repository adaptation supersedes the Enterprise setup blocker **for the primary Artemis path only**: credential-free hosted CI must pass for the exact reviewed source commit, then the existing local driver requires explicit maintenance and exact saved-plan hash authorization. The optional Enterprise Actions path retains all independent approval/runner checks. Local authorization is not independent approval. The affected suite now has 17 passing offline tests; exact local A → B → A commands and mocked negative cases are in [the controller guide](floci-private-cicd.md). No subscription/ownership/runner change is needed for Artemis.

Final publication command update: all 51 accumulated changed paths remain assigned once to the existing six groups, now named for the CI-gated Artemis controller. The [fish runbook](floci-publication-plan.md) adds explicit checked-head merge, resulting-main SHA/hosted-CI confirmation, private config assembly from genuine existing evidence and later separately authorized B/A stages. Review scope since the preceding controller adaptation is documentation-only. New command blocks and inline Python are syntax-checked without execution; earlier code/security/validation/acceptance evidence is reused. No staging, commit, push, merge, deployment or infrastructure modification was performed.
