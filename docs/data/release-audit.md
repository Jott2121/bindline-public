# Release audit: `data-manifests/` against data card §2 rule 1 (S16-1)

Status: reviewed at the stage-16 release candidate `f68be6b`. It is the audit that ADR-0038 (Licence and notices) asks for before the release candidate.

## Method

- **The rule.** `docs/data/data-card.md` §2, rule 1: PR text, code, diffs, review comments and logins are never redistributed. Only aggregates per repository-month leave `$BINDLINE_DATA`. Logins are HMAC'd before analysis.
- **The list.** `git ls-files data-manifests`, 42 files, on `main` at `38d598d`.
- **The evidence.** Only the docs and the code that writes each file. No data file was opened. For the CSV files, only the header row was read, to confirm the column names.
- **Reading "code".** Rule 1 bans repository code, meaning source taken from a repository. Code that the project wrote for itself is not a failure of the rule.
- **Verdicts.**
  - `pass`: the writer, its self-check or the docs show that the file holds no PR text, repository code, diff, review comment or login, and holds only hashes, counts, aggregates or project-made synthetic data.
  - `passes (lead, DATE)`: the file's content comes from outside the project's code, so the docs and code cannot show what it holds, and the lead scanned its text on DATE and found no PR text, repository code, diff, review comment or person's login.
  - `needs the owner`: rule 1 is met, but the file holds a kind of content that rule 1 does not cover, and the owner decides whether it is released.
- **Scanned by the lead.** The five CI job logs (three under `t4/`, two under `t6/t6i/`) were scanned by the lead, who read their text (2026-12-06). Their verdict is `passes (lead, 2026-12-06)`.
- **Not checked.** This audit does not scan the other files' bytes. The writers' own self-checks are named where they exist, and a byte scan of the files is a step before stage 17 (going public). That scan must check the T2 smoke receipts' `server_fault_reason` field for local paths, since a server error message can quote one.

## Folders

| Folder | Verdict | Why |
|---|---|---|
| `data-manifests/` | pass, with the exceptions in its files | Four files at the top, and the folders below. |
| `data-manifests/t1/` | pass | Holds `unsealing.json`, `dev/` and `receipt/`. |
| `data-manifests/t1/dev/` | pass | T1 development aggregates, keyed by `repo_hid`. |
| `data-manifests/t1/receipt/` | pass | One aggregates-only receipt. |
| `data-manifests/t2/` | pass, with the exceptions in `cli/` | One pin file and four folders. |
| `data-manifests/t2/cli/` | needs the owner (two files) | The two capture receipts. The three probe receipts pass. |
| `data-manifests/t2/dev/41e861c41d63/` | pass | Synthetic development items. |
| `data-manifests/t2/smoke/` | pass | Receipts of local-model runs on synthetic items. |
| `data-manifests/t3/` | pass | Queueing simulation output on synthetic configurations. |
| `data-manifests/t3/t30/`, `t31/`, `t32/` | pass | As above. |
| `data-manifests/t4/` | pass | The three CI job logs pass on the lead's scan (below). The other six files pass. |
| `data-manifests/t6/`, `data-manifests/t6/t6i/` | pass | The two CI job logs pass on the lead's scan (below). The other two files pass. |

## Files

### Top level (4 files)

| File | Writer | Verdict | Why |
|---|---|---|---|
| `agent_logins.txt` | Written by hand and committed (PR-24). Read by `tools/data/gh_pull.py` (`AGENT_LOGINS`) and `tools/data/t1_split.py`. | pass | See the section on this file below. |
| `aidev.json` | `tools/data/aidev_pin.py manifest`, validated against the v0 schema. | pass | It holds the dataset name, the 40-hex revision, each file's path, size and SHA-256, row counts per table, the column list, a retrieval time and a fixed licence note. `revision_evidence` is a short text the operator passes in, and it points to `docs/data/aidev-pin-evidence.md`. No row of the dataset is in it. |
| `eligible_repos.csv` | `tools/data/t1_funnel.py build`. Header: `repo_hid,step_passed,excluded_at,reason`. | pass | Every row is a 64-hex `repo_hid`, which is an HMAC under the export key, not a name. The writer checks the pattern and refuses a name. A reason is one of the funnel's fixed strings, or a deviation-2 reason that must match `[A-Za-z0-9 ,.;:()'_-]{1,120}`, so it holds no slash, URL or `owner/name`. There is no licence column (data card §2 rule 3). |
| `github-pull.json` | `tools/data/t1_keyed.py pull-manifest`. | pass | Query hashes, the first and last fetch times, two totals, and one sorted list of HMAC-SHA-256 hashes of page hashes. The writer refuses any `/` and any login-like byte. It holds no `repo_hid` and no per-repository count. |

### `t1/` (7 files)

| File | Writer | Verdict | Why |
|---|---|---|---|
| `t1/unsealing.json` | `tools/t1/dev.py --record`. | pass | Code hashes, p_a, the fallback s, a list of the choices made, and three input hashes. No row, name or login. |
| `t1/receipt/t1-receipt.json` | `tools/t1/run.py` (`receipt`). | pass | T1's reported numbers, the commit and input hashes. Per repository it keeps only `repo_hid` and four error values. That is coarser than a repository-month, and no month-level holdout outcome, name or login is written (the docstring says so). |
| `t1/dev/panel_dev_post.csv` | `tools/data/derived_export.py write --dev`. Header: `repo_hid,month,opened_human,opened_agent,merged,reviewers_primary,reviewers_sensitivity,n_reviews,opened_human_nobot,merged_nobot,median_ttm_h,median_ttm_h_nobot`. | pass | One row per repository-month. Every column is a count or a median. `reviewers_*` are counts of reviewers, not their logins. The export checks every column name, every cell against its column's pattern, and every byte for login-like content (`"login"`, `__typename`, `[bot]`, `@`, a 16-hex pseudonym), and writes nothing on a hit. |
| `t1/dev/panel_pre_dev.csv` | Same writer. Same header. | pass | As above, for the pre-window months. |
| `t1/dev/t1_stats_dev.csv` | Same writer, from `tools/data/t1_stats.py`. Header: `repo_hid,pre_h_created,pre_h_merged,pre_h_created_nobot,pre_h_merged_nobot,carry_merged,carry_from_extra,post_a_created,post_a_merged,pre_ttm_median_h,pre_ttm_median_h_nobot`. | pass | One row per repository, all counts and medians. A per-repository row is coarser than a repository-month, so it is still an aggregate of the kind the rule allows. The same self-check applies. |
| `t1/dev/summary.json` | Same writer. | pass | Row counts and input hashes. It records the SHA-256 of `split/assignment.csv`, which is a one-way commitment and gives no name back. |
| `t1/dev/MANIFEST.sha256` | Same writer. | pass | File names and SHA-256 values only. |

### `t2/` (12 files)

| File | Writer | Verdict | Why |
|---|---|---|---|
| `t2/local-models.json` | No writer. It is a pin file edited by hand (`tools/t2/local.py` reads it as `PINS`; ADR-0028 and `docs/t2/hosted-cli-design.md` describe it). | pass | The docs describe it as model file names, SHA-256 values, sampling settings and the `claude_tiers` block. The code reads only `models[].file`, `sha256` and `id`, and the request settings. It has no connection to GitHub data. |
| `t2/cli/probe-20261112T230410Z.json` | `tools/t2/probe.py`. | pass | The docstring says the receipt keeps no personal value: init scalars, list lengths and key names, the answer's length and SHA-256, and byte counts. Every message sent is one of the fixed non-item messages in `PROBES`. |
| `t2/cli/probe-20261112T232328Z.json` | Same. | pass | As above. |
| `t2/cli/probe-20261112T232359Z.json` | Same. | pass | As above. |
| `t2/cli/capture-20261115T150843Z.json` | `tools/t2/capture.py`, using `tools/t2/transcript.py`. | needs the owner | Rule 1 is met: the file holds no PR text, repository code, diff, review comment or login. But `docs/t2/hosted-cli-design.md` says it keeps the redacted text of the CLI's skill listing, and tool names that can name the owner's plugins and connectors. Those are private names, not credentials. Redaction covers emails, ids, directories and the user name, and the owner reads the printout before commit. Whether these names go into a public release is the owner's decision. |
| `t2/cli/capture-20261115T210423Z.json` | Same. | needs the owner | Same reason. |
| `t2/dev/41e861c41d63/dev-items.jsonl` | `tools/t2/draw.py dev`. | pass | The development items are generated by the project's own generators. The function source comes from templates "written for this project" with "no third-party or benchmark code", and the ledger rows are synthetic (`docs/t2/generator-design.md`, T2G-F1 and T2G-F3). |
| `t2/dev/41e861c41d63/dev-items.csv` | Same. Header: `item_id,draw,sha256,replaced_draws`. | pass | A listing of ids, draw numbers and hashes. |
| `t2/dev/41e861c41d63/generator.json` | Same. | pass | The generator version, module hashes, the seed and the count. |
| `t2/smoke/20261030T002611Z.json` | `tools/t2/smoke.py`. | pass | Answers of two local models to development item 000 of each family, with outcomes, token counts, durations and file hashes. The items are synthetic. A fault reason, if one is recorded (`server_fault_reason`), is a server error message; the pre-release byte scan checks it for local paths. |
| `t2/smoke/20261102T224719Z.thinking.json` | Same. | pass | As above. |
| `t2/smoke/20261102T225618Z.json` | Same. | pass | As above. |

### `t3/` (6 files)

All six come from the T3 tools, which simulate queues on synthetic configurations. They read no data root (a search of `tools/t3/` for the data root, the panel and AIDev finds nothing).

| File | Writer | Verdict | Why |
|---|---|---|---|
| `t3/t30/20261103T182930Z.json` | `tools/t3/t30.py` | pass | Receipt of the oracle against closed forms: seeds, results, `uv.lock` hash, commit. |
| `t3/t31/20261106T230424Z.json` | `tools/t3/grid.py` | pass | Receipt of the grid run: results per configuration. |
| `t3/t31/grid.csv` | `tools/t3/grid.py --list`. Header: `name,c,utilization,service,spike,lam,scored`. | pass | A list of queue parameters. |
| `t3/t32/buffer.json` | `tools/t3/shock.py calibrate` | pass | The two fitted numbers a and b. |
| `t3/t32/calibration-20261108T180537Z.json` | `tools/t3/shock.py calibrate` | pass | Simulated waits and pool results. |
| `t3/t32/scoring-20261108T181221Z.json` | `tools/t3/shock.py score` | pass | Simulated waits and pool results. |

### `t4/` (9 files)

| File | Writer | Verdict | Why |
|---|---|---|---|
| `t4/20261201T010622Z-runner.json` | `tools/t4/run.py runner` | pass | Timings, exit codes, SHA-256 of each output file, the commit, `uv.lock` hash and tool versions. The demo is the README's synthetic quickstart. |
| `t4/20261201T171411Z-runner.json` | Same | pass | As above. |
| `t4/20261203T235237Z-runner.json` | Same | pass | As above. |
| `t4/20261201T010622Z-machine.json` | `tools/t4/run.py machine` | pass | As above, for the second machine. It records the host string from `platform.platform()`. |
| `t4/20261201T171411Z-machine.json` | Same | pass | As above. |
| `t4/20261203T235237Z-machine.json` | Same | pass | As above. |
| `t4/20261201T010622Z-runner.job.log.gz` | No code writes it. ADR-0037 (item 3) says the job log is committed by hand, gzipped, beside the receipts. | passes (lead, 2026-12-06) | A raw GitHub Actions log. The lead scanned its text: it names no account other than the repository owner's handle and the owners of the public tool repositories it downloads (actionlint, gitleaks); secrets appear masked as `***`; the other `@` strings are pinned action commits. No PR text, code, diff, review comment or other person's login. |
| `t4/20261201T171411Z-runner.job.log.gz` | Same | passes (lead, 2026-12-06) | A raw GitHub Actions log. The lead scanned its text: it names no account other than the repository owner's handle and the owners of the public tool repositories it downloads (actionlint, gitleaks); secrets appear masked as `***`; the other `@` strings are pinned action commits. No PR text, code, diff, review comment or other person's login. |
| `t4/20261203T235237Z-runner.job.log.gz` | Same | passes (lead, 2026-12-06) | A raw GitHub Actions log. The lead scanned its text: it names no account other than the repository owner's handle and the owners of the public tool repositories it downloads (actionlint, gitleaks); secrets appear masked as `***`; the other `@` strings are pinned action commits. No PR text, code, diff, review comment or other person's login. |

### `t6/t6i/` (4 files)

| File | Writer | Verdict | Why |
|---|---|---|---|
| `t6/t6i/20261201T004131Z.json` | `tools/t6/run.py` | pass | The seed list, hashes of the rules, registry, plans, truth files and gate outputs, and the scored results. The plans come from `tools/t6/generate.py` and are synthetic. |
| `t6/t6i/20261203T230106Z.json` | Same | pass | As above. |
| `t6/t6i/20261201T004131Z.ci.log.gz` | `tools/t6/run.py` copies the CI job log "as saved" (`--ci-log`), then it is compressed. | passes (lead, 2026-12-06) | A raw GitHub Actions log. The lead scanned its text: it names no account other than the repository owner's handle and the owners of the public tool repositories it downloads (actionlint, gitleaks); secrets appear masked as `***`; the other `@` strings are pinned action commits. No PR text, code, diff, review comment or other person's login. |
| `t6/t6i/20261203T230106Z.ci.log.gz` | Same | passes (lead, 2026-12-06) | A raw GitHub Actions log. The lead scanned its text: it names no account other than the repository owner's handle and the owners of the public tool repositories it downloads (actionlint, gitleaks); secrets appear masked as `***`; the other `@` strings are pinned action commits. No PR text, code, diff, review comment or other person's login. |

## `agent_logins.txt`

The file holds four public service-account names of AI coding agents. They are named by the AIDev dataset card's mining queries. They are not logins of people pulled from GitHub.

The docs support this reading:

- `docs/data/data-card.md` §4 says `data-manifests/agent_logins.txt` "holds four coding-agent service accounts from the AIDev card's mining queries", in the form GitHub's GraphQL API returns them: `claude`, `copilot-swe-agent`, `devin-ai-integration` and `google-labs-jules`.
- The same section says the card's `[bot]` logins and REST's `Copilot` are the same accounts, and that the names were checked on one public pull request each.
- A list match counts only for an account whose `__typename` is `Bot`. A person's account does not match.
- The list is public by design: `derive` hashes the whole file (its SHA-256 is in ADR-0017), and the card names every entry.
- Codex and Cursor open pull requests under the human's login, so they have no entry. No human login is in the list for that reason.

Verdict: pass. Rule 1 says "logins are never redistributed", and the card's rule has no exception written in. It means logins of people. A reader could still take the word literally. The card's §2 rule 1 or §4 should say that the four agent service accounts are not people's logins. That edit is outside this audit, and it is not needed for the file to pass.

I did not open the file, so the count of four is from the card.

## Summary

- **40 files pass rule 1.** 35 pass on the docs and code; the 5 CI job logs pass on the lead's scan of their text (2026-12-06).
- **2 files need the owner.**

| File | Needs | Reason |
|---|---|---|
| `t2/cli/capture-20261115T150843Z.json` | the owner | Rule 1 is met. It holds the names of private plugins and connectors, which rule 1 does not cover. |
| `t2/cli/capture-20261115T210423Z.json` | the owner | Same. |

No file fails rule 1. The owner decides whether the two capture files ship in a public release; until then they stay, and the question is open for stage 17 (ADR-0038).
