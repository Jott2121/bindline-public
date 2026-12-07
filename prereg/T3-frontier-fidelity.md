# T3: fidelity of the analytic frontier against a simulator

- **ID:** T3 · **Version:** v1 · **Status:** FROZEN v1
- **Kind:** T3(0) is a **check**; T3(1) and T3(2) are **tests** (COMMON §3).
- **Scheduled:** weeks 3–4 · **Conventions:** `prereg/COMMON.md` applies throughout.
- **Oracle:** the discrete-event simulator Ciw 3.2.7 (decision D-04). Replacing it, including by the SimPy fallback, is an amendment (COMMON §6).

## Hypothesis

- **T3(0), check (no hypothesis):** the Ciw set-up reproduces closed-form queueing results, so the oracle is configured correctly. A pass is not evidence for any claim.
- **T3(1), H1:** at utilization ≤ 0.9, the frozen analytic frontier (M5, including its P90 rule) predicts the simulator's P90 wait within tolerance for at least 90% of a pre-registered grid of configurations. Its throughput prediction must also be within tolerance, but that is a bookkeeping check, not evidence (Analysis). **H0:** fewer than 90% of the configurations are within both tolerances.
- **T3(2), H1:** the frontier plus a shock buffer of fixed form, fitted on one set of shocks, covers the transient P90 wait without over-sizing it on a disjoint set of shocks, in at least 90% of pools. **H0:** it does so in fewer than 90%.

## Primary metrics

- **T3(0):** for each case, the replication mean of the simulated quantity, its standard error over the replications, and the closed-form value.
- **T3(1):** for each grid configuration, whether the frontier is within tolerance of Ciw for **throughput** and for **P90 wait**. The metric is the count of the 192 configurations at utilization ≤ 0.9 that are within both.
- **T3(2):** for each scoring pool, whether it is **covered** (Threshold). The metric is the count of the 12 scoring pools covered.

## Threshold

- **T3(0), per case** (the Little's-law cases use their own identity rule, under Data):
  - **Pass:** the closed-form value lies inside the 99.9% t-interval of the replication mean (t with 29 degrees of freedom: ± 3.66 × SE), **and** that interval's half-width is at most 5% of the replication mean. Jeff chose 5% on 2026-10-19; the plan had a flat 2% error, which a correct oracle fails by chance.
  - **Too wide:** a case whose half-width exceeds 5% is not failed. Its customers per replication are doubled, with the same seeds, and the case is rerun until the half-width is at most 5%. Each doubling is reported.
  - **Fail:** the closed-form value lies outside the interval. T3(0) passes only if every case passes; otherwise nothing downstream proceeds until the oracle is fixed and T3(0) passes (Allowed deviations).
- **T3(1):** pass if at least 173 of the 192 configurations at utilization ≤ 0.9 (90%, rounded up) are within both tolerances:
  - **throughput:** |frontier − Ciw| ≤ 0.10 × Ciw;
  - **P90 wait:** |frontier − Ciw| ≤ max(0.20 × Ciw, 0.10 time units) (the floor is a PROPOSAL). The floor keeps the rule computable where the P90 wait is 0, which it is wherever fewer than 10% of items wait.

  Fail otherwise. The 64 configurations at 0.95 and 0.98 are reported and never scored.
- **T3(2):** a scoring pool is **covered** if observed ≤ F_pre + buffer ≤ max(2 × observed, observed + 0.10). Here "observed" is the observed transient P90 wait, and F_pre and the buffer are defined under Analysis; the factor 2 and the 0.10 floor are PROPOSALs. A prediction above the upper bound is a miss, because the buffer sizes head-count. Pass if at least 11 of the 12 scoring pools (90%, rounded up) are covered; fail otherwise.

## Data

All data are simulated; there is no external data set. Time is measured in units of one mean service time.

### Runs (all parts)

- Runs are by time, with Ciw's `simulate_until_max_time`. A grid or T3(0) configuration runs for T = 10⁵ / (external arrival rate) time units, so about 10⁵ customers.
- A **customer** is one external arrival (one Ciw individual). Its rework passes are later visits of the same individual.
- **Warm-up and unfinished customers.** For a grid or T3(0) replication, the warm-up drops customers whose first arrival is in the first 10% of T. A T3(2) replication's warm-up is the 1,000 time units stated under T3(2) shocks. A grid or T3(0) customer who arrived in the measured horizon but has not started its first review when the run ends is left out and counted.
- **Lognormal service** has mean 1 and coefficient of variation 2. The underlying normal therefore has μ = −ln(5)/2 ≈ −0.8047 and σ = √ln(5) ≈ 1.2686. The same distribution object is used wherever lognormal service appears.
- The Ciw calls are part of the committed harness, so they are covered by its hash.

### T3(0) cases

- **M/M/c, Erlang C:** the probability of waiting and the mean wait, for c ∈ {1, 2, 5, 10} × utilization ρ ∈ {0.5, 0.8, 0.9}: 12 configurations, 24 cases.
- **M/G/1, Pollaczek–Khinchine:** the mean wait for deterministic, exponential and lognormal service, at ρ ∈ {0.5, 0.8, 0.9} (PROPOSAL): 9 cases.
- **Jackson network with a rework loop:** one M/M/c station whose finished items return to its queue with probability p ∈ {0.1, 0.3}, for c ∈ {1, 5} at effective utilization 0.8 (PROPOSAL): 4 configurations, 8 cases.
  - The closed forms: with λ_eff = λ/(1 − p), the mean number in the system is the M/M/c value at λ_eff, and the mean total time in the system is that number divided by λ.
- **Little's law:** one further case for each of the 25 configurations above. The replication mean of the time-average number in the system is compared with the observed arrival count divided by the measured time, times the mean time in the system. Little's law is an identity, so this case passes if the two differ by at most 2%.
- **Replications:** R = 30 (seeds 0–29).

### T3(1) grid

c ∈ {1, 2, 3, 5, 8, 13, 21, 34} × utilization {0.50, 0.60, 0.70, 0.80, 0.85, 0.90, 0.95, 0.98} × service {exponential, lognormal} × spike {none, periodic} = **256 configurations**. The scored denominator is the **192** at utilization ≤ 0.9.

- **Acceptance.** Every configuration has acceptance probability 0.9 (PROPOSAL): a reviewed item is accepted with that probability and otherwise returns to the queue for rework. Utilization is the offered load including rework, λ / (p·c·μ), computed at the base arrival rate.
- **Periodic spike** (Jeff chose it on 2026-10-19; it replaces the plan's single spike, which made the P90 wait depend on the run length):
  - The arrival rate doubles for the first 10% of every period of P = 200 time units (PROPOSAL).
  - The time-average offered load is then 1.1 × the configuration's utilization. That is below 1 at every scored level (0.99 at 0.9), while the unscored spike configurations at 0.95 and 0.98 are overloaded on average.
  - The P90 wait is taken over the whole measured horizon.
- **Replications:** R = 30 (seeds 0–29, PROPOSAL).

### T3(2) shocks

A **pool** is one combination of a shock size and a pool size c. A shock is a permanent step down in acceptance probability, from 0.9 (PROPOSAL) by the shock size, at the step time.

- **Calibration pools:** steps {−0.10, −0.20, −0.30} × c ∈ {3, 8, 21}: 9 pools, seeds 100–129.
- **Scoring pools (disjoint):** steps {−0.15, −0.25, −0.35} × c ∈ {2, 5, 13, 34}: 12 pools, seeds 200–229.
- **Before the step**, every pool runs at utilization 0.60 (PROPOSAL), with exponential service and no spike. Utilization after the step is therefore 0.60 × 0.9 / (0.9 + step): from about 0.68 (−0.10) to about 0.98 (−0.35), so every pool stays stable.
- The −0.35 step and the pool sizes 2 and 34 lie outside the calibration range. Near 0.98 the queue relaxes far more slowly than the 500-unit window, so those pools test a short transient, not a steady state.
- **Run length:** each replication runs 2,000 time units before the step, of which the first 1,000 are warm-up, and 500 time units after it (PROPOSAL). It then continues until every customer who arrived in the 500-unit window has started its first review, and the length of that extension is reported.

## Analysis

### Definitions

- **Wait:** the waiting time of a customer's first record, from its arrival to the start of its **first** review (the T5 SLO uses the same quantity). Rework passes add to the time in the system, not to the wait.
- **P90 wait:**
  - For one replication, the 90th percentile of its measured customers' waits. Ciw's value for a configuration is the mean of that over the replications.
  - For a T3(2) pool, the **observed transient P90 wait** is the 90th percentile of the waits of all customers who arrive in the 500 time units after the step, pooled over the pool's 30 replications (PROPOSAL).
  - Percentiles use COMMON §2's method.
- **Throughput:** accepted items per time unit over a replication's measured horizon; Ciw's value is the mean over the replications.
  - The throughput tolerance is a bookkeeping check, not evidence. On configurations without a spike it holds by identity, because a stable queue's throughput equals its arrival rate.
  - For spike configurations, the frontier's throughput prediction is the time-average accepted rate, 1.1 × the base rate.
- **Frontier inputs.** For each configuration the frontier receives exactly:
  - c, the external arrival rate, the mean service time, the service coefficient of variation and the acceptance probability;
  - for spike configurations, also the amplitude 2, the duty 0.1 and the period P.

  It receives no simulator output.

### Order of work and freezes

1. T3(0) is set up and run against the closed forms. It uses Ciw only, never the frontier.
2. The T3(1) grid code is written and the grid list committed. No grid configuration is simulated yet.
3. **The frontier, including its P90 rule, is frozen by hash (M5)**; the hash is written in the kill-log.
4. The T3(1) grid runs, and each configuration is scored against the frozen frontier.
5. **The buffer is fitted on the calibration pools only.**
   - The nine calibration pools run.
   - The buffer has a fixed form: buffer(step, c) = s × (a + b × (F_post − F_pre)).
     - F_pre and F_post are the frontier's steady-state P90 waits at the pool's pre-step and post-step parameters.
     - a and b are fitted by least squares on the nine calibration pools, regressing (observed transient P90 − F_pre) on (F_post − F_pre).
     - s = 1.2 is a fixed safety factor (PROPOSAL).
   - The fitted a and b are committed, and their hash written in the kill-log, **before any scoring pool is simulated**.
6. The scoring pools run, and each is scored as covered or not (Threshold).

### Seeds, software and compute

- Seeds are as listed under Data; no other seed is used for a scored number. The software pin and the runner guard are COMMON §2's.
- **Timing pilot.** Before T3(0), one replication of M/M/1 at ρ = 0.9 (T = 10⁵ / λ) is timed on the bot's box, which has been the reference machine since 2026-10-18 (PROPOSAL). The runtime is UNVERIFIED until then.
- **Pre-declared compute branch** (an execution, not an amendment; COMMON §6):
  - If the pilot time × 750 replications projects T3(0) over 4 wall-clock hours, the lognormal case at ρ = 0.9 is dropped from T3(0) and nothing else changes.
  - If the pilot time × 7,680 replications projects the grid over 24 hours (PROPOSAL), the grid's run length drops to T = 2 × 10⁴ / λ with R unchanged. T3(0) keeps 10⁵.
  - The pilot time, the projections and the branch taken go in the receipt.

  This departs from the plan's compute branch, under which T3(0) also shrank (review finding F-a64).

### Report-only (not part of pass or fail)

- **Indexing.** Rolling means are indexed by arrival time, over 50 time units.
- **Time to reach:** the first time after the step at which the rolling mean wait is within 10% of the frontier's post-step steady-state mean wait. It is "not reached" if that does not happen inside the 500-unit window.
- **Overshoot:** the peak rolling mean wait divided by that steady-state mean, reported only where the level was reached.
- **Pre-step P90:** the observed pre-step P90 wait, from the 1,000 measured time units before the step, beside the frontier's F_pre.
- **High utilization:** the T3(1) results at utilization 0.95 and 0.98.

### Validated region (for gate check 8)

- The region is stated separately for exponential and for lognormal service, at acceptance probability 0.9, for 1 ≤ c ≤ 34.
- For each service class, u_v is the largest grid utilization such that **every** level at or below u_v has at least 15 of its 16 configurations (8 pool sizes × both spike settings; 90%, rounded up) within both tolerances. If 0.50 does not qualify, the region is empty.
- This rule applies whether T3(1) passes or fails: a service class's region stops at its own u_v.
- Gate check 8 flags any cell outside the region for its service class, or with an acceptance probability other than 0.9.

## Kill rule and consequence

- **T3(0) fails →** the oracle is misconfigured, and nothing that depends on it proceeds until it is fixed and T3(0) passes.
- **T3(1) fails → K4** (COMMON §7): the project continues on the validated region defined under Analysis. Gate check 8 flags cells outside it, and the worked example uses Ciw directly for S and M cells outside it.
- **T3(2) fails →** the transient is declared outside the plan, and the artifact says so.

## Void conditions

Besides COMMON §5, a T3 result is **void** if:

1. any T3(1) grid configuration was simulated before the frontier's hash was in the kill-log;
2. any scoring pool, or any step-change shock other than the nine calibration pools, was simulated before the buffer's hash was in the kill-log, or the buffer was fitted on anything other than the calibration pools;
3. a scored number used a seed other than those listed under Data or, for a T3(0) rerun, under Allowed deviations.

## Allowed deviations

- **T3(0) reruns.** T3(0) is a check: when a case fails, the oracle set-up may be fixed and the whole suite rerun.
  - Each rerun must follow a recorded change to the set-up, never a bare change of seeds.
  - There are at most two reruns, on seeds 30–59 and then 60–89. A third needs an amendment (COMMON §6).
  - Every run, failed or passed, is reported. The closed forms, the cases and the pass rule do not change.
- The precision doublings under Threshold, and the compute branch under Analysis.
- Nothing else may change without an amendment (COMMON §6).

## Roles and blinding

- **Author:** the build lead (Opus). **Refute-first review:** Fable, before the freeze (`prereg/reviews/fable-2026-10-21.md`). **Sign-off:** Jeff signs every PROPOSAL by a relayed Y that quotes its request ID.
- Blinding is procedural:
  - the frontier is frozen by hash before the grid runs;
  - the buffer's form is fixed here, and its fitted values are frozen by hash before any scoring pool runs;
  - all the simulations are seeded, so any result can be rerun and checked.

## Reporting

One `RESULTS.md` line each for T3(0), T3(1) and T3(2), published pass or fail.

- **T3(0):**
  - every case's replication mean, SE, closed-form value and interval;
  - the doublings, and the number of T3(0) runs needed.
- **T3(1):**
  - the count within both tolerances out of 192;
  - every configuration's two errors, including the unscored ones at 0.95 and 0.98;
  - the validated region per service class.
- **T3(2):**
  - the number of scoring pools covered out of 12;
  - each pool's observed P90 wait, F_pre, buffer and bounds;
  - the fitted a and b;
  - the report-only quantities.
- **All parts:** the timing pilot, the compute branch taken, the tag and the receipts.
