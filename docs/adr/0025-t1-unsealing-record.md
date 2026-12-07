# ADR-0025: T1's unsealing record

- Status: Accepted when the carrying PR merges on Jeff's own Y (never a D4 merge: CONTRIBUTING, Y A-56)
- Date (UTC): 2026-11-10 · Deciders: Jeff (approver, via the carrying PR's own merge Y; Y A-54 and Y A-55 earlier the same day) · Proposer: build lead (Opus)
- Item / step: M4 · W1-40 · Sources: prereg T1 (Analysis lines 80–86, void condition, Reporting) and COMMON §2, §5; ADR-0013, ADR-0017, ADR-0020; `docs/t1/adapter-design.md` T1-2 and T1-4 to T1-6; CONTRIBUTING, Seal rule 2(c)

## Context

T1 is scored once on the holdout, after an unsealing record fixes the field adapter and the values tuned on the dev set (T1 Analysis). The code is final on `main`, including Fable's area-3 fixes (#137 exact ties, #138 and #140 the runner's pins). The dev dry run (43 repositories, development only) gives ρ_pre median 0.081 and maximum 0.521, 0 of 86 post months at or past capacity, ΔMAE y1 0 [0, 0] and y2 −0.373 [−1.011, 0]. Under the strict rule (T1 Threshold) that is a fail, and Jeff chose to run as planned and accept it (Y A-54).

## Decision

The record is `data-manifests/t1/unsealing.json`, SHA-256 **6e42f580672ab7cf5ffa4af23aea49a4332b721c600f8901cef9318f8525306f**, written by `tools/t1/dev.py --record` from the committed dev files. It fixes:

- the frontier, by ADR-0020's recipe: `7e0129d90a637438c6541f154f3a13a83b62c07c28b3560e013d41d723dfbe16`;
- `src/bindline/t1/adapter.py` `df1701d3c1ceed69792ebc65aa9978aa6e6c9e4533a95530631700d669d5f8e7`, `rows.py` `10c299b8ae0d902f5c1b65ce02a349cbe00ac9d461457c6bfae83631cf92f274`, `scoring.py` `899167b116d49be1465a5de20f25e6ebedf23742a5ae587bc03703b38b95d55c`;
- the frontier's inputs and their sources (T1 line 86; T1-2): c from `reviewers_primary` (c_m = max(1, R_m); c_pre the rounded six-month mean); lam_h from p_h,r (`pre_h_merged`/`pre_h_created`) and `opened_human`; lam_a from p_a and `opened_agent`; s fitted to `pre_ttm_median_h` on the pre-window panel, else the dev fallback; cv = 1; both acceptances 1; with p_a = 0.5605095541401274 and the dev fallback s = 9.4392 h in each view, both recomputed by the runner from `data-manifests/t1/dev/`;
- the split and panel the dev files came from: `split/assignment.csv` `6c85a1b6…aa2335de68f` (ADR-0017), `split/split.json` `b87364d3…bbca2ae5`, `derived/panel_v1.parquet` `50fa906e…33f4dcd1`, as in the dev export's `summary.json`;
- the twelve choices it lists, each a choice and not a derivation: the first five (T1-6); the capacity model unchanged (Y A-54); sensitivity (b) as written, empty under GraphQL logins on dev and reported as empty if so on the holdout (Y A-55); y2 capped at the month's hours; a resample with no y2 repository discarded; a repository with no pre-window median left out of y2; sensitivity (a) counting every non-author, non-bot merger, the reading of T1's "merged a PR without a review" baked into the pinned panel; a listed agent login counting only for a Bot account, the Data rule fixed before the split (data card, S34-F9, A-33);
- as before: the carry-over share pooled over every eligible repository, the funnel and agent mix from ADR-0017, and COMMON §2's bootstrap (seed 20261022, 10,000 resamples, linear 2.5 and 97.5 percentiles).

## Consequences

Jeff runs `tools/t1/run.py` once on his Mac from clean `main`; the receipt comes back in a PR, then T1's RESULTS line and, on a fail, K3 (T1 Threshold). Holdout outcomes may be read once this ADR is merged (Seal rule 2(c)). Until the receipt's PR merges, changing the record or what the run reads needs Jeff's Y (CONTRIBUTING), and a change to the frontier, adapter or scoring code voids the run unless made by amendment (T1 line 86).

## Alternatives considered

A tighter capacity model (Fable, area 3): worse on dev in every variant tried, and post hoc; rejected by Y A-54. Re-deriving sensitivity (b) with `__typename == Bot`: needs an amendment; rejected by Y A-55.

## Hours estimate 20 min · actual pending (filled by the weekly roll-up PR from the hour log, not by the author)
