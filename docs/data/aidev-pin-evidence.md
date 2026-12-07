# AIDev pin evidence (W1-04, W1-10)

Retrieved on 2026-10-19 (UTC) in a cloud session, which Jeff chose on 2026-10-18 because AIDev is public and can be fetched again from the pin. `HF_HOME` sat inside the data root, and `~/.cache/huggingface` stayed empty. The machine-checkable record is `data-manifests/aidev.json`; `tools/data/aidev_pin.py verify` re-checks it.

## The pinned revision

**`68ed5f4b80d27a9e057fc57567f38bd322ac73ec`**, "Update README.md", 2026-05-10 UTC.

- It is the last commit before `a1a0e853682c2396474538c2026930802505c1d5`, "Promote v4 (AIDev-2.7M, cutoff Nov 2025) to main" (2026-08-21 UTC). That is the plan's candidate rule [W1 §4.2].
- The maintainers' tag `v3` resolves to the same commit (`list_repo_commits(revision="v3")`; `list_repo_refs` reports the tag's target as `3ca0045`, which may be a tag object). The pin is still the 40-hex commit, never the tag.
- Both of the paper's counts [R2 R-1] reproduce at this revision, so the plan's approval rule is met. The bot lead approved the revision (W1-10); no deviation request is needed.

Row counts, read from the parquet footers at each revision:

| Revision | Date (UTC) | `all_pull_request` | curated `pull_request` |
|---|---|---|---|
| `f6d7fb7` "Update dataset" | 2025-08-21 | 932,791 | 33,596 |
| `07fdd9b`, `580def0`, `4c65121` "Update dataset" | 2025-08-25 to 2025-10-28 | 932,791 | 33,596 |
| `f7870e7` "Added `write_page_index=True`" | 2026-03-18 | 932,791 | 33,596 |
| **`68ed5f4` (pinned, tag `v3`)** | 2026-05-10 | **932,791** | **33,596** |
| `a1a0e85` (v4, tag `v4`) | 2026-08-21 | 2,743,854 | 71,677 |

The counts are stable from August 2025 to the v4 promotion. By the LFS hashes, `all_pull_request.parquet` changed bytes at `f7870e7` (a page index was added), while `pull_request.parquet` and `repository.parquet` are byte-identical from `4c65121` to the pin. The SHA-256 pins therefore select `68ed5f4`'s layout of the full table.

## Files pinned

| File | Table | Bytes | Rows | SHA-256 equals the HF LFS `sha256` |
|---|---|---|---|---|
| `all_pull_request.parquet` | full PR table | 330,776,130 | 932,791 | yes |
| `pull_request.parquet` | curated subset | 16,855,612 | 33,596 | yes |
| `all_repository.parquet` | repositories (full) | 6,136,253 | 116,211 | yes |
| `repository.parquet` | repositories (curated) | 167,251 | 2,807 | yes |
| `README.md` | the dataset card | 15,808 | — | not an LFS file |

No PR bodies, diffs, comments or timelines were fetched, although `all_pull_request` and `pull_request` carry `title`, `body` and `user` columns. Those columns are never read or published (§4.4).

## The plan's open questions, answered [W1 §4.1]

- **Tags:** yes: `v0.1` (456,973 / 7,122 rows, re-tagged 2026-06-12), `v3` (the pin) and `v4`.
- **Tables and format:** parquet. The PR tables have `id, number, title, body, agent, user_id, user, state, created_at, closed_at, merged_at, repo_id, repo_url, html_url`. The repository tables have `id, url, license, full_name, language, forks, stars`. `repo_id` is `double` in `all_pull_request` and `int64` in `pull_request`.
- **Review or timeline tables for the curated subset:** yes, at the pin: `pr_reviews`, `pr_review_comments`, `pr_review_comments_v2` and `pr_timeline`. They are not fetched; T1's reviewer counts come from the GitHub pull (PR-11).
- **Distinct repositories in the curated subset:** 2,807 (`repo_id`). That is at least the 300 that T1's step-0 rule needs, so the curated subset suffices (the rule is still a PROPOSAL in T1).
- **On-disk size:** 354 MB for the five pinned files.
- **Gated:** no.
- **Licence:** the card metadata carries `license: cc-by-4.0`. The card's License section says "Each source repository retains its original copyright and license" and "Do not assume a universal re-license". The manifest's licence note follows the second statement. Not legal advice.
- **Agent identity:** each PR has one of five `agent` labels: `OpenAI_Codex` (814,522 in the full table / 21,799 curated), `Copilot` (50,447 / 4,970), `Cursor` (32,941 / 1,541), `Devin` (29,744 / 4,827) and `Claude_Code` (5,137 / 459). AIDev does not ship a list of agent accounts, so the committed bot/agent login list (PR-11) is still needed.
- **Dates:** `created_at` in the full table runs from 2024-12-24 to 2025-07-30, inside the paper's 2025-08-01 cutoff.

## Not yet decided

`columns_used` was filled in PR-08, after the refute-first review (F-a03): T1 reads `id, number, agent, created_at, repo_url` of `all_pull_request` and nothing else; it keys repositories by `repo_url` (F-a82). Outcomes (`state`, `closed_at`, `merged_at`) come from the GitHub pull, never from AIDev.

## Reproduce

```sh
export BINDLINE_DATA=<a directory outside the repository> HF_HOME=$BINDLINE_DATA/hf-cache
uv run --locked python tools/data/aidev_pin.py fetch 68ed5f4b80d27a9e057fc57567f38bd322ac73ec --include all_pull_request.parquet --include pull_request.parquet --include all_repository.parquet --include repository.parquet --include README.md
uv run --locked python tools/data/aidev_pin.py verify
```
