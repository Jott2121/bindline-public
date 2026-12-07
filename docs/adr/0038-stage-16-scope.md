# ADR-0038: Stage 16's scope and hour estimate (open-source release candidate)

- Status: Proposed (merges on Jeff's Y A-115 on this PR's head; roadmap stage 16 needs it before any stage-16 work)
- Stage 16 exited (2026-12-06): every line merged (#271 to #283); the scan, vocab-lint and receipts-check green on the release-candidate commit `f68be6b`; Fable reviewed that commit as a whole and signed it (RC SIGN-OFF). The audit is `docs/data/release-audit.md`. The Docker image was built and run on arm64 at branch commit `8b8b875`; since then the Dockerfile changed in comments only, and `README.md` and `src/bindline/view.py`, which the image copies but its command does not run, also changed. amd64, a native Linux host and Windows are not verified (docs/guide/install.md). Stage-16 hours against the 42 h cap are tallied in the week-8 roll-up.
- Date (UTC): 2026-12-06 · Deciders: Jeff (approver, Y A-115) · Proposer: build lead (Opus)
- Item / step: C (outside the Must budget) · stage 16 · Sources: `docs/roadmap.md` stages 16 and 17, `docs/product-direction.md` (stage-16 rows), `docs/data/data-card.md` §2, ADR-0003, ADR-0004, ADR-0007, ADR-0013, ADR-0037, `docs/killlog/k7-name-checks.md`, `prereg/COMMON.md` K8, `prereg/T7-calibration-check.md` (seeds)

## Context

- **Entry.** Stage 15 has exited (ADR-0037; K7 cleared, `docs/killlog/k7-name-checks.md`). S1 never ran, so K8 does not apply. Stage 16's entry still needs this ADR, which fixes the stage's scope and hour estimate; both sit outside the Must budget.
- **Price.** `docs/product-direction.md` already prices the work at 28 h (its stage-16 rows).
- **The freeze and T4.** ADR-0037's freeze ends with stage 15. T4's result of record holds only for the outputs it timed at `b0e8ba3`: red-team R-5 was exactly a gate change after T4's run.

## Decision

Stage 16 builds the roadmap's seven "done when" lines, plus product-direction's two stage-16 rows (a wheel, and a pipeline example), and nothing else:

1. **Licence and notices (2 h).**
   - Apache-2.0 stays (ADR-0007). `NOTICE` gains the third-party notices from `uv.lock`, and a software bill of materials is generated from the same lock. The data notices name the AIDev dataset and the GitHub API terms.
   - "Aggregates only" means `docs/data/data-card.md` §2 rule 1, unchanged: no PR text, code, diff, review comment or login, and logins HMAC'd. An audit checks every file under `data-manifests/` against it, and any file that fails is fixed by a reviewed PR before the release candidate.
   - `eligible_repos.csv`, the committed agent-login list and the T1 development files stay, as ADR-0013 and T1 require. The audit records why each one meets rule 1.
2. **Model adapter (4 h).**
   - One Python protocol that sends a system prompt and a user message and returns a reply with its receipt fields. It lives in `tools/models/`, not in the wheel.
   - Two backends wrap code that exists now: a local llama.cpp server (`tools/t2/local.py`) and the Claude CLI (`tools/t2/hosted.py`).
   - A new test, ADR-0003's import check, fails if anything under `src/bindline/` imports it.
   - Tests use fakes. A live call of either backend is a model launch, and it and any paid API use need Jeff's Y.
3. **Sample dataset (1.5 h).** Synthetic plans from `tools/t6/generate.py` at development seeds 4601, 4606, 4611, 4616, 4621, 4626, 4631 and 4636 (defect classes 1 to 8), and 4641 and 4642 (clean), with a data card. All are below 5000, as `prereg/T7-calibration-check.md` reserves 5000 and above for scored runs, and none is used elsewhere in the repository.
4. **Package and one command (5 h).**
   - A wheel that installs offline and runs `bindline check`, checked on macOS and on Linux.
   - A Docker image built from a pinned base runs the README's demo from a clean clone.
   - A Windows check needs a workflow change, which is on the high-stakes list, so it runs only on Jeff's Y. Without it, stage 16 exits with Windows unchecked, and the docs' limits say so.
5. **Local read-only view (6 h).** A static page over one gate run's output folder. It writes nothing, and the Capacity Bridge stays a table (ADR-0004).
6. **Docs (7.5 h).** Install, adapter guide, dataset card, how to run, the stated limits, and the CI step that treats exit 10 as a pass with flags (docs only).
7. **Reserve (2 h)** for what review finds.

**T4 stays true.** Stage 16 changes no behaviour of `src/bindline/gate/`, `src/bindline/cards/` or the quickstart. Its first PR adds a test that the quickstart's output hashes equal the T4 runner receipt's at `b0e8ba3`. If a later change breaks that test, the release candidate needs a T4 re-run, a scored run on Jeff's Y.

**Stage 16 exits** when:
- every line above is merged;
- the scan, `vocab-lint` and `receipts-check` are green on the release-candidate commit;
- Fable has reviewed that commit as a whole. This is an addition to the roadmap's lines.

Nothing is made public: that is stage 17, on Jeff's own Y, and stage 17's ADR also decides whether the public repository carries this history.

## Consequences

**Hours.**
- Stage 16's rows use item C, so no Must burn check moves. Item C has a lint test.
- `budget.csv` gains each new week's row in that week's first day file, as now, with no Must minutes.
- Each row's note starts with its line (`S16-1` to `S16-7`).
- If a line passes one and a half times its estimate, or the stage passes 42 h, the lead stops and asks Jeff. The 2 h reserve has no per-line limit.

**Revisit if** the audit finds a file that rule 1 cannot fix, or if a backend needs a paid API.

## Alternatives considered

- **A stricter rule (no row per repository or per account).** Rejected: it would supersede the data card, break the K1 funnel's reproducibility (ADR-0013), and change T1's code and tests for no gain over rule 1.
- **A model adapter inside the gate.** Rejected by ADR-0003.
- **A served web UI.** Rejected: a static page is enough to read the outputs, and it has no write path.

## Hours estimate 28 h (stage 16; cap 42 h) · this ADR 45 min · actual pending (filled by the weekly roll-up PR from the hour log, not by the author)
