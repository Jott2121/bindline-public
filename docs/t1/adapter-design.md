# T1 adapter, scoring and runner design (M4)

Status: accepted design (#122, with Fable's sign-off), amended by the PRs that cite it; roadmap stage 7 work (`docs/roadmap.md`), built before the unsealing record, which is the entry condition of T1's run, not of this code. The adapter's choices are the lead's defaults, which Jeff accepted on 2026-11-08 at 18:34 UTC ("defaults"). Sources: prereg T1 (frozen) and COMMON; A-0001 (keyed repository names, the split on Jeff's Mac); ADR-0013 (data root), ADR-0017 (the split), ADR-0020 (the frozen frontier); `docs/frontier/design.md` F-1 to F-5; `docs/data/derived-export.md`; `CONTRIBUTING.md`, Seal rule. Where this file and a frozen prereg file differ, the prereg file wins and this file is wrong.

T1 asks whether the frozen frontier predicts a repository's monthly merged PRs (y1) and median time to merge (y2) after it adopts coding agents better than the additive baseline does (T1 H1). This file fixes three pieces of code, each hashed by the unsealing record (T1 Analysis): the **field adapter**, which turns a repository-month's inputs and pre-window statistics into a frontier pool; the **scoring module** (the baseline, the metrics, the bootstrap and the report-only comparisons); and the **runner** on Jeff's Mac, which checks the hashes before it opens the sealed store.

## T1-1. Data

What exists (`docs/data/derived-export.md`; ADR-0017: n = 146, dev 43, holdout 103):

- `derived/panel_v1.parquet`: every repository's pre-window months a_r−6 to a_r−1 (`opened_human`, `opened_agent`, `merged`, `reviewers_primary`, `reviewers_sensitivity`, `n_reviews`, the `_nobot` counts, `median_ttm_h`, `median_ttm_h_nobot`), keyed by `repo_key`. Month a_r−7 is pulled but is not a panel row.
- `sealed/post_window.parquet`: the same columns for months a_r to a_r+2, and `derived/post_window_dev_v1.parquet`, the dev rows released from it after the draw.

What T1 also needs, and the monthly panel cannot give, because each counts PRs by the month they were **created**, not the month they merged:

| Statistic | Definition (T1) | Used for |
|---|---|---|
| `pre_h_created`, `pre_h_merged` | the repository's pre-window PRs not in A; of those, the ones with a non-null `merged_at` at pull time | p_h,r |
| `pre_ttm_median_h` | the median time to merge over all its PRs merged in the pre-window | ŷ2 and the s fit |
| `carry_merged`, `carry_from_extra` | its PRs merged in month a_r−6; of those, the ones created in a_r−7 | Reporting's carry-over share (T1 Sources) |
| `post_a_created`, `post_a_merged` | agent PRs created in months a_r+1 and a_r+2; of those, the merged ones | p_a, dev repositories only |

with `_nobot` versions of the first two rows for sensitivity (b). `pre_merged` (the reviewer-only null's numerator) and the y1 scale of ΔMAE_rel come from the panel, the sum and the mean of the six `merged` values; `t1_stats` asserts that its own count of pre-window merges equals that sum.

A new Mac command, `tools/data/t1_stats.py derive`, computes the table from the verified pages with `gh_pull.derive`'s attribution rules (`_Rules`, the login list's hash checked) and writes the whole of it, every repository, to `sealed/t1_stats.parquet`: `pre_h_merged` counts merges up to the pull, so a holdout row carries post-a_r content, and T1's void condition keeps every such quantity in the sealed store. Like `release-dev`, it then copies the dev rows to `derived/t1_stats_dev_v1.parquet` and leaves `sealed/` byte-identical. Holdout rows of `post_a_created` and `post_a_merged` are written for symmetry and never read: p_a is fixed from the dev rows in the unsealing record.

**What the lead sees.** `derived_export.py write --dev` gains two files: `panel_pre_dev.csv`, the pre-window panel rows of the dev `repo_hid`s only, and `t1_stats_dev.csv`. Jeff writes the dev export outside any git working tree (the exporter refuses one inside), runs `check` and `shasum -c`, and copies five files into `data-manifests/t1/dev/`: `panel_pre_dev.csv`, `panel_dev_post.csv`, `t1_stats_dev.csv`, `summary.json` and `MANIFEST.sha256`. That puts dev aggregates in the repository (Seal rule 2(e)'s "dev-set aggregates Jeff commits"), which D3 and the export doc did not foresee, so the PR that adds them carries Jeff's Y naming the five files. The lead develops and tunes on those files alone (Seal rule 2). No holdout row, pre-window or post-window, is committed before T1's receipt.

## T1-2. The field adapter (Jeff, "defaults", items 1–6)

`src/bindline/t1/adapter.py`, with `src/bindline/t1/rows.py`, which maps the panel's and `t1_stats`' columns to these inputs in each view (the unsealing record hashes both files as T1's field adapter); pure functions of their arguments: `adapter.py` imports only `bindline.frontier.model`, `rows.py` only `adapter` and `scoring`, and neither reads a file. For repository r and month m:

1. **Time unit: one hour.** A month's length h_m is its number of UTC days × 24.
2. **Reviewers:** c_m = max(1, R_m), where R_m is the month's `reviewers_primary`. Under sensitivity (a), `reviewers_sensitivity` replaces it everywhere: in c_m, in c_pre and so in the s fit. Panel integers are cast to `int`, since `Pool` refuses other integer types.
3. **Arrivals: the PRs that will be merged.** In the field a rejected PR is closed, not sent back for another review, so the frontier sees each eventually-merged PR as one item reviewed once:
   - lam_h = p_h,r · H_m / h_m and lam_a = p_a · A_m / h_m, with the baseline's own p_h,r and p_a (T1-3);
   - the frontier's acceptance inputs are p_h = p_a = 1.

   Below capacity the frontier's throughput is then exactly the baseline's ŷ1. It differs only where the reviewers are past capacity, which is the claim T1 tests. **Cost, declared:** unmerged PRs, which still take reviewer time, are not counted, and with both acceptances at 1 the frontier's fall past saturation (F-3, `p_a < p_h`) cannot occur, so past capacity it predicts the cap c/s. `validated()` is false for every T1 pool (it needs acceptance 0.9); T1 does not read it. The alternative, every opened PR with acceptance p, makes the frontier predict that every PR is eventually merged, which the field contradicts.
4. **Review time s_r, fitted on the pre-window:**
   - The pre-window pool uses the six months' summed arrivals over their summed hours, λ̄_r = Σ(p_h,r·H + p_a·A)/Σh, and c_pre = max(1, ⌊mean of the six `reviewers_primary` values + 0.5⌋).
   - s_r is the s at which the frontier's median time to merge for that pool, median wait + s, equals `pre_ttm_median_h`. The left side rises from 0 to infinity as s goes from 0 to c_pre/λ̄_r, so there is one root. It is found by bisection to a relative tolerance of 1e-9, in at most 200 steps. When the pool has no median wait at s = `pre_ttm_median_h`, that value is the root and is returned exactly, so a fit with no wait ties the baseline's ŷ2 exactly rather than to within the tolerance (Fable, deep dive area 3, finding 1).
   - When λ̄_r = 0 or `pre_ttm_median_h` is missing or 0, s_r is the **dev fallback**: the median of the dev repositories' s_r that were fitted, not fallen back (lower middle on an even count), fixed in the unsealing record.
   - s_r is a median-equivalent parameter, not a measured mean review time: the fit treats review time as the constant s, so ρ = λ·s_r/c is a modelled utilization. Both models agree on y2 at the pre-window load by construction, and differ only through the change in load.
5. **Review-time spread:** cv = 1 (exponential). The field data cannot measure it.
6. **Predictions** for month m, with the pool Pool(c_m, s_r, cv = 1, lam_h, p_h = 1, lam_a, p_a = 1):
   - ŷ1 = `throughput(pool)` × h_m. Below capacity that throughput is the arrival rate (F-3), so ŷ1 is computed as the baseline's own p_h,r·H_m + p_a·A_m, one expression for both models; a tie on y1 is then exactly 0 on every platform, and the strict pass rule fails it (Fable, deep dive area 3, finding 1);
   - ŷ2 = the median wait + s_r, capped at h_m. The median wait comes from the frontier's own tail, P(wait > t) = C·exp(−θt) (F-5): it is ln(2C)/θ when C > 0.5, else 0, with C = `delay_probability(pool)` and θ = `decay(pool)`. When `utilization(pool)` ≥ 1, ŷ2 = h_m.

   Nothing is fitted on post-window months, and each month's prediction uses only that month's H_m, A_m and R_m, the inputs the baseline also gets (T1 Analysis, Inputs); p_a is the one post-window-derived number both models use, by T1's own rule.

The unsealing record names each input and its source: c from `reviewers_primary`; lam_h from p_h,r and `opened_human`; lam_a from p_a and `opened_agent`; s from `pre_ttm_median_h`, the pre-window panel and the dev fallback; cv = 1; both acceptances 1.

## T1-3. The scoring module

`src/bindline/t1/scoring.py`, a pure function of per-repository tables. It follows T1 Analysis and Primary metrics:

- **Baseline:** p_h,r = `pre_h_merged`/`pre_h_created`, with 0 when nothing was created (a convention T1 does not state, named in the unsealing record); p_a = Σ`post_a_merged`/Σ`post_a_created` over the dev repositories; ŷ1 = p_h,r·H_m + p_a·A_m; ŷ2 = `pre_ttm_median_h`.
- **Metrics:** y1 = `merged`; y2 = `median_ttm_h`, missing below 3 merges. The per-repository MAE over months a_r+1 and a_r+2, then the equal-weight mean over repositories; ΔMAE = frontier − additive for each metric; repositories with no y2 month are left out of y2 and counted.
- **Bootstrap:** paired cluster bootstrap over holdout repositories, 10,000 resamples, seed 20261022, COMMON §2's generator and percentile method, one generator for both metrics, each resample drawing n_h indices in order. That one sequence of draws is reused for every interval: the primary y1 and y2, the reviewer-only null, ΔMAE_rel and both sensitivities. In each resample, repositories without a y2 month are dropped from the y2 computation only.
- **Pass:** ΔMAE < 0 on both metrics and each interval's upper bound below 0.
- **Report-only:**
  - sensitivities (a) and (b), each recomputing both models on its columns. Under (b), "the y2 pool" is read as both the post-window medians and the pre-window pool, so p_h,r, `pre_ttm_median_h` and s_r are recomputed on the `_nobot` columns, which keeps H_m and p_h,r on one cohort; p_a is unchanged, since no listed agent login ends in `[bot]`. The unsealing record states this reading;
  - the reviewer-only null, k_r = `pre_merged` / Σ pre-window `reviewers_primary`, ŷ1 = k_r·R_m, with its paired interval and the label "capacity proxy not excluded" when the upper bound is not below 0; repositories with a zero sum left out and counted;
  - ΔMAE_rel, scaled by the pre-window mean monthly merges (y1) and `pre_ttm_median_h` (y2);
  - the label "underpowered" (30 ≤ n ≤ 99): n = 146, so no label;
  - A1: "not computed (slot not taken)" unless the week-9 check takes the slot.

## T1-4. Runner and unsealing (Jeff's Mac)

`tools/t1/run.py` runs only on the Mac, where `sealed/` is:

1. The runner guard: tag, clean tree, `uv lock --check`, the manifest (COMMON §2).
2. The unsealing guard: the SHA-256 of `src/bindline/frontier/*.py` by ADR-0020's recipe, of `adapter.py` with `rows.py` and of `scoring.py`, recomputed from the working tree and from the modules actually imported, must equal those in `data-manifests/t1/unsealing.json`, and an ADR on `main` must quote that file's SHA-256 and the four code hashes (the unsealing record). The record's p_a and each view's fallback s must equal those recomputed from `data-manifests/t1/dev/`, and it pins the SHA-256 of `split/assignment.csv`, `split/split.json` and `derived/panel_v1.parquet` from the dev export's `summary.json`. Any difference exits before `sealed/` is opened. The data root's split and panel must then match those pins, and the split must hold the committed eligible list's n with ⌊0.3·n⌋ dev and the rest holdout, or the run exits 2 (Fable, deep dive area 3, findings 2, 7, 8 and 10).
3. It reads `derived/panel_v1.parquet` and the holdout rows of `sealed/post_window.parquet` and `sealed/t1_stats.parquet`, read-only (and, for the carry-over share, the two pre-window carry columns of every eligible repository), scores, and writes one aggregates-only receipt outside the data root: every number in T1 Reporting, the funnel from ADR-0017, and per repository only `repo_hid` with its two models' errors, with the SHA-256 of every input it read and the bootstrap's seed and resample count (COMMON §2). No name, login, or month-level outcome of a holdout repository leaves the Mac in any other form.
4. Jeff sends the receipt into a PR; the lead reviews it with Fable; T1's RESULTS line and K3 (on a fail, K2/K9 with T2/T5) follow.

## T1-5. Build order (each a PR under 400 lines, Fable-reviewed)

1. This file.
2. `t1_stats.py` and the dev export's two new files, with tests on synthetic pages. Jeff runs it on the Mac, exports, and commits the five files of `data-manifests/t1/dev/` (T1-1), with his Y naming them.
3. `adapter.py` and `scoring.py`, with tests on synthetic tables (float comparisons to 1e-12 relative) and a dev-only dry run whose numbers are reported as development, never as T1. The dry run also reports the dev repositories' fitted ρ_pre and the count of saturated dev months: if most fit near ρ_pre ≈ 1, the frontier acts in T1 as a saturation flag more than a queue model, and Jeff sees that before the unsealing Y.
4. `tools/t1/run.py` with the unsealing guard, tested with a fake sealed store.
5. The unsealing ADR (Jeff's Y): the three hashes, the inputs table, p_a and the dev fallback s.
6. Jeff runs T1 on the Mac; the receipt PR; RESULTS.md; K3; then K6, since T3(2) is logged (ADR-0024).

## T1-6. Choices the unsealing record names (Jeff's Y)

T1's frozen text leaves these open; the record states each before the run, as a choice, not a derivation:

1. the dev fallback s and p_a, with their values;
2. p_h,r = 0 when a repository created no non-agent pre-window PR;
3. sensitivity (a) switches c_pre and the s fit as well as c_m;
4. sensitivity (b)'s reading of "the y2 pool" (T1-3);
5. one sequence of bootstrap draws for every interval (T1-3).

Fable's review answered the draft's two questions: `pre_ttm_median_h` is the right target for s_r (it is T1's own ŷ2 and the only pre-window location statistic the pipeline has), and the reading of (b) above is the coherent one.
