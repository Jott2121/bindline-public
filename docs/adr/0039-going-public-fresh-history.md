# ADR-0039: Going public with a fresh history (stage 17)

- Status: Accepted (proposed for Jeff's Y A-116 and merged on it as #286). Stage 17 exited on 2026-12-07 (ADR-0040).
  - That Y approves this plan, its two preparation PRs and the defaults under "For Jeff" below.
  - It approves no change to this repository's `.github/` and makes nothing public.
  - Going public needs a second Y from Jeff, naming the exact public commit id (step 6). Stage 17's Y is never delegated (roadmap stage 17).
- Accepted on Jeff's Y A-116 (#286, 2026-12-07).
- 2026-12-07: Jeff, "Fix and re-export": the export also removes the local time zone outside the frozen files, ADR-0005's Context paragraph, the key-file locations and SECURITY.md's private inventory (tools/release/export_public.py).
- 2026-12-07: updates land as a new commit on top, so "its one commit" below describes the first export only (ADR-0041).
- Date (UTC): 2026-12-06 · Deciders: Jeff (approver) · Proposer: build lead (Opus)
- Item / step: C (outside the Must budget) · stage 17
- Sources:
  - `docs/roadmap.md` stage 17; ADR-0038; ADR-0007; ADR-0010, ADR-0015, ADR-0016, ADR-0018 and ADR-0021 (the tags).
  - `prereg/MANIFEST.sha256`; `prereg/amendments/A-0006-gate-first-scope.md:139-140`; `src/bindline/prereg/guard.py`.
  - `tools/prereg_freeze.py`; `.github/`; `.claude/`; `CLAUDE.md`; `RESULTS.md:11`; `docs/data/release-audit.md`.
  - Fable's reviews of `f68be6b` and of this ADR's first draft.

## Context

- **Where stage 16 left things.** Stage 16 has exited at `f68be6b` (ADR-0038).
- **Jeff's decisions on 2026-12-06.**
  - "Start fresh": the public repository carries none of this repository's history.
  - "Remove them": the two T2 CLI capture files (`data-manifests/t2/cli/capture-20261115T150843Z.json`, `capture-20261115T210423Z.json`) stay out of the public repository. They name his private plugins and connectors.
- **The record leans on this repository's git history.**
  - The pre-registration is proved by the signed tags `prereg-v1` to `prereg-v1-a6`, checked by `tools/prereg_freeze.py verify` in CI.
  - Every scored runner refuses unless a tag lists its protocol (`require_frozen`).
  - RESULTS, the receipts, the ADRs and the hour log cite commit ids, PR numbers and run URLs.
  - About two dozen tests and tools call git.
- **The tree has text that should not go public as it stands.**
  - The owner's surname appears in five tagger lines (ADR-0010:19, ADR-0015:17, ADR-0016:17, ADR-0018:17, ADR-0021:18).
  - The home-folder user name appears in `docs/data/derived-export.md` and `docs/data/mac-session.md`.
  - Private-repository wording appears in public-facing files.
  - Several `.github` and `.claude` files work only for this repository.

## Decision

**This repository stays private, permanently, as the record of provenance.** The public repository is new. Its one commit is an export of a named commit of this `main` (the export commit). This repository's `.github/` does not change.

1. **Tag check (preparation PR 1; tests and tools only, no `.github` change).**
   - `prereg_freeze verify` selects its mode by one marker: `PROVENANCE.md` at the repository root, which only the export creates.
   - With no `PROVENANCE.md`, the full check runs. A manifest that lists amendments while zero `prereg-*` tags are present is a FAIL. This closes today's pass on a tagless clone (`tools/prereg_freeze.py:97-98`).
   - With `PROVENANCE.md` and no tags, provenance mode runs. It checks the manifest against the files, and each recorded tag's manifest prefix digest and line count against the manifest.
   - `PROVENANCE.md` together with any `prereg-*` tag fails closed.
   - Tests that need history or tags skip on the same marker, with one reason. Each of the three cases gets a test.
   - `require_frozen` (`src/bindline/prereg/guard.py`) gets no provenance mode and stays fail-closed. In the public repository no scored runner runs (T1, T3, T4 including its machine step, T6). `PROVENANCE.md` says so.
   - No gate, card or quickstart file changes, so TT-10 stays green.
2. **Export tool (preparation PR 2).** `tools/release/export_public.py` writes a folder holding:
   - the export commit's tree (`git archive`), less the exclusions in step 3;
   - with the step-4 scrubs applied;
   - with the step-3 workflow variants applied;
   - plus a generated `PROVENANCE.md`.

   It refuses on a dirty tree, an unknown commit, a scrub pattern with no match, or a forbidden pattern left after scrubbing, with one stated exemption, `NOTICE`'s copyright line. Its test, which skips on the `PROVENANCE.md` marker so the exported suite does not run it again, runs inside a fresh `git init` of an export of `HEAD` with one commit, as the public repository will be. It checks the exclusions, the scrubs, provenance mode and the local loop.
3. **What ships, per file.**
   - **Excluded:**
     - the two capture files;
     - `CLAUDE.md` and `.claude/`, this repository's agent operating rules;
     - `.github/CODEOWNERS`, `.github/dependabot.yml`, `.github/workflows/main-audit.yml` (its merge-commit audit cannot pass on a single export commit) and `.github/workflows/t4.yml` (the guard refuses it publicly);
     - `tools/blocked_terms.hmac` and the keyed `scan` job, since the key is not shared.
   - **Kept as is:** `ci.yml` as a stated variant, applied by the export tool only: the keyed `scan` job removed, `ci-ok`'s `needs` without it, zizmor not given the excluded `dependabot.yml`, and the header comment updated; `audit.yml`; `.github/allowed_signers` (a key with no email); `.github/pull_request_template.md`.
   - **Everything else ships**, including `docs/killlog/` with its hour log, subject to "For Jeff" below.
4. **Scrub rules, applied by pattern over the whole exported tree.**
   - The surname and the home-folder user name are replaced everywhere: "the repository owner", `<your clone>`, `<your data root>`.
   - The tagger lines lose their names and UTC offsets.
   - The first name "Jeff", which names the approver role across the frozen protocols, stays. So does `NOTICE`'s copyright line, since the licence needs a holder.
   - Public-facing private-repository wording is rewritten in `README.md`, `WRITEUP.md`, `SECURITY.md` and `docs/guide/install.md`.
   - Process records (`CONTRIBUTING.md`, `docs/roadmap.md`, `docs/video-script.md`, ADRs) keep their wording. `PROVENANCE.md` says they describe the private build.
   - `PROVENANCE.md` lists each scrubbed file by name only. It gives no private hash, which would let a reader confirm a guess.
5. **`PROVENANCE.md` contents.**
   - The export commit id and tree hash.
   - Each `prereg-v1` tag: its object id, target commit, manifest line count and manifest prefix digest.
   - `prereg/MANIFEST.sha256`'s hash.
   - The withheld files with their SHA-256, as A-0006 quotes them, and the note that `tools/t2/capture.py`'s launch count is short by their launches.
   - The excluded and scrubbed files.
   - Three plain statements:
     - Commit ids, PR numbers and Actions run URLs in the records refer to the private repository.
     - Freeze-before-run ordering and the tag signatures can be checked only there.
     - No scored run can be repeated from the public repository.
6. **Dry run, scans, review, then the second Y.**
   - Once both preparation PRs merge, the lead exports `main` into a fresh one-commit repository. The commit has a fixed identity: author and committer "Bindline" with the owner's GitHub noreply address, a UTC timestamp, and the message "Bindline public release (export of private commit <id>)".
   - In that repository the lead runs:
     - the local loop;
     - gitleaks, vocab-lint and receipts-check;
     - a byte scan of every file, with `.gz` files decompressed, for the forbidden patterns (with the same `NOTICE` exemption) and `server_fault_reason` paths.
   - Jeff runs the keyed blocked-terms scan on his Mac, since only he holds the key (ADR-0008): this repository's `tools/scan_blocked_terms.py --repo <export repo> --digests tools/blocked_terms.hmac --require-key --all-history-messages`. Its exit code and the commit id scanned are recorded. No CI route is used: the export's `ci.yml` has no scan job, so a CI run there would pass without scanning.
   - Fable reviews the exported repository as a whole.
   - The lead then asks Jeff for "Y A-NN" naming the public commit id. The commit id covers the tree, the identity, the time and the message.
7. **The push, on that Y only.**
   - The lead creates the new GitHub repository as private and pushes the one commit.
   - The lead checks that the remote commit id and tree hash equal the named ones, and that the kept workflows run green.
   - Jeff switches the repository to public himself. That switch is stage 17's act.
   - A short ADR in this repository records the second Y, the commit id and the switch, and exits stage 17 (roadmap stage 17).
   - Later public updates are new exports by the same tool, each on its own Y.

## For Jeff (defaults that A-116 approves unless he says otherwise)

- **Public name:** a name other than `bindline` (for example `bindline-gate`), so the many `Jott2121/bindline#NNN` and run-URL citations keep pointing at this record.
  - If he wants `bindline` itself, this repository is renamed between the second Y and the push. Those citations then point at the public repository, and `PROVENANCE.md` says so.
- **Hour log:** ships. It is the budget record, and it shows working times by the minute.
- **The tag objects:** not published. Publishing them would let anyone verify the signatures with `ssh-keygen`, at the cost of the tagger name and email.
- **"Elon":** stays as the name of a working role in the process records (31 files).

## Consequences

- **Fork PRs.** Without the keyed scan, fork PRs run CI with no secret and can pass. The scan stays a private-record check.
- **Lost referent.** If this repository is ever deleted, the public citations lose their referent. `PROVENANCE.md` says so.
- **Revisit if** a scan finds something the scrub rules cannot fix, or if provenance mode is ever selected inside this repository (it cannot be, without the export's marker).

## Alternatives considered

- **Publish this repository with its history.** Rejected by Jeff ("Start fresh").
- **Rewrite history and publish that.** Rejected: every id changes, and the signed tags stop verifying.
- **Scrub in this repository first.** Rejected: the record stays byte-for-byte.
- **Select the mode by the absence of tags.** Rejected: a tagless private clone would silently take the weak path.

## Hours estimate 10 h (PR 1: 3 h, PR 2: 4 h, dry run, scans and review: 3 h; item C; cap 15 h) · this ADR 1.5 h · actual pending (filled by the weekly roll-up PR from the hour log, not by the author)
