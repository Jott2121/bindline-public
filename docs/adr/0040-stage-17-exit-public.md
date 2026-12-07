# ADR-0040: Stage 17 exits; the public repository is live

- Status: Accepted. It records Jeff's Y A-117 and his switch to public, as ADR-0039 step 7 asks. It needs no Y of its own.
- Date (UTC): 2026-12-07 · Deciders: Jeff (Y A-117, the switch) · Proposer: build lead (Opus)
- Item / step: C (outside the Must budget) · stage 17
- Sources: ADR-0039, ADR-0008, `docs/blocked-terms-setup.md`, #293, #294

## Decision

Stage 17 has exited. The public repository is `Jott2121/bindline-public`. It holds one commit, exported from this repository's `main` at `5b41fd47c1501d0066a9505a8160eb669880839f` by `tools/release/export_public.py`:

- commit `a14986bcbb66de6e942dfc01b6d1fc2381c73d02`
- tree `12a6866c54e1c5d6f7e8fa88ffbff3c062cfdbdd`
- no parent

## The record

1. **Step 6, the checks before the Y.**
   - The lead ran the local loop (pre-commit, vocab-lint among its hooks, and pytest), gitleaks, receipts-check and the byte scan in the export. All were clean. Verify ran in provenance mode: 16 files and 7 recorded tags.
   - Fable reviewed the export as a whole and signed off on `a14986b` with no blockers.
   - The keyed blocked-terms scan of `a14986b` exited 0: 675 files, canary 1/1. It ran from this repository's root as `python3 -I -S tools/scan_blocked_terms.py --repo <export repo> --require-key --all-history-messages --canary tests/fixtures/scan/canary.expected.json`, with the digest file at its default, `tools/blocked_terms.hmac`. Who ran it is under "Departures".
2. **The second Y.** Jeff, 2026-12-07 04:50 UTC: "Y A-117", to the ask naming `a14986bcbb66de6e942dfc01b6d1fc2381c73d02`.
3. **Step 7, the push.**
   - The lead created `bindline-public` as a private repository and pushed the one commit as `main`. No hooks were installed in the export, per Fable's export minor m-4.
   - The remote commit id and tree hash equal the named ones, and the commit has no parent.
   - The kept workflows were dispatched on `a14986b`. `ci` passed: `checks` and `ci-ok`. `audit` failed: see "Departures" below.
   - The commit's timestamp, 2026-12-07T06:00:00Z, is the export's fixed UTC time (ADR-0039 step 6), not the push time, so it reads later than the 04:50 Y.
4. **The switch.** Jeff switched the repository to public himself on 2026-12-07. The lead read its visibility as `PUBLIC` at 13:15 UTC, with the same commit and tree.
5. **Private vulnerability reporting** is enabled, as the public `SECURITY.md` requires.

## Departures from ADR-0039, each on Jeff's word

- **Who ran the keyed scan (ADR-0039 step 6; ADR-0008 Isolation).**
  - Jeff's scan of `a14986b` failed closed on a canary mismatch. The key file on his Mac still held the 2026-10-21 key, and the 2026-10-31 key (#83) had been lost.
  - Jeff then said "Make a new key", and then "I would like you to just do all this for me I trust you with key".
  - On that, the lead generated the new key straight into Jeff's key file, which is mode 0600. The key was never printed.
  - Jeff typed the terms himself at setup's hidden prompt, so no agent saw a term.
  - The lead ran the keyed scan on Jeff's Mac, using this repository's scanner, digest file and canary.
  - That digest file was the new one in the working tree, before #293 merged at 05:03 UTC, after the Y. Its bytes are the blob #293 merged (`8a4f5cf`), which Fable reviewed on #293's head.
  - The new digest file merged as #293, on Fable's sign-off.
  - Jeff's words cover this rotation and this scan. Whether the lead may use the key again, for later exports, is Jeff's to confirm in the next export's ask; until then ADR-0008's Isolation stands as written. Workers and Fable never get it.
- **The Actions secrets.** Setting them is Jeff's own step, since the lead's permissions refuse `gh secret set`. Until he sets both, every scan in this repository fails closed with a canary mismatch.
- **The audit (ADR-0039 step 7, "the kept workflows run green").**
  - `audit` failed in the public repository on `filelock` 4.2.2. It is a dev-only transitive dependency, with 30 OSV advisories: 5 medium and 25 low.
  - This repository's own scheduled audit has failed since at least 2026-10-26. The cause of its earlier runs was not checked.
  - #294 bumps it to 4.3.3 here, and its audit passed.
  - The lead offered a re-export first, under a new Y. Jeff chose: "Make it public now".
  - The fix reaches the public repository with the next export, on its own Y.
- **The order of reporting and the switch.** Fable's export minor m-3 asked for private vulnerability reporting before the switch. GitHub offers that setting only on public repositories, so Jeff enabled it right after the switch.

## Consequences

- **Updates.** Public updates are new exports by the same tool, each on its own Y (ADR-0039 step 7). The first one will carry #294.
- **Status of the export's ADR-0039.** The export's copy still opens with "Status: Proposed", as Fable's export minor m-1 noted. The next export corrects it.
- **The stale key file.** The old key file is kept beside the new one as `blocked_terms.key.stale-2026-10-21`. Neither file is in any repository.

## Hours estimate 1 h (this ADR; item C) · actual pending (filled by the weekly roll-up PR from the hour log, not by the author)
