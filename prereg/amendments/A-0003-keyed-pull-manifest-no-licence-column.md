# A-0003: keyed page hashes in the pull's manifest; no licence column in the eligible list

- **ID:** A-0003 · **Amends:** `prereg-v1` (commit `a3f666d6d9bc289fef2a9773a6508538db18b803`, ADR-0010), as amended by A-0001 (`prereg-v1-a1`, on commit `41eb4c77a72bba17d7ec4e453666a1bea01dd21c`, ADR-0015) and A-0002 (`prereg-v1-a2`, on commit `d499c8e05cf67e2ab787b61bc22499b4c9f4a6ad`, ADR-0016) · **New tag:** `prereg-v1-a3`
- **Date (UTC):** 2026-10-22
- **Proposer:** the build lead (Opus), on Jeff's decisions relayed 2026-10-22 14:50 UTC (08:50 MT), verbatim: "1. yes 2. yes.". Item 1 approves Fable's N-1: a narrow amendment, made before the split is drawn, so that the keyed page hashes of the pull's manifest are the primary rule (COMMON §6). Item 2 approves Fable's N-2: the committed `eligible_repos.csv` has no licence column, and its step-3 rows give one reason that names no licence. The manifest's format is Jeff's earlier decision, relayed 2026-10-22 14:12 UTC (08:12 MT), verbatim: "Y A-33d": page hashes keyed as HMAC-SHA-256 under the export key, in one sorted list with no grouping by repository.
- **Refute-first review:** Fable. Fable writes its review outside the repository, and the operator posts it as a comment on the PR that carries this file, before the merge. The review is not part of this file, so this file's hash does not change when it is posted. The operator supplies its text then, and the follow-up PR that records the tag commits it under `prereg/reviews/`. No tag `prereg-v1-a3` is signed without it, and no scored run of T1 starts without it (COMMON §6).
- **Approval:** Jeff's HIGH-STAKES Y on request A-35, relayed as "Y A-35", as the merge approval of the PR that carries this file; Jeff then signs `prereg-v1-a3` on the merge commit on his Mac (`prereg/README.md`, Amend). `prereg-v1-a1` and `prereg-v1-a2` were signed and pushed on 2026-10-21 (ADR-0015, ADR-0016).

Tests affected: T1

## Reason

Two files that the split ADR fixes by hash (T1 line 69) are written differently from the words that bind them, on Jeff's decisions.

- **The pull's manifest.** T1 line 35 lists "page hashes". A licence page holds public repository data and the response's `rateLimit` (remaining, resetAt), and the pull fetched in owner/name order, so a bare page SHA-256 can be brute-forced back to its fetch order and its repository (Fable B-1). A reader without the key could then link pages to repositories, which A-0001 Change 3 says that reader cannot do. Jeff chose keyed entries ("Y A-33d"). Whether a keyed page hash is a "page hash" under line 35 was open (flag A33-F5): a run that departs from the protocol outside its allowed deviations is void (COMMON §5 item 5; T1 Allowed deviations, item 3), so line 35 is amended. A-0001 line 61 says the export key is used only to write `repo_hid`; keyed page hashes are a second use, so line 61 is amended too.
- **The eligible list.** The funnel wrote each row's SPDX licence id and a step-3 reason that named it. A licence is a public fact about a repository, so a rare licence on one row links that row to its repository among the public step-0 candidates (Fable N-2). A-0001 line 68 says a reader without the key cannot link a row to its repository; that claim is corrected below to what holds once the licence is dropped.

Nothing else changes. Line numbers are those of the files at `prereg-v1-a2`.

## Change 1: the pull's manifest (T1 line 35)

- **Before:** "- **The pull's manifest** (`data-manifests/github-pull.json`: page hashes, pull dates and the hash of the query text) is committed before the split is drawn, and its SHA-256 goes in the split ADR. A page fetched or re-fetched after that commit is not an input to T1; a re-pull is an amendment (COMMON §6)."
- **After:** "- **The pull's manifest** (`data-manifests/github-pull.json`: for each page, the HMAC-SHA-256 under `BINDLINE_EXPORT_KEY` (A-0001 Change 3) of the lower-case hex text of the page's SHA-256, as one sorted list with no grouping by repository; pull dates; and the hash of the query text) is committed before the split is drawn, and its SHA-256 goes in the split ADR. A page fetched or re-fetched after that commit is not an input to T1; a re-pull is an amendment (COMMON §6)."
- **Read as.** The pull has three query texts (licence, PRs, reviews), and the manifest holds the SHA-256 of each; that is how "the hash of the query text" is read, and those words are unchanged. The pull dates are the ledger's creation time and the whole pull's first and last fetch; no per-page or per-repository fetch time is written. The header also holds the pull ID and two totals, the counts of repositories and of pages. No entry carries a `repo_hid`, a per-repository count or a page path.
- **Who can check an entry.** The raw pages stay on Jeff's Mac (ADR-0013), so only the Mac could check a bare page hash against its page; with the key there, it checks each keyed entry the same way. The split ADR's hash of the file also fixes the key, since under any other key every entry, and so the hash, would differ.
- **Cut-off.** Line 35 is under Data (Sources), so this change is primary only because no split has been drawn (COMMON §6; T1 Allowed deviations, item 3).

## Change 2: the export key's uses (A-0001 line 61)

- **Before:** "- **The key.** `BINDLINE_EXPORT_KEY` is export-only: it is used only to write `repo_hid`, and it is not `BINDLINE_PULL_KEY`. It is never committed, never printed and never leaves Jeff's Mac. It is fixed for T1: it is not rotated or replaced before T1's `RESULTS.md` line, and a replacement is an amendment."
- **After:** "- **The key.** `BINDLINE_EXPORT_KEY` is export-only: it is used only to write `repo_hid` and the keyed page hashes of `github-pull.json` (T1 line 35, as A-0003 Change 1 words it), and it is not `BINDLINE_PULL_KEY`. It is never committed, never printed and never leaves Jeff's Mac. It is fixed for T1: it is not rotated or replaced before T1's `RESULTS.md` line, and a replacement is an amendment."

## Change 3: no licence in `eligible_repos.csv` (A-0001 line 68)

- **Before:** "- **Public reproducibility lost.** With names in the list and the salt public (ADR-0010), anyone could redraw the split from the repository alone and check each row against GitHub and AIDev. A reader without the key can no longer redraw the dev and holdout sets, link a row or a deviation-2 exclusion to its repository, or re-check a row's licence, fork or archived status. Fable's refute-first review of a deviation-2 exclusion reads its `repo_hid` and its reason, not the repository."
- **After:** "- **Public reproducibility lost.** With names in the list and the salt public (ADR-0010), anyone could redraw the split from the repository alone and check each row against GitHub and AIDev. The committed `eligible_repos.csv` holds, for each row, only its `repo_hid`, the last eligibility step it passed, the funnel stage that removed it and a reason. It has no licence column, and every step-3 row gives the same reason, which names no licence. A reader without the key can no longer redraw the dev and holdout sets from the repository, or re-check a row's licence, fork or archived status. What remains is the stage: steps 1 to 5 and the reasons given at steps 2 and 4 are facts about public repositories and PRs, so a reader who recomputes them from GitHub and AIDev for every step-0 candidate narrows each row to the candidates of its stage and reason, and a stage or reason held by one candidate links that row to its repository; that reader can also rank the recomputed eligible set by name and the public salt. The D3 export (`derived_export.py`), keyed by `repo_hid`, holds each repository's SPDX id, fork and archived flags and pre-window counts; it is not committed and stays on the Mac and the box (ADR-0013). Fable's refute-first review of a deviation-2 exclusion reads its `repo_hid` and its reason, not the repository."
- **Step 3's count is unchanged.** Line 53 makes the count removed at step 3 a named funnel row; it is still recomputed from the committed file alone (A-0001 line 69). The SPDX id of a removed repository is not part of T1's funnel rows.
- **Cut-off.** Line 68 describes Change 3 of A-0001, under T1's Data, so this change too is primary only because no split has been drawn.

## What this amendment does not change

- No test, threshold, value, PROPOSAL, rule, seed, prior, seal, nonce, void condition, allowed deviation, blinding rule, role or date.
- T1's split salt, the commit of `prereg-v1` (COMMON §6), and its split rule: the name and the rank (lines 64–68), the 30% dev share and the three hashes of the split ADR (line 69). The eligibility steps and their order (lines 49–57), n and K1 (line 24 as A-0001 words it), and line 35's other words, a re-pull being an amendment among them.
- A-0001's other lines, A-0002, COMMON, T2–T7, ADR-0009 and `vocab/task_class.yaml`.

## Data seen before amending

- **Results: none.** No scored run or check of T1–T7 has run, and `RESULTS.md` does not exist.
- **T1.** As A-0001 states under "Data seen before amending", and A-0002 after it. The hashes they give still hold at `050d48e`: T1 at `prereg-v1` `9c0558271fdc39465e80a94cb2d52b7e6086b0cab0e496f02e28816d9e000a34`; `data-manifests/aidev.json` `504ff4166420ab8aeb67c6a33b46dce2996a2b02192ae47e118a18e15a2da12a`; `docs/killlog/hours/wk01/lead-20261020.csv` `4c6aa2b24be8f10da1e6d6037d0e48b2c1f41fbac77aab7449b68301adbe737b`; `docs/killlog/hours/wk01/PR-11c.csv` `a263b67edd306d2d99e83ee9764128ab1550e2b197a01e64ea9edaa1ff8fc0a1`.
- **T1, since A-0002.** The pull is done, on Jeff's Mac. No D3 export and no `github-pull.json` in an earlier format (grouped by `repo_hid`, or with bare page hashes) has left the Mac, as the operator relays with request A-35. The eligibility funnel has not run on pulled data, n is not counted, and the split has not been drawn: `eligible_repos.csv`, `github-pull.json` and the split ADR do not exist. The code merged since (PR-23 to PR-26c) ran on synthetic fixtures only, and the build lead has seen no output of it on pulled data. `data-manifests/agent_logins.txt` (PR-24, SHA-256 `e824abebdf3a7ff2b777134e636a1b88e8380d7ff63c6e81b75313c736abac77`) holds four public service-account logins, each checked on one public PR (status flags S34-F7, S34-F8); it holds no outcome.
- This amendment was written without opening, quoting or checking any sealed text.

## Primary or secondary

Every change is made before any scored run of T1 and before T1's split is drawn, so under COMMON §6 each is primary once `prereg-v1-a3` is signed and pushed. Until then T1 line 35 and A-0001 lines 61 and 68 bind as written, and a split drawn before that push would leave these changes secondary. While this file is on `main` without its tag, the runner guard refuses scored runs of T1 (`prereg/README.md`, Runner guard). The manifest under `prereg-v1-a3` lists A-0001's and A-0002's lines too.
