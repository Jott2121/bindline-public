# Data card: the T1 field panel and the T7 public benchmarks (W1-40, week 2)

Status: draft. **PENDING** marks a value that needs the pulled data, a later step or Research; it is filled by a later PR, never guessed. Rules are quoted from the frozen protocols (T1, T7 at `prereg-v1`) and the plan (§4.4, §4.6); where this card and a protocol differ, the protocol governs. Flags M3-F1 to M3-F7 are open questions for Jeff, listed in PR-16 and PR-16b.

## 1. AIDev (T1 source)

| Field | Value |
|---|---|
| Dataset | `hao-li/AIDev` (Hugging Face dataset); paper arXiv:2602.09185 |
| Citation | The citation the dataset card asks for (read 2026-10-21): Hao Li, Haoxiang Zhang, Ahmed E. Hassan. "The Rise of AI Teammates in Software Engineering (SE) 3.0: How Autonomous Coding Agents Are Reshaping Software Engineering." arXiv:2507.15003, 2025. The dataset paper: Hao Li, Haoxiang Zhang, Ahmed E. Hassan. "AIDev: Studying AI Coding Agents on GitHub." MSR '26, Rio de Janeiro, April 13-14, 2026. arXiv:2602.09185 |
| Revision | `68ed5f4b80d27a9e057fc57567f38bd322ac73ec`, the maintainers' `v3`, the paper version (`data-manifests/aidev.json`, `docs/data/aidev-pin-evidence.md`). On 2026-10-21 the Hugging Face card shows v5 (cutoff 2026-03-31); this project uses the revision pinned in `data-manifests/aidev.json`, and the pin is unchanged |
| Rows | `all_pull_request` 932,791 (every row an agent PR); curated `pull_request` 33,596 |
| Columns T1 reads | `id, number, agent, created_at, repo_url` of `all_pull_request`; outcomes come from the GitHub pull, never from AIDev (T1 line 33) |
| Coverage | `created_at` from 2024-12-24 to 2025-07-30, before the 2025-08-01 cutoff |
| Licence note | No single dataset licence: the card metadata says `cc-by-4.0`, but the card's own text says each source repository keeps its own licence. The manifest follows the second. Not legal advice |

## 2. Handling rules (plan §4.4, ADR-0013)

1. PR text, code, diffs, review comments and logins are never redistributed. Only aggregates per repository-month leave `$BINDLINE_DATA`; logins are HMAC'd before analysis.
2. The licence filter runs before the holdout draw, on GitHub's detected `licenseInfo.spdxId` at pull time, stored with its timestamp. If a licence changed after the AIDev snapshot, the pull-time licence decides.
3. `data-manifests/eligible_repos.csv` is committed and reproduces the K1 funnel. Each row is a `repo_hid` (A-0001 Change 3) with its funnel stage and reason; there is no licence column, and every step-3 row reads `licence not on the allowlist` (A-0003 Change 3). The SPDX ids stay in the D3 export's `repos.csv`, which is not committed.

- **Step 0 (T1 lines 38-40):** repositories whose post-window (a_r+1, a_r+2) ends by 2025-07 and that have at least 3 AIDev agent PRs opened in it; a_r = 2024-12 is left-censored and excluded. At the pin: 1,580 meet both conditions, 39 left-censored, **1,541 candidates**.
- **Allowlist (T1 line 53):** MIT, Apache-2.0, BSD-2-Clause, BSD-3-Clause, ISC, 0BSD, Unlicense, MPL-2.0, EPL-2.0, LGPL-2.1, LGPL-3.0, GPL-2.0, GPL-3.0, AGPL-3.0; `-only` and `-or-later` variants match. `NOASSERTION`, `OTHER` and no licence are excluded. Code: `tools/data/licence_fetch.py` (it also ignores case and a trailing `+`: flag M3-F7). GitHub's exact strings: UNVERIFIED until the pull's licence phase is read.

## 3. Eligibility funnel and K1 (T1 lines 24-27, 49-57, 129-130)

`tools/data/t1_funnel.py build EXPORT_DIR` runs on the D3 export (box) or on the Mac; it reads no raw page, `sealed/` or secret. `t1_funnel.py count` recomputes every number below from the committed `eligible_repos.csv`.

| Stage, in order | Rule | Removed |
|---|---|---|
| unfetched-licence | allowed deviation 1: licence page not fetched after retries (flag M3-F3) | PENDING |
| step-1 | not resolvable on GitHub | PENDING |
| step-2 | a fork or archived | PENDING |
| step-3 | licence not on the allowlist | PENDING |
| gone-prs | resolved at the licence check, not during the PR pull (flag M3-F2) | PENDING |
| unfetched-prs | allowed deviation 1: a PR page not fetched after retries | PENDING |
| step-4 | fewer than 20 merged PRs in the pre-window, or a counted reviewer in fewer than 4 of its 6 months (flag M3-F5) | PENDING |
| step-5 | fewer than 3 agent PRs opened in the post-window (pulled A_m: AIDev match or login list) | PENDING |
| deviation-2 | named exclusion with its reason, reviewed refute-first before the split (flag M3-F3) | PENDING |

- **K1:** n = PENDING; dev = ⌊0.3·n⌋ = PENDING; n_h = PENDING; label (cancelled below 30, underpowered 30 to 99): PENDING. **Agent mix** of the eligible set (`t1_keyed.py agent-mix` on the Mac, T1 line 75): PENDING.

## 4. The split (T1 lines 64-69, 123-125)

- **Salt:** `a3f666d6d9bc289fef2a9773a6508538db18b803`, the commit `prereg-v1` points to (ADR-0010). `t1_split.py draw` refuses unless the tag verifies, or an explicit `--salt` equals it and ADR-0010 at HEAD (a tag that does not verify also needs `--tag-unverified`, recorded in `split.json` with HEAD's commit); ranking key: flag M3-F1.
- **Split ADR** (merged before the draw) with the SHA-256 of `eligible_repos.csv`, `data-manifests/github-pull.json` and `data-manifests/agent_logins.txt`: PENDING (`github-pull.json` is not committed yet; `agent_logins.txt` is a draft, below).
- **`github-pull.json` page hashes (T1 line 35 as A-0003 Change 1 words it):** each entry is HMAC-SHA-256 under `$BINDLINE_EXPORT_KEY` of the page's SHA-256, in one sorted list with no `repo_hid` or per-repository count (Jeff, "Y A-33d", 2026-10-22 14:12 UTC). Why: a licence page holds public repository data and the response's `rateLimit` (remaining, resetAt), so a bare page SHA-256 can be brute-forced back to fetch order and its repository, which A-0001 Change 3 says a reader without the key cannot learn (Fable B-1). Only the Mac, holding the key, can check an entry against the raw pages. A-0003 amends line 35 to this format and A-0001 line 61 to let the export key write these hashes as well as `repo_hid` (Jeff, "1. yes", 2026-10-22 14:50 UTC; flag A33-F5). It binds, and this is no longer a deviation, once `prereg-v1-a3` is pushed, before the split ADR.
- **Login list:** `data-manifests/agent_logins.txt` (PR-24) holds four coding-agent service accounts from the AIDev card's mining queries, in the form GitHub's GraphQL API returns them, which is what `derive` compares: `claude`, `copilot-swe-agent`, `devin-ai-integration`, `google-labs-jules`. The card's `[bot]` logins and REST's `Copilot` are the same accounts; GraphQL drops the suffix and names Copilot's coding agent `copilot-swe-agent` (checked on one public PR each, 2026-10-22; status flags S34-F7, S34-F8). Its header comments give each entry's source; `derive` skips `#` lines, and the hash covers the whole file. Codex and Cursor open PRs under the human's login, so they have no entry and only AIDev rows match them. A list match counts only for an account whose `__typename` is `Bot` (flag S34-F9, A-33).
- **Order:** commit `agent_logins.txt`, then run `gh_pull.py derive` (it records the list's SHA-256 in `derived/manifest.json`), export, build the funnel, write `github-pull.json`, merge the split ADR, draw. On the Mac, `docs/data/mac-session.md` runs these in two parts around the ADR. The export runs only after the list is committed (Jeff, 2026-10-22 01:44 UTC, flag S34-F3). `draw` refuses if derive used another list or none; `derive` refuses once `split/` exists.
- **Assignment:** n, dev, holdout and `split/assignment.csv`'s SHA-256: PENDING. Deviation-2 sides, both readings: PENDING (flag M3-F4).
- **Dev release:** `t1_split.py release-dev`, on the Mac, copies dev rows of `sealed/post_window.parquet` to `derived/post_window_dev_v1.parquet`; holdout rows stay sealed and the file is unchanged. Rows released: PENDING.
- **The GitHub pull (PR-11)** runs on Jeff's Mac (ADR-0013); D3 carries aggregates to the box. Pull ID, dates, `github-pull.json` SHA-256 and the carry-over share (T1 line 34): PENDING.

## 5. BLS benchmarks for T7 (T7 lines 30-43; Research)

- **Release rule:** the newest OES release and the newest JOLTS release **available on 2026-10-25**; later releases are never used. Research identifies them and records them here before any M9 code. They cannot be fixed before that date, and this card was written offline.
- **OES release:** PENDING. **JOLTS release:** PENDING. As of 2026-10-21 both stay PENDING: the rule names the releases available on 2026-10-25, so neither can be fixed before that date. **`data-manifests/bls.json`** (URLs, retrieval dates, SHA-256): PENDING.
- **Series (PROPOSAL, signed):** OES annual wage percentiles, national; JOLTS seasonally adjusted monthly quits rates; the 36 most recent months of the pinned JOLTS release.
- **Job families and industries,** by name with expected size per preset (S, M), binding M9: PENDING (Research). Each maps to one SOC detailed occupation or one JOLTS industry series; one with no single fitting code stays unmapped and PRIOR. Map version: PENDING. **Marginals expected below their floor** (n_min 2,000; n_min,quits 1,500) per preset: PENDING.
