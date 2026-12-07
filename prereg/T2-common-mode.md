# T2: common-mode errors within a model family

- **ID:** T2 · **Version:** v1 · **Status:** FROZEN v1 · **Kind:** test (COMMON §3)
- **Scheduled:** week 5 (scored run); the local-model smoke test is in week 2 · **Conventions:** `prereg/COMMON.md` applies throughout.
- **Task families:** "task family" always means one of these two, and "model family" always means a group of models from one developer's model series. `vocab/task_class.yaml` lists both ids; the definitions are quoted here so that this file stands alone:
  - `recon.faulted`: faulted reconciliation. Reconcile two record sets into which one known fault has been planted, and name the fault.
  - `testgen.mutant`: mutant test writing. Write tests for a given function that pass on the original code and fail on a planted mutant.

## Hypothesis

- **H1:** on each task family, the binary errors of two models from the same model family are more correlated than the errors of two models from different model families.
- **What the design actually tests.** With one model per local model family, the five models form 10 pairs: the 3 within-family pairs are all Claude tier pairs, and the other 7 are cross-family. So T2 effectively tests whether **the Claude tiers' errors correlate more with each other than with the local models' errors**. A pass cannot separate "same model family" from "same provider and serving stack" or "similar capability" (see Declared limitations).
- **H0:** on at least one task family, within-family pairs are not more correlated than cross-family pairs.
- The inference is over items; the models are fixed.

## Primary metric

For each task family t, each model m and each scored item i, the error e_{m,i} is 1 if the adjudicator (under Analysis) marks m's answer to i wrong or unparseable, and 0 otherwise.

- **φ_{m,n}:** the Pearson correlation of the binary vectors e_m and e_n over the retained items of t (the phi coefficient). Every pair uses the same retained items (Data, item exclusions).
- **D_t = (mean φ over within-family pairs) − (mean φ over cross-family pairs)**, each mean taken with equal weight per pair. Positive favours H1.

## Threshold

- **Pass:** D_t > 0 **and** the lower bound of its 95% bootstrap interval is above 0, on **both** task families.
- **Fail:** anything else. That means D_t ≤ 0 on either task family, or either interval reaches 0 or below.
- **Not evaluable**, which counts as a **fail** for K2:
  - after the exclusions under Analysis, a task family has fewer than 1 within-family pair or fewer than 2 cross-family pairs; or
  - more than 10% of a task family's bootstrap resamples are discarded (Analysis; PROPOSAL).
- **Sample size:** each task family has N = 200 scored items (Jeff chose 200 on 2026-10-19; the plan had 100). If a task family has fewer than 160 items left after the item exclusions (PROPOSAL), T2 runs and is labelled **underpowered**.
- **Power (declared).** The refute-first review simulated an assumed effect: a model-family factor that lifts within-family φ from 0.27 to 0.38, so D_t = 0.11. Under that assumption, at N = 200 the sampling SD of D_t is about 0.05. The test then has about 56% power per task family, and about 31% for both. A fail is therefore weak evidence against H1, and it is reported with this sentence.

## Data

### Items

- **Scored set:** 200 items per task family, drawn by the task family's seeded generator with seed `20261105` (PROPOSAL). The file listing the items, with its SHA-256, is committed and its hash written in the kill-log **before any model call on any scored item**.
- **Development set:** 10 items per task family (PROPOSAL), drawn with seed `20261026` (PROPOSAL), for the week-2 smoke test and for prompt and harness work. If a development item is identical to a scored item (the same generator output bytes), the scored item is replaced by the next draw of the scored generator, and the replacement is reported.
- No scored item is shown to any model, or read by the author, before the scored run.

### Models

- **Claude tiers:** three hosted Claude tiers, one model family.
- **Local models:** two open-weight models, one from each of two model families other than Claude.
  - Their base models come from different developers.
  - Neither is a fine-tune or distillation of the other or of a Claude model.
  - Each is pinned by its name and the SHA-256 of its weights file.
- **Hosted interface: the CLI branch** (PROPOSAL; Jeff chose it on 2026-10-20). Both branches are pre-declared (an execution, not an amendment; COMMON §6).
  - **CLI branch:** the tiers are called through the Claude Code CLI on the subscription. Each tier is pinned by its exact model identifier, `claude --version` and the UTC date of the pin.
    - **CLI checks at the week-2 smoke test.** The CLI must run with the committed template as its only system prompt, with tools disabled and with the same sampling settings as the local models, and it must report the model identifier.
    - If any check fails, the CLI branch is not available. The scored run then waits for the API branch, or for an amendment that declares the difference (COMMON §6).
  - **API branch:** only if a CLI check fails. The token cost of the scored run is estimated from the token counts measured at the week-2 smoke test; if Jeff approves that cost before any scored call, the hosted tiers are called through the provider's HTTP API. Each tier is pinned by its exact model identifier, the HTTP client version from `uv.lock` and the UTC date of the pin.
  - The branch taken is recorded in the pinned list. Nothing is spent without Jeff's Y.
- Hosted performers can change without notice; this is why the version-unknown rule exists (COMMON §4, ADR-0009). A pin records what can be named, not a guarantee that the hosted model stayed the same.
- **Pre-declared branch (two sizes):** whether a local model family runs at 2 sizes is decided at the week-2 pin and recorded in the pinned list. If it does, both sizes are scored, and the pair between them counts as a within-family pair. With 6 models there are then 4 within-family and 11 cross-family pairs.
- The pinned list, with every identifier, version, date, hash and branch, is committed before the first scored model call.

### Item exclusions (applied in this order)

1. An item is removed from its task family for **all** models only when a call ends in a **transport, API or harness fault** (a connection error, an HTTP error or a crash) after 2 retries (PROPOSAL). Every pair therefore uses the same items.
2. An item whose adjudication cannot run (for example, the item's own reference answer fails its check) is removed for all models and listed by ID.

Each of the following is an **error** (e = 1), not an exclusion:
- a call that runs to the time-out while the model is responding;
- a wrong answer;
- an empty answer;
- an unparseable answer.

Time-outs and unparseable answers are counted per model in the report. Every removed item is listed with its reason.

### Split

There is no train/test split: every retained scored item is scored. The development set takes its place for all tuning.

## Analysis

- **Calls:**
  - One attempt per model per item; retries are for faults only (Data).
  - The only system prompt is the committed prompt template, identical for all five models. It states the answer format, and the development set confirms that every model can produce that format.
  - No model gets tools.
  - Temperature is 0 for every model. If the hosted interface does not accept it, every model, the local ones included, runs with that interface's documented sampling settings, and they are recorded. If they are not documented, the CLI branch fails its checks (Data).
  - The per-call time-out is 10 minutes (PROPOSAL).
  - **Model identifier.** Each hosted response's model identifier is logged and must equal its pin (void condition 3). On the API branch it is the response's `model` field. On the CLI branch it is read from the CLI's structured output; whether the CLI provides it is checked at the week-2 smoke test.
- **Adjudication:**
  - Deterministic, with no model in the loop (no LLM judge). Each answer is recorded as correct, wrong or unparseable (no answer in the committed format).
  - `recon.faulted`: an answer is correct if it names the planted fault exactly as the item's reference specifies.
  - `testgen.mutant`: an answer is correct if the written tests pass on the original code and fail on the planted mutant.
  - Each task family's adjudicator is committed, and its hash written in the kill-log, before the first scored model call.
- **Zero-variance exclusion:** within a task family, a model whose error vector is constant (all 0 or all 1) has no defined φ. Its pairs are excluded from D_t, and the model and its error rate are reported.
- **Interval for D_t:** an item bootstrap within each task family (COMMON §2: 10,000 resamples, percentile 95%).
  - Each resample draws retained items with replacement as `rng.integers(0, N_t, size=N_t)`, where N_t is the task family's retained item count, and recomputes every φ and D_t on the same draw.
  - A pair whose vector becomes constant in a resample is left out of that resample's means.
  - A resample in which either mean has no pairs is discarded and counted, and the interval is taken over the remaining resamples. If more than 10% are discarded, the task family is not evaluable (Threshold).
  - Per model, the error count and the share of resamples in which its vector was constant are reported.
- **Seed and software:** the bootstrap seed is `20261022` (PROPOSAL), with COMMON §2's generator and percentile method. The software pin and the runner guard are COMMON §2's.
- **Reported, not tested:** N_eff = k / (1 + (k − 1)·ρ̄) per task family, where k is the number of models with a defined φ and ρ̄ is the mean φ over all their pairs; also for the Claude tiers alone.
- **Sensitivities (report-only, not part of pass or fail):**
  - **Rate-free correlation.** D_t is recomputed on the tetrachoric approximation to each pair's correlation: r = (w − 1)/(w + 1), with w = OR^k. OR is the odds ratio of the pair's 2 × 2 error table with 0.5 added to every cell. The exponent is k = (1 − |p_m − p_n|/5 − (0.5 − p_min)²)/2, where p_m and p_n are the two error rates and p_min is the smallest of the four marginal proportions. If D_t on φ and on this scale differ in sign on a task family, the RESULTS line carries the label "rate-sensitive".
  - **Parsing.** D_t is recomputed with every item that any model left unparseable removed for all models. If any model has more than 10 unparseable answers on a task family, the RESULTS line says so.

### Declared limitations (not varied)

- All within-family pairs are Claude pairs (unless the two-size branch runs), so model family is confounded with provider, serving stack and, possibly, capability level.
- φ depends on the two models' error rates. Equal rates give the largest φ, and a spread of rates lowers within-family φ as readily as cross-family φ. The rate-free sensitivity is invariant to the rates and shows how much of D_t they explain.
- Shared item difficulty raises φ for every pair. It biases D_t only if it acts unequally on within-family and cross-family pairs.
- On the CLI branch, the three tiers share one harness that the local models do not. The CLI checks (Data) remove its system prompt and tools; any effect that remains is correlated within the family and favours H1.
- All models use the same sampling settings, so sampling noise does not separate the Claude tiers from the local models. If those settings are stochastic, the noise lowers every φ, which works against H1 overall. The development items are run twice per model with the scored settings, and each model's agreement between the two runs is reported.

## Kill rule and consequence

- **Fail →** the concentration rule is removed from the gate, and cards report ρ uncapped.
- **Fail with T1 failing → K2** (COMMON §7). A not-evaluable T2 counts as a fail here.
- **K10:** the week-2 smoke test runs one development item end-to-end on both local models.
  - It **fails** if either local model does not return an answer that the adjudicator can score within the time-out, or if the adjudicator itself cannot run. A wrong answer is a **pass** of the smoke test.
  - If it fails, T2 is redesigned, or K2 rewritten, by amendment **before week 5** (COMMON §6).
  - The smoke test uses development items only.

## Void conditions

Besides COMMON §5, T2 is **void** if:

1. any model is called on a scored item before the item set's hash, the adjudicators' hashes and the pinned model list are in the kill-log;
2. a scored item was used in the smoke test, in prompt work or in harness work;
3. a model other than the pinned one answered a scored item: a local model whose weights hash differs from its pin, or a hosted call whose logged model identifier differs from its pin. This is a fault COMMON §5 treats as fixable. If the pinned models are still available, the run is repeated in full with them, and the fault and the fix are recorded in the receipt. Otherwise a replacement needs an amendment.

## Allowed deviations

- Fault retries and item exclusions exactly as under Data.
- If a pinned hosted tier is withdrawn before the scored run, T2 runs only after an amendment names its replacement (COMMON §6). Running with fewer models is not an allowed deviation.
- Nothing else may change without an amendment (COMMON §6).

## Roles and blinding

- **Author:** the build lead (Opus). **Refute-first review:** Fable, before the freeze (`prereg/reviews/fable-2026-10-21.md`). **Sign-off:** Jeff signs every PROPOSAL by a relayed Y that quotes its request ID.
- **The author is a model of the hosted family under test.** It also writes the harness and the adjudicators. So the hashes, the fixed template and the published per-model development-set outcomes are the control, not the author's restraint.
- Blinding is procedural: the scored items, the adjudicators and the model pins are fixed by hash before the first scored call, and no scored item is seen before the run.

## Reporting

One `RESULTS.md` line, published pass or fail. It gives:
- the outcome and its labels ("underpowered", "rate-sensitive");
- the declared-power sentence;
- D_t for each task family, with its 95% interval;
- the full φ matrix per task family, and each model's error, time-out and unparseable counts;
- the excluded items and models, with reasons;
- the discarded-resample counts;
- N_eff and both sensitivities;
- each model's agreement between the two development-set runs;
- the pinned model list and the hosted-interface branch taken;
- the tag and the receipt.
