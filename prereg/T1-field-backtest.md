# T1: field backtest of the frontier against the additive baseline

- **ID:** T1 · **Version:** v1 · **Status:** FROZEN v1 · **Kind:** test (COMMON §3)
- **Scheduled:** week 4 · **Conventions:** `prereg/COMMON.md` applies throughout.

## Hypothesis

- **H1:** after a repository adopts coding agents, the frozen analytic frontier (M5) predicts its monthly merged-PR throughput **and** its monthly median time-to-merge more accurately than the additive baseline does.
- **H0:** the frontier is no more accurate than the additive baseline on at least one of the two metrics.

## Primary metrics

For each held-out repository r and each post-window month m (defined under Data), computed over the pulled PRs (Sources):

- **Time to merge** of a PR = merged_at − created_at, in hours.
- **y1** = PRs merged in month m; **y2** = the median time to merge over PRs merged in month m. y2 is missing for a month with fewer than 3 merges (PROPOSAL).
- Per model, per metric: the repository's mean absolute error over its post-window months, then the **equal-weight mean over repositories** (MAE). A repository with no non-missing y2 month is left out of the y2 mean and counted.
- **ΔMAE = MAE(frontier) − MAE(additive)**, computed separately for y1 and y2. Negative favours the frontier.

## Threshold

- **Pass:** ΔMAE < 0 on **both** y1 and y2, **and** the upper bound of each paired 95% bootstrap interval is below 0 (PROPOSAL).
- **Fail:** anything else. That means ΔMAE ≥ 0 on either metric, or either interval reaches 0 or above.
- **Sample size (K1).** n is the number of eligible repositories before the split, dev and holdout together, at the end of week 2. The holdout has n_h = n − ⌊0.3·n⌋ repositories. Both are reported.
  - Fewer than 30 → T1 is **cancelled**.
  - 30 to 99 → T1 runs and is labelled **underpowered**. At n = 30 the dev set is 9 repositories: those are what M5 is tuned on and what p_a pools over.
  - 100 or more → no label.

## Data

### Sources

- **AIDev**, pinned in `data-manifests/aidev.json`: `hao-li/AIDev` at revision `68ed5f4b80d27a9e057fc57567f38bd322ac73ec` (the paper version, arXiv:2602.09185). T1 uses only the full table `all_pull_request` (932,791 PRs; every row is an agent PR), and only the columns listed for it under `columns_used`. Outcomes never come from AIDev; they come from the pull. Inputs whose hashes do not match the manifest void the run (COMMON §5).
- **A GitHub pull** (PR-11) of each candidate repository's PRs created in months a_r−7 to a_r+2, with their reviews (PROPOSAL). The extra month before the pre-window covers merges of older PRs; its own outcomes are not used. y1, y2 and the reviewer counts are computed over the pulled PRs, and the share of first-pre-window-month merges that come from that extra month is reported.
- **The pull's manifest** (`data-manifests/github-pull.json`: page hashes, pull dates and the hash of the query text) is committed before the split is drawn, and its SHA-256 goes in the split ADR. A page fetched or re-fetched after that commit is not an input to T1; a re-pull is an amendment (COMMON §6).
- Only aggregates per repository-month leave the data root; logins are hashed before analysis.

### Step 0: candidates

The candidates are the repositories of `all_pull_request` at the pinned revision whose post-window (Windows) ends by 2025-07 **and** that have at least 3 agent PRs, by AIDev's own rows, opened in the post-window (PROPOSAL). Repositories with a_r = 2024-12, AIDev's first month of coverage, are excluded as left-censored and counted (PROPOSAL). Both conditions are computed from the pinned files before the GitHub pull. The rule and the resulting count go in the data card and ADR-0013. At the pin, the build lead measured 1,580 repositories that meet both conditions, of which 39 are left-censored, so 1,541 candidates remain (`prereg/reviews/fable-2026-10-21.md`, F-a01 and F-a82).

### Windows

- **Repository key.** Throughout T1, a repository in `all_pull_request` is the lower-cased `owner/name` of its `repo_url`. `repo_id` is not used: 2,499 rows have a null `repo_id`, and every row has a `repo_url`. The step-0 counts in this file were measured with this key.
- **Adoption month a_r:** the first UTC month with at least one row for repository r in `all_pull_request` at the pinned revision, by `created_at`. The committed login list (Attribution) does not move a_r.
- **Pre-window:** the 6 months before a_r (PROPOSAL). **Post-window:** months a_r+1 and a_r+2 (PROPOSAL; Jeff chose 2 months on 2026-10-19). Month a_r itself belongs to neither window.
- The post-window's last month must be at or before 2025-07, the last whole month before the AIDev cutoff of 2025-08-01, and at or before the month before the GitHub pull starts. Repositories whose window does not fit are excluded and counted in the funnel.

### Eligibility (applied in this order, before the holdout draw)

1. resolvable on GitHub;
2. not a fork and not archived;
3. a licence on the allowlist, by GitHub's detected SPDX identifier at pull time (PROPOSAL): MIT, Apache-2.0, BSD-2-Clause, BSD-3-Clause, ISC, 0BSD, Unlicense, MPL-2.0, EPL-2.0, LGPL-2.1, LGPL-3.0, GPL-2.0, GPL-3.0, AGPL-3.0, compared so that `-only` and `-or-later` variants match; `NOASSERTION`, `OTHER` and no licence are excluded, and the count removed here is a named funnel row;
4. at least 20 merged PRs in the pre-window (PROPOSAL), and at least one counted reviewer in at least 4 of its 6 months (PROPOSAL);
5. at least 3 agent PRs opened in the post-window (PROPOSAL).

Every step's removed count is a row of the published funnel.

### Attribution, reviewers and the split

- **Agent PRs:** a pulled PR is in `A_m` if its (repository, PR number) matches a row of `all_pull_request` at the pin, or if its author login is on `data-manifests/agent_logins.txt`, the committed list of coding-agent service accounts. Matching is never by author alone, because some agents open PRs under the human's own login. The list holds coding-agent accounts only: dependency and CI bots are not on it, and their PRs stay in `H_m` (sensitivity (b) moves them). `H_m` = all other PRs opened in month m, which may include agents AIDev cannot see. The list's SHA-256 is written in the split ADR before the split is drawn, and the list changes only by amendment.
- **Reviewer:** a distinct account with at least one submitted review (APPROVED, CHANGES_REQUESTED, COMMENTED or DISMISSED; PENDING excluded) in month m on repository r. The PR's author and bots are excluded; a bot is `__typename == Bot`, a login ending in `[bot]`, or a login on the committed list.
- **Null authors:** a review whose author is null counts as one distinct reviewer named `ghost`. A PR whose author is null is kept, and `ghost` is not counted as its own reviewer.
- **Split:**
  - Each eligible repository's name is the `owner/name` in its AIDev `repo_url` at the pin, in lower case. It is never taken from the pull, so renamed or transferred repositories keep their AIDev name.
  - Rank the eligible repositories by SHA-256 of that name, then `:`, then the full commit SHA that the tag named exactly `prereg-v1` points to. The salt is recorded in ADR-0010.
  - The dev set is the first ⌊0.3·n⌋ repositories in ascending order of the hex digest (30%, PROPOSAL). It is used for week-3 M5/M6 work. The rest are the **holdout**.
  - The salt does not exist before the freeze, so the split cannot be chosen.
  - The **split ADR**, merged before the split is drawn, records the SHA-256 of the eligible list (`eligible_repos.csv`), of the pull's manifest and of the login list.

### Declared limitations (not varied)

- Eligibility uses post-window counts of agent PRs **opened**, not merged: selection on adoption intensity, not on outcomes.
- Agents that AIDev cannot identify fall into `H_m` and bias the additive baseline in an unknown direction.
- **Agent mix.** The eligible set's agent mix is reported in the funnel. At the pin, OpenAI_Codex has a post-window PR in 971 of the 1,580 repositories that meet step 0's two conditions (before the left-censoring exclusion), Devin in 354, Copilot in 315, Cursor in 71 and Claude_Code in 59 (a repository can count under several).
- **Reviewer count.** The additive baseline does not use the reviewer count, and the frontier does. A frontier win on y1 is consistent with reviewer activity moving with merges for reasons other than queueing; the reviewer-only null (Analysis) bounds this.

## Analysis

- **Frontier:** the M5 frontier exactly as frozen, built and tuned on the dev set only.
- **Unsealing record.** Before any holdout outcome is read, an ADR is merged to `main` that lists the SHA-256 of three things:
  1. the frozen M5 frontier module;
  2. T1's field adapter, the code that maps a repository-month's inputs and pre-window statistics to the frontier's inputs;
  3. T1's scoring module (the baseline, the metrics and the bootstrap).

  The ADR also names each frontier input and the pre-window statistic it comes from. The runner recomputes the three hashes from the working tree, refuses if any differs from the ADR, and only then opens the sealed store. After the record exists, a change to any of the three voids the run unless it is made by amendment.
- **Additive baseline:**
  - ŷ1 = p_h·H_m + p_a·A_m.
  - p_h: among the repository's PRs created in the pre-window that are not in A, the share with a non-null merged_at at pull time.
  - p_a: among agent PRs created in the post-window months of the **dev** repositories, those merged (non-null merged_at at pull time) over those opened, summed across repositories.
  - ŷ2 = the median time to merge over all of the repository's PRs merged in the pre-window: one median over PRs, with no congestion term.
- **Inputs:** both models get the same observed inputs for each month (PRs opened by humans and by agents, and the reviewer count) and nothing else from the post-window.
- **Interval for ΔMAE:** a paired cluster bootstrap over holdout repositories (COMMON §2: 10,000 resamples, percentile 95%). Each resample draws `n_h` repositories with replacement and recomputes ΔMAE for y1 and y2 on the same draw. Repositories without a non-missing y2 month are dropped from that resample's y2 computation only.
- **Seed and software:** the bootstrap seed is `20261022` (PROPOSAL), with COMMON §2's generator and percentile method: one generator for both metrics, each resample drawing its indices in order. The software pin and the runner guard are COMMON §2's.
- **Sensitivity (report-only, not part of pass or fail):**
  - (a) count as reviewers the accounts that merged a PR without a review; as for reviewers, the PR's own author and bots are not counted;
  - (b) drop the PRs of accounts whose login ends in `[bot]` from `H_m`, from y1 and from the y2 pool.

  Each is reported beside the primary result.
- **Reviewer-only null (report-only).** ŷ1 = k_r·R_m, where R_m is month m's counted reviewers and k_r is the repository's merged PRs per reviewer-month over the pre-window: its pre-window merged PRs divided by the sum of its six monthly reviewer counts. A zero sum leaves the repository out of this comparison and is counted. ΔMAE(frontier − reviewer-only) for y1 is reported with its paired interval. If the interval's upper bound is not below 0, the RESULTS line carries the label "capacity proxy not excluded". The label never changes pass or fail.
- **Scale-free ΔMAE (report-only).** ΔMAE_rel is the equal-weight mean over repositories of (MAE_frontier,r − MAE_additive,r) divided by a per-repository scale, with the same paired interval. The scale is the pre-window mean monthly merges for y1 and the pre-window median time to merge for y2.

## Calibration (A1): report-only (Could)

This section fixes how calibration **would** be measured. The computation is a Could and never enters pass or fail.

- **Whether it runs.** A1 is computed if and only if the Could slot is taken at the week-9 check, on hours alone. The decision and the hour figures go in the kill-log before any A1 number exists. Otherwise the RESULTS line says "A1: not computed (slot not taken)".
- **Residual ratios.** For each model and each metric, apply the model to every pre-window month of every **dev** repository, using the same inputs as in Analysis. The residual ratio of a month is y / ŷ. Months with ŷ = 0, and y2 months that are missing, are left out of the pool and counted.
- **80% interval, for both models.** Let q10 and q90 be the 10th and 90th percentiles of that model's pooled residual ratios for that metric, computed by COMMON §2's percentile method. For a held-out month with prediction ŷ, the 80% interval is [q10·ŷ, q90·ŷ]; a held-out month with ŷ = 0 has the interval [0, 0]. The frontier and the additive baseline each use their own pool.
- **Coverage.** The share of held-out repository-months, per model and metric, whose observed y lies inside its 80% interval, endpoints included.
- **PIT.** For a held-out month, PIT = F̂(y / ŷ), where F̂(t) is the share of the same pooled residual ratios at or below t. Reported as a 10-bin histogram on [0, 1], with each bin's count and its binomial standard deviation.
- **Disclosure, beside every calibration number:**
  - Every quantity fitted on the pooled months is listed per model: p_h and ŷ2 for the additive baseline, and for the frontier the inputs named in the unsealing record. Both models' intervals are therefore optimistic by construction.
  - The intervals are built on pre-adoption months and scored on post-adoption months, so coverage mixes calibration with the change of regime at adoption. The two are not separated here.
  - The share of months left out of the pool for ŷ = 0 is reported per model. For the additive baseline's y1 these are the months with p_h·H_m + p_a·A_m = 0, typically months with no PRs opened.

## Kill rule and consequence

- **K1** applies through the sample-size rule under Threshold. A cancelled T1 is neither pass nor fail (COMMON §5).
- **Fail → K3:** the additive baseline becomes the default sizing model, and the gate's queue-region check drops to FLAG only.
- **Fail with T2 failing → K2. Fail with T5 failing → K9** (COMMON §7). A void T1 from COMMON §5 items 1, 3, 4 or 5 counts as a fail for these rules; a void from item 2 is re-run under the same tag (COMMON §5).

## Void conditions

Besides COMMON §5, T1 is **void** if any post-window quantity of a holdout repository, other than its count of agent PRs opened, is read before the unsealing record (Analysis) exists. Until then, all post-window quantities of holdout repositories are written only to the sealed store, and the runner refuses to read it. Dev repositories' post-window quantities are readable once the split is drawn. The count of agent PRs opened is allowed out earlier because eligibility step 5 needs it.

## Allowed deviations

1. A repository with any page of the pull that cannot be fetched after the pull's retries is excluded and counted. Months are not reconstructed from partial pages.
2. Exclusions for reasons the eligibility steps do not name are made **before the split is drawn**. Each is listed by name, with its reason, in `eligible_repos.csv`, and reviewed refute-first before the split. For each such exclusion the funnel reports which side of the split the repository would have fallen on.
3. Nothing else may change without an amendment (COMMON §6). After the split is drawn, an amendment to a rule under Data is reported as secondary (COMMON §6).

## Roles and blinding

- **Author:** the build lead (Opus). **Refute-first review:** Fable, before the freeze (`prereg/reviews/fable-2026-10-21.md`). **Sign-off:** Jeff signs every PROPOSAL by a relayed Y that quotes its request ID.
- Blinding is procedural:
  - the split salt does not exist before the freeze;
  - the eligible list, the pull's manifest and the login list are fixed by hash in the split ADR before the split is drawn;
  - holdout outcomes stay sealed until the unsealing record fixes the frontier, the adapter and the scoring code by hash;
  - the runner guard refuses an unfrozen protocol.

## Reporting

One `RESULTS.md` line, published pass or fail. It gives:
- the outcome and, where they apply, the labels "underpowered" and "capacity proxy not excluded";
- ΔMAE for y1 and y2, with their 95% intervals;
- n, n_h and the dev count;
- the full eligibility funnel and the agent mix;
- the carry-over share of first-pre-window-month merges;
- the sensitivity results, the reviewer-only null and ΔMAE_rel;
- the calibration numbers with the disclosure above, or "A1: not computed (slot not taken)";
- the tag and the receipt.
