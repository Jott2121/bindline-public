# ADR-0013: Field-panel data handling

- Status: Accepted
- Date (UTC): 2026-10-19 · Deciders: Jeff (approver, via the PR-10 merge Y) · Proposer: Engineer
- Item / step: M3 · W1-15 · Sources: [W1 §4.1–4.5, §8 Q8], [DEC D-09], [P3 §4 #10, #13], [RM §2 rule 1]

## Context

T1 needs two field sources: the AIDev dataset at its paper version, and a GitHub pull of reviewer counts [W1 §4]. AIDev is public and re-downloadable. The GitHub raw pages contain logins and cannot be re-created, because repositories change and PRs are deleted. The plan put both on the bot's box with `$BINDLINE_DATA` [W1 §8 Q8]; there is no box. On 2026-10-18 Jeff chose to fetch AIDev in a cloud session. On 2026-10-19 he chose his Mac for the GitHub pull (Q8). He had first chosen a personal droplet, but agent sessions cannot reach it and it also hosts a live app whose disk the raw pages could fill.

## Decision

- **Data never enters git, Actions or agent prompts** beyond aggregates. It lives under `$BINDLINE_DATA`, outside the working tree; `.gitignore` is the backstop [RM §2 rule 1].
- **AIDev is pinned, not kept.** `data-manifests/aidev.json` records the 40-hex revision, each file's size and SHA-256, and row counts per table; `tools/data/aidev_pin.py verify` re-checks them wherever the files are fetched again. `HF_HOME` must sit inside the data root. The pin is `68ed5f4b80d27a9e057fc57567f38bd322ac73ec`, the maintainers' `v3`, which reproduces 932,791 PRs and the 33,596-PR curated subset [W1 §4.2; P3 §4 #13].
- **The GitHub pull (PR-11)** stores raw pages outside git with a second copy on another disk. Derived tables use HMAC'd logins, and only aggregates leave the data root. Raw pages are kept until the 2027-01-15 freeze, then deleted. Post-window outcomes stay sealed until the M5 hash [W1 §4.3].
- **Licences:** only aggregates are published. The licence filter runs before the holdout draw, with the allowlist frozen in T1 [W1 §4.4; DEC D-09].
- **Where the GitHub pull runs (Q8, Jeff, 2026-10-19):** on Jeff's Mac. The data root and a file holding the GitHub token and the pull key are readable by Jeff alone; neither secret ever reaches git, Actions or an agent session. Jeff runs `tools/data/gh_pull.py run` from `main` and relays `status` output; the pull pauses while the Mac sleeps and resumes from its ledger. The second copy of the raw pages is in Jeff's iCloud Drive (Jeff, 2026-10-20: no external drive, and the droplets were unreachable), in a folder only he can read, made with `rsync` (AIDev and the Hugging Face cache left out, since they are re-downloadable) and checked identical by a checksum dry run. It is refreshed by the same `rsync` after any change to the data; no new spend. Raw pages are deleted from both, including iCloud's Recently Deleted, after the 2027-01-15 freeze. How derived aggregates reach analysis sessions is decided in week 2.

## Consequences

- A cloud session can rebuild the AIDev inputs from the pin alone; a hash or count mismatch stops the run.
- The K1 funnel is reproducible from committed manifests and `eligible_repos.csv`, without committing any data.
- Revisit if AIDev's history is rewritten so the pinned revision disappears; the evidence note then decides the replacement, by ADR.

## Alternatives considered

Keeping AIDev bytes in git or Git LFS (data never enters git). Fetching AIDev on Jeff's Mac (more of his time, for public data).

## Hours estimate 15 min · actual pending
