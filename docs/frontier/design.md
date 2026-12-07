# Frontier design (M5)

Status: accepted design, frozen by hash in ADR-0020 (merged on Jeff's Y A-46); results in ADR-0022 and ADR-0024; build stage 5 (`docs/roadmap.md`). Settled at the lead's defaults (Jeff, 2026-11-03 15:48 UTC, "defaults"), with Fable's corrections of PR-73 and the order of work Jeff set by "Y A-44" (16:33 UTC). Sources: P3's M5 row and §2.4 check 4 (`docs/plan/p3-rm-sections.md`); ADV2 A-1, A-6 and A-10, O4's frontier chart, IDE2 §3.2 items 2 and 3 and IDE §3.3 (`docs/plan/frontier-sources.md`); prereg T1, T3 and T5 (frozen); `CONTRIBUTING.md`, Seal rule; `docs/gate/design.md` G-8 items 14–22. Where this file and a frozen prereg file differ, the prereg file wins and this file is wrong.

The frontier is analytic queue arithmetic: Erlang C with the Allen–Cunneen correction, an acceptance and rework term, and two kinds of work (P3 M5; IDE2 item 2). It is a pure function of its arguments: it reads no file and no data, and uses no simulator, fitted parameter, clock or randomness. It carries no T5 computation (Seal rule, item 1).

## F-1. Inputs

One **pool** of reviewers working one first-in, first-out queue. Time is in any fixed unit; T3 uses one mean service time.

| Input | Meaning | Rule |
|---|---|---|
| `c` | reviewers | integer, 1 or more |
| `s` | mean review time per review | above 0 |
| `cv` | coefficient of variation of review time | 0 or more (1 is exponential; T3's lognormal is 2) |
| `lam_h`, `p_h` | human items: external arrival rate and acceptance probability per review | rate 0 or more; probability in (0, 1] |
| `lam_a`, `p_a` | agent items: the same | as above |
| `spike` | optional periodic surge: amplitude `A`, duty `d`, period `P` | `A` ≥ 1, `d` in (0, 1), `P` above 0 |

A reviewed item is accepted with its kind's probability; otherwise it rejoins the queue for rework (T3, Acceptance). Arrivals of both kinds are Poisson; the spike multiplies both rates by `A` for the first `d·P` of every period (T3, Periodic spike). T3's single-kind settings are `lam_a = 0`. T1's adapter (stage 7) and the gate's adapter (gate step 6) map their inputs onto these; neither is part of M5.

## F-2. Load and utilization

- Reviews per unit time: `r = lam_h/p_h + lam_a/p_a` (each item is reviewed `1/p` times on average).
- Offered load `a = r·s`; **utilization** `rho = a/c`. With a spike, the time-average utilization is `rho_bar = rho·(1 + d·(A − 1))` and the peak is `rho·A`.

## F-3. Verified throughput (the frontier)

Accepted items per unit time (IDE §3.3, second bullet):

- **Below saturation** (`rho < 1`): every item is eventually accepted, so throughput is `lam_h + lam_a`.
- **At or past saturation** (`rho ≥ 1`): the reviewers work at capacity `c/s`, and under first-in, first-out with rework only a share `theta` of queue entries is served before the queue outgrows them. Kind `k` is then reviewed at rate `f_k = theta·lam_k / (1 − theta·(1 − p_k))`, where `theta` in (0, 1] solves `f_h + f_a = c/s` (found by bisection), and throughput is `p_h·f_h + p_a·f_a`. This is IDE §3.3's (c/s) × P(accept | reviewed) with P(accept | reviewed) taken from the reviewed mix, not the arrival mix (Fable, PR-73 B2): the arrival-mix ratio `(lam_h + lam_a)/r` is lower once only part of the rework is served.

The two pieces meet at `rho = 1` (`theta = 1`). Past it, throughput falls as agent volume rises whenever `p_a < p_h`: that is the collapse (IDE2 item 2). With one kind of work, as in T3, both forms give `p·c/s`. With a spike, throughput is `(1 + d·(A − 1))·(lam_h + lam_a)` while `rho_bar < 1` (F-6); T3's spike settings give 1.1 × the base rate.

## F-4. The falling region (gate check 4) and the validated region (gate check 8)

- **Falling region:** `rho ≥ 1` (`rho_bar` with a spike): the pool is at or past review capacity. This covers IDE2's "cells sitting in the falling region or past their pool's capacity" with one rule. `region(pool)` returns `falling = rho ≥ 1` and `distance = |1 − rho|`, never negative; the gate reads the distance only outside the falling region (gate G-8 item 17), so its 0.05 band flags `0.95 ≤ rho < 1`.
- **Validated region:** T3's Analysis rule. A pool is inside only if every kind with arrivals has acceptance 0.9, `cv` is 1 (exponential) or 2 (lognormal), `1 ≤ c ≤ 34`, and `rho ≤ u_v` for its service class. `validated(pool, limits)` takes the per-class `u_v` table as an argument; the table was to come from the T3(1) grid (stage 6), which left the region empty for both service classes (ADR-0022), so the table is empty and `frontier.toml` has no `[limits]`; the gate's adapter (gate step 6) supplies it from a file in the rules folder, which the run's receipt hashes. With no table, every pool is outside (Fable, PR-73 B3).

## F-5. The P90 rule (steady state)

The wait is the time from an item's arrival to the start of its first review (T3, Definitions). For `rho < 1` and no spike:

1. Erlang C delay probability `C = C(c, a)`, from the Erlang B recursion (stable for `c` up to the thousands).
2. Allen–Cunneen variability factor `k = (ca² + cv²)/2` with `ca² = 1` (Poisson external arrivals). With rework the review stream is burstier than Poisson when `cv > 1`: about `ca² = 1.03` at `p = 0.9, cv = 2`, but about 1.75 at `p = 0.5`, so `k` and the P90 are biased low, by under 1% for T3 and by up to about 15% for low-acceptance agent pools (Fable, PR-73). That is the arrival-stream term only: against the simulator T3(1) found the lognormal P90 high, not low, growing with pool size (ADR-0022), by up to about 100% relative for `c ≥ 2` (23–104% in the cells outside tolerance; Fable's deep dive, 2026-11-10).
3. Tail decay `theta = (c − a)/(s·k)`, so P(wait > t) ≈ `C·exp(−theta·t)`, and the mean wait is `C/theta`.
4. **P90** = `ln(C/0.1)/theta` when `C > 0.1`, else 0 (fewer than 10% of items wait).

For M/M/c (`cv = 1`) steps 1–3 are exact, so T3(0)'s Erlang C cases are the frontier's own closed-form check. For `rho ≥ 1` the P90 is unbounded and reported as infinity.

## F-6. Spikes

- **Peak below capacity** (`rho·A < 1`): each phase is treated as stationary at its own rate. P(wait > t) is the arrival-weighted mixture of the base and surge tails from F-5, with surge weight `A·d/(1 + d·(A − 1))`, and the P90 is where the mixture equals 0.1.
- **Peak at or over capacity, average below** (`rho·A ≥ 1 > rho_bar`): the backlog is treated as a fluid. It grows at `A·r − c/s` reviews per unit time through the surge, then drains at `c/s − r`. It always drains before the next surge when `rho_bar < 1`, since growth over `d·P` is at most drain over `(1 − d)·P` exactly then. An item arriving with fluid backlog `Q` waits `Q·s/c` plus a base-phase stationary wait. P(wait > t) is that sum's tail averaged over arrivals on a fixed grid of 1,000 points per phase, and the P90 is found by bisection.
- **Average at or over capacity** (`rho_bar ≥ 1`): the P90 is infinite and throughput is F-3's past-saturation value at the time-average rates.
- **Known weak setting:** on T3's grid the peak is at or over capacity at every level, and at `rho = 0.5` the surge is exactly critical, so the fluid backlog is 0 and the spike P90 equals the no-spike P90 while the simulator sees 20 time units at full load. Those cells are expected to fall outside tolerance.
- **Flaws found after the freeze** (Fable's deep dive, 2026-11-10; the frozen code is unchanged): the fluid growth `A·r − c/s` uses review arrivals `r = λ/p` while rework re-enters at `(1 − p)·c/s`, so the backlog in items is about `1/p` too large; and the stationary branch does not depend on the surge's length, so the P90 grows without bound as `rho·A` rises to 1 from below and then drops at 1. No product code calls `spike.py`; what to claim about surges is Jeff's decision.

## F-7. Module, tests and freeze

- **Module:** `src/bindline/frontier/`, standard library only (`math`), floats, with no import from the gate. `model.py` holds `utilization`, `throughput`, `p90_wait`, `mean_wait`, `region` and `validated(pool, limits)`, and `spike.py` the F-6 rule; `__init__.py` exports nothing, so callers import the modules. The gate's adapter (gate step 6) implements `docs/gate/design.md` item 18's `Frontier` on top of it, mapping a plan pool's FTE and volumes from cards. It keeps the pool's capacity: `c = max(1, ⌊FTE⌋)` and the review time scaled by `c/FTE`, so a 0.5-FTE pool is one reviewer at half speed, not a refusal.
- **Tests:** only the frontier's own arithmetic, with no simulator:
  - known Erlang C values and the exact M/M/1 and M/M/c tails;
  - continuity of throughput at `rho = 1`, and its fall past it when `p_a < p_h`;
  - IDE §3.3's metamorphic check: doubling `c` and both arrival rates leaves `rho` unchanged;
  - time-unit scaling;
  - a spike with `A = 1` equals no spike;
  - refusal of out-of-range inputs.
- **Freeze:** prereg T3's order holds (Jeff, "Y A-44"; CONTRIBUTING Seal rule 2(b) and 3; roadmap stages 5 and 6):
  1. T3(0) is set up and run against the closed forms (Ciw only); the lead may read it;
  2. the T3(1) grid code and list are committed;
  3. the frontier's module hash is quoted in an ADR merged to `main`;
  4. only then does the grid run.

  Steps 1 and 2 start once the frontier code has merged. Roadmap stage 5 is done at step 3, before any grid configuration is simulated or any T1 holdout outcome is read.
- **Not in M5:**
  - IDE §3.3's gate-catch term (taken as 0) and its tail-risk term (C3);
  - the T3(2) shock buffer, which was fitted in stage 7 and is void since T3(2) failed (ADR-0024);
  - the T1 and gate adapters;
  - anything T5.
