# Final source and portfolio review

The agreed Floci lifecycle is accepted and its maintenance lease released.
Publication does not authorize another deployment or replay historical kits.

## Logical commit scope

| Group | Intended changes |
| --- | --- |
| Reusable supervisor publication | `supervision/floci/` plus ignore rules for private execution kits/notes; implementation bytes unchanged, example/test address synthetic |
| Portfolio overview and evidence | README, architecture, runbook, portfolio copy, current status, acceptance and completion summary |
| Operational and publication reconciliation | Existing adapter/monitoring/controller/operations guidance and focused publication review |

Private evidence, state, plans, actual inventory and credentials are never commit
candidates. Review staged paths explicitly rather than using `git add .`.

## Review and PR procedure

1. Work on a review branch from the accepted base; do not rewrite main.
2. Check public links/anchors and documentation shell/Python syntax without
   executing operational commands. Check unchanged supervisor implementation
   hashes and scan only publication candidates for secrets/private identifiers.
   Reuse accepted tests and Terraform validation; this is not another live run.
3. Commit the logical groups and inspect `git show --stat` and the final diff.
4. Push only the review branch. Open a **draft PR** against main describing the
   completed local results, publication boundary, retained limitations and
   documentation checks. Keep raw evidence and private receipt paths out of the
   PR body. Do not enable auto-merge or merge the PR.
5. Review hosted source CI when it becomes available. This exact revision does
   not inherit an older CI result. No deployment workflow needs dispatching.

For an already reviewed local branch, the publication commands are:

```bash
git log --oneline main..HEAD
git diff --stat main...HEAD
git status --short
git push --set-upstream origin docs/floci-portfolio-closeout
gh pr create --draft --base main --head docs/floci-portfolio-closeout \
  --title 'Present completed Floci platform and lifecycle portfolio' \
  --body-file /private/path/reviewed-pr-description.md
```

Use the actual base ref if `main` is not checked out locally. The PR description
file must contain only the public summary; a private file path is not itself an
artifact to publish. Successful publication is separate from a PR reviewer or
hosted CI accepting it. The branch must remain a review candidate until reviewed.

## Screenshot handling

The [portfolio guide](portfolio.md) identifies the strongest existing evidence.
Publish redacted copies only after checking image content, filename and metadata.
Do not attach dashboards, terminal exports or logs containing private hosts,
IDs, usernames, token-bearing URLs, profiles, state or unrelated HomeLab data.
No new live demo is needed to finish publication.
