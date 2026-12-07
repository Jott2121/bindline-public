# ADR-0037: The demo is frozen; T4 re-runs at the freeze commit

- Status: Proposed (merges on Jeff's Y A-113 on this PR's head). That Y covers both merging this ADR and starting T4's re-run, a scored run on CONTRIBUTING's high-stakes list. The RESULTS line takes its own later Y.
- R-5 fixed in #265 (2026-12-05): T4 re-ran at the freeze commit `b0e8ba3` and passed (`RESULTS.md` line 19). Stage 15 still waits on K7, Jeff's name hand checks.
- K7 cleared (2026-12-06): Jeff judged the name hand checks on the one candidate, the searches run by the lead at his direction, and wrote "Bindline clears K7" (16:36 UTC; `docs/killlog/k7-name-checks.md`). Stage 15 exits.
- Date (UTC): 2026-12-03 · Deciders: Jeff (approver, Y A-113) · Proposer: build lead (Opus)
- Item / step: stage 15 (freeze), red-team R-5 · Sources: `docs/roadmap.md` stages 14 and 15, `prereg/T4-repro-runtime.md` as A-0006 Change 4 reads it, `tools/t4/run.py`, `.github/workflows/t4.yml`, ADR-0036, `RESULTS.md` (T4 and T6(i) lines), `docs/killlog/red-team-ledger.md` (R-5), `docs/gate/red-team-fixes.md` (R-5)

## Context

**Stage 14 has exited.** Every one of its "done when" lines holds on `main` at `f9ddf83`:
- every test and check has its `RESULTS.md` line;
- the README has one sentence, one real-data chart (T1, #256) and one command;
- WRITEUP is written (#255), and it and the README say that sizing through a shock is outside the plan (ADR-0024);
- the demo runs in under 10 s from a clean clone: T4's final run gives a median of 0.1657 s (`RESULTS.md` line 18). The lead also timed 0.85 s cold from a clean clone at `a5e53b2`, a figure in no committed file; `a5e53b2..f9ddf83` changes only README text and one reason string in `src/bindline/gate/checks.py`;
- `receipts-check` and the scan are green on every merged PR's head (in the local loop until 2026-12-01, in CI since);
- every finding of the self red-team ledger is fixed or listed, except R-5, which WRITEUP lists with its step still owed. The ledger's rule for a freeze row that can close only at the freeze commit applies, read here as follows: R-5 cannot close before T4 runs at this ADR's own merge commit, so this ADR records R-5 fixed by a dated status line that the RESULTS PR adds (Decision, step 4).

**Stage 15** needs three things:
- an ADR that freezes the demo at a commit (this one);
- Jeff's name hand checks (K7), which are his to run and are not yet recorded;
- the video script, which is written (#261).

**R-5 is half done.** T6(i) re-ran as run 2 at `33a1ffb` and passed 40 of 40 (ADR-0036, #263). T4's final run is still at `45bba14`, before the gate and card changes of #230 to #259.

## Decision

**The demo is frozen at this ADR's merge commit (the freeze commit).** From that merge until stage 15 exits, nothing under `src/`, `examples/`, `templates/`, `tools/t4/` or `prereg/` changes (the runner guard reads its manifest), nor `uv.lock`, `pyproject.toml`, `.python-version`, `.github/workflows/t4.yml` or the README's quickstart command. Docs, hours, the ledger and RESULTS may change. A change to a frozen path before stage 15 exits needs a new freeze ADR and a new T4 run.

**T4 re-runs at the freeze commit,** as `tools/t4/run.py` and A-0006 Change 4 define it, in this order:
1. Start the `t4` workflow (`workflow_dispatch` on `main`) at the freeze commit, before any other merge to `main`: a dispatch checks out `main`'s head and cannot name a commit. Its runner step times the README's command and writes the runner receipt. That receipt's `commit` must equal the freeze commit, or the run is not logged as this re-run.
2. Run the machine step once on the second machine, a cloud session VM as in the final run (A-0006 Change 4): from a checkout of the freeze commit, against a separate fresh clone of the same commit, with the runner receipt kept outside both, as `tools/t4/run.py` requires. Its output hashes must equal the runner's.
3. Commit both receipts, the job log gzipped beside them, and their pointers in `receipts/`, as #229 did.
4. Add the outcome to `RESULTS.md` under its own Y. The new line becomes T4's result of record, and the first logged run and the final run stay in the record. The same PR marks R-5 fixed in the ledger, adds a dated status line to this ADR ("R-5 fixed in #N"), and updates WRITEUP's lines that name `45bba14` and "R-5, half done".

**Stage 15 exits** when T4's re-run line is on `main`, R-5 is marked fixed in the ledger, and Jeff has run K7. The ledger mark and the stage exit are recorded by the PR that merges the RESULTS line.

## Consequences

- If T4 fails at the freeze commit, stage 15 does not exit. The failure is reported, and the fix goes through a new freeze ADR.
- The video script's scene 7 is filmed after T4's re-run, as the script's header says. If its line changes, scene 7 changes with it.
- K7 is Jeff's alone. Until a name clears, the repository stays private and stage 16 does not start (roadmap stage 16; COMMON §7, K7).

## Alternatives considered

- **Freeze at `f9ddf83` by naming it here.** Rejected: the freeze commit would then predate the ADR that freezes it, and T4 would time a commit that lacks this record.
- **Keep T4's final run at `45bba14` and list R-5 as a known limit.** Rejected: R-5 is graded freeze, and the ledger's rule closes such a row only as fixed or answered.
- **Amend T4 before re-running it.** Rejected. T4's Allowed deviations (Reruns) name a fail as the case for a rerun, but they also set the test of one: each rerun follows a recorded change to the code, a rerun on an unchanged commit is not a new run, and every run is reported with its commit. This re-run follows the recorded changes of #230 to #259 on a new commit, and Reporting gives one line per run. No threshold, command or void rule changes, as ADR-0036 found for T6(i).

## Hours estimate 30 min · actual pending (filled by the weekly roll-up PR from the hour log, not by the author)
