# Portfolio screenshots — final integration and collection reference

The subsequent real AWS demonstration screenshots are integrated in the [AWS evidence index](aws-evidence.md). This guide documents the earlier Floci collection.

**Collection is complete.** All six supplied captures are integrated below;
no additional screenshots or live acceptance runs are required. The capture
recipes are retained as reference, not outstanding work.

Use the accepted screenshot storyboard in [portfolio.md](portfolio.md). Collect
the current dashboard views and **retained** acceptance excerpts; do not redeploy,
restart, rerun verification, fire alerts, generate load or create a new tunnel.
This is presentation work, not another acceptance run.

The operator's ignored companion at
`artifacts/portfolio-screenshots-20261220/PRIVATE-COLLECTION.md` supplies the exact
private URLs and local receipt-viewer commands. Those addresses, paths and the
viewer stay private. This public guide uses `$GRAFANA_URL` for the existing base
URL and `$SCREENSHOT_TOOLS` for the private companion directory.

## Capture once, publish redacted copies

On the existing Artemis Wayland session, `grim` and `slurp` are available. In
Bash, from the project root, prepare private storage:

```bash
umask 077
export SCREENSHOT_TOOLS="$PWD/artifacts/portfolio-screenshots-20261220"
export PRIVATE_SHOTS="$SCREENSHOT_TOOLS/raw"
mkdir -p "$PRIVATE_SHOTS"
```

For each view, set the filename from the table and select only the relevant
browser/terminal content. Run the capture from another terminal so the command
does not replace the output you want to photograph:

```bash
# Example: select the visible dashboard, excluding address bar and desktop chrome.
grim -g "$(slurp)" "$PRIVATE_SHOTS/03-observability.png"
```

Use the existing desktop selection tool if Wayland capture is unavailable; do
not install or reconfigure software. Crop browser tabs/address bars, the desktop,
terminal prompts and unrelated services. Keep the original privately. Apply
opaque redaction to a copy before export; blur alone can leave text readable.

## Shot list and README placement

### Final integrated exports

Every supplied capture was visually inspected for credentials, addresses,
hostnames, personal identifiers and sensitive infrastructure details. Embedded
metadata was reviewed as well. The exports use these consistent public paths:

| Export | README placement | Treatment and interpretation |
| --- | --- | --- |
| [Application overview](images/portfolio/03-observability.png) | After **Verified results** table | Existing Grafana export reused unchanged; controlled demonstration GET traffic, not production traffic |
| [Deployment/rollback](images/portfolio/02-release-rollback.png) | After **Delivery flow** | Blank terminal margin and prompt cropped; formatted summary derived from retained receipts |
| [Final lifecycle](images/portfolio/07-lifecycle-closure.png) | After **Technology and engineering decisions** | Original pixels retained; formatted retained-receipt summary, not a fresh verification run |
| [Collector/logs](images/portfolio/04-collector-and-logs.png) | Collapsed supporting evidence under **Verified results** | Existing Grafana export reused unchanged; visible evicted-batches counter does not establish loss-free logging |
| [Telegram firing/resolved](images/portfolio/05b-telegram-firing-resolved.png) | Same supporting block | Synthetic end-to-end delivery test; unique test IDs and internal links opaquely redacted, avatar/unused space cropped; states/timestamps preserved |
| [Supervisor/recovery](images/portfolio/06-supervisor-recovery.png) | Same supporting block | Original pixels retained; uninterrupted adoption precedes a separate controlled restart with 39.729s application recovery |

The retained receipts agree with the terminal summaries: A → B recovery 30.529s,
B → A 27.830s, supervisor recovery 39.729s/300s, final serial 14, 38 managed
resource instances and the selected release commit. Those aggregate/public
release fields are suitable for publication; raw inventories and private profile
or backend values are not included.

Pixel comparison verified that crops preserve the original pixels and Telegram
pixels outside the declared opaque redactions are unchanged. No text, metric or
graph value was regenerated. The two Grafana assets are reused, not duplicated.
Original uploads stay in ignored `ss/`; private receipts and editing review data
stay in ignored `artifacts/` and the operator store. No live check, traffic run,
restart or acceptance test was performed for integration.

The saved dashboard's **5xx ratio** field now explicitly uses `min=0`, `max=1`
with its existing `percentunit`, matching the captured **0–100%** visualization.
Only repository display bounds changed; PromQL, datasources, alerts and live
monitoring configuration were not modified. The capture still shows zero 5xx.

Keep the README concise: use **02, 03 and 07** as the three primary images.
Supporting images belong in one collapsed evidence block or this linked guide.
The architecture/delivery diagrams already render natively in the README.

The six filenames in the completed inventory above are canonical. Native
architecture/delivery diagrams remain in the README; the optional diagram,
alert-rule and CI capture recipes below are reference only, not missing assets.
Public images live under `docs/images/portfolio/`. README links are relative to
the repository root; links in this guide are relative to `docs/`.

## 01 — Architecture and delivery diagrams

Open these merged README views:

- Architecture: <https://github.com/SwapnajXD/aws-iac-platform#architecture>
- Delivery: <https://github.com/SwapnajXD/aws-iac-platform#delivery-flow>

Scroll to the rendered Mermaid diagram; use its expanded view if offered and
capture only the diagram. Keep the Floci/model boundary text in the surrounding
presentation or caption. No infrastructure URL or credential is needed.

Caption: **“Floci-validated infrastructure model and ownership; AWS deployment deferred.”**

## 02 — Deployment and rollback evidence

Use the already prepared local viewer; it reads only allowlisted fields from the
existing A/B/rollback and final application receipts:

```bash
python3 -B "$SCREENSHOT_TOOLS/render-evidence.py" releases
```

Capture A → B PASS, B → A PASS, measured recovery, zero convergence and the final
A HTTP statuses. The final HTTP statuses are **retained acceptance**, not new
requests. No directly usable application browser URL was retained: the accepted
ALB checks used the emulator's private transport and Host header. Do not invent
an Internet ALB URL or expose/forward a port for this shot.

Caption: **“Retained A → B → A acceptance: 30.529s / 27.830s recovery; final A endpoints HTTP 200. Releases had interruption.”**

Hide terminal prompts, private paths, resource IDs, backend identifiers, registry
references and private plan/profile hashes. The viewer omits them by design.

## 03 — Current Grafana overview

URL: `$GRAFANA_URL/d/floci-deploylab?orgId=1&from=now-30m&to=now`.

1. Open the existing authenticated Grafana session. Navigate **Dashboards** and
   search **Floci DeployLab (single instance)**, or open the URL above.
2. Select **Last 30 minutes** and turn automatic refresh **Off**. Do not save or
   edit the dashboard.
3. Frame **Availability through ALB**, **Healthy targets / desired capacity**,
   **Collector component health**, request rate and error ratios. Capture the top
   overview; a second crop may include log health if useful.
4. Leave genuine idle/No data panels as they are. The p95 panel explicitly allows
   idle No data. Do not generate requests or change queries to make a graph busy.

Caption: **“Current single-instance Floci metrics: availability, target capacity and collector health.”**

Redact management URLs/IPs, private target/instance labels, datasource identities
and unrelated dashboards. Do not imply that a current view proves earlier outage
timing or long-term retention.

## 04 — Sanitized Loki application records

Start from the same dashboard URL, find **Sanitized application and controller
events**, then choose the panel menu's **Explore** action. This carries its
existing Loki datasource into Explore; do not create/reconfigure a datasource.
The Explore landing URL is `$GRAFANA_URL/explore` if navigating manually.

Use the existing application-only stream in **Code** mode:

```logql
{job="floci_deploylab",environment="dev",source="application"} | json
```

Choose **Last 24 hours**, refresh **Off**, and run this read-only query once.
Keep a small group of existing `server_listening` or `http_request` records with
event/level/method/route/status. Do not expand raw details or controller events.
If recent records are absent, select the retained final acceptance window supplied
in the private guide. If retention has expired, use an existing screenshot or the
retained sanitized-log acceptance excerpt; do not regenerate traffic/logs.

```bash
python3 -B "$SCREENSHOT_TOOLS/render-evidence.py" logs
```

Capture that fallback as `04b-retained-log-receipt.png` and caption it **retained
verification log excerpt, not a fresh Loki view**.

Caption: **“Existing allowlisted application records in Loki; collected through the private observer and Alloy.”**

Hide `filename` paths, stream identities, instance/run IDs, host labels and any
unrelated log content. Sanitized ingestion is not blanket permission to publish
all labels or a full Explore export.

## 05 — Alert rules and existing Telegram delivery

Rule-list URL: `$GRAFANA_URL/alerting/list`.

Navigate **Alerting → Alert rules**, filter folder **Floci** / group
**floci-deploylab**, and capture only this project's rule names/statuses. Use
the actual current state; do not enable, pause, edit or evaluate a test rule.
Avoid contact-point/notification-policy configuration screens.

For delivery evidence, open <https://web.telegram.org/> in the existing session
and select the existing project alert conversation. Locate the retained test
messages on **2026-12-17, 21:31 and 21:36 IST** (16:01 and 16:06 UTC). The private
guide supplies the exact search identifier. Capture the firing and resolved
messages together, retaining the actual timestamps.

Do not send a new message, call a bot API or trigger an alert. If the pair cannot
be found, display the existing operator-confirmation receipt instead:

```bash
python3 -B "$SCREENSHOT_TOOLS/render-evidence.py" alerts
```

Caption actual messages **“Historical Telegram firing/resolved delivery, 2026-12-17.”**
Caption the fallback **“Retained operator-confirmed delivery record; original helper failure is a separate fact.”**
Never present the receipt as a screenshot of messages.

Redact chat/user/bot identities, phone numbers, message links, token-bearing URLs,
private hostnames/IPs and unrelated conversations. Keep project rule/status,
severity and timestamps. The earlier helper failed even though delivery was
separately operator-confirmed; do not silently relabel that helper as PASS.

## 06 — Supervisor and controlled recovery

The private companion provides one **optional read-only** SSH command selecting
only systemd active/enabled status and Docker running/restart-policy fields.
It performs no restart or health test. Skip it if existing authentication is
unavailable; do not change permissions or provision credentials for a screenshot.

Display the retained successful measurement separately:

```bash
python3 -B "$SCREENSHOT_TOOLS/render-evidence.py" recovery
```

Capture **39.729s / 300s**, enabled supervision and one controlled restart.
Clearly label any live status crop **“Current read-only status”** and the timing
crop **“Retained controlled restart acceptance.”** Do not replay the restart or
infer host reboot/automatic application recovery from this evidence.

Caption: **“Systemd owns Floci lifecycle, Docker restart policy no; retained application recovery 39.729s against 300s.”**

Hide login prompts/addresses, usernames, paths, full container IDs, journal output,
profile contents and `docker inspect` payloads. Do not omit the distinction between
the lease retained during restart and its later final release.

## 07 — Final lifecycle closure

```bash
python3 -B "$SCREENSHOT_TOOLS/render-evidence.py" lifecycle
```

Capture GO, cleanup/redeployment PASS, application acceptance, zero convergence
actions, serial 14, preserved resources/supervisor, retained state history,
archived original lease and absent active lease. Backend checksum/unlocked
acceptance is attributed to the final receipt, not a fresh backend query.

Caption: **“Retained final lifecycle acceptance: Release A redeployed, zero-change convergence, state/history preserved, original maintenance lease archived and released.”**

No Terraform command is needed. Do not print state/lineage values, version IDs,
bucket names, ARNs, plans, private lease owner/path, backups or profile hashes.

## 08 — Optional hosted CI screenshot

Existing accepted run:
<https://github.com/SwapnajXD/aws-iac-platform/actions/runs/49804051179>.

Open the **checks** job, showing the existing green Terraform validation,
Ansible/configuration and security-check steps. Do not click **Re-run jobs** or
dispatch any workflow. Frame the job summary rather than raw log/environment
dumps. Crop account navigation and any unrelated repository details.

Caption: **“Credential-free hosted source CI for the accepted controller revision; deployment ran through the trusted local operator-authorized controller.”**
This historical run is not the current branch's CI result and is not CD approval.

## Export and final README assembly

Use a local image editor to crop and apply opaque redaction. Inspect the exported
pixels at full size, including chart legends, tooltips, notification text and
terminal margins. Export only the reviewed copy as PNG to
`docs/images/portfolio/`. Strip metadata from that copy, then inspect it again:

```bash
# Set this to one reviewed export, never the raw original.
exiftool -all= -overwrite_original "$REDACTED_EXPORT"
exiftool -a -G1 -s "$REDACTED_EXPORT"
```

Do not publish raw captures, the private companion or receipt files. Add the
three primary images at their mapped locations with the captions above. Put logs,
alerts and recovery in a `<details>` block titled **Supporting acceptance
evidence**; keep the existing Floci/AWS limitations immediately accessible.
Screenshots illustrate retained/current evidence; they do not replace its
acceptance provenance or turn the project into production AWS validation.
