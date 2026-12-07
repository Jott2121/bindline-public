# Stage 3 on Jeff's Mac: one session, two parts (A-33)

T1's order is frozen: the split ADR, with the SHA-256 of `eligible_repos.csv`, `github-pull.json` and `agent_logins.txt`, is merged before the split is drawn (T1 lines 35, 69), and under A-0001 Change 3 the draw runs where the names and the export key are, on the Mac. So the session has two parts. **Part 1** runs everything up to the split ADR and writes the files to commit. Its folder is copied to the box, the split ADR PR is merged on Jeff's Y, and **part 2** draws the split, releases the dev rows and exports them. `tools/data/mac_session.py` runs each part, prints one line per step and stops at the first failure; `--print` lists the commands, and each runs alone.

**Before you start.** Use one Terminal window for both parts, with `BINDLINE_PULL_KEY` set the way you set it for the pull: `derive` needs it, and the export-key tools refuse unless it is set and differs from the export key. The repository does not record that file's path. The export key line is the one in `derived-export.md`: never echo it, run `env` or copy the file off the Mac. Do not open the work folder in Finder (`.DS_Store` fails `check`). Replace `ELON_TARGET` with the `user@host:/path` Elon gives you. If you have deviation-2 exclusions (T1 line 130, reviewed refute-first), put them, as `repo,reason` with names, in a file outside the clone, such as `~/bindline-exclusions.csv`, and add `--exclusions` with that path after `part1`. None are planned. The names file stays on the Mac.

## Part 1

```sh
builtin cd <your clone>
git switch main && git pull --ff-only
export BINDLINE_EXPORT_KEY="$(cat <your export key file>)"
uv run --locked python tools/data/mac_session.py --data-root <your data root> --work ~/bindline-session-20261022 part1
(builtin cd ~/bindline-session-20261022/part1/export-pre && shasum -a 256 -c MANIFEST.sha256)
rsync -av --exclude .DS_Store ~/bindline-session-20261022/part1/ ELON_TARGET/bindline-session-20261022/part1/
```

It prints ten lines, `[1/10] ok aidev_pin verify: aidev: hao-li/AIDev@68ed5f4… verified, …` to `[10/10] ok pull manifest: pull-manifest: github-pull.json sha256 …`, then `part1: done` and the three lines of `sha256.txt`. Line 2 shows the licence and PR phases (T and R both 0), line 4 the `agent_logins.txt` SHA-256 `derive` used, line 7 `K1: n = …`, line 8 `match: 1541 rows, one-to-one with 1541 step-0 candidates`, and line 9 the eligible agent mix. `shasum` prints `OK` for four files. Relay the printed lines. A `FAILED` line stops the part, and nothing has left the Mac; relay that line. If K1 says `cancelled`, stop: no split is drawn.

On the box, L commits `part1/data-manifests/eligible_repos.csv` and `github-pull.json` under `data-manifests/` with the split ADR, which quotes `sha256.txt`. Jeff's Y merges it.

## Part 2 (after the split ADR is merged)

Part 2 also waits until Jeff's tag `prereg-v1-a3` (A-0003) is pushed and recorded on `main` in ADR-0018 and `prereg/AMENDMENTS.md`; do not run the draw before that.

```sh
builtin cd <your clone>
git switch main && git pull --ff-only
export BINDLINE_EXPORT_KEY="$(cat <your export key file>)"
uv run --locked python tools/data/mac_session.py --data-root <your data root> --work ~/bindline-session-20261022 part2 --split-adr docs/adr/SPLIT-ADR.md
(builtin cd ~/bindline-session-20261022/part2/export-dev && shasum -a 256 -c MANIFEST.sha256)
rsync -av --exclude .DS_Store ~/bindline-session-20261022/part2/ ELON_TARGET/bindline-session-20261022/part2/
```

L replaces `SPLIT-ADR.md` with the merged ADR's file name. It prints `[1/4] ok draw: draw: n = …, dev …, holdout … | salt a3f666d… (tag prereg-v1, verified); assignment sha256 …`, then `release-dev`, the dev export's `write` and `check`, and `part2: done`. If the draw fails on the tag, add `--salt a3f666d6d9bc289fef2a9773a6508538db18b803` after `--split-adr …`. If the tag is present but does not verify, run `--print` and run its commands alone, adding `--tag-unverified` to the draw.

**Afterwards.** Both parts change the data root (`derived/` in part 1; `split/` and `derived/post_window_dev_v1.parquet` in part 2), so refresh the iCloud Drive copy and its checksum dry run (ADR-0013) after each.

## Files

| File | Part | Goes to |
|---|---|---|
| `part1/data-manifests/eligible_repos.csv`, `github-pull.json` | 1 | committed under `data-manifests/` with the split ADR |
| `part1/sha256.txt` (the ADR's three hashes) | 1 | box; quoted in the split ADR |
| `part1/funnel.txt`, `agent_mix.txt`, `steps.txt` (counts) | 1 | box; the data card and the relay |
| `part1/exclusions.csv` (`repo_hid,reason`, only with `--exclusions`) | 1 | box; may be committed |
| `part1/export-pre/` (the D3 export) | 1 | box only, outside any git tree |
| `part2/draw.txt`, `steps.txt` (n, the salt, the assignment's SHA-256, deviation-2 sides by `repo_hid`) | 2 | box |
| `part2/export-dev/` (dev rows, months a_r to a_r+2, by `repo_hid`) | 2 | box only, outside any git tree |
| the data root (`github/`, `derived/`, `sealed/`, `split/` with its named `assignment.csv`), the exclusions names file, both keys | both | Mac only |
