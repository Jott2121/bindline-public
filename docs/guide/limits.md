# Limits

These are the stated limits. Each has its source. None is new here. `WRITEUP.md` has the full account, and "Known limits" there is the red-team ledger's list.

## What the gate does not do

- **It does not check the measurement behind a card.** A live LAB or FIELD card of the claim's task class clears the evidence block (G-02) whatever its measured values are. The gate never compares a card's measured effect with the size of the claim it supports, so sizing a claim against its card is the reviewer's job. Source: `WRITEUP.md`, Tool card, "What it does not check"; [concepts.md](concepts.md), "What the gate does not check".
- **It does not authenticate a signature.** A signature is recorded, not authenticated. Its signer and role are whatever the card says. Source: `WRITEUP.md`, same entry.
- **It is not a layoff calculator, and it decides nothing about a person or a vacancy.** It reads aggregate cells only, with a closed set of columns and none for a person. Source: `WRITEUP.md`, Tool card, "Out of scope".
- **It gives no legal assurance.** Nothing here says a law or regulation is met or covered. Source: `WRITEUP.md`, Tool card, "Not legal advice".
- **It cannot tell a wrongly supported claim from a correct one.** A claim shown as supported by mistake can drive a workforce decision, and a person may be named in a cell code. Humans own the decision. Source: `WRITEUP.md`, Tool card, "Ethical considerations".

## Limits a plan's author can use

- **The as-of date is chosen by the caller (R-9).** Moving `--as-of` earlier removes an expired-card block. The gate cannot tell a true date from a chosen one. Source: `WRITEUP.md`, Known limits.
- **Baseline and headcount are the author's own figures.** A claim is held to its cell's baseline and, in FTE, its headcount, so the author can raise them to pass. Source: `WRITEUP.md`, Known limits; [concepts.md](concepts.md), "What the gate does not check".
- **Cell codes can name a person (R-11).** A cell coded `J.Smith` is accepted. The closed columns keep identity out, and the gate does not detect it. Source: `WRITEUP.md`, Known limits.
- **It catches only crude placeholder hashes (V-17).** A made-up hash that looks random passes on a card that is not synthetic. Source: `WRITEUP.md`, Known limits.
- **A second role can be declared for the same people.** A claim's owner can then sign its own evidence. Source: `WRITEUP.md`, Known limits.
- **The override rules were not probed.** The first red-team pass read them and did not exercise them. Source: `WRITEUP.md`, Known limits.

## Sizing through a shock is outside the plan

Sizing uses the additive baseline. Sizing through a shock is outside the plan, since the transient test failed (ADR-0024). Source: `README.md`, "Why sizing uses the additive baseline"; `WRITEUP.md`, "What the product is now".

## T1 and T3 failed

What failed, with the lines of `RESULTS.md` (line numbers are the file's own):

- **T3(1), line 8.** 118 of 192 scored configurations were within both tolerances. A pass needed 173. The validated region is empty for both service classes.
- **T3(2), line 9.** 6 of 12 scoring pools were covered. A pass needed 11.
- **T1, line 10.** On real open-source data, the capacity model's error minus the additive baseline's was +0.332 merges [-0.051, +1.023] for PRs merged in a month, and +12.21 h [+1.16, +28.23] for the median time to merge. A pass needed both below 0 with both upper bounds below 0.

What this means, as `README.md` and `WRITEUP.md` state it:

- The capacity model did not beat the additive baseline, so sizing uses the baseline. The merges interval includes zero. The hours interval does not (`RESULTS.md`, line 10).
- Neither the quickstart rules nor `templates/rules/` carry a queue check. The queue checks G-04 and G-08 stay in the code as optional rules. Their reasons do not say the model failed, so `WRITEUP.md` says it, in "What the product is now".
- The product is the gate first (A-0006, ADR-0035).

T2, T5, T6(ii) and T7 were cancelled by amendment A-0006. That is neither a pass nor a fail (`RESULTS.md`, lines 11 to 14).

**T2 was cancelled after H1 failed (R-10).** H1, the first of T2's three hosted-CLI checks (the CLI adds no text beyond framing), failed as written: the CLI added text the caller did not write. `RESULTS.md` and A-0006 do not say that H1 failed; ADR-0034 records it. Source: `WRITEUP.md`, Known limits, line 60.

## The passing checks are checks, not evidence

T3(0), T4 and T6(i) are checks, not evidence. T4 checks that the quickstart runs fast and reproduces. T6(i) checks the project's own code against its own planted defects. Neither shows the gate works on real plans. Defect classes outside T6(i)'s eight, such as red-team R-1 and R-2, were not tested. Source: `WRITEUP.md`, "What was tested and what happened"; `RESULTS.md`, lines 15 and 16.

## The sample and quickstart data are synthetic

- Every committed card is synthetic, including the four in the quickstart (ADR-0034). No measured LAB or FIELD-OSS card exists. Source: `WRITEUP.md`, Cards.
- A synthetic card still clears the evidence block (G-02). The output labels such a claim "Supported only by synthetic cards". Only the check G-12 blocks or flags it, and the quickstart's rules do not carry G-12. Source: `WRITEUP.md`, Cards; [concepts.md](concepts.md), "Evidence grades".
- The sample plans in `examples/sample` are made by a program from a seed. No real organization, person or measurement is in them. Source: `examples/sample/DATA_CARD.md`, "Synthetic only".
- The quickstart's eight claims are synthetic, so its result says nothing about any real plan. Source: [quickstart.md](quickstart.md); `WRITEUP.md`, line 38.
- **Synthetic cards place pools.** This matters only for the queue checks G-04 and G-08, which neither the quickstart rules nor `templates/rules/` carry. Source: `WRITEUP.md`, Known limits, line 65.

## Nothing here has been piloted

Adoption is a proposal, not evidence. Nothing has been piloted. Source: `WRITEUP.md`, "How an organization would adopt it".

## Platforms

Windows is not checked. A Windows check needs a workflow change, which needs the project owner's approval, so stage 16 exits with Windows unchecked. Source: ADR-0038, item 4. Linux runs from a clone in CI and in T4, and the wheel check passes there, possibly with its `--deps-online` fallback. The fully offline wheel install is confirmed on macOS only, and the Docker image is verified on arm64 only, in Colima on macOS; no amd64 image has been built ([install.md](install.md)).
