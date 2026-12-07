# ADR-0041: Public updates land as a new commit on top

- Status: Accepted. It settles a step ADR-0039 left open ("Later public updates are new exports by the same tool, each on its own Y"). It changes nothing that needs a Y: each update still needs Jeff's own Y naming its commit id.
- Date (UTC): 2026-12-07 · Deciders: build lead (Opus), Fable (review); Jeff approves each update by its Y · Proposer: build lead (Opus)
- Item / step: C (outside the Must budget) · after stage 17
- Sources: ADR-0039, ADR-0040, `tools/release/export_public.py`

## Context

`bindline-public` is public with one commit, `a14986b` (ADR-0040). The first update, the public README and graphics work Jeff asked for on 2026-12-07 ("make the public repo absolutely top tier content wise and visually"), needs a way to land. There are two:

- **Replace `main` with one new commit.** This keeps the repository one commit, but it is a force-push to a public `main`. It breaks every clone, fork and link to the old commit.
- **Add a new commit on top.** The public history grows one commit per export. Every earlier public commit stays reachable.

## Decision

Each public update is one new commit on top of the current public `main`:

1. The lead exports the private commit as ADR-0039 steps 2 to 5 describe. The checks of step 6 run on the new export, and Fable reviews it.
2. In a fresh clone of the public repository, the lead replaces every tracked file with the export's files.
3. The lead commits with the identity and message form that ADR-0039 fixed: author and committer "Bindline" with the owner's GitHub noreply address, a UTC timestamp (the first export used a whole hour), and the message "Bindline public release (export of private commit <id>)".
4. The lead checks that the new commit's tree equals the tree of the same export committed alone, and that its only parent is the public `main` it was made on.
5. Jeff's Y names the new commit id. On that Y alone, the lead pushes it as a fast-forward. A push is never forced.
6. After the push, the lead checks that the remote `main` is that commit id with that tree, as ADR-0039 step 7 does.

`PROVENANCE.md` now says that each commit on `main` is one export, and that the file describes the latest, in place of "a one-commit export". The scan of every commit message (`--all-history-messages`) covers the earlier commits too.

## Consequences

- The public history shows when each export was made, and from which private commit.
- An old public commit's `PROVENANCE.md` still describes its own export.
- **The keyed scan.** It stays Jeff's (ADR-0008, ADR-0040). The lead runs it only if Jeff says so in that update's ask.

## Hours estimate 0.5 h (this ADR and the wording change; item C) · actual pending (filled by the weekly roll-up PR from the hour log, not by the author)
