# Plan sections on the frontier (as written)

Copied as written for the M5 frontier design (`docs/frontier/design.md`) from four planning documents the repository cites but never committed: ADV2 (`ADVERSARIAL-v2.md`), O4, IDE2 (`IDEATION-v2.md`) and IDE (`IDEATION.md`). Elon extracted the ADV2, O4 and IDE texts on 2026-11-02 and 2026-11-03; the IDE2 items reached Jeff through the Grok bot, so the T5 setters' side has seen IDE2's wording of the frontier, though no formula. The IDE §3.3 equations reached only Jeff and the build lead. Jeff passed all of them to the build lead. The only edits: house-banned words are replaced and marked `[house word replaced]` (ADR-0012). Bracketed source codes refer to documents not in this repository. Where these texts differ from the pre-registration or `docs/roadmap.md`, those govern; P3 and RM sections are in `docs/plan/p3-rm-sections.md`.

## 1. ADV2 (ADVERSARIAL-v2.md) item A-6, full
### A-6. LP dual prices [house word replaced]: are "value of one more reviewer" numbers meaningful?

**Not as LP-relaxation duals. Meaningful if computed by re-solve.**

Three problems with reporting relaxation duals from a MILP with discrete configurations and stability
penalties [IDE2 §3.2 item 3; §6.2 risk 8]:
1. **Integrality.** The relaxation's dual is the marginal value of a fractional reviewer in a problem
   that is not the one being solved. With discrete pool configurations, the true marginal value of the
   next integer reviewer can be zero (slack) or a step (unlocks a configuration), neither of which the
   dual shows.
2. **Degeneracy.** At a vertex with many binding rows, which is what a plan with dozens of pools and
   bargaining-unit rules will look like, duals are not unique. Two solver runs can report different
   "values" for the same constraint.
3. **Stability penalties contaminate the dual.** The penalty on changing a pool between quarters means
   the dual on the pool row includes the cost of change, not just the value of capacity.

**Fix:** compute the Constraint Register's value column by finite difference. Add one FTE to pool k,
re-solve, report the change in total cost. For a few dozen binding pools at the M preset this is a few
dozen extra solves; at L it may need to be restricted to binding pools only. Label it "re-solve marginal
value", not "LP dual price [house word replaced]". Keep duals as a solver diagnostic.

One more consequence the doc should state: the LP uses a piecewise-linear outer approximation of the
*monotone* region of the frontier [IDE2 §3.2 item 3]. The LP therefore cannot see the collapse region at
all; it excludes it. That is fine for planning, but the "more agents, less output" chart is then drawn by
the DES, not by the plan, and the auditor role must check submitted BU plans against the full frontier,
not the LP's approximation.

## 2. ADV2 item A-10, full
### A-10. Gate gaming: how a BU leader beats the gate, and does T6 test it?

**T6 plants honest mistakes and a few political ones. It plants no adversary.** [IDE2 §2.1 layer 10; §6.3 T6]

Ways to game it, all [opinion]:
1. **Cell splitting** to get each piece under the materiality or 1-FTE threshold.
2. **Stream relabelling** to move work onto a pool that has slack on paper.
3. **Cheap evidence refresh**: re-measure an agent on easy items from the task class to mint a fresh LAB
   card with a new expiry. Goodhart on the card.
4. **Threshold hugging**: submit utilization just under the falling-region boundary.
5. **Paper transfers** of reviewers between pools at quarter end.
6. **Reclassifying agent work as "assisted human work"** so it never touches the AI line, and the
   saving appears as human productivity.
7. **Claiming in an unaudited stream** if the gate's coverage is partial.

Mitigations that fit in scope:
- **Conservation at BU level.** Any restructuring of cells must reconcile to the stock-flow totals
  before and after. Splitting cannot create or hide hours.
- **Cards bound to a difficulty distribution.** A card is LAB only if its measured item distribution
  matches the stream's within tolerance (a hash of the sampling protocol in the receipt). Otherwise it
  is PRIOR.
- **Boundary sensitivity.** Re-run the gate on merged cells and flag plans whose verdict flips.
- **An adversarial round in T6.** A second agent, given the gate rules and asked to produce a passing
  plan containing a planted double-count or relabel. Pre-register how many adversarial plans and report
  the catch rate separately from the honest-mistake catch rate.
- Say plainly in the artifact that the gate makes claims auditable and does not fix incentives. The
  doc already says this once [IDE2 §2.3]; it should say it where the CFO reads.

## 3a. ADV2, item A-1 (transient / which P90), lines 40-62

**Yes, by design, and T3 as written cannot catch it.**

- The stock-flow spine is monthly, the LP is quarterly, and the queue frontier is steady-state
  [IDE2 §3.2]. A model release or deprecation shifts the acceptance probability for every deployment of a
  model family [house word replaced] within days [IDE2 §2.3 "Synchronized shocks"]. None of the three planning layers has a time step
  short enough to represent the queue overshoot and recovery that follows.
- The T3 grid is over *static stream configurations* (utilization, tails, calendar spikes)
  [IDE2 §6.3 T3]. It is stratified over parameter space, not over events in time. A frontier that matches
  the DES on every static configuration can still miss a two-week backlog that breaks a within-quarter P90
  SLO after a release.
- The LP's SLO is "at P90" per quarter [IDE2 §3.2 item 3]. A steady-state P90 over a quarter and a P90
  that includes a transient are different numbers. The doc never says which one the SLO means.

**What would fix it (cheap):**
- Add a transient sub-test to T3: step-change the acceptance probability for one model family [house word replaced] in the DES,
  measure queue overshoot and time-to-recover per pool, and compare with the frontier's steady-state
  answer. Pre-register a tolerance.
- Carry the result into the LP as a per-pool **shock buffer** constraint: required slack = the DES
  overshoot under the worst synchronized shock the stock-flow spine can produce. That is the "buffer" in
  the drum-buffer-rope metaphor the build lead reached for, and it is currently missing from the model.
- State in the artifact which P90 the SLO is. If it is the steady-state one, say the transient is
  outside the plan.

## 3g. O4 chart table row 3 (what the frontier curve plots)
| 3 | **Reviewer-utilization frontier**: verified throughput and P90 latency vs pool utilization for a few pool sizes, with Ciw points overlaid and **u\*(c) marked** | Ops/reliability reader. [A3 §4] wants the shock buffer above the fold | Mostly (M5/M6/M11) | 0.5 to overlay u\* and the shock buffer | Keep; fold into M11 |

## 3h. O4 rebound paragraph (falling region), first three lines only
- **In the worked example (ADD AS STRETCH, 1.5 h): link rebound to the reviewer queue.** When agents make work cheaper
  and demand rebounds, agent *output volume* rises. That raises the **arrival rate into the reviewer pool**, which
  pushes utilization toward the frontier's falling region [P3 §2.4 check 4]. One sensitivity bar in the Bridge

## IDE2 (IDEATION-v2.md) §3.2 item 2, as written
2. Queue frontier layer (per work stream). For each stream, compute the verified-throughput frontier F(reviewers, agents, gate on/off, mix) analytically, using multi-server approximations (Erlang-C / Allen–Cunneen / Kingman-style) with an acceptance-probability term for agent work mixed into review [IDE §3.3]. The frontier is non-monotone in agents at fixed reviewers. That is the collapse.

## IDE2 §3.2 item 3, as written
3. Allocator (LP/MILP, per quarter). Minimize fully loaded cost (salary + tokens + compute + review + rework) subject to:

* each stream's service-level objective (SLO) at P90, via the frontier, either as discrete configurations or a piecewise-linear outer approximation of the monotone region;
* shared reviewer rows across streams;
* CBA rules and lead times;
* model family [house word replaced] concentration caps (from N_eff);
* plan-stability penalties (no chatter between quarters);
* evidence rules (load-bearing parameters must be FIELD/LAB and unexpired).

LP dual prices [house word replaced] on reviewer-pool rows become the Constraint Register's "what an extra reviewer is worth". These are reported from the LP relaxation and labelled as such.

## IDE2 §3.2, the auditor paragraph after the list, as written
Additive is the baseline in every test [DEC D-16]. The auditor role also uses the frontier. Any plan, including a BU's own spreadsheet, gets run through it, and cells sitting in the falling region or past their pool's capacity are blocked or flagged.

## IDE (IDEATION.md) §3.3, lines 382–398, as written
3.3 The model, in four equations (enough to see it is real)

* Station load: ρ_j = λ_j · E[S_j] / c_j. The binding constraint is the station with the largest ρ_j. Agents raise λ at verify by `attempts × (1 − gate_catch)`.
* Accepted output under review saturation: ≈ (c_review / E[S_review]) × P(accept | reviewed). Mixing in low-p agent items lowers P(accept | reviewed), so output can fall as agents are added. That is the congestion-collapse chart. Kingman's approximation gives the latency blow-up as ρ → 1.
* Gate value: saved reviewer-minutes = g · (1 − p) · λ · E[S_review], where g is the share of bad items the gate catches. Divide by productive minutes per FTE-month to get the FTE equivalent (C4).
* Tail risk: N_eff = n / (1 + (n−1)ρ̄) per model family [house word replaced], applied to the variance of agent output. It moves P10, not P50 (C3).

Property tests that make the engine trustworthy, in crucible/oracle-gate style:

* Little's law (L = λW) holds within tolerance.
* Work is conserved (in = done + escaped + queued).
* Seeded runs are byte-reproducible.
* Metamorphic: doubling all capacities and arrivals leaves utilizations unchanged.

The only other mention of the collapse in IDE is the bullet "congestion collapse," at line 136, in a list of things the model can express; it has no caption or chart description.
