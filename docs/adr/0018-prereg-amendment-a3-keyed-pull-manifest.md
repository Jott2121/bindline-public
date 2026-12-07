# ADR-0018: Pre-registration amendment A-0003: keyed page hashes in the pull's manifest; no licence column in the eligible list

- Status: Accepted
- Date (UTC): 2026-10-22 · Deciders: Jeff (decisions relayed 14:12 and 14:50 UTC; approver via the carrying PR's HIGH-STAKES merge Y A-35 and the signed tag `prereg-v1-a3`) · Proposer: build lead (Opus)
- Item / step: M1 · W1-29 · Sources: `prereg/COMMON.md` §5–6, `prereg/README.md` (Amend), T1 lines 35 and 69, A-0001 and ADR-0015, A-0002 and ADR-0016, ADR-0013, Fable's reviews of PR-26a (B-1, N-1, N-2)

## Context

PR-26a writes `github-pull.json` as one sorted list of page hashes keyed by the export key, on Jeff's decision of 2026-10-22 14:12 UTC, verbatim: "Y A-33d". T1 line 35 (frozen) lists "page hashes", A-0001 line 61 lets the export key write only `repo_hid`, and the data card recorded the difference as a deviation (flag A33-F5). Fable also found that the SPDX id on each row of `eligible_repos.csv` can link a row to its public repository, against A-0001 line 68. On 2026-10-22 at 14:50 UTC Jeff relayed, verbatim: "Y A-33", "Y A-33b", "Y A-33c", "1. yes 2. yes.", "Y A-35". "1. yes" approves Fable's N-1, a narrow amendment before the split so the keyed format is the primary rule (COMMON §6); "2. yes" approves N-2, no licence column in the committed list and one generic step-3 reason.

## Decision

Amendment A-0003 (`prereg/amendments/A-0003-keyed-pull-manifest-no-licence-column.md`, Tests affected: T1) makes three changes, each quoted before and after. T1 line 35: the manifest holds, for each page, HMAC-SHA-256 under `BINDLINE_EXPORT_KEY` of the hex text of its SHA-256, in one sorted list with no grouping by repository, with the pull dates and the query hash. A-0001 line 61: the export key writes `repo_hid` and those keyed hashes only. A-0001 line 68: the committed list has no licence column and one step-3 reason, and the line now states what a reader without the key can still learn (a row's funnel stage, recomputable from public data) and that the D3 export, which holds the SPDX ids, is not committed. `t1_funnel.py` writes the list that way (PR-28). No test, threshold, rule, seal, prior, salt, split rank or void condition changes, and no frozen file is edited. Manifest line 13 is appended. A-0003 binds once Jeff signs `prereg-v1-a3` on the merge commit and pushes it, before the split ADR.

## Consequences

- **Tag.** `prereg-v1-a3`, annotated, object `db6caaaa453f36332860a34c36e4125aff93365f`, on commit C3 `13ef05f0b2f0212b1e3957e1fe6492414932ef3f` (#49's merge), after `prereg-v1-a2`; tag time 2026-10-31T18:43:55Z (tagger the repository owner, epoch 1793472235); `MANIFEST.sha256` at C3 (13 lines) SHA-256 `00b3167959e54282ca29304e6185a0efae0347bfc7597fd023d82b8cf68ab5b0`; its line 13, for A-0003's file, is `1289cffd5f3319f3f758e7dfe216ca23f40a5c5958b12b9397112d5ca560f08d`. Signed on the Mac with the operator key; `prereg_freeze.py verify` gives state (c), 4 tags verified, 13 files unchanged (the lead, after the push). A-0003 binds as the primary rule from that push.
- Fable's refute-first review is posted on the carrying PR before the merge, as for A-0001 and A-0002, and no tag is signed without it.
- A split drawn before the push would leave A-0003 secondary (COMMON §6), so part 2 of `docs/data/mac-session.md` waits for the push.
- Revisit if Fable finds a committed per-row value, beyond the funnel stage A-0003 names, that links a row to its repository.

## Alternatives considered

Recording the keyed hashes as a data-card deviation only: COMMON §5 item 5 could void T1. Bare page hashes: brute-forceable to fetch order (Fable B-1). Keeping the licence column: a rare licence links its row.

## Hours estimate 30 min · actual pending (filled by the weekly roll-up PR from the hour log, not by the author)
