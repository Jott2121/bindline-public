# Week-1 status (wk01, Sun 2026-10-18 to Sat 2026-10-24)

As of `cef1503` (2026-10-21 UTC), for plan rows W1-34 and W1-35. No earlier file held the weekly status; ADR-0011 (Process) says what it carries, so this file starts the place for it.

## Merges against the approval log (ADR-0011, Process)

`git log --first-parent cef1503`, the Y each merge body cites, and the `jeff-approval` hour row for that Y.

| Commit | PR | Y in the body | Hour row |
|---|---|---|---|
| `cef1503` | #26 | Y A-16 | `H-20261021-jeff-03` (this PR); `H-20261021-elon-01` (on #28) records the merge |
| `3a552a3` | #25 | Y A-15 | `H-20261020-jeff-47` |
| `a3f666d` | #15 | Y H-6 (A-12) | `H-20261020-jeff-45` |
| `d0931b3` | #16 | Y A-10 | `H-20261020-jeff-44` |
| `e8f0ea2` | #20 | Y A-14 | `H-20261020-jeff-43` |
| `1b479f9` | #24 | Y A-11d | `H-20261020-jeff-08` |
| `16b175c` | #23 | Y A-11c | `H-20261020-jeff-04` |
| `2b72c7c` | #22 | Y A-11b | `H-20261020-jeff-01` |
| `c0859ce` | #21 | Y A-11 | `H-20261019-jeff-17` |
| `378a4f0` | #19 | Y A-13 | `H-20261019-jeff-13` |
| `69649d3` | #18 | Y A-06c | `H-20261019-jeff-12` |
| `8683c1e` | #17 | Y A-09 | `H-20261019-jeff-11` |
| `0481ddd` | #14 | Y A-08b | `H-20261019-jeff-05` |
| `3f0450b` | #13 | Y A-08a | `H-20261019-jeff-04` |
| `ce795a4` | #12 | Y A-07 | `H-20261019-jeff-02` |
| `18f0acd` | #11 | Y A-06b | `H-20261018-jeff-16` |
| `291dc99` | #10 | Y A-06a | `H-20261018-jeff-13` |
| `8618e1f` | #9 | Y A-05b | `H-20261018-jeff-11` |
| `80404a8` | #8 | Y A-05a | `H-20261018-jeff-11` |
| `14b01b4` | #7 | Y A-04b | `H-20261018-jeff-09` |
| `9a49c6d` | #6 | Y A-04a | `H-20261018-jeff-08` |
| `f75f629` | #5 | Y A-03b | `H-20261018-jeff-05` |
| `48176b6` | #4 | Y A-03a | `H-20261018-jeff-04` |
| `0b2bc38` | #2 | none | `H-20261018-jeff-01` (Y A-02) |
| `e4fbb1d` | #1 | none | none |
| `f8bb11e` | none (initial commit, created by GitHub) | none | none |

Unmatched, for Jeff: `f8bb11e` has no PR and no Y; #1 has no Y anywhere; #2's Y is in the hour log only. #26's Y A-16 had no `jeff-approval` row until this PR added `H-20261021-jeff-03`. Open, not on main: #27 (A-17), #28 (A-18), #29 (A-19), #30 (A-20) and this PR (A-21).

## Hours (`hours_lint.py --report --week 1`, rows on main plus PR-17)

| Item | Approval | Attended | Charged | Unattended | Budget | Delta |
|---|---|---|---|---|---|---|
| M1 | 100 | 225 | 325 | 165 | 360 | -35 |
| M2 | 2 | 33 | 35 | 0 | 150 | -115 |
| M3 | 33 | 69 | 102 | 15 | 120 | -18 |
| A1 | 2 | 7 | 9 | 6 | 60 | -51 |
| A2 | 6 | 12 | 18 | 16 | 30 | -12 |

Must through week 1: charged 489 of 720 minutes. K6, K6a and K6' are not due.

## W1-34: M2

- **Week-1 check:** W1-33 ran it on the branch; PR-09b merged as `378a4f0` on Y A-13 with CI green. The 15 bad fixtures (V-01 to V-13, V-05b, V-11b) each exit 1 naming their rule and the 2 good ones exit 0. Re-run at `cef1503`: `uv run --locked pytest tests/unit/test_card_fixtures.py`, 18 passed.
- **Week-2 M2 backlog:**
  1. **V-14:** not built; `tests/unit/test_card_fixtures.py:3` assigns it to M8. Carried to M8 by name. Its rule text is not in the repo.
  2. **The `Estimate.n` rule for M8:** today `Estimate.n` only requires `n >= 1` (`src/bindline/cards/model.py:68`), and V-10 adds `n >= 30` for a LAB card's `success_at_80` alone (`LAB_MIN_N`, PROPOSAL). The M8 rule is not written in the repo. Carried to M8 by name.
  3. **Third good fixture:** the week-2 exit check is "accepts 3 good / rejects 3 bad fixtures", and `tests/fixtures/cards/good/` has 2. Closed by PR-21 (below).

### M2 exit (stage 2 of `docs/roadmap.md`): met

Branch `eng/W2-m2-cards` from `fef5a9b` (PR-21, request A-28), 2026-10-21 UTC. Each "done when" line of stage 2, with its evidence:

- **Schema carries grades (FIELD-OSS included), expiry, receipt and sampling-protocol hash.** No model or schema change was needed. `schemas/card.v0.schema.json`: `grade` enum lines 329–338 (FIELD-OSS line 333); `expires_at` lines 311–315; `expiry_events` lines 316–328; `Provenance.receipt_hash` lines 258–270; `Provenance.sampling_protocol_hash` lines 271–283. Source: `Grade`, `Event` and `Provenance` in `src/bindline/cards/model.py`. `uv run --locked python tools/gen_schema.py --check` prints `schema: up to date` (exit 0). `test_f04` in `tests/unit/test_card_fixtures.py` asserts these fields.
- **Validator accepts 3 good and rejects 3 bad fixtures.** PR-21 adds `tests/fixtures/cards/good/field-oss-population.json`, the first good FIELD-OSS fixture (synthetic, shape metrics only, 365-day horizon). `test_f05` asserts the line on the whole set.
  - `uv run --locked bindline cards validate tests/fixtures/cards/good/*.json --as-of 2026-10-25T00:00:00Z --expect-status ACTIVE`: 3 lines `OK ACTIVE`, exit 0.
  - `uv run --locked bindline cards validate tests/fixtures/cards/bad/*.json --as-of 2026-10-25T00:00:00Z`: 15 lines, each `INVALID <rule>` naming its file's rule (V-01 to V-13, V-05b, V-11b), exit 1.
  - `uv run --locked pytest tests/unit/test_card_fixtures.py`: 21 passed.
- **M2 backlog carried to M8 by name** (stage 9, "M8 Gate core", which points here): **V-14** and **the `Estimate.n` rule for M8**, items 1 and 2 above. Neither rule's text is in the repository, and PR-21 writes neither.

## W1-35: pull status, PENDING-JEFF

The data is on Jeff's Mac (ADR-0013). This box does not read the data root or run the pull. Jeff runs, on the Mac, in a new Terminal window (`status` needs neither the token nor the pull key):

```sh
builtin cd <the repo clone>
git switch main && git pull --ff-only
uv run --locked python tools/data/gh_pull.py --data-root <the data root> status
```

`--data-root` goes before `status`; without it the tool reads the same data-root variable the pull uses. `status` has no flags of its own. Done, per the row, on the printed lines:

- `licence phase: T todo, R running, E excluded, G gone, F failed; P passed`: T and R are both 0, so every step-0 candidate (`N jobs` on the first line) has left the licence phase. Or the pull stopped at its `--max-points` cap (`run` printed `stopped by max-points`); T + R is then the remaining count, logged here and carried to week 2.
- `PR phase: … D done …`: D > 0.
- Every failed job listed with its reason: `status` prints a `<repo> failed: <error>` line (and `gone` lines), at most 20 for G and F together; if G + F is above 20, the counts are logged here and the full listing is carried to week 2.

Jeff relays the printed lines; L records them here with an hour row. Earlier relays (`H-20261020-opus-02` licence phase done, `H-20261020-jeff-04` pull finished, `H-20261020-opus-05` every page matches) predate this check and are not its result.

The row's other parts:

- **Backup copy (Jeff, on the Mac):** ADR-0013 records the second copy in Jeff's iCloud Drive, made with `rsync`, checked by a checksum dry run and refreshed after any change to the data. Jeff re-runs that dry run after the pull's last change and relays whether it printed differences. Whether iCloud counts as plan row W1-35's "second disk or volume" is Jeff's call; if it does not, its absence is logged here as a risk.
- **Data-card notes reviewed (R):** the data card is on #30, not on main; R's review is pending.

**Nothing goes off the box without a Y.** For this check no raw page, ledger, login or derived file leaves the Mac; the relayed lines are counts, repository names and error text. Anything more needs Jeff's Y.

## Stages 3 and 4: status at f677d4f

Branch `eng/W2-stage34` from `f677d4f` (PR-22, request A-29), 2026-10-21 UTC. Each "done when" line of `docs/roadmap.md` stages 3 and 4, read from the repository and this box only; the data root was not read. **DONE**: in the repository, with its commit. **BOX-NOW**: can be written or run on this box with no data and no Jeff input. **MAC**: needs the data root on Jeff's Mac, the export key or a run there (ADR-0013). **JEFF-Y**: needs Jeff's decision. A line with parts gets one row per part. Rows refreshed at `13ef05f` (Y A-36, 2026-10-27) for A-0003 and #44 to #49.

### Stage 3, M3 Field panel: not met

| Done when | Status | Evidence, or what is missing |
|---|---|---|
| `aidev_pin.py verify` exits 0 | MAC | Pin committed in `ce795a4` (`data-manifests/aidev.json`). The pinned files are under the data root; no hour row records a `verify` exit 0 there |
| `gh_pull.py status`: licence and PR phases done, failures listed | MAC | Tool: `c0859ce`, `16b175c`. The check is W1-35 above, still PENDING-JEFF |
| Licence filter applied: code | DONE | `licence_fetch.py` (`c0859ce`), funnel stage step-3 (`4beafa4`); flag M3-F7 open |
| Licence filter applied: run | MAC | The pull's licence phase on the Mac; shown done by the `status` line above (T and R both 0) |
| Funnel: `t1_funnel.py` reads the D3 export | DONE | PR-23, `afc625d` (#41): `build` runs the export's own self-check, keys every row by `repo_hid` and exits 2 on any mismatch (repeated keys, rows without a done job, the old `repo_key` header). `eligible_repos.csv` and deviation-2 exclusions carry `repo_hid` only (A-0001 Change 3); `write` refuses an owner/name. Since `13ef05f` (#49) the list has no licence column and one step-3 reason (A-0003). K-08 builds from what `derived_export.py write` writes |
| Funnel: `count --aidev` (agent mix, T1 line 75) | MAC | `count --aidev` refuses (exit 2) since `afc625d` (#41), because only the export key can match `repo_hid` rows to AIDev names (flag S34-F4). `t1_keyed.py agent-mix` (PR-26b, `050d48e`) counts the mix on the Mac from the eligible rows after the one-to-one match, and only counts per agent leave the Mac (flag A33-F3). It runs in part 1 of `docs/data/mac-session.md` |
| Funnel: `data-manifests/agent_logins.txt` | DONE | PR-24 commits four coding-agent service accounts (T1 line 61) in the login form `derive` compares, each sourced in the file's header from the AIDev card. The forms were checked against GitHub (S34-F7, S34-F8 closed). It precedes `derive` and the export (S34-F3) |
| Funnel: `data-manifests/github-pull.json` | MAC | Not committed. `t1_keyed.py pull-manifest` (PR-26a, `da010ed`) writes it on the Mac in part 1 of `docs/data/mac-session.md`: the query hashes, the pull dates and one sorted list of page hashes keyed under the export key, with no `repo_hid` or per-repository count ("Y A-33d"; T1 line 35 as A-0003 amends it, `13ef05f`). It is committed with the split ADR |
| Funnel: `derive`, export, `build`; n logged (**K1**) | MAC | After the four rows above: `derive` and `derived_export.py write` on the Mac (`docs/data/derived-export.md`); `build` on either machine; n by hour row and its `RESULTS.md` line |
| Split: drawn with the `prereg-v1` SHA | MAC | Salt checks DONE (`be0774c`, `b2b93c9`). `rank` hashes the `repo` cell of `eligible_repos.csv`; A-0001 Change 3 needs the draw to rank by AIDev name after matching each `repo_hid` one-to-one by HMAC under the export key. In code since `050d48e` (PR-26b, flag S34-F5): `draw` runs `t1_keyed.py match`, which checks the match in both directions and stops on a step-0 candidate with no row, then ranks names with the unchanged salt and rule. The draw runs on the Mac, in part 2 of `docs/data/mac-session.md` |
| Split ADR records the eligible list's SHA-256 | MAC | Needs the three hashes (`eligible_repos.csv`, `github-pull.json`, `agent_logins.txt`); merged before the draw; `prereg-v1-a3` is pushed before the draw (A-0003 Primary or secondary, ADR-0018 Consequences) |
| Dev post-window rows in `derived/`, holdout sealed | MAC | `release-dev` DONE (`be0774c`); it runs on the Mac after the draw |
| Data card: AIDev citation | DONE | PR-22 (`docs/data/data-card.md` §1) |
| Data card: revision, licence note, allowlist | DONE | `be0774c` (§1, §2) |
| Data card: funnel counts | MAC | From `t1_funnel.py count` once the funnel has run |
| Data card: OES and JOLTS releases | BOX-NOW (Research) | T7 line 33 (A-0002): identified "on or after 2026-10-25" by Research. That date has passed, so Research can do it on the box now |
| Derived data reaches analysis sessions per D3: pre-window | MAC | Export DONE (`b09b9a9`); no export has been recorded on the box |
| Derived data reaches analysis sessions per D3: dev post-window | MAC | In code since `da010ed` (PR-26a, A-33): after `release-dev`, `derived_export.py write --dev` exports the dev rows as `panel_dev_post.csv` by `repo_hid` and refuses unless they are exactly the dev side of `split/`; holdout rows stay sealed (`docs/data/derived-export.md`). It runs in part 2 of `docs/data/mac-session.md`, after the draw |

### Stage 4, T2 smoke test and pins: not met; nothing for it is on the box

T2 (as A-0002 words it) needs, for one development item end-to-end on both local models:

| Needed | Status | On the box at `f677d4f` |
|---|---|---|
| Development items: 10 per task family, seed `20261026`, from each task family's generator (T2 line 38) | JEFF-Y | No generator. Writing one is outside this task's scope by rule; who writes it, and when, is flag S34-F1 |
| The committed prompt template, the one system prompt for all five models (T2 line 79) | BOX-NOW, after the items | No template. It fixes the answer format, so it follows the item format |
| One deterministic adjudicator per task family (T2 lines 85-88) | BOX-NOW, after the items | None. K10 also fails if the adjudicator cannot run |
| Two local open-weight models from two developers other than Claude's, neither a fine-tune or distillation of the other or of a Claude model, each pinned by name and weights SHA-256 (T2 lines 44-47) | JEFF-Y | None chosen. No weights; no runtime (`ollama`, `llama-server`, `llama-cli`, `vllm` absent); no GPU; 8 CPUs, 15 GiB RAM, 118 GB free disk. Which models, and which machine runs them, is Jeff's |
| CLI checks: the committed template as the only system prompt, tools disabled, the local models' sampling settings, the model identifier reported (T2 lines 50, 83) | JEFF-Y | No `claude` CLI on this box's `PATH`. The checks use the subscription, so where they run is Jeff's call |
| Token counts measured at the smoke test (T2 line 52) | blocked | Measured by the run itself; only the API branch spends, and only after Jeff's Y |
| The pinned list, with the two-size branch recorded (T2 lines 53, 55-56) | JEFF-Y | No pinned list. The two-size branch is decided at the pin |
| **K10** decided | blocked | After the run: a wrong answer passes, no scorable answer within 10 minutes fails |

No scored item exists, and none was made for this status.

### Flags

- **S34-F1:** stage 4 cannot exit without the two task families' generators (T2 line 38). This task's scope excludes them, so stage 4 waits for a scoping decision.
  - **Decided** (Jeff, "Yes to all", 2026-10-22 01:44 UTC, `H-20261022-jeff-01`): Opus writes the T2 item generators now, on their own branch (PR-25).
- **S34-F2:** `github-pull.json` (T1 line 35) is a committed input of the split. Whether A-0001 Change 3 ("every other committed file of the eligibility funnel or the split") requires its page entries to carry `repo_hid` rather than raw page paths is for Fable and Jeff before the tool is written.
  - **Decided** (Jeff, same Y): `github-pull.json` names repositories by `repo_hid` only. Superseded by "Y A-33d" (flag A33-F2) and A-0003: one sorted list, no `repo_hid`.
  - **Built** (PR-26a): `t1_keyed.py pull-manifest` writes it on the Mac: each query text's SHA-256, the pull dates (first and last fetch), the totals, and one sorted list of every page's SHA-256 keyed as HMAC-SHA-256 under the export key, with no `repo_hid`, per-repository count or per-page fetch time (Fable B1 and B-1; Jeff decided the format, "Y A-33d", flag A33-F2). Only the Mac can check an entry. The same ledger and key give the same bytes (flag A33-F1).
- **S34-F3:** D3's "before Oct 23" export would run `derive` before `agent_logins.txt` is committed, so `derive` and the export would have to be run again; Jeff decides whether to export now or wait.
  - **Decided** (Jeff, same Y): the export runs only after `agent_logins.txt` is committed. The data card's order line records it. PR-24 commits the list with its login forms checked (S34-F7, S34-F8); any later change to it, before the split ADR, means `derive` and the export run again.
- **S34-F4 (PR-23):** the agent mix (T1 line 75) needs AIDev names matched to `repo_hid` under the export key. A-0001 does not say how line 75 is counted under Change 3, and code that reads a secret is outside D4 (`CONTRIBUTING.md`, mechanical cases). Where it runs, and on whose Y, is Jeff's.
  - **Decided** (Jeff, same Y, following Fable's #41 review): the agent mix is counted on the Mac from the eligible rows after the one-to-one HMAC match, and only counts per agent leave the Mac.
  - **Built** (PR-26b): `t1_keyed.py agent-mix` (flag A33-F3).
- **S34-F5 (PR-23):** the split's match of each `repo_hid` to its AIDev name (A-0001 Change 3, the rank bullet) is not built. It reads `BINDLINE_EXPORT_KEY`, so its PR is outside D4. A-0001 also does not say whether a step-0 candidate with no row in the list stops the draw, and the deviation-2 side report by `repo_hid` (line 130 as amended) depends on the same match. For Jeff.
  - **Decided** (Jeff, same Y, following Fable's #41 review): a step-0 candidate with no row stops the draw, and the match is checked in both directions. The code reads the export key, so its PR is still outside D4.
  - **Built** (PR-26b): `t1_keyed.py match`, which `t1_split.py draw` runs before it ranks names with the unchanged salt and rule. Deviation-2 sides print by `repo_hid`.
- **S34-F6 (PR-23):** `--exclusions` now takes `repo_hid,reason`. No tool turns a repository into its `repo_hid` for that file; on the Mac it needs the export key, the same question as S34-F5.
  - **Decided** (Jeff, same Y, following Fable's #41 review): a tool that reads the export key writes the exclusions file on the Mac. Not built; outside D4 for the same reason.
  - **Built** (PR-26b): `t1_keyed.py exclusions`.
- **S34-F7 (PR-24):** the AIDev card names Copilot's account in a search qualifier (`copilot`), and search ignores case. `derive` matches case exactly. The list had `Copilot`, which was unverified from this box. Research confirms the casing the pull records before `derive`.
  - **Closed** (Elon, 2026-10-22 about 02:10 UTC): on one public Copilot coding-agent PR, GitHub's GraphQL API, which `gh_pull.py` queries, returns `author { login: "copilot-swe-agent", __typename: "Bot" }`; REST shows `Copilot`. The list now has `copilot-swe-agent`.
- **S34-F8 (PR-24):** the list holds the `[bot]` logins the AIDev card gives. `derive` compares them with each PR's `author.login` from the pull's API, and that API may return an app's login without the `[bot]` suffix (the card's own `author:app/claude` form suggests this). If it does, those three entries match no PR, and only the AIDev rows attribute those agents' PRs. Research checks one public PR of each agent before `derive`. Two fixes need a decision: change the list's entries, or change `derive` to compare the suffixed form for `__typename == Bot`. Either change reaches code or data that `derive` reads.
  - **Closed** (Elon, same check): one public PR each, GraphQL `__typename` `Bot` and logins `claude`, `devin-ai-integration` and `google-labs-jules`, none with the suffix. The list now holds those forms, so `derive` is unchanged. The four PR references are in Elon's relay, not in the repository: three of the four owners are personal accounts, and A-0001 Change 3 keeps repository names out of the split's committed files, the list among them.
- **S34-F9 (PR-24):** `derive` puts a PR in `A_m` when its author's login is on the list, without checking `__typename`. The list now holds bare app logins, so a human account with the same login, if one exists, would have its PRs counted as agent PRs and its reviews excluded. Requiring `__typename == Bot` for a list match closes it. That changes `gh_pull.py`, which reads secrets, so it is outside this PR and needs Jeff's call.
  - **Built** (PR-26a, on Fable's reading; Jeff's Y on request A-33 decides it): `derive` counts a list match, as an agent PR and as a bot reviewer or merger, only for a `__typename == Bot` account. `derive` runs after the merge.

### Flags of PR-26a to PR-26c (requests A-33, A-33b, A-33c)

`docs/data/mac-session.md` (PR-26c) runs stage 3's MAC rows in one session on Jeff's Mac: part 1 up to the split ADR, part 2 after its merge and after `prereg-v1-a3` is pushed and recorded.

- **A33-F1:** at 14,244 pages, `github-pull.json` is about 1.0 MB (one 64-hex entry of about 70 bytes a page; 1.4 MB in the grouped format), above the 500 KB `check-added-large-files` hook. PR-26a exempts that one path from the hook; CI does not run it.
- **A33-F2:** `github-pull.json` lists each `repo_hid`'s pages. Per-page fetch times are removed (Fable B1): the pull runs jobs in owner/name order, so sorting `repo_hid` rows by first fetch time and the public step-0 list by name matched every row to its repository. The D3 export's `repos.csv` drops `licence_fetched_utc` for the same reason. Residual: per-repo page counts are derivable from public GitHub for large repos, so a reader without the key could still link some `repo_hid` rows to repositories, which A-0001 Change 3 says that reader cannot do. Fable recommends one sorted list of page hashes with no grouping; S34-F2 keeps the grouping by `repo_hid`. For Jeff, before the split ADR.
  - **Decided** (Jeff, "Y A-33d", 2026-10-22 14:12 UTC): one lexicographically sorted list of page hashes, no grouping by `repo_hid` and no per-repository page or part count; the header keeps the whole pull's first and last fetch, query hashes and totals. Each entry is HMAC-SHA-256 under `$BINDLINE_EXPORT_KEY` of the page's SHA-256 (Fable B-1: a bare licence-page hash can be brute-forced over its `rateLimit` values back to fetch order, which matches `repo_hid` rows to the public step-0 names). Built in PR-26a.
- **A33-F5:** T1 line 35 (frozen) asks for "page hashes"; `github-pull.json` now holds keyed ones (A33-F2). The data card §4 records this as a deviation; `prereg/` is unchanged. T1's allowed deviation 3 says nothing else changes without an amendment, and COMMON §5 item 5 voids a run that departs from the protocol outside its allowed deviations. If a keyed page hash is not a "page hash" under line 35, an amendment is needed, and COMMON §6 lets it be primary only before the split is drawn. For Jeff, before the split ADR.
  - **Decided** (Jeff, "1. yes 2. yes.", 2026-10-22 14:50 UTC, on Fable's N-1 and N-2): amendment A-0003 (PR-28, request A-35) amends T1 line 35 and A-0001 line 61 to the keyed format, and drops the licence column of `eligible_repos.csv` (A-0001 line 68). It binds once `prereg-v1-a3` is pushed, before the split ADR.
  - **Merged** as `13ef05f` (#49) on "Y A-35". `prereg-v1-a3` is not on GitHub as of 2026-10-29: `git ls-remote --tags` on GitHub on 2026-10-29 lists `prereg-v1`, `prereg-v1-a1` and `prereg-v1-a2` only, and `prereg_freeze.py verify`, run that day in a clone fetched from GitHub, gives state (c) with that clone's 3 tags.
- **A33-F3:** the agent mix applies T1 line 75's own measure (repositories with one of that agent's AIDev PRs opened in a_r+1 to a_r+2) to the eligible rows. Neither T1 nor A-0001 says so for the eligible set. The tool also prints that measure over step 0's two conditions beside line 75's numbers, so a mismatch shows. For Fable and Jeff.
- **A33-F4:** the pull key's file is not recorded in the repository, so the runbook says "as for the pull". `derive` needs it, and every export-key tool refuses without it.

### T2 task-family generators (PR-25, request A-32)

S34-F1 was answered by Jeff at 01:44 UTC on 2026-10-22: "Yes to all", so Opus writes the generators. Branch `eng/W2-t2-generators` from `afc625d`. T2 defines each task family in one sentence (lines 6-7) and its adjudication in one more (lines 86-87). That is not enough to build an item generator for either family without making choices, and choices are Jeff's. So `tools/t2/` holds only what T2 and COMMON §2 fix: the seeded draw stream, the development set's seed and size, line 38's development-duplicate rule, and the adjudication decisions once an answer has been read. No item of either family exists, the scored seed is refused, and nothing was drawn at it. Stage 4 stays not met.

- **T2G-F1:** `recon.faulted` items. Not defined: the record schema, records per set, how the two sets relate before the fault, the kinds of fault and how they are drawn.
- **T2G-F2:** the reference. Not defined: the form in which a `recon.faulted` reference names the fault (line 86, "exactly as the item's reference specifies"), and the `testgen.mutant` reference answer that line 61's check runs.
- **T2G-F3:** `testgen.mutant` items. Not defined: the language, where the functions come from, the mutation operators and how they are drawn, whether the mutant is shown to the model, and what happens to a mutant that no test can tell apart from the original.
- **T2G-F4:** item bytes and IDs. Line 38 compares "generator output bytes", and line 37 hashes the listing file. Neither the byte encoding nor the item IDs nor the listing's format is defined, and the encoding decides which items count as identical.
- **T2G-F5:** line 38 does not say what to do with two scored items identical to each other; the code keeps both. It replaces positions in order, each with the next unused draw, and replaces again if a replacement is itself a development item. Both are readings for Fable and Jeff to confirm.
- **T2G-F6:** drawing the scored set is not built. Open: whether it is a scored-run entry point under COMMON §2's runner guard, and who runs it and where. The PR that builds it removes the scored-seed refusal.
- **T2G-F7:** the committed answer format (lines 79 and 85) belongs to the prompt template, which does not exist, so no answer parser is built. Lines 66-67 list an empty answer apart from an unparseable one, and line 69 counts only time-outs and unparseable answers. Open: whether an empty answer is reported as unparseable.
- **T2G-F8:** running `testgen.mutant` tests. Not defined: the test runner; isolating model-written code; a time limit for test runs (line 82's 10 minutes is the model call); and whether a suite that errors, collects no tests or times out passes. Also open: whether "fail on the planted mutant" (line 87) means that at least one test fails. The code takes suite-level pass or fail as given.
- **T2G-F9:** COMMON §2 requires `numpy.random.default_rng`, and ADR-0007 makes pydantic the only runtime dependency. So numpy is in the dev group, following pyarrow's precedent in PR #12, and the module sits under `tools/`. Whether that needs an ADR is for Jeff and Fable. `docs/killlog/budget.csv` has no M7 row; the hour row uses M7, the roadmap's item for T2 (stages 4 and 8), and step W1-40.

**Designed** (PR-25b, on Jeff's "Y T2 design", 2026-10-27 14:34 UTC, `H-20261027-jeff-01`): `docs/t2/generator-design.md` gives a design for each of T2G-F1 to T2G-F9. Every choice is a build detail inside T2's words, so none needs an amendment. That holds with Fable's reading of time-outs (review of PR #50, B-2): a time-out is its own outcome with e = 1, not unparseable, so line 99's parsing sensitivity keeps its item. Jeff may instead keep time-out as unparseable, by amendment (N-1). Readings R1 to R9 are in the file. No generator is built and no item is drawn.
