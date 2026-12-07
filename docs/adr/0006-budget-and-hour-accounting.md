# ADR-0006: Budget of record and hour accounting

- Status: Accepted
- Date (UTC): 2026-10-18 · Deciders: Jeff (approver, via the PR-05a merge Y) · Proposer: Engineer
- Item / step: A2 · W1-06 · Sources: [RM §2 rule 6, §3, §5 K6/K6a/K6′], [DEC D-01, D-40], [A4 §7.3], [W1 §0, §5.3, §6.4, §8 Q9]

## Context

Capacity is 134 h, holiday-adjusted. The lead's estimate is 120.5 h Must, 13.5 h slack (10.1%), 13.0 h Should and 0.5 h reserve [RM §3; DEC D-40]. The reviewer's rates put the same Musts at ~146–206 h (*illustrative*) [A4 §7.3]. The burn checks can only be computed from hours logged per M-item [RM §2 rule 6]. On 2026-10-18 the operating model changed: week 1 runs Sun 2026-10-18 to Sat 2026-10-24, and Jeff's part is approvals. The week-1 plan books 768 charged minutes against 720 budgeted [W1 §0, §6.4].

## Decision

- **Budget of record:** the lead's 120.5 h Must, always shown beside the reviewer's ~146–206 h. Neither is a measurement.
- **What counts as charged (Q9, the plan's rule):** Jeff's approval minutes plus bot-attended minutes, i.e. the bot lead's own work or its live steering of an agent. Unattended agent minutes are logged but not charged. Every roll-up prints approval, bot-attended, charged and unattended minutes per item, so any other rule can be recomputed.
- **Burn checks:** cumulative charged Must minutes against budgeted Must minutes through the report week. K6 fires at more than 20% over at the end of week 4; K6a at more than 15% over on the spine at the end of week 6; K6′ at more than 30% over at the end of week 9 [RM §5]. Should and Could minutes are excluded.
- **Where hours are logged:** one CSV per PR or per day of the lead's log, in `docs/killlog/hours/<project-week>/`, using the schema in [W1 §5.3]. `tools/hours_lint.py` (PR-05b) checks it. Weeks come from `docs/killlog/budget.csv`, not from ISO week numbers; week 1 is `wk01`.
- **Who logs what, since 2026-10-18:** the bot-lead role is carried out by the Opus build session. Its review, merge and coordination minutes are `bot-attended` with `who=opus`; its build minutes are `unattended-agent` with `who=engineer`. Jeff's hands-on minutes (such as W1-09a) are also `jeff-approval`, with the note saying so; there is no fourth mode (Jeff, 2026-10-18).
- **H-2 dropped (ADR-0005):** week-1 approval minutes go from 67 to 62, and charged minutes from 768 to 763.

## Consequences

- Charged hours measure attention, not total effort; the unattended column keeps total effort visible.
- Open: whether weeks after week 1 also run Sun–Sat [W1 §7.2 R21].
- Revisit: if Jeff wants total effort charged. The log already supports recomputing.
- Session rows (Jeff, Y A-37, 2026-10-31): the bot lead logs each working session with real start and end times, one row per PR split by time without overlap, no longer one window per commit; Fable checks every hour row in the weekly roll-up PR, which the bot lead opens by the Tuesday after each week (CONTRIBUTING, Hours); minutes stay exact for K6, K6a and K6′, and count once still holds (CONTRIBUTING, Hours).

## Alternatives considered

Charging unattended minutes too (K6 would then measure agent volume, not lead time). Recording only one estimate (it would hide the reviewer range).

## Hours estimate 10 min · actual pending
