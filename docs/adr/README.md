# Kill-log: decision records

The kill-log is this ADR series plus the hour log in `../killlog/hours/`. Every scope cut, burn check and freeze is an ADR. New records use [`0000-template.md`](0000-template.md), stay at 30 lines or fewer, and are approved by Jeff's merge Y on the PR that carries them.

## Index

| ADR | Decision | Status | Carried by |
|---|---|---|---|
| [0001](0001-jev-excluded-from-gate-path.md) | Jev is excluded from the gate path, permanently | Accepted | PR-05a (merged) |
| [0002](0002-demand-rebound-graded-basis.md) | Demand rebound is a graded demand basis with a FLAG rule | Accepted | PR-05a (merged) |
| [0003](0003-no-learned-component-in-gate.md) | No learned component in the gate | Accepted | PR-05a (merged) |
| [0004](0004-bridge-is-a-table.md) | The Capacity Bridge is a table, not a waterfall chart | Accepted | PR-05a (merged) |
| [0005](0005-clearance-record-rejected.md) | Clearance record in Jeff's own words: not kept | Rejected | PR-05a |
| [0006](0006-budget-and-hour-accounting.md) | Budget of record and hour accounting | Accepted (burn-check trigger and open point superseded by 0014) | PR-05a (merged) |
| [0007](0007-stack-and-licence.md) | Stack and licence | Accepted | PR-01 (merged) |
| [0008](0008-blocked-terms-scan.md) | Blocked-terms scan with keyed digests and a trusted-ref scanner | Accepted | PR-03a (merged) |
| [0009](0009-version-unknown-caps-at-prior.md) | A version-unknown card caps at PRIOR | Accepted (frozen in prereg-v1 at C) | PR-07a1, refined in PR-08 (merged) |
| [0010](0010-prereg-v1-frozen.md) | Pre-registration v1 frozen | Accepted | PR-12 (merged), values in PR-12b |
| [0011](0011-branch-protection-fallback.md) | Branch protection fallback at no cost | Accepted | PR-02 (merged) |
| [0012](0012-house-vocabulary-scope.md) | House vocabulary applied literally, from one list file | Accepted | PR-04b (merged) |
| [0013](0013-field-panel-data-handling.md) | Field-panel data handling | Accepted | PR-10 (merged) |
| [0014](0014-build-paced-roadmap.md) | The build is paced by ordered stages, not calendar dates (D5) | Accepted | PR-15 (merged) |
| [0015](0015-prereg-amendment-a1-stage-triggers.md) | Pre-registration amendment A-0001: stage triggers for T1's n and the T5 setting | Accepted | PR-18 (merged), tag in PR-20 |
| [0016](0016-prereg-amendment-a2-event-triggers.md) | Pre-registration amendment A-0002: event triggers for the remaining timings | Accepted | PR-19 (merged), tag in PR-20 |
| [0017](0017-t1-split.md) | T1 split inputs fixed by hash | Accepted | PR-42 (merged) |
| [0018](0018-prereg-amendment-a3-keyed-pull-manifest.md) | Pre-registration amendment A-0003: keyed page hashes in the pull's manifest; no licence column in the eligible list | Accepted | PR-28 (merged), tag in PR-41 |
| [0019](0019-gate-first-scope-changes.md) | Gate first, and scope changes from an outside product review | Accepted (T2, T5 and M9 assumptions superseded by A-0006, ADR-0030) | PR-45 (merged) |
| [0020](0020-frontier-frozen-by-hash.md) | The M5 frontier is frozen by hash | Accepted | PR-79 (merged) |
| [0021](0021-prereg-amendment-a4-t2-cli-sampling.md) | Pre-registration amendment A-0004: T2's CLI branch runs the Claude tiers at the CLI's own sampling settings, declared | Accepted | PR-81 (merged), tag in PR-83 |
| [0022](0022-k4-t3-1-fails.md) | K4: T3(1) fails, and the validated region is empty | Accepted | PR-85 (merged) |
| [0023](0023-t3-2-buffer-frozen.md) | The T3(2) shock buffer is frozen by hash | Accepted | PR-90 (merged) |
| [0024](0024-t3-2-fails-transient-outside-plan.md) | T3(2) fails, and the transient is outside the plan | Accepted | PR-91 (merged) |
| [0025](0025-t1-unsealing-record.md) | T1's unsealing record | Accepted | #141 (merged on Y A-60) |
| [0026](0026-k3-t1-fails.md) | K3: T1 fails, and the additive baseline becomes the default sizing | Accepted | #143 (merged on Y A-61) |
| [0027](0027-k6-burn-check.md) | The K6 burn check does not fire | Accepted | #146 (merged on Y A-64) |
| [0028](0028-prereg-amendment-a5-t2-claude-thinking.md) | Pre-registration amendment A-0005: T2's Claude tiers run at effort `low`, thinking not turned off, declared | Accepted | #153 (merged), tag in #165 |
| [0029](0029-product-direction.md) | Product direction: an evidence gate for AI-savings claims, adjusted at each result | Accepted (T2, T5 and M9 assumptions superseded by A-0006, ADR-0030) | #167 (merged on Y A-85) |
| [0030](0030-prereg-amendment-a6-gate-first.md) | Pre-registration amendment A-0006: gate first (T2 and T5 cancelled; T6(i) without M9; T4 on the quickstart) | Accepted | #189 (merged), records in this PR |
| [0031](0031-k6a-burn-check.md) | The K6a burn check does not fire | Accepted | #200 (merged on Y A-94) |
| [0032](0032-t6i-run-1-inputs-frozen.md) | T6(i) run 1's inputs are frozen by hash | Accepted | #212 (merged on Y A-98) |
| [0033](0033-k6-prime-burn-check.md) | The K6′ burn check does not fire; T1's A1 slot is not taken | Accepted | #225 (merged on Y A-105) |
| [0034](0034-stages-4-and-8-close.md) | Stage 4's CLI checks count as run, with H1's failure recorded; stage 8's cards line is cut | Accepted | #245 (merged on Y A-109) |
| [0035](0035-product-direction-refresh.md) | Product direction refreshed after A-0006 and red-team pass 1 | Accepted | #254 (merged per D4, lead and Fable) |
| [0036](0036-t6i-run-2-inputs-frozen.md) | T6(i) run 2's inputs are frozen by hash | Accepted | #262 (merged on Y A-111); run 2 passed (#263, Y A-112) |
| [0037](0037-freeze.md) | The demo is frozen; T4 re-runs at the freeze commit | Accepted | #264 (merged on Y A-113); T4 re-run passed (#265, Y A-114); K7 cleared, stage 15 exits (`docs/killlog/k7-name-checks.md`) |
| [0038](0038-stage-16-scope.md) | Stage 16's scope and hour estimate (open-source release candidate) | Accepted | #270 (merged on Y A-115); stage 16 exited at `f68be6b` |
| [0039](0039-going-public-fresh-history.md) | Going public with a fresh history (stage 17) | Accepted | #286 (merged on Y A-116); stage 17 exited (ADR-0040) |
| [0040](0040-stage-17-exit-public.md) | Stage 17 exits; the public repository is live | Accepted | this PR; public commit `a14986b` on Y A-117 |
| [0041](0041-public-updates-on-top.md) | Public updates land as a new commit on top | Accepted | this PR |

ADRs 0001–0004 are the four that roadmap item A2 requires.

## Source keys

Bracketed citations point to the planning documents, which are kept outside this repository (sections of P3 and RM are copied in `docs/plan/p3-rm-sections.md`):

- [P3]: `PLAN-v3.md`
- [O4]: `OPTIMIZE-v4.md`
- [A4]: `ADVERSARIAL-v4.md`
- [A3]: `ADVERSARIAL-v3.md`
- [DEC]: `lead/DECISIONS.md`
- [RM]: `lead/ROADMAP.md`
- [W1]: `BUILD-PLAN-W1.md`
