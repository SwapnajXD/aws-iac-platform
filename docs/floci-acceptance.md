# Persistent Floci infrastructure, deployment and rollback acceptance

Infrastructure accepted from 2026-12-15 UTC evidence; Artemis CI/CD accepted on 2026-12-16. This is the sanitized publication record for Floci 2.6.0, dev, region `ap-south-1`. Existing evidence was consolidated; no runtime operation or completed test was repeated for this closeout.

## Final decision — 2026-12-20

**GO: the agreed local Floci infrastructure and lifecycle scope is complete.**
Final Release A application verification passed all five actual ALB endpoints,
release/runtime identity, managed membership/target health, guest isolation and
bounded sanitized logs. Final Terraform convergence is **0 add / 0 change /
0 destroy / 0 replace**, state serial **14**, lineage unchanged, backend checksum
valid, prior state history retained and backend unlocked.

| Final milestone | Retained evidence reviewed for closure |
| --- | --- |
| Guarded recovery | Verified cold backup, one existing-container start, state/release/application/guest preservation acceptance |
| Systemd supervision | Running container adopted without interruption/recreation; active/enabled supervisor, Docker restart `no`, same container |
| Controlled restart | Application recovered in **39.729 seconds against 300 seconds**; data/catalog/network and unrelated resources preserved |
| Scoped cleanup/redeployment | Saved cleanup applied once at serial 13; exactly one ASG creation restored A at serial 14; launch-template version 8 and other managed resource identities preserved |
| Final lifecycle acceptance | Private final summary and Ansible acceptance PASS; full convergence and state/history/locking accepted |
| Maintenance ownership | Original lease archived after successful acceptance; active lease absent |

The final summary, final Ansible acceptance, state metadata and archived lease
were inspected locally. Restart timing and previously accepted deployment,
observability and notification results are reused from retained receipts and
operator confirmation. No live checks or acceptance tests were repeated for this
publication. Private receipts, hashes identifying private profiles, inventory and
operator paths are intentionally not included.

The sections below retain **historical release and timing evidence**. Serial 12
in the earlier CI/CD record describes that earlier acceptance; final serial is
14 after the scoped ASG lifecycle cycle. The architecture remains private
EC2-model ASG guests behind an ALB. Both release transitions used the same target
group; no blue/green listener switch or zero-downtime release is claimed.

**Known limitation:** earlier catalog maintenance recovered functionally but its
457.1-second outage exceeded 300 seconds. This historical breach remains
unremediated and is not relabeled as passed by later recovery results. It and
extended soak/telemetry/boot testing are outside the completed portfolio scope.
**Real AWS deployment is deferred until an account is available.** Local success
does not establish AWS IAM, SSM, ECR, CloudWatch, availability or production CD.

## Exact public release identities

Both are existing, immutable GHCR releases from the separate `SwapnajXD/DeployLab` repository. ECR publication remains unverified; these records are not an AWS ECR handoff.

| Field | Release A | Release B |
| --- | --- | --- |
| Source commit | `2bd8bca76f92c465fcba8a9d512fd01b5ca8a1a5` | `f86471d3ee89934e242319d6c1a9d96c8b1bab2e` |
| Version | `v0.0.0-sha.2bd8bca76f92c465fcba8a9d512fd01b5ca8a1a5` | `v0.0.0-sha.f86471d3ee89934e242319d6c1a9d96c8b1bab2e` |
| Build time (UTC) | `2026-12-12T17:20:13Z` | `2026-12-11T15:06:53Z` |
| GHCR URI | `ghcr.io/swapnajxd/deploylab@sha256:8f936a5ae77ce956a89aace108f015d1a7a9c6b79eb6e79ecf2409fc006c8060` | `ghcr.io/swapnajxd/deploylab@sha256:0e8f387a59341d232f3ed8c883efc6e4c440bb9c2c31d518eb2b232c39e3f881` |
| Publisher image configuration ID | `sha256:39b96bbdf72bf7acfab77f8d905914aaa988bb8e80383a4d622dd68ae1a64708` | `sha256:6727ae338eb58743e6d7c2e25d7dc61b882419be8050c93d3805f873a97875b3` |
| Deterministic Floci AMI | `ami-b31ea5936cd4a61b1` | `ami-403381ee7522bdc13` |
| Successful publisher CI | [49003048961](https://github.com/SwapnajXD/DeployLab/actions/runs/49003048961) | [48809730543](https://github.com/SwapnajXD/DeployLab/actions/runs/48809730543) |

Authentic publisher/security artifacts, registry manifests/configuration and genuine Docker inspection were checked. Existing CI scan evidence reported no fixable HIGH/CRITICAL findings at publication; no new scan or current-vulnerability claim is made. Both releases passed the isolated-v2 qualification before persistent deployment. B obtains instance identity through bounded IMDSv2 discovery; A also supports validated `EC2_INSTANCE_ID` injection. Neither release was patched or rebuilt.

The active combined catalog has **33 mappings**: the exact 31 bundled Floci entries plus A and B. Catalog generation preserved the bundled default, aliases and every existing mapping. A → B → A changed desired release inputs, not catalog mappings. Generated bundles/catalogs remain private; the reviewed generator and vendored upstream catalog are publication candidates.

The final convergence check explicitly selected the accepted A release bundle and empty maintenance input. Committed defaults preserve the Nginx fallback; always provide the intended release var-file before a future native DeployLab plan.

## Historical operator-run transitions (2026-12-15)

| Transition | Template change | State serial | Reviewed apply | Functional recovery from resumption | Sampled ALB outage | Sampled upper bound | 300s budget |
| --- | --- | --- | --- | --- | --- | --- | --- |
| A → B | 4 → 5 | 8 → 9 | 0 add, 2 update, 0 delete/replace | 19.519s (about 19.5s) | 10.002s (about 10s) | 11.002s (about 11s) | PASS |
| B → original A | 5 → 6 | 9 → 10 | 0 add, 2 update, 0 delete/replace | 19.513s (about 19.5s) | 10.001s (about 10s) | 11.002s (about 11s) | PASS |

Functional recovery means the new ASG-managed instance was running/InService/Healthy, the old instance terminated and old target was removed, the sole new blue target was healthy on TCP 8080, and all five actual ALB endpoints passed release/identity checks. Instances changed on both legs; no unmanaged instance was launched. The original accepted A bundle restored the exact A digest and startup adapter through a new numeric template version, rather than returning the ASG pointer to historical version 4.

The actual ALB DNS/listener was exercised from the private controller route with the ALB Host header. HTTP 200 was required for `/`, `/healthz`, `/readyz`, `/version` and `/api/runtime`. Version, full commit, digest, baked build time and dev environment matched the selected release; runtime instance ID, region and AZ matched the actual EC2 record. No fabricated identity or guest-local HTTP substitute was accepted.

Outage sampling used one-second requests to the actual ALB `/readyz`. Observed outage is first failed sample to first recovered sample; the conservative bound is last-good sample to recovered sample. Historical recovery timing starts at explicit ASG resumption and ends after functional verification. These are sampled measurements, not exact packet-level timings. Both application legs passed both budget comparisons, independently of functional acceptance.

## Accepted Artemis CI/CD transitions (2026-12-16)

Credential-free **GitHub-hosted CI** passed for exact source [`168179ec436506bdabf51eebb7bcc04068424936`](https://github.com/SwapnajXD/aws-iac-platform/commit/168179ec436506bdabf51eebb7bcc04068424936), [run 49804051179](https://github.com/SwapnajXD/aws-iac-platform/actions/runs/49804051179), attempt 1. **Artemis executed CD** with the published controller against private Floci. GitHub did not execute these deployments. The optional Enterprise deployment workflow remains unvalidated.

| Controller transition | Numeric template | State serial | Reviewed apply | Controller recovery | Sampled ALB outage | Sampled upper bound | 300s budget |
| --- | --- | --- | --- | --- | --- | --- | --- |
| A → B | 6 → 7 | 10 → 11 | 0 add, 2 update, 0 delete/replace | 30.529s | 10.002s | 11.002s | PASS |
| B → original A | 7 → 8 | 11 → 12 | 0 add, 2 update, 0 delete/replace | 27.830s | 10.002s | 11.002s | PASS |

Each leg required separate explicit maintenance authorization and then authorization of its reviewed saved-plan SHA256 within its 30-minute validity window. Apply revalidated exact-source CI, release/input hashes and state freshness/locking. Both retained all nine suspensions during apply, verified the numeric template's qualified AMI/startup/no-profile/IMDS controls before resumption, and checked that all suspensions were actually cleared. Local operator authorization is not independent reviewer approval.

Both replacements were ASG-managed. Previous instances terminated and old targets disappeared; new targets were healthy. Controller-only Ansible verified all five actual ALB endpoints, exact release digest/commit/build/environment, actual emulator instance/region/AZ, non-root execution, credential isolation, SG enforcement and loopback-only helpers. Final A is the original immutable release above. Managed infrastructure identities and state lineage were preserved, checksum valid, backend unlocked, convergence **0/0/0**, maintenance inputs `[]`; lease clearance occurred only after successful verification and recovery-budget checks.

Controller recovery measures from the pre-resumption gate through Ansible acceptance, convergence and state checks, including controller overhead. A separate bounded private sampler queried actual ALB `/readyz` approximately once per second with a two-second request timeout, starting before apply; it used the same first-failure/first-recovery and last-good upper-bound methodology as B acceptance. All five endpoints were checked by Ansible. Sampling is not built into the published driver; raw samples and checksummed acceptance reports stay private. The measured outage excludes any zero-downtime claim.

The ASG void-response fix was exercised on both legs: successful empty suspend/resume replies are accepted only for those mutation operations (plus the existing missing-item DynamoDB exception), exit status is checked first, required structured replies remain strict and actual suspension postconditions remain mandatory. Hosted offline negative-path evidence covers invalid/stale plans, failed/missing CI, invalid release evidence, absent authorization and failed verification; no new live fault injection is claimed. See [controller gates and guarded failure recovery](floci-private-cicd.md#stage-sequencing).

## Catalog maintenance result — separate budget failure

| Operation | Application outage | Sampled upper bound | Budget | Outcome |
| --- | --- | --- | --- | --- |
| Persistent combined-catalog activation with A recovery | **457.1s** | **458.1s** | 300s | **BREACH: 157.1s over budget**, functional recovery passed |

The full measured outage includes paused verification/resumption gates; those intervals are not subtracted. State remained byte-for-byte unchanged at serial 8 during catalog maintenance, with a valid backend checksum and no active lock. Fresh logical and cold backups were retained privately. The backup read used Docker's archive API to include protected TLS data without changing host permissions; backup contents and private keys are not published.

Graceful Floci shutdown stops running EC2 guests and persists them as stopped. Startup reconciliation prunes stale ASG membership and deregisters targets even while all nine processes are suspended. Explicit resumption then allows the same ASG to replace the stopped guest using its selected A template. No state editing, force-kill of Floci, manual instance launch or infrastructure recreation was used. The original-catalog recovery path was prepared but unnecessary. This measured maintenance failure must be remediated and remeasured in a separately approved window before claiming maintenance-budget acceptance.

## Security verification and validation boundaries

- Guests and application processes ran as UID/GID **10001**, unprivileged, with zero effective/permitted application capabilities, no added guest capabilities, and `NET_ADMIN`/`NET_RAW` dropped.
- No application host mounts, Docker socket, published guest ports, public IP or instance profile. Child AWS credential variables were absent; only configured `AWS_REGION` remained. Experiments stayed disabled; release metadata was preserved.
- SG enforcement remained enabled. Existing ALB-SG ingress was retained; the emulator-only proxy rule was TCP 8080 from one operator-selected private `/32`. The dedicated helper network and effective loopback-only helper publication were verified. No public app/SSH ingress or whole-subnet exception was added.
- Isolated-v2 runs used fresh UUID ownership namespaces and fail-closed resource/port guards. Cleanup verified ownership, tags and relationships before removing only isolated resources. Persistent namespace and access settings were preserved.
- Every deployment applied the reviewed saved plan with all nine suspensions retained; numeric template/image/startup/no-profile checks preceded explicit resumption. Final maintenance inputs are empty, preventing stale overrides from re-suspending the ASG. Final convergence is strict 0/0/0 with zero replacements; no `ignore_changes` workaround was introduced.

**Locally validated:** catalog determinism/preservation/collision rejection, metadata failure handling, startup rendering, dev-only input/SG/suspension guards, AWS/Nginx preservation, mock Terraform tests and affected backend-free validation. Existing evidence is reused; local validation does not prove runtime behavior.

**Emulator validated:** both isolated releases; persistent Terraform infrastructure/state; catalog activation and A recovery; A → B → A managed replacement, healthy actual ALB traffic, release/runtime identity, isolation checks and strict convergence. Successful release rollback does not prove failure-triggered automatic rollback, application self-healing, CloudWatch delivery, canonical Ansible/SSM deployment or GitHub-executed Floci CD. Artemis controller CI/CD is accepted separately above.

**Real AWS pending:** approved IAM/OIDC, ECR handoff/publication, artifact and SSM transfer buckets, S3 native locking, SSM agent/controller path, Docker/Ansible bootstrap and idempotence, IMDS/credential isolation, real ASG health/warmup/replacement, monitoring/logging/alerts, costs and cleanup. Floci uses DynamoDB locking; AWS remains on native S3 locking with Terraform >=1.10. Blue/green remains deferred.

Floci overrides guest CMD with `tail -f /dev/null`; the application is a background process, so a running container/ASG InService/refresh Successful is insufficient proof of readiness or self-healing. IMDS identity remains reachable in the guest; the tested credential endpoint was denied/absent with no profile. This is not equivalent to AWS host/container IMDS isolation. A configured 90% minimum healthy capacity and 180-second warmup did not prevent terminate-before-replace emulator outage.

## Evidence retention and publication

This record intentionally omits live instance/container IDs, state lineage, actual bucket/ARN/network addresses, operator paths, raw API output, controller environment, backups, state and saved plans. Public release identities above are retained for reproducibility. Raw evidence and a checksummed provenance ledger are held under ignored `artifacts/` and in the private operator evidence store; they must not be force-added to Git. Existing acceptance JSON, transition samples and backend/checksum records support this summary. See [publication review](publication-review.md) and [status/checklist](STATUS.md).
