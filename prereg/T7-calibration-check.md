# T7: calibration check of the synthetic generator

- **ID:** T7 · **Version:** v1 · **Status:** FROZEN v1 · **Kind:** check (COMMON §3). It checks calibration; it is not evidence that the generator is realistic.
- **Scheduled:** the releases are identified in week 2, before any M9 code. The check and its report are in week 9. **Conventions:** `prereg/COMMON.md` applies throughout.

## Hypothesis

No hypothesis: T7 is a calibration check. It verifies that the S and M presets reproduce two public marginals within frozen thresholds:
- wages by occupation, from the BLS Occupational Employment and Wage Statistics (OES);
- quits by industry, from the BLS Job Openings and Labor Turnover Survey (JOLTS).

Structure the benchmarks do not cover stays at PRIOR grade.

## Primary metrics

- **Wages:** for each benchmarked occupation and preset, the Kolmogorov–Smirnov distance D between the generated wages and the wage distribution implied by the published OES percentiles (Analysis).
- **Quits:** for each benchmarked industry and preset, the relative gap between the mean of the generated monthly quits rates and the mean of the 36 published monthly rates. The two-sample KS distance and the two standard deviations are reported, not scored.

## Threshold

- **Pass:** for both presets, all of these hold:
  - every wage D is at most 0.05 (Jeff chose 0.05 on 2026-10-19; PROPOSAL);
  - every quits gap is at most 10% of the published mean (Jeff chose the level test on 2026-10-19; PROPOSAL);
  - every benchmarked marginal has enough generated values (Analysis, minimum size).
- **Fail:** any benchmarked marginal is above its threshold or too small, except as the data card allows (Analysis).
- The plan scored quits with a two-sample KS. With only 36 published months, that test fails a correctly calibrated generator too often (review finding F-b17), so quits are scored on their level.

## Data

### Public benchmarks and the release rule

- **Sources:** BLS OES national wage percentiles by occupation, and BLS JOLTS monthly quits rates by industry.
- **Release rule:** use the newest OES release and the newest JOLTS release available on 2026-10-25. Research identifies them in week 2 and records them in the data card **before any M9 code**. Later releases are not used, even if they appear before week 9.
- **Pinned like AIDev.** The downloaded files are pinned in a data manifest, `data-manifests/bls.json`, with their URLs, retrieval dates and SHA-256. An input whose hash differs voids the run (COMMON §5).
- **The lists and the maps bind M9.** The week-2 data card lists the generator's job families and industries by name, with their expected size per preset. M9 implements exactly that list; the generator may not add, drop or rename a family or an industry without an amendment.
  - Each family maps to exactly one SOC detailed occupation, and each industry to exactly one JOLTS industry series (PROPOSAL).
  - A family or industry with no single fitting code is left unmapped and stays PRIOR.
  - Every mapped family and industry is a benchmarked marginal.
- **Series choices (PROPOSAL):**
  - OES annual wage percentiles at national level;
  - JOLTS seasonally adjusted monthly quits rates;
  - the quits window is the 36 most recent months in the pinned JOLTS release.

### Generated data

- **Presets.** The S preset uses 50 organizations, seeds 9001–9050; the M preset uses 50 organizations, seeds 9101–9150 (PROPOSAL). Seeds 9001–9999 are reserved for T7.
- **Development** of the generator and its calibration use seeds below 5000 only, as in T5. Seeds 5000 and above are reserved for scored runs (T5: 5001–5050; T6: 7101–7950 and 8001–8090; T7: 9001–9999).
- **Months.** Each organization is simulated for H = 12 months (PROPOSAL), and every month enters.
- **Generated wages:** each simulated worker's annual base wage, pooled over the organizations, per mapped occupation. The annual base wage is the hourly rate × 2,080 for hourly workers and the salary for salaried ones, matching the OES annual convention.
- **Generated quits rates:** for each industry and each simulated month, the pooled rate over all 50 organizations: total quits divided by total employment, as JOLTS defines a rate.

### Cell floor (report-only)

The share of M-preset cells (BU × region × job family) with fewer than 10 workers is reported. The floor of 10 is a PROPOSAL. By decision Q6 it may change, by an ADR, until the week-9 T7 report; it is frozen after that.

## Analysis

- **Published wage distribution.** For an occupation, F_pub is the piecewise-linear CDF through the published percentile points (p10, 0.10), (p25, 0.25), (p50, 0.50), (p75, 0.75) and (p90, 0.90). A percentile the release marks as top-coded is dropped.
- **Wage D:** the maximum of |F_gen(t) − F_pub(t)|, evaluated at every retained percentile point and at every generated wage between the lowest and highest retained point. At each generated wage it is evaluated both just below that wage and at it. F_gen is the empirical CDF of the generated wages, counting ties as "at or below". The tails outside that range are not scored.
- **Quits gap:** |mean of the 12 generated monthly rates − mean of the 36 published rates| divided by the published mean.
- **Minimum size.** A benchmarked marginal needs at least n_min = 2,000 generated values in a preset (PROPOSAL); for quits, the count is the expected number of quits in the preset, the industry's worker-months × the published mean rate, and the floor is n_min,quits = 1,500 (PROPOSAL). A marginal below its floor (n_min, or n_min,quits for quits) is a **fail** of that preset, unless the week-2 data card names it as expected below its floor there. In that case it is reported as "too few to score" and counted.
- **Why these sizes.** At n = 2,000, a correctly calibrated occupation exceeds D = 0.05 by chance with probability about 9 × 10⁻⁵, so even 30 marginals are safe. The 0.05 threshold catches a wage-level error of about 5%. For quits the pooled rate's relative standard deviation is about 1/√(expected quits); at 1,500 expected quits it is about 2.6%, so a calibrated industry exceeds the 10% gap by chance with probability about 1 × 10⁻⁴. At 2,000 worker-months and a 2% rate it would be about one time in two.
- **Seeds and software:** seeds as under Data. The software pin and the runner guard are COMMON §2's.

### Declared limitations (not varied)

- The generator is calibrated against the same public sources, so a pass shows that calibration worked, not that the generated organizations are realistic.
- Every benchmarked marginal must pass. With many marginals this is strict, and a fail on one marginal fails T7.
- Quits are checked on their level only. Their month-to-month spread depends on preset size and is reported, not scored.

## Kill rule and consequence

- **Fail →** the generator is recalibrated and the change disclosed. No headline result is drawn from a preset that has not passed. Structure the benchmarks do not cover stays PRIOR.

## Void conditions

Besides COMMON §5, T7 is **void** if:
- a release later than the release rule allows was used;
- the mapping changed after any M9 code was committed;
- a scored number used a seed outside the ranges under Data or under Allowed deviations;
- the generator's list of families or industries differed from the data card's.

## Allowed deviations

- **Reruns after recalibration.** T7 is a check: after a fail, the generator may be recalibrated and T7 rerun on fresh seeds (rerun k uses S: 9001 + 200·k to 9050 + 200·k and M: 9101 + 200·k to 9150 + 200·k, for k = 1 to 4; PROPOSAL). A fifth rerun needs an amendment. Every run, failed or passed, is reported with what changed. The thresholds, the release rule and the mapping do not change.
- The cell floor may change by ADR until the week-9 T7 report (decision Q6).
- Nothing else may change without an amendment (COMMON §6).

## Roles and blinding

- **Author:** the build lead (Opus). **Release identification and the data card:** Research. **Refute-first review:** Fable, before the freeze. **Sign-off:** Jeff signs every PROPOSAL by a relayed Y that quotes its request ID.
- No blinding: the benchmarks are public, and the generator is calibrated to them in the open. The release rule and the mapping, fixed before any M9 code, keep the comparison from being chosen after the fact.

## Reporting

One `RESULTS.md` line per T7 run, published pass or fail. It gives:
- every benchmarked marginal's D or quits gap, with its threshold, and each quits marginal's KS distance and standard deviations;
- the marginals too small to score;
- the releases used, with their hashes;
- the mapping version;
- the cell-floor share;
- what changed since the previous run;
- the tag and the receipt.
