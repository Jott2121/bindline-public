# ADR-0030: Pre-registration amendment A-0006: gate first

- Status: Accepted
- Date (UTC): 2026-11-16 · Deciders: Jeff (decision 2026-11-16, verbatim "yes go gate first, draft the amendment and rules"; approver via the carrying PR's merge Y A-92 and the signed tag) · Proposer: build lead (Opus), after Fable's review of the whole project
- Item / step: A2 · W1-40 · Sources: `prereg/COMMON.md` §3, §5, §6 and §7; A-0001, A-0002 and A-0005; ADR-0006, ADR-0013, ADR-0022, ADR-0024, ADR-0026; `docs/product-direction.md`; `prereg/reviews/fable-2026-11-16-a0006.md`

## Context

**Three tests failed:** T1 (K3), T3(1) (K4) and T3(2).

**The gate is built and runs from the README** (#187, #188). It does not depend on the queue frontier that failed those tests.

**Fable's review of the whole project** said the remaining research changes little in the product. It advised putting the remaining hours into the gate, its cards and its first readers. Jeff agreed.

## Decision

Amendment A-0006 (`prereg/amendments/A-0006-gate-first-scope.md`; Tests affected: T2, T4, T5, T6, T7) records seven changes:
1. **T2 is cancelled** (COMMON §3), neither pass nor fail. K2 does not fire (§5). K2's consequence applies by Jeff's decision: stop the worked example after the gate core, and ship the gate, the cards and the published nulls (T1, T3(1), T3(2)).
2. **T5 is cancelled.** Its setting never started, its seals stay unopened, and seeds 5001–5050 stay reserved. K9 does not fire. K9's consequence applies by decision: the queue framing is retired publicly, and bindline is an evidence-and-reconciliation gate on additive plans. K3 stays fired.
3. **T6(i) starts** once the M8 gate core is logged and its own defect-plan generator is committed, without M9.
4. **T4 checks the gate quickstart demo,** with the cloud session VM as its second machine.
5. **Before T6(i) runs, Jeff logs** whether M9 is built and whether T6(ii) and T7 run; otherwise they are cancelled. T7 is also cancelled if K6a leaves M9 at the S preset only.
6. **K6a runs when the tag is pushed.**
7. **A deployment may declare task classes** outside `vocab/`, never used in T1–T7.

No hypothesis, threshold, seed or blinding rule of a test that still runs changes, apart from T4's demo, inputs, timing and second machine. No frozen file is edited. Manifest line 16 is appended.

## Consequences

**Readings, from Fable's round-3 minors:**
- "From its seeds" and "from their seeds" (Changes 3 and 5) mean the presets' development seeds below 5000, never the scored seeds 8001–8090 or 9001–9150.
- The rule that cancels T7 under an S-only M9 is in Change 5's "Read as".
- T4 lines 10, 33 and 36 (seed `1001`, preset generation, the two commands) are superseded by Change 4: one quickstart command and committed inputs.

**Tag.** `prereg-v1-a6`, annotated:
- object `9dc20ae6a34674b361de9970ab2c4efb8abcae82`;
- on commit `3ffcfde3bbfadbc8225b11022d7945c0f5656486` (#189's merge), after `prereg-v1-a5`;
- tag time 2026-11-16T04:21:20Z (tagger the repository owner, epoch 1794802880);
- `MANIFEST.sha256` there has 16 lines, SHA-256 `873d4d589f9db1582a6b0f548bd241304cce0b9d5c7b96192e1f881147924e0a`;
- verify: state (c), 7 tags, 16 files unchanged.

**Results.** `RESULTS.md` gains T2 and T5 lines, "cancelled (A-0006)". Each states that its kill rule did not fire and that its consequence applies by decision.

**K6a.** It is computed in its own ADR. That ADR counts the charged rows up to the tag time, including the 2026-11-16 day file, on ADR-0006's rule and the roadmap's sides (A-0006 Change 6).

**Follow-ups, in a D4 docs PR:**
- `docs/gate/design.md` G-6 (T6(i)'s generator after the T5 ADR, line 94);
- ADR-0019 (scope changes) and ADR-0029 (product direction): note that A-0006 supersedes their T2, T5 and M9 assumptions;
- `docs/roadmap.md`:
  - stages 8 and 10 to 14;
  - line 62;
  - the T5 setting bullet;
  - K2, K9 and K6a.

  These align with A-0006: the T6(i) generator is built after the gate core is logged, with no M9 and no T5 setting.

**Other consequences:**
- Seeds 5001–5050 (T5) and the T5 seals stay reserved and sealed for good.
- No money is spent by this amendment. A paid adversary for T6(ii) would still need Jeff's Y (A-0006 Change 5).
- Revisit if a reader's feedback calls for the queue sizing again. That would need a new protocol, not a re-run.

## Alternatives considered

- **Capping T2 at four more hours instead of cancelling it.** It keeps a test whose outcome changes nothing in the product, and it costs a scored run and its amendment.
- **Keeping T5.** It decides only K9, and T1 has already failed.
- **Running T6(ii) and T7 unconditionally.** They need M9 and an outside adversary. A-0006 leaves them to Jeff's decision before T6(i) runs.

## Hours estimate 30 min · actual pending (filled by the weekly roll-up PR from the hour log, not by the author)
