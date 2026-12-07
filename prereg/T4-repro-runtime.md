# T4: reproducibility and runtime of the demo

- **ID:** T4 · **Version:** v1 · **Status:** FROZEN v1 · **Kind:** check (COMMON §3), not evidence for any claim.
- **Scheduled:** week 12 (the M-preset timing is first logged in week 9) · **Conventions:** `prereg/COMMON.md` applies throughout.

## Hypothesis

No hypothesis: T4 is an engineering check. It verifies two things about the demo of the S and M presets:
- it runs within its time budget on a reference machine anyone can use;
- every output is byte-identical when it is rerun from the same seed.

## Primary metrics

- **Runtime:** the wall-clock time of one demo run, from the start of the demo command to its exit, for each of the S demo with the gate and the M demo with the gate.
- **Reproducibility:** for each demo, whether the SHA-256 of every output file matches across the reruns in Data.

## Threshold

- **Pass:** all of these hold.
  - The median runtime of the S demo with the gate is below 10 s.
  - The median runtime of the M demo with the gate is below 2 min.
  - Every output file has the same SHA-256 in every rerun of the same demo.
  - Every required file (Data) exists after every run.
  - The bot box's output hashes equal the runner's (Analysis).
- **Fail:** anything else.

## Data

There is no external data. The inputs are the S and M presets, generated from the demo's own seed `1001` (PROPOSAL), at the commit under test. Seed 1001 is below 5000, so using it during development breaks no scored-seed reservation.

- **Scope of the timed command (fixed here):**
  - It starts in an installed clone with no generated preset, no cache and no output directory present.
  - It generates the preset from the seed and runs the gate with the as-of instant given on the command line.
  - It writes the report and the receipt.
  - A run that reads anything produced by an earlier run is not a T4 run.
- **Commands.** The two demo commands, one for S and one for M, each with the gate, are named in `README.md` and committed before T4's first logged run in week 9. T4 runs exactly those commands. Their text may change later as a recorded change; a change to their scope is an amendment (COMMON §6).
- **Arguments.** The demo takes `--as-of <UTC instant>` and `--out <directory>`. The README command pins the as-of instant. The report's attestation date is that instant, never the wall clock.
- **Reference machine:** a GitHub-hosted `ubuntu-24.04` runner, through a manually triggered CI job. The runner image version is recorded.
- **Clones:** two fresh clones of the same commit, in two different directories on the same runner. Each clone's environment is installed with `uv sync --locked` before any timing; installing is not timed.
- **Runner guard.** The T4 CI job, and the script that runs the demo on the bot's box, call the runner guard (COMMON §2) before their first run; the demo command itself does not.
- **Outputs:**
  - Each run names a `--out` directory that does not yet exist; the command creates it.
  - **Required files.** These must exist after every run: `blocked_claims.csv`, `blocked_claims.html` and the run receipt, and for the worked-example demo also the Bridge table and the Register. A run missing any of them fails. If M8 or M10 names a file differently, the change is an amendment, made before week 9.
  - Every file under the output directory enters the hash comparison; no file or field is excluded.
  - Making an output canonical (stripping a time, sorting rows) is a code change, recorded with its commit.

## Analysis

- **Runtime:** in the first clone, each demo runs 5 times in a row. All 5 runs count: there are no warm-up runs, so the first run's cold start is included. The median is the third-smallest time.
- **Reproducibility on the runner:** each demo also runs once in the second clone. A demo passes if every output file of all 6 runs (5 in the first clone, 1 in the second) has the same SHA-256, and the set of output file names is the same.
- **Reproducibility across machines:** the bot's box runs each demo once, from a fresh clone at the same commit, with the same command and as-of instant. Its output hashes must equal the runner's; this is decisive. Its times are reported and are not decisive.
- **Seed and software:** the seed is fixed under Data. The software pin and the runner guard are COMMON §2's.

## Kill rule and consequence

- **Fail →** the actual numbers are published.
- Nondeterminism is fixed before the demo is published in week 12. An over-budget runtime is either fixed, or published as over budget beside the target.

## Void conditions

Besides COMMON §5, a T4 result is void if any of these holds:
- the runner image was not `ubuntu-24.04`;
- the two clones were at different commits;
- the commands differed from the committed ones;
- the bot's box ran at a different commit.

## Allowed deviations

- **Reruns.** T4 is a check: after a fail, the cause may be fixed and T4 rerun on a new commit. Each rerun follows a recorded change to the code or the environment; a rerun on an unchanged commit is not a new T4 run. Every run, failed or passed, is reported with its commit.
- If GitHub retires the `ubuntu-24.04` image before week 12, the nearest later Ubuntu LTS image is used and named in the receipt.
- Nothing else may change without an amendment (COMMON §6).

## Roles and blinding

- **Author:** the build lead (Opus). **Refute-first review:** Fable, before the freeze. **Sign-off:** Jeff signs every PROPOSAL by a relayed Y that quotes its request ID.
- No blinding is needed: T4 measures the software, not a claim.

## Reporting

One `RESULTS.md` line per run of T4, published pass or fail. It gives:
- the commit and the runner image;
- each of the 5 runtimes per demo and their median, and the bot box's times;
- the list of output files per demo;
- for each demo, whether all output hashes matched, with a list of any files that differed;
- the tag and the receipt.
