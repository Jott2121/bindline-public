# ADR-0011: Branch protection fallback at no cost

- Status: Accepted
- Date: 2026-10-18 (UTC)
- Deciders: Jeff (approver, via PR-02 merge Y) · Proposer: Engineer
- Item/step: M1 · W1-08

## Context

`main` must only change through a merged PR that Jeff approved. Repository rulesets and protected
branches may need a paid plan for a private repository (UNVERIFIED; L checks the rulesets API in
W1-02 only to learn whether they are available at no cost). Q3 is DECIDED (2026-10-18): no paid
plan. Every credential on the box acts under Jeff's account, so GitHub-side approvals cannot
distinguish the author of a PR from its approver.

## Decision

The plan of record is the $0 fallback (plan §1.7). It has four layers:

1. **Preventive, agents.** `.claude/settings.json` deny rules stop agent sessions from pushing
   to `main`, force or `+refspec` pushes, remote deletes, `gh pr merge`, `gh secret`,
   `gh repo edit`, non-GET `gh api` calls and `git tag`. They stop accidents; they are not a
   security boundary and they do not bind L. This list has since been narrowed and widened; the
   Consequences bullets of 2026-12 record each change, and `.claude/settings.json` is the current list.
2. **Preventive, local.** The `no-push-main` pre-push hook in `.pre-commit-config.yaml` refuses
   pushes to `refs/heads/main` and non-fast-forward pushes.
3. **Detective.** `.github/workflows/main-audit.yml` runs on every push to `main` with
   `contents: read, pull-requests: read`. It fails if `github.event.forced` is true, or unless
   the head commit has an associated PR with `merged_at != null`, `merge_commit_sha ==
   github.sha` and base `main`. Association alone is not enough, because a PR head pushed
   straight to `main` is also associated. A second step then requires that GitHub created the
   head commit: `GET /repos/{repo}/commits/{sha}` must show `commit.committer.email ==
   "noreply@github.com"` and `commit.verification.verified == true`. GitHub signs the merge and
   squash commits it creates; a commit made locally cannot carry that signature, and a forged
   committer e-mail is reported as unverified. This covers a fast-forward push of an open PR's
   head to `main`, which GitHub may record as a merge of that PR (review finding S-1). A red
   run emails Jeff's account, which he will not read while away, so L lists the `main-audit`
   runs after every merge and at the start of each day and relays any red run to Jeff at once.
4. **Process.** L squash-merges with the operator credential only after Jeff's relayed Y; the
   merge commit body cites the approval ID. The weekly status puts `git log --first-parent main`
   beside the approval log, and every merge must match a Y.

`ci-ok` in `.github/workflows/ci.yml` is the single gate check. Without rulesets it is not
enforced by GitHub; L does not merge unless it is green.

If rulesets turn out to be available at no cost, L enables them as well (ruleset `main`: no
bypass, block deletions and force pushes, linear history, PR required with 0 approvals,
conversation resolution, required check `ci-ok` up to date; ruleset `prereg-tags` on
`prereg-*`). The fallback stays in place as defence in depth. An upgrade prompt means spend,
so the answer is no.

## Consequences

- Nothing on GitHub stops a push to `main` by a credential with write access; the controls
  above prevent it for agents and detect it afterwards. Recovery is a revert PR plus a
  kill-log entry.
- From Mon 2026-10-19 the Engineer credential loses Workflows write, so later `.github/`
  changes arrive as patch files that L applies after Jeff's Y. This is why `ci.yml` carries
  every job from PR-02 on.
- `main-audit` checks only the head commit of each push. A multi-commit direct push is still
  caught, because its head is not a merge commit.
- Amended 2026-10-21 by D4 (CONTRIBUTING, Roles and merges): delegated merges match an hour
  row and Fable's sign-off, not a Y.
- D4 changed on Jeff's Y A-36 (2026-10-27 14:34 UTC; approved as "Yeah A", 2026-10-21 17:37 UTC):
  until 2026-11-01 (UTC), while GitHub Actions minutes are exhausted, local CI (the operator's box
  script running `ci.yml`'s PR jobs on the PR's exact head sha) counts as green CI for a D4 merge.
  It expires on 2026-11-01; from then only `ci-ok` counts (CONTRIBUTING, Roles and merges).
- D4 passed to the bot lead on Jeff's message of 2026-10-29 23:19 UTC ("3. They do pass to you",
  `H-20261029-jeff-01`): from then the bot lead holds the D4 role in place of Elon, and merge
  messages say "delegated merge per D4 (lead+Fable)" (CONTRIBUTING, Roles and merges).
- Light review on Jeff's Y A-37 (2026-10-31): a PR whose every change is an hour row added or
  corrected in a week not yet rolled up may merge on the bot lead's sign-off and green `ci-ok`, without Fable; Fable checks every hour row in the
  weekly roll-up PR. Its merge message says "delegated merge per D4 (lead)" and matches the
  bot-lead hour row alone (CONTRIBUTING). Delegated merges with Fable still match an hour row and
  Fable's sign-off.
- Layer 1 narrowed twice in 2026-12 (UTC). On Jeff's Y A-103 (#219, 2026-12-01 04:32 UTC, `H-20261201-jeff-05`) the denies on
  remote deletes and `git tag` were removed, so the bot lead can delete merged branches and use
  tags; main pushes and force pushes stay denied. On Jeff's Y A-104 (2026-12-01 05:01 UTC, `H-20261201-jeff-06`) the blanket
  `gh pr merge` deny was replaced by denies on `gh pr merge` with `--admin` or `--auto` and on
  `gh alias`, so the bot lead can make D4 merges from the Mac with `--match-head-commit`
  pinned to the signed head (CONTRIBUTING, Roles and merges). Other agent sessions still never
  merge; that now rests on CONTRIBUTING and their briefs, not on a deny rule. The same change
  denies `gh api -i...`, which closes bundled short-flag forms such as `-iXDELETE` (Fable,
  #220 m-1); it also blocks `gh api -i` reads, which no tool here uses. The #220 deny rules
  block every field-flag form, so a read that passes its query with `-f` or `-F` is blocked
  too (Fable, #220 m-2).
- Repository settings, 2026-12-01 (about 13:01 UTC; Jeff, by hand, checked with `gh repo view`): squash
  merging only (merge commits and rebase merging are off), and GitHub deletes a PR's head branch
  when it merges. A merge can then only squash, whatever flags a command carries, which closes the
  bundled short-flag forms (such as `-dm`) that no deny glob can match. Merged branches need no
  delete push. The #223 minors (m-3, m-4) added denies on `XDG_DATA_HOME`, `GH_HOST`, a `-R` or
  `--repo` flag written after a space anywhere in a `gh pr` command, and the GitHub host name
  followed by a slash anywhere in a `gh pr` command (Fable, #230 m-4), message text included
  (Fable, #228 m-5). A bundled short form that carries the repository flag (such as `-sR`) is not
  matched, and the repository setting does not reach another repository, so that form stays open.
  As for `gh pr merge` itself, the rule that no session but the bot lead uses it rests on
  `CONTRIBUTING.md` and the briefs (Fable, #228 m-3).

## Tools pinned with this PR

Licences read from each repository's `LICENSE` file at the pinned tag on 2026-10-18.

| Tool | Version | Licence | Use |
|---|---|---|---|
| actionlint | 1.7.12 | MIT | `workflow-lint` |
| zizmor | 1.31.1 (PyPI, via `uv.lock`) | MIT | `workflow-lint` |
| gitleaks | 8.30.1 | MIT | `secrets` |
| osv-scanner | 2.7.0 | Apache-2.0 | `audit.yml` |

## Open points

- UNVERIFIED: whether rulesets are available at no cost on this account (W1-02).
- UNVERIFIED: whether `hashFiles` works in a job-level `if:`; it is used only at step level.
- UNVERIFIED: the fast-forward-push scenario. If an open PR's head is pushed straight to
  `main`, GitHub may mark the PR as merged with `merge_commit_sha` equal to that head, which
  would satisfy the merged-PR step alone. Whether the GitHub-created step then fails as
  intended (committer is the pusher's, signature absent or not GitHub's) has not been run.
  L tests it on GitHub after push and records the result here.

## Hours

Estimate 30 · actual pending.
