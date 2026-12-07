# PROPOSAL sign-off record

Jeff signs every PROPOSAL value in the pre-registration by a relayed Y that quotes its request ID. The values are signed in three batches (plan §2.3). L ticks each line, citing the approval and the relay time (UTC).

- **Batch 1 (H-3):** COMMON and T1–T3, as on PR-08 at `2635c8e`. **Signed: "Y H-3", relayed 2026-10-19 15:58 UTC.** Values marked (chosen) are Jeff's calls of the same day, made while dispositioning the refute-first review (`prereg/reviews/fable-2026-10-21.md`).
- **Reopened:** T2-09 (the hosted-interface branch). The check of the applied dispositions (F-a83) changed what "otherwise CLI" means: if the CLI fails its checks, T2 waits for the API branch or for an amendment. T2-09 is therefore signed again in batch 3.
- **Batch 2 (H-4):** T4–T7, as on PR-07b at `6165cbb`. **Signed: "Y H-4", relayed 2026-10-19 16:42 UTC.** T5's skeptic-prior and SLO procedure is not in this batch; it goes to batch 3 with T2-09.
- **Batch 3 (W1-24):** the final values after all dispositions. Signed: T1-D7, T2-09, T5-11, T6-10, T7-10 and T5-G (G's procedure text, by its SHA-256) below. The T4–T7 rows came from PR-07b's `prereg/reviews/batch3-t4-t7.md`, deleted when #16 was merged in. It also carries one wording change to T1 made after batch 1: sensitivity (a) leaves out a merger who is the PR's own author or a bot, as T1 does for reviewers (Jeff's decision 7, 2026-10-19). It also carries two changes on PR-07b made after batch 2: T7's quits floor n_min,quits = 1,500 expected quits (`f20b036`, finding F-b81), and T5's sealed anchor and fallback files with the distribution vocabulary (`c2efc34`, findings F-c01 to F-c08).

## Batch 1 (H-3)

| Signed | ID | Value | Consequence if signed |
|---|---|---|---|
| [x] Y H-3, 15:58 | C-01 | Default seed 20261022 | Any protocol without its own seed uses it |
| [x] Y H-3, 15:58 | T1-01 | y2 missing in a month with < 3 merges | Thin months drop out of y2 |
| [x] Y H-3, 15:58 | T1-02 | Pass needs both CI upper bounds < 0 | Strict two-metric pass (plan) |
| [x] Y H-3, 15:58 | T1-03 | Pull PRs created a_r−7 … a_r+2 (chosen) | One extra month covers carry-over merges |
| [x] Y H-3, 15:58 | T1-04 | Step 0: full table, post-window ends by 2025-07, ≥ 3 agent PRs in it | 1,580 candidates at the pin |
| [x] Y H-3, 15:58 | T1-05 | Exclude a_r = 2024-12 as left-censored | −39 candidates |
| [x] Y H-3, 15:58 | T1-06 | Pre-window 6 months | Baseline fit length (plan) |
| [x] Y H-3, 15:58 | T1-07 | Post-window 2 months (chosen) | Four agents well represented |
| [x] Y H-3, 15:58 | T1-08 | Licence allowlist: 14 SPDX ids | Named funnel row |
| [x] Y H-3, 15:58 | T1-09 | ≥ 20 merged pre-window PRs | Eligibility (plan) |
| [x] Y H-3, 15:58 | T1-10 | ≥ 1 counted reviewer in ≥ 4 of 6 pre-window months | Eligibility (plan) |
| [x] Y H-3, 15:58 | T1-11 | ≥ 3 agent PRs opened in the post-window | Eligibility (plan) |
| [x] Y H-3, 15:58 | T1-12 | Dev set = first 30% by hash | Tuning set for M5/M6 (plan) |
| [x] Y H-3, 15:58 | T1-13 | Bootstrap seed 20261022 | Fixes the CI draw |
| [x] Y H-3, 15:58 | T1-14 | A1 pool: pre-window dev months (chosen) | Coverage mixes in the adoption shift; disclosed |
| [x] Y H-3, 15:58 | T1-15 | FIELD-OSS card version-known via dataset pin (chosen; ADR-0009) | T1 can issue a shape-only FIELD-OSS card |
| [x] Y H-3, 15:58 | T2-01 | N = 200 items per task family (chosen) | ~56% power per family at the assumed effect |
| [x] Y H-3, 15:58 | T2-02 | Underpowered below 160 items | Label only |
| [x] Y H-3, 15:58 | T2-03 | Not evaluable if > 10% of resamples discarded | Counts as a fail for K2 |
| [x] Y H-3, 15:58 | T2-04 | Scored-item seed 20261105 | Fixes the item set |
| [x] Y H-3, 15:58 | T2-05 | 10 dev items per task family, seed 20261026 | Smoke test and prompt work only |
| [x] Y H-3, 15:58 | T2-06 | 2 retries, then fault-only listwise exclusion | Time-outs count as errors |
| [x] Y H-3, 15:58 | T2-07 | 10-minute time-out per call | Slow answers are errors |
| [x] Y H-3, 15:58 | T2-08 | Bootstrap seed 20261022 | Fixes the CI draw |
| [x] Y H-3, 15:58 | T2-09 | Hosted interface: API if you approve the measured cost at week 2, else CLI (chosen) | No spend without your Y |
| [x] Y H-3, 15:58 | T3-01 | T3(0): 99.9% interval check, 5% precision cap (chosen) | A correct oracle passes; doublings if wide |
| [x] Y H-3, 15:58 | T3-02 | P–K cases at ρ 0.5 / 0.8 / 0.9 | 9 check cases |
| [x] Y H-3, 15:58 | T3-03 | Jackson cases: c 1 and 5 at 0.8 | 8 check cases |
| [x] Y H-3, 15:58 | T3-04 | T3(1) P90 floor 0.10 service times | Zero-P90 cells become computable |
| [x] Y H-3, 15:58 | T3-05 | Acceptance probability 0.9 (grid and pre-step) | Rework load in every cell |
| [x] Y H-3, 15:58 | T3-06 | Periodic spike, period 200, duty 10% (chosen) | 96 spike cells become passable |
| [x] Y H-3, 15:58 | T3-07 | Grid seeds 0–29 | Fixes the grid draws |
| [x] Y H-3, 15:58 | T3-08 | Pre-step utilization 0.60 | Post-step 0.68–0.98, all stable |
| [x] Y H-3, 15:58 | T3-09 | 2,000 units before the step (1,000 warm-up), 500 after | Transient window |
| [x] Y H-3, 15:58 | T3-10 | Observed transient P90 pooled over 30 replications | T3(2) metric |
| [x] Y H-3, 15:58 | T3-11 | Buffer safety factor s = 1.2 (form fixed; chosen) | Slack is fixed, not tuned |
| [x] Y H-3, 15:58 | T3-12 | Covered: upper bound max(2 × observed, observed + 0.10) | Over-sizing counts as a miss |
| [x] Y H-3, 15:58 | T3-13 | Reference machine = the bot's box | Where the timing pilot runs (plan) |
| [x] Y H-3, 15:58 | T3-14 | Grid compute trigger: projected > 24 h | Grid shrinks to 2 × 10⁴; T3(0) keeps 10⁵ |

## Batch 2 (H-4)

| Signed | ID | Value | Consequence if signed |
|---|---|---|---|
| [x] Y H-4, 16:42 | T4-01 | Demo seed 1001 | Outside every scored-seed block |
| [x] Y H-4, 16:42 | T5-01 | (a) one-sided u* on the plotted pool size (chosen) | (a) asks: is S0 tighter than the P90 wait at 5 reviewers, 85%? |
| [x] Y H-4, 16:42 | T5-02 | (b) pass: ≥ 20% of review pools above break-even (pools chosen) | Pools, not BU-quarters |
| [x] Y H-4, 16:42 | T5-03 | 50 organizations, M preset | Size of the scored sample |
| [x] Y H-4, 16:42 | T5-04 | Organization seeds 5001–5050 | Scored seeds; development below 5000 |
| [x] Y H-4, 16:42 | T5-05 | Grid u = 0.30 … 0.99 in 0.01 steps, load = u·c | Where u* is searched |
| [x] Y H-4, 16:42 | T5-06 | (a) mean review time s = 1 h | Fixes what "2.5 h" means |
| [x] Y H-4, 16:42 | T5-07 | (a) acceptance probability 0.9 | Same as T3 |
| [x] Y H-4, 16:42 | T5-08 | Bootstrap seed 20261022 | Fixes the interval draw |
| [x] Y H-4, 16:42 | T5-09 | Plan gap = Σ max(c_q − c, 0) / Σ c | H-frag only (report-only) |
| [x] Y H-4, 16:42 | T5-10 | Fragmentation = 1 − Σ (load share)² | H-frag only (report-only) |
| [x] Y H-4, 16:42 | T6-01 | Each invariant test runs ≥ 200 examples | A skipped or empty test cannot pass |
| [x] Y H-4, 16:42 | T6-02 | T6(ii) pass at ≥ 24 of 30 | Plan's 80% |
| [x] Y H-4, 16:42 | T6-03 | 5 plans per class (40) + 10 clean | T6(i) size (plan) |
| [x] Y H-4, 16:42 | T6-04 | T6(i) run k seeds 7000 + 100k + j, k ≤ 9 | Fresh seeds every run |
| [x] Y H-4, 16:42 | T6-05 | Defect size X = max(0.5 FTE, 5% of claim) | Plan's X |
| [x] Y H-4, 16:42 | T6-06 | Adversary sees docs + ground truth, not code or tests, cannot run the gate | Black-box round |
| [x] Y H-4, 16:42 | T6-07 | N = 30 adversarial plans | Plan's N |
| [x] Y H-4, 16:42 | T6-08 | Base organizations: S preset, seeds 8001–8030 | Task size for the adversary |
| [x] Y H-4, 16:42 | T6-09 | Regeneration seeds 8031–8060; second set 8061–8090 | Seed blocks after a rules change or a fail |
| [x] Y H-4, 16:42 | T7-01 | Wage D ≤ 0.05 (chosen) | Catches a ~5% wage-level error |
| [x] Y H-4, 16:42 | T7-02 | Quits: mean within 10% of published (chosen) | Level test; KS reported only |
| [x] Y H-4, 16:42 | T7-03 | One SOC code per family, one JOLTS series per industry | No mixed benchmarks |
| [x] Y H-4, 16:42 | T7-04 | OES annual national; JOLTS seasonally adjusted; last 36 months | Which published series |
| [x] Y H-4, 16:42 | T7-05 | Seeds: S 9001–9050, M 9101–9150 | Scored seeds |
| [x] Y H-4, 16:42 | T7-06 | 12 simulated months per organization | Quits sample size |
| [x] Y H-4, 16:42 | T7-07 | Cell floor 10 (may change by ADR until the week-9 report, Q6) | Report-only share |
| [x] Y H-4, 16:42 | T7-08 | n_min = 2,000 generated values per marginal | Noise floor under 0.05 |
| [x] Y H-4, 16:42 | T7-09 | Up to 4 reruns, seeds 9001 + 200k …, k ≤ 4 | Reruns stay inside 9001–9999 |

## Batch 3 (W1-24)

- **Signed: "Y T1-D7", "Y T2-09 CLI", relayed 2026-10-20 17:23 UTC,** on T1 as on PR-08 at `9a81a59`; T2 was then set to the CLI. They sign the text only; they approve no merge.
- **Signed: "Y T2-09 keep API fallback", relayed 2026-10-20 17:46 UTC,** on T2 as on PR-08 at `22f109a`. It keeps T2 as written: the CLI is chosen, and the API branch is used only if a CLI check fails and only on Jeff's separate Y to its measured cost. T2 is not edited. It signs the text only; it approves no merge.
- **Signed: "Y T5-11", "Y T6-10", "Y T7-10", relayed 2026-10-20 17:23 UTC,** on the values as on PR-07b at `5664e78`. They sign the text only; they approve no merge.
- **Confirmed: "Y T6-06", "Y T6-07", "Y T6-04", "Y T5-01", "Y T7-08", relayed 2026-10-20 17:46 UTC,** on the text as on PR-07b at `172e246` (`a90d9e5`). No value changes and no new line is added. They confirm the text only; they approve no merge.
- **Signed: "Y T5-G 1335f8dc4267ed32e495e63936db34af5cfe31e7343a923960384c93f59809e2", relayed 2026-10-20 18:22 UTC,** on G's T5 procedure text, `prereg/T5-break-even-utilization.md` lines 82–186 as on PR-07b at `a90d9e5`, which G confirmed by that SHA-256 in a comment on PR #16. It signs that text only; it approves no merge. The merge approvals of the same relay ("Y A-14", "Y A-10, L may write the manifest") are in the hour log.

In the "Where; from" column, T4–T7 line numbers are those of the protocol files on PR-07b when the rows were written.

| Signed | ID | Value | Consequence if signed | Where; from |
|---|---|---|---|---|
| [x] Y T1-D7, 17:23 | T1-D7 | Sensitivity (a) leaves out a merger who is the PR's own author or a bot, as for reviewers (decision 7) | Report-only; pass or fail unchanged | T1; Jeff's decision 7, 2026-10-19 |
| [x] Y T2-09 CLI, 17:23; Y T2-09 keep API fallback, 17:46 | T2-09 | Hosted interface: CLI (chosen). If a CLI check fails at the week-2 smoke test, the scored run waits for the API branch or for an amendment (F-a83) | No spend without your Y; a failed CLI check delays T2 | T2; F-a83 |
| [x] Y T5-11, 17:23 | T5-11 | The prior vocabulary: `Fixed`, `Uniform`, `Beta`, `LogNormal`, `Normal`, `Poisson` and `k + Poisson`, `Choice`, `Round`, and `Truncate` (redraw, never clip); integer items only from `Fixed`, `Poisson`, `k + Poisson`, `Choice` or `Round`; a law that can leave its item's range is wrapped in `Truncate` | Both priors are written in it and M9 implements exactly it, so it bounds what the skeptic's prior can say. The sealed anchor and fallback files were written to it; a different vocabulary would need them rewritten and sealed again | T5 `:40-51`; Fable PR #16 review M-4 |
| [x] Y T6-10, 17:23 | T6-10 | At most 30 invalid adversarial plans; beyond that T6(ii) is reported as not evaluable | A free parameter that decides an outcome, like T2-03's 10% discard limit | T6 `:71`; b3 F-b98 |
| [x] Y T7-10, 17:23 | T7-10 | Quits minimum size n_min,quits = 1,500 expected quits per industry and preset (the industry's worker-months × the published mean rate) | A calibrated industry exceeds the 10% gap by chance with probability about 1 × 10⁻⁴; T7-08's 2,000 stays for wages | T7 `:61-62`; b3 F-b81 |
| [x] Y T5-G 1335f8dc…, 18:22 | T5-G | G's T5 procedure text (`prereg/T5-break-even-utilization.md` lines 82–186, below the list of required contents), identified by `sed -n 82,186p prereg/T5-break-even-utilization.md \| sha256sum` as on PR-07b at `a90d9e5`, which G confirmed in a comment on PR #16: `1335f8dc4267ed32e495e63936db34af5cfe31e7343a923960384c93f59809e2` | The signature names one exact text; any later change to it is an amendment | T5 `:82-186`; G's comment on PR #16 |

### Batch-2 values whose consequence the b3 fixes touch, without changing the value

No new line is proposed for these; Jeff confirms that none is needed.

- [x] Y T6-06, Y T6-07, 17:46. **T6-06, T6-07:** under F-b82 the adversary also writes the honest form of its change for each plan (T6 `:68`). That changes what it produces, not what it sees or how many plans it makes.
- [x] Y T6-04, 17:46. **T6-04:** F-b93 states that run k counts from k = 1, so T6(i) uses 7101–7950.
- [x] Y T5-01, 17:46. **T5-01:** F-b84 gives (a) its own pass or fail, which K9 reads as T5(a) when K6a has fired; F-b89 corrects the sentence about u_plan = 1.0. Neither moves the rule.
- [x] Y T7-08, 17:46. **T7-08:** stays as signed for wages; T7-10 takes over quits.
