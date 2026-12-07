# ADR-0017: T1 split inputs fixed by hash

- Status: Accepted (merged on Jeff's Y A-34; hashes and n filled from part 1 of the Mac session, run 2026-10-31)
- Date (UTC): 2026-10-22 · Deciders: Jeff (approver, via the carrying PR's merge Y A-34) · Proposer: Elon (operator); filled by the bot lead
- Item / step: M3 · W1-40 · Sources: prereg T1 lines 35, 69, 138; A-0001 Change 3; ADR-0010 (salt); `docs/data/mac-session.md`

## Context

T1 (frozen) requires a split ADR, merged before the split is drawn, that records the SHA-256 of `eligible_repos.csv`, of the pull's manifest `data-manifests/github-pull.json`, and of `data-manifests/agent_logins.txt` (T1 lines 35, 69, 138). Under A-0001 Change 3 the draw runs on Jeff's Mac, where the names and the export key are. Part 1 of the Mac session (`mac_session.py part1`) wrote the two data manifests and `sha256.txt`; Jeff committed the two manifests from the Mac (`9e9fcaf`) and this PR carries them. Part 2 draws the split only after this ADR is merged.

## Decision

- `data-manifests/eligible_repos.csv` (repo_hid rows), SHA-256 `53c0a9a403d8139e689981996c8c9fd5d214b7fdb0325e1eead8f77e2f20294b`.
- `data-manifests/github-pull.json`, SHA-256 `5ee15966b78da320a63e644bd29c190f27b0f7094cd3eb26e63ead9441211dce`. Per Jeff's Y A-33d (2026-10-22 14:12 UTC), it holds the whole-pull header (query hashes, first and last fetch, totals) and one sorted list of page hashes keyed as HMAC-SHA-256 under the export key, with no grouping by repo_hid and no per-repository counts (A33-F2 decided; Fable's recommendation). Amendment A-0003 makes this keyed format T1 line 35's own wording (ADR-0018); its tag `prereg-v1-a3`, on `13ef05f0b2f0212b1e3957e1fe6492414932ef3f`, was signed at 18:43:55 UTC (tag time) on 2026-10-31 and pushed after, before the split, so no deviation remains (COMMON §6).
- `data-manifests/agent_logins.txt`, SHA-256 `e824abebdf3a7ff2b777134e636a1b88e8380d7ff63c6e81b75313c736abac77`, the file on `main` since #43, as `derive` used it.
- K1: n = 146 eligible rows (dev 43, holdout 103); deviation-2 exclusions: none. Funnel (T1 line 57): 1,541 step-0 candidates; step 1 removed 223, step 2 141, step 3 566 and step 4 465; step 5, deviation 2 and the unfetched and gone rows removed none. The eligible agent mix: Claude_Code 10, Copilot 70, Cursor 12, Devin 34, OpenAI_Codex 57 (a repository can count for more than one agent).
- The salt is the full commit SHA of tag `prereg-v1`, `a3f666d6d9bc289fef2a9773a6508538db18b803` (ADR-0010). Ranking and the 30% dev cut are T1's, unchanged.
- The draw (`mac_session.py part2 --split-adr docs/adr/0017-t1-split.md`) refuses unless this file is committed at HEAD with the three hashes quoted and the committed files match them (`check_split_adr`); merging it first is the runbook's order (`docs/data/mac-session.md`).

## Consequences

- Any change to the three files after this merge voids the split; a new split needs a new ADR before any draw.
- A keyless reader can check the counts and the hashes of the committed files, but cannot check a page entry or link a repo_hid to a repository; only the Mac can (A-0001 Change 3).
- Revisit if part 2's draw reports a hash mismatch: stop, no split.
- **The draw ran** on Jeff's Mac on 2026-10-31, after this file merged as `3d454ed` and the a3 tag record as `96fd8af`: n = 146, dev 43, holdout 103; salt `a3f666d6d9bc289fef2a9773a6508538db18b803`, tag `prereg-v1` verified; assignment SHA-256 `6c85a1b66977b39e1017a7aa7808a9b9df1c8fff01ce451fff474aa2335de68f`. `release-dev` wrote 129 post-window rows of the 43 dev repositories; the dev export passed its self-check and manifest. The assignment file stays on the Mac, and the holdout rows stay sealed.

## Alternatives considered

- Bare page SHA-256s grouped by repo_hid (the PR-26a round-1 format): rejected, Fable B1 and r2 B-1 showed both link repo_hid rows to the public name list.
- One digest over the whole page list: workable, but Jeff chose the sorted keyed list (Y A-33d).

## Hours estimate 20 · actual pending (filled by the weekly roll-up PR from the hour log, not by the author)
