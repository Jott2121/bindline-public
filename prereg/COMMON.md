# COMMON: conventions and rules for T1–T7

- **ID:** COMMON · **Version:** v1 · **Status:** FROZEN v1
- **Applies to:** every pre-registered test and check, T1–T7, of the project.
- **Precedence:** where a protocol and this file disagree, the protocol's own text governs that test; this file governs everything a protocol leaves unsaid.
- **PROPOSAL:** a value marked PROPOSAL is a free parameter that Jeff has not yet signed. At the freeze every PROPOSAL carries his signed value, and the marker is kept so the record shows which values were choices.

## 1. Time and units

- All instants are UTC and written ISO 8601 with `Z`, for example `2026-10-22T18:00:00Z`.
- A **month** is a calendar month in UTC. "Month m" means the interval from 00:00:00Z on its first day up to, not including, 00:00:00Z on the first day of the next month.
- Durations are reported in hours, to two decimal places, unless a protocol says otherwise.
- **"In the kill-log"**, said of a hash, means quoted in an ADR merged to `main`.

## 2. Randomness, resampling and software

- **Seeds.** Every random step takes an explicit integer seed, written in the protocol before its scored run and recorded in the run's receipt. A protocol that needs a seed and does not state one uses `20261022` (PROPOSAL). No seed is chosen, changed or re-drawn after any outcome of that test is seen.
- **Generator and percentiles.** Every seeded random step uses `numpy.random.default_rng(<seed>)`, one generator per analysis, drawing in the order the protocol states. A bootstrap resample of n units draws its indices as `rng.integers(0, n, size=n)`. Percentiles, including the bounds of percentile intervals, use numpy's `linear` method.
- **Bootstrap defaults.** 10,000 resamples; percentile 95% confidence interval (the 2.5th and 97.5th percentiles of the resampled statistic). A protocol that clusters its bootstrap names the cluster unit (for example, the repository in T1).
- **Software pin.** Software is not frozen by this file. Each scored run's receipt records the SHA-256 of `uv.lock` and the full commit SHA of the repository at run time, and a scored run refuses to start if `uv lock --check` fails.
- **Runner guard.** Every scored-run entry point first checks, and refuses with exit 3 unless all hold:
  - every file listed in the newest `prereg-*` manifest that lists its protocol hashes at HEAD to its manifest line (so COMMON, ADR-0009 and the vocabulary file count, not only the protocol);
  - the whole working tree is clean (`git status --porcelain` prints nothing);
  - `uv lock --check` passes;
  - every amendment touching the test is in the newest tag's manifest.

  A run that did not pass the guard is void (§5). `prereg/README.md` gives the commands.

## 3. Tests, checks and reporting

- A **test** puts a research claim at risk: T1, T2, T3(1), T3(2), T5 and T6(ii).
- A **check** verifies that the machinery is configured or calibrated as intended and is not evidence for any claim: T3(0) (simulator configuration), T4 (reproducibility and runtime), T6(i) (gate acceptance) and T7 (calibration of the synthetic generator).
- **Publish pass or fail.** Every test and check gets one line in `RESULTS.md`, whatever the outcome: its ID, the frozen tag it ran under, the outcome (pass, fail, not evaluable, cancelled or void) and, where it applies, the label "underpowered", the primary numbers with their intervals, and the receipt that produced them.
- An **underpowered** pass or fail is published with that label and counts as run; it is not re-run with more data unless the protocol pre-declares how.
- Results are reported on the project's synthetic or public data only; no employer data is used anywhere in T1–T7.

## 4. Version-unknown rule

A card whose performer has `version_status == "unknown"` has an effective grade of PRIOR, whatever grade it declares. Hosted performers can change without notice, so a measurement whose performer version cannot be named cannot support more than a prior. For a FIELD-OSS card, the performer is the dataset's agent population and its version is the dataset pin's 40-hex revision; that counts as version-known, and such a card supports shape claims only. The rule is ADR-0009, which is listed in the same manifest as this file; changing either is an amendment (§6).

## 5. Void conditions

A scored result is **void**, and is published as void with its reason, if any of these holds:

1. its protocol was not frozen when the run started, or the run did not pass the runner guard;
2. an input's hash differs from its pinned manifest (for example `data-manifests/aidev.json`);
3. a sealed outcome was read before the protocol's unsealing condition was met (for T1: any post-window quantity of a holdout repository, other than its count of agent PRs opened, before T1's unsealing record exists);
4. the software-pin check of §2 failed or was skipped, or the working tree was not clean;
5. the analysis departed from the frozen protocol in a way its "Allowed deviations" section does not cover, and the departure was not made by an amendment before the run.

A void from item 2 (an input hash mismatch), or from a fault that a protocol names as fixable, is fixed and re-run under the same tag, with the fault and the fix in the receipt. A void from items 1, 3, 4 or 5 counts as a **fail** for K2, K3 and K9 and is not re-run as a primary result; a re-run by amendment is reported as secondary. A **cancelled** test (K1) is neither pass nor fail: K2 and K9 cannot fire on it, and no FIELD-OSS grade is issued.

## 6. Amendments

- Frozen files are never edited. The CI `prereg` job fails if any file listed under any `prereg-*` tag differs at HEAD from its line under the newest tag that lists it.
- An amendment is a new file `prereg/amendments/A-NNNN-<slug>.md` that states:
  - the date (UTC) and a line `Tests affected: <IDs>`; an amendment without that line counts as touching every test;
  - the exact rule before and after, and the reason;
  - **data seen before amending:** "none", or a list of what was seen, with file hashes;
  - the proposer, the refute-first review (required before any scored run of an affected test), and Jeff's approval, given as a HIGH-STAKES Y that quotes its request ID.
- It also gets a row in `prereg/AMENDMENTS.md`, a line appended to `prereg/MANIFEST.sha256` (the existing lines stay as they are), and a new signed tag `prereg-v1-aN`.
- **Before** a test's scored run, an amended rule is the primary rule. **After** it, the original rule stays primary, and the amended analysis is reported as secondary, labelled "decided after seeing results".
- **T1's data rules cut off earlier.** For T1, a rule under Data (sources, step 0, windows, eligibility, attribution, reviewers, the split) can be amended as the primary rule only before the split is drawn, which the split ADR records with the eligible list's hash. After the split, an amendment to such a rule is reported as secondary, as if it had been made after the scored run. Rules under Analysis keep the scored-run cut-off.
- A conditional branch that a protocol declares in advance (T2's two-size branch, T3's compute branch, K10) is an execution of that protocol, not an amendment.
- The split salt of T1 is the commit that the tag named exactly `prereg-v1` points to; no amendment or later tag changes it.

## 7. Kill-rule map

The kill rules are the roadmap's; this table records which results trigger them, so a result cannot be read without its consequence.

| Rule | Trigger | Consequence | Fed by |
|---|---|---|---|
| K1 | End of week 2: fewer than 100 usable repositories after attribution and the licence filter (T1's n: eligible repositories before the split) | T1 runs if n ≥ 30, labelled underpowered below 100; below 30 T1 is cancelled and no FIELD-OSS grade is issued. Work continues | T1 funnel |
| K2 | T1 **and** T2 fail | Pivot: stop the worked example after the gate core; ship the gate, the cards and two published nulls | T1, T2 |
| K3 | T1 fails alone | Continue; the additive baseline becomes the default sizing; the gate's queue-region check drops to FLAG | T1 |
| K4 | T3(1) fails | Continue on a narrower validated region | T3(1) |
| K5 | T6(i) fails twice on fresh seeds | Stop all non-gate work until it passes; if still failing at the end of week 9, the demo is the spine plus the gate's failure report | T6(i) |
| K6 | End of week 4: Musts more than 20% over estimate | Drop all Shoulds; apply the roadmap's drop order | hour log |
| K6a | End of week 6: the research spine more than 15% over | Before more M8 work, M9 drops to S only (T5(b) then reported as not run) | hour log |
| K6′ | End of week 9: more than 30% over | Worked example S only; M13 shrinks to the README and one demo | hour log |
| K7 | Both name candidates fail the week-2 hand checks | A descriptive private repository name; nothing public until a name clears; not a build stop | name checks |
| K8 | Only if S1 runs: both readers see a "layoff calculator" | Rewrite the report framing before anything is public | S1 |
| K9 | T5(a) or T5(b) fails **and** T1 fails | Retire the queue framing publicly; the project becomes an evidence-and-reconciliation gate on additive plans | T1, T5 |
| K10 | The week-2 local-model smoke test fails, as T2 defines failure | Redesign T2, or rewrite K2, by amendment before week 5 | smoke test |
