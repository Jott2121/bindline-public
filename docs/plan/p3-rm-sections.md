# Plan sections: P3 and RM (as written)

Copied as written from two planning documents the repository cites by short name but never committed: P3 (`PLAN-v3.md`, the project plan) and RM (`lead/ROADMAP.md`, the roadmap and budget). Elon extracted them on 2026-11-02 and Jeff passed them to the build lead; they are committed for stage 5 (the M5 frontier) and so that the burn checks can quote RM §3's per-item Must estimates (ADR-0014). The only edit: the house-banned word in P3's T3 row and RM's M7 row is replaced by "model family" and marked `[house word replaced]` (ADR-0012). Bracketed source codes such as [ADV2 A-6], and section references such as RM §7, refer to documents not in this repository; the copy also omits the source's trailing blank line.

**Superseded where the repository already records otherwise.** The pre-registration and `docs/roadmap.md` govern wherever this text differs:
- every calendar week (RM §3.1's week calendar, the "Weeks" columns, S1's "by end of wk 5"): there are no calendar dates (ADR-0014; the roadmap says Jeff names S1's candidates when he chooses);
- RM §3.3's Should list and §3.6's drop order: ADR-0019 and the roadmap's "Scope changes" drop S4 and S5 and add S6 (2.5 h) and S7 (2.0 h);
- P3's M5 freeze point ("before T1") and grid size ("≥200 configs"): the frontier is frozen by hash before the T3(1) grid runs and before any T1 holdout outcome is read (RM M5, prereg T3, roadmap stage 5), and T3 scores 192 configurations at utilization ≤ 0.9.

RM §3.2's Must figures (120.5 h and the per-item estimates) match ADR-0004, ADR-0006 and ADR-0014 and are current.

## P3 (PLAN-v3.md) section 2.3, as written
### 2.3 Evidence grades
| Grade | Meaning | What it may support |
|---|---|---|
| **FIELD** | Measured on the deploying organization's own work stream | Levels and shapes |
| **FIELD-OSS** (new [ADV2 A-5]) | Measured on public open-source review data (AIDev + GitHub API) | **Shape parameters only**: relative review rounds, relative acceptance, latency scaling. Never levels or dollars |
| **LAB** | Measured in BINDLINE's own harness on a pre-registered task family, with a matching sampling-protocol hash | Levels for that task class only |
| **PRIOR** | Literature, vendor claim, benchmark, judgment | Scenarios only. Never a load-bearing committed number |

**Default expiry** (PROPOSAL): LAB cards expire at 90 days **or** on the next performer version,
whichever comes first. FIELD-OSS cards expire when the pinned dataset version is superseded and
re-run. Expiry is a feature [BRF §7.4; DEC D-06].


## P3 section 2.4, check 4, as written
4. **Queue region**: the cell's planned reviewer FTE and agent volume put the pool in the falling
   region of the **full** frontier, not the LP approximation [ADV2 A-6] → BLOCK. Within a pre-set band
   of the boundary → FLAG ("threshold hugging" [ADV2 A-10]).

## P3 M5 row (the only place P3 describes the M5 frontier), as written
| M5 | Analytic queue frontier (Erlang-C / Allen–Cunneen with acceptance and rework terms), **frozen by hash before T1** | 7 | 3 |

## P3 P90 text, as written (section 2.5 sizing bullet)
- **Sizing**: per-pool reviewer FTE from the analytic frontier, with an SLO and a per-pool
  **shock buffer** from T3's transient sub-test [ADV2 A-1]. The artifact states which P90 the SLO is
  (steady-state, with the transient carried separately as the buffer).

## P3 T3 row (the only P90 pass criteria in P3), as written
| **T3** | Must / wk 3–4 | **Frontier fidelity, three steps.** **(0)** Ciw vs closed form: M/M/c (Erlang-C delay probability and mean wait), M/G/1 (Pollaczek–Khinchine mean wait), a Jackson network with a rework loop, Little's law. **(1)** Frontier vs Ciw on a pre-registered grid of ≥200 configs (utilization 0.5–0.98, light/heavy tails, ± calendar spikes). **(2)** Transient: step-change acceptance probability for one model family [house word replaced]; measure overshoot and time-to-recover per pool | (0) Ciw within 2% of closed form on every case. (1) ≥90% of configs at utilization ≤0.9 within 10% on verified throughput **and** 20% on P90 latency. (2) The frontier + shock buffer covers the observed transient P90 in ≥90% of pools | (0) any case >2% → the oracle is misconfigured, and nothing proceeds until fixed. (1) >10% of configs at ≤0.9 miss tolerance. (2) the buffer misses in >10% of pools | (1): gate check 8 shrinks the validated region, and the worked example uses Ciw directly for S/M cells outside it. (2): the transient is declared outside the plan, and the artifact says so |

## P3 T1 row (the only text on what the frontier predicts for held-out repos), as written
| **T1** | Must / wk 4 | **Field backtest.** The frozen analytic frontier (M5) vs the additive baseline predict post-adoption monthly merged-PR throughput and median time-to-merge on hash-selected, licence-filtered held-out repos [IDE2 §6.3] | Lower MAE on **both** metrics **and** the paired-bootstrap 95% CI on the difference excludes 0 | MAE ≥ additive on either metric, **or** the CI includes 0 | Publish. Additive becomes the default sizing model. Gate check 4 (queue region) drops to FLAG only. See K2/K3 |

## RM (lead/ROADMAP.md) section 3, as written
## 3. Scope and hours (all estimates)

### 3.1 Capacity: 134 h
12 h × 9 normal weeks (1–5, 7–9, 12) = 108; + wk 6 (Thanksgiving) 6 + wk 10 (Christmas) 4 + wk 11 (New Year) 6 +
wk 13 (five days) 10 = **134** [P3 §3.1].

### 3.2 Must: 120.5 h
| # | Item | h | Weeks |
|---|---|---|---|
| M1 | Foundations: repo (Jeff), CI with `receipts-check`, blocked-terms scan (planted-term fixture), kill-log, T1–T7 pre-registration with all [A3 §5] changes, hash-frozen | 6.0 | 1 |
| M2 | Card schema: grades incl. FIELD-OSS, expiry, receipt + sampling-protocol hash, **owner as role code** and **task class** from closed lists, version-unknown field; validator + 3 good / 3 bad fixtures | 6.0 | 1, 2, 6 |
| M3 | Field panel: AIDev pinned to the paper version by HF revision hash, licence filter before the holdout draw, GitHub API reviewer counts, data card | 10.0 | 1–2 |
| M4 | **T1** field backtest + field chart | 8.0 | 4 |
| M5 | Analytic frontier incl. its P90 rule; **frozen by hash after T3(0)/(1) are set up and before the T3(1) grid runs** | 7.0 | 3 |
| M6 | Ciw 3.2.7 oracle + config check T3(0) + T3(1) grid + T3(2) transient (split calibration/scoring shocks) → shock buffer | 9.0 | 3–4 |
| M7 | Lab harness, 2 families (faulted reconciliation, mutant test writing), Claude tiers + 2 local model families [house word replaced], **T2**, LAB cards. Includes the week-2 local-model smoke test | 12.0 | 2, 5–6 |
| M8 | **Gate core**: plan-file schema, rules DSL, checks 1–8, blocked-claims CSV/HTML, receipts, exit codes; sub-floor = BLOCK (fail closed) | 14.0 | 5–8 |
| M9 | `orggen`-lite S/M (reviewer = producer, scattered cost owner, planted double-count) + **T7** | 10.0 | 8–9 |
| M10 | Worked example: minimal stock-flow, frontier sizing, **Bridge as a table** (with a "blocked by gate" row), Register (re-solve marginal value) | 6.0 | 11–12 |
| M11 | **T5** break-even utilization (two priors, several SLOs, partial correlation) | 6.0 | 10–11 |
| M12 | **T6** (i) honest round, (ii) adversarial round: generation wk 8, scoring wk 9 | 5.0 | 8–9 |
| M13 | Name hand checks (wk 2); demo (card printed beside each block; one claim clears on LAB); README; WRITEUP (page one = tool card); `RESULTS.md`; T4 timing; freeze | 8.0 | 2, 12–13 |
| | **v3 Musts after the Bridge cut** (111 − 4.0) | **107.0** | |
| A1 | Calibration pre-registration for T1 (80% interval coverage + PIT, with the interval construction written down) | 1.0 | 1 |
| A2 | ADR-format kill-log + hour logging (first four ADRs: Jev excluded from gate, rebound as FLAG, no learned component, Bridge-as-table) | 1.0 | 1, 6 |
| A3 | Property-based invariants, core: (i) row-order invariance, (iii) monotone in time, (vii) fail closed, (viii) citation completeness | 4.0 | 8 |
| A4 | Report hashes + attestation (plan SHA-256, rules SHA-256, registry commit, counts by disposition, date; no "resolved") | 1.5 | 7–8 |
| A5 | `demand_basis` as a **graded** basis + `claim_type` field + R-DEM-01 (FLAG; fires only on FTE/backfill claims that pass the evidence checks) | 2.5 | 7 |
| A6 | Version-unknown expiry rule | 0.5 | 7 |
| A7 | Disposition stacked bar (0.5, wk 8) + u\* overlay on the frontier chart (0.5, wk 11) | 1.0 | 8, 11 |
| A8 | [A3] fixes v4 depends on: (owner, card) aggregate materiality (1.0, wk 7); two lab-family work streams in the M preset (1.0, wk 9) | 2.0 | 7, 9 |
| A9 | Tool card as WRITEUP page one (+1.0), replacing README text already in M13 (−1.0) | 0.0 | 12 |
| | **Additions** | **13.5** | |
| | **Must total** | **120.5** | |
| | **Slack against 134 h** | **13.5 (10.1%)** | |

Gate-side Must hours (M2, M8, A3–A6, A7 stacked bar, A8 materiality) = 6 + 14 + 4 + 1.5 + 2.5 + 0.5 + 0.5 + 1.0 =
**30.0 h (25%)**, up from 20 h (18%) in [P3]. That is the "rebalance toward the gate" [A3 §6 rows 3, (a)].

### 3.3 Should: 13.0 h (from slack only, in this rank order) [A4 §7.3]
| Rank | Item | h | Earliest week (dependency) |
|---|---|---|---|
| S1 | Practitioner reviews of the blocked-claims report; **one reader internal-audit or controllership type**; Jeff names candidates by end of wk 5 and does all outreach | 3.0 | 12 (needs A4 hashes and the report) |
| S2a | Data manifest (SHA-256 of every input) + uv lockfile + CI rerun diff | 1.5 | 5 |
| S2b | JSON Schema as single source of truth + remaining closed vocabularies (grade, severity, claim_type) | 2.0 | 12–13 |
| S3 | Structured "to clear" + **clear-value ranking** (which card upgrades unblock the most FTE) | 2.0 | 13 |
| S4 | **Card-impact table** (1.0) + **evidence-decay step chart** (1.5), labelled a synthetic demonstration with N cards | 2.5 | 13 |
| S5 | Property invariants (ii) monotone in evidence, (iv) split invariance | 2.0 | 13 |

Must + Should = 133.5 h. **Reserve 0.5 h.**

### 3.4 Slack priority (A3 condition 1, "M8 first call")
Slack is spent in this order: (1) **M8 overrun**; (2) **M12 T6(ii) shortfall** (+3.0 h, see §7 flag); (3) Shoulds by rank.

### 3.5 Could (only if Musts come in under estimate after the week-9 check)
Rebound → reviewer-queue pre-registered test, e_queue < e_head in ≥70% of BU-quarters, PROPOSAL (2.5) · T1 coverage
computation (1.5) · LP/MILP allocator with HiGHS (~10) · L preset (~50k) and T4 at L · Wind Tunnel / T10.

### 3.6 Drop order if a burn check fires [A4 §7.3]
S5 invariants (ii)(iv) → decay chart (keep impact table) → clear-value ranking (keep structured "to clear") →
vocab files beyond owner-role and task-class → property core trimmed to (vii)(viii).
**Never dropped:** report hashes (A4), `demand_basis` (A5), tool-card page (A9), hour logging (A2).

---
