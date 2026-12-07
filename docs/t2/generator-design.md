# T2 task-family generators: design for flags T2G-F1 to T2G-F9

- **Status:** Proposed (design only). Branch `eng/W3-t2-design` from `13ef05f`, PR-25b, 2026-10-27 UTC, on Jeff's "Y T2 design" (`H-20261027-jeff-01`). Revised once for Fable's review of PR #50 (B-1 to B-4, m-1 to m-8).
- **Author:** L (Opus), who is a model of the hosted family under test (T2 line 135). The controls are the hashes T2 lines 37, 56 and 88 put in the kill-log before the first scored call, and the published development-set outcomes.
- **Scope:** this file only. No generator is written, no item of either family is drawn at any seed, and no scored item exists. Frozen files are unchanged. Line numbers are those of `prereg/T2-common-mode.md` at `prereg-v1`. A-0002 changes only their week wording.
- **Inputs:** the flags (`docs/killlog/status-wk01.md`, T2G section), PR-25's `tools/t2/items.py` and `tools/t2/adjudicate.py`, T2, COMMON §2 and `vocab/task_class.yaml`.

## How each decision is classed

- **(a) build detail:** T2 and COMMON say nothing on the point, no frozen sentence is contradicted, and the choice is fixed before the scored run. The generator is fixed by the listing's hash (line 37). The adjudicators and test runner are fixed by their hashes (line 88). The prompt template (`system.txt` and `render.py`) is fixed by its hashes, quoted with the adjudicators' (T2G-F7); line 56's pinned list does not cover it. Model settings are fixed in the pinned list (line 56) and in the pre-run ADR.
- **(b) needs amendment, Jeff:** the choice changes or adds to a rule that T2 or COMMON states (COMMON §5 item 5, §6).
- A **reading** is an (a) choice where a frozen sentence allows more than one honest interpretation. Readings are listed at the end for Fable's review of this PR. T2's own refute-first review (line 134) was before the freeze.

**Result: every chosen design below is (a). No item needs an amendment.** This holds with Fable's reading of time-outs (R5): a time-out is its own outcome with e = 1, not an unparseable answer. Jeff may instead keep the first draft's R5, time-out as unparseable; in Fable's view that needs an amendment before T2's scored run (REVIEW-50 N-1). The section for each flag names the alternatives that would have been (b).

| Flag | Open question | Chosen design (section) | Class |
|---|---|---|---|
| T2G-F1 | `recon.faulted` record schema, set size, relation, fault kinds | Synthetic ledger rows; B is A reordered with one fault from six kinds | (a) |
| T2G-F2 | Form of each family's reference | `"<kind> <id>"`; a one-test module built from a witness input | (a) |
| T2G-F3 | `testgen.mutant` language, source, operators, mutant visibility, equivalent mutants | Python 3.12; the project's own synthetic templates; five token operators; mutant hidden; equivalent mutants rejected inside the draw, with a bounded loop | (a), readings R3, R9 |
| T2G-F4 | Bytes, item IDs, listing format | Canonical ASCII JSON; IDs kept out of the bytes; CSV listing of hashes | (a), reading R1 |
| T2G-F5 | Scored items identical to each other; line 38's order | Keep both and report the count; replace in position order | (a), reading R2 |
| T2G-F6 | Scored draw: who runs it, where, and under the guard? | A guarded entry point; Elon runs it on the box; it writes hashes only | (a) |
| T2G-F7 | Answer format, template owner, empty answers, time-outs | One system prompt; strict per-family formats and a testgen answer contract; empty is unparseable; a time-out is its own e = 1 outcome | (a), readings R4, R5, R7 |
| T2G-F8 | Test runner, isolation, limits, what "fail on the mutant" means | Own stdlib runner under `bwrap` with no network and a fixed hash seed; CPU and wall limits | (a), readings R6, R8 |
| T2G-F9 | numpy placement | numpy stays in the dev group; the T2 code stays under `tools/`; no ADR | (a) |

## T2G-F1: `recon.faulted` items

- **Records.** Each record is one CSV row `id,date,account,amount`:
  - `id`: `R` followed by 4 digits, distinct within the item, drawn from 1000 to 9999;
  - `date`: an ISO date in one synthetic month, 2026-01-01 to 2026-01-31;
  - `account`: one of eight fixed synthetic names (`cash`, `sales`, `rent`, `fees`, `payroll`, `supplies`, `travel`, `interest`);
  - `amount`: integer cents from 100 to 999999, shown as `1234.56`.
  - No float appears anywhere, so the bytes do not depend on float formatting.
- **Two sets.** Set A, the source, has n records, with n drawn from 12 to 24. That keeps one prompt near 1.5k tokens for the CPU-bound local models. Set B, the copy, is A in a drawn order with exactly one fault planted. Records are matched by `id`. Apart from the fault, B equals A up to row order.
- **Fault kinds.** Six, drawn uniformly. Each names exactly one record:
  - `missing`: a record of A is absent from B.
  - `extra`: B has a record whose `id` is not in A.
  - `duplicate`: a record of A appears twice in B, identical both times.
  - `amount`: one record's amount differs in B, by two adjacent unequal digits swapped or one digit changed.
  - `date`: one record's date moves 1 to 3 days within the month.
  - `account`: one record's account changes to another name on the list.
- **Draw order inside an item:** n, the ids, each row's fields in row order, B's order (Fisher–Yates on `rng.integers`), the kind, the target record, then the fault's parameters. The code documents this order.
- **Difficulty.** The n range and how subtle each fault is are set before the development set is drawn. Like the template, they may change only on development-set evidence (line 73) before the scored draw. Any change redraws the development set at its seed with the changed generator, so line 38 compares outputs of one generator. This same-seed redraw is tuning under line 73; COMMON §2 bars only a change of seed.
  - The author tunes difficulty on development outcomes (line 135). So every generator version's development items and per-model development outcomes are committed, not only the final ones, and line 135's control covers the tuning.
- **Would be (b):** asking for a full reconciliation as the answer instead of the fault's name. Line 86 scores the named fault only.

## T2G-F2: references

- **`recon.faulted`.** The reference is the ASCII string `"<kind> <id>"`, for example `amount R4821`. For `extra` the id is the new record's. Line 86's "exactly" is string equality with the parsed answer, which is normalized only as T2G-F7 states.
  - Line 61's check: an independent reconciler in the adjudicator matches A and B by `id` and must find exactly one difference, and that difference must equal the reference. If it does not, the item is removed and listed by ID.
- **`testgen.mutant`.** The reference is a test module with one function, `test_reference`, which does `from subject import <name>` and asserts `<name>(<witness>) == <original's output>`. It keeps the answer contract of T2G-F7. The witness is defined under T2G-F3. Line 61's check runs it through the T2G-F8 runner, where it must pass on the original and fail on the mutant.
- Both references are part of the item bytes. They are never rendered into a prompt.

## T2G-F3: `testgen.mutant` items

- **Language:** Python 3.12, the repository's pinned minor version (ADR-0007), stdlib only.
- **Function source: synthetic.** About twelve function templates are written for this project in `tools/t2/` under the repository's Apache-2.0 licence, with no third-party or benchmark code. Public corpora were rejected for two reasons: their licences would have to be tracked, and the models may have trained on them.
  - Each template is one pure function of ints, strings or lists, 8 to 25 lines long, with no imports, I/O or randomness. Its loops are `for` loops over finite iterables, so no mutant can loop forever.
  - The draw sets the function and parameter names (from fixed word lists), the integer constants (within ranges) and one of two or three body variants.
  - With about twelve templates, template-level difficulty drives φ for every pair (declared limitation 3). The report therefore also gives per-template error rates per model, descriptive only.
- **Mutation operators.** Each one replaces a token at one marked site in the template text. Edits are made on the text, not with `ast.unparse`, so the bytes do not depend on Python's unparser.
  - ROR: `<`↔`<=`, `>`↔`>=`, `==`↔`!=`.
  - AOR: `+`↔`-`.
  - CRP: an integer constant k becomes k+1 or k−1.
  - LCR: `and`↔`or`.
  - NEG: inserts or removes `not` in a condition.
  - The draw takes the template, then its parameters, then one site uniformly among that template's sites, then the operator's variant.
- **Equivalent mutants are rejected inside the draw.** The generator runs the original and the mutant, its own synthetic code, on a probe list: the template's boundary probes built from the drawn constants, then 50 inputs drawn for that attempt. The first input on which the original returns and the mutant returns a different value or raises is the witness. With no witness, the mutation is discarded and the next site, operator and 50 inputs are drawn from the same generator, still within the one item. Every mutant can therefore be killed, and the T2G-F2 reference kills it by construction.
  - The loop is bounded (reading R9): after 32 discards in one item the draw stops with an error that names only the family and the position, never the template (n-1). A template with no killable site is a generator bug, fixed on the development set before any draw at the scored seed. The draw never skips the position silently.
- **The mutant is not shown (reading R3).** The prompt shows the original function, its name, the five operator kinds and the answer contract (T2G-F7). It says that a copy, `subject.py`, has one planted change of one of those kinds at one place, and that the tests must pass on the given function. Line 7 says the function is given; it does not say the mutant is. Showing the mutant would make the task close to trivial, and constant error vectors would push T2 toward "not evaluable" (lines 27-29, 89).

## T2G-F4: item bytes, item IDs, listing

- **Bytes.** An item is a JSON object. Its generator output bytes (line 38) are `json.dumps(item, sort_keys=True, separators=(",", ":"), ensure_ascii=True).encode("ascii")`, with no trailing newline.
  - recon fields: `family`, `set_a`, `set_b`, `kind`, `reference`.
  - testgen fields: `family`, `template`, `name`, `original`, `mutant`, `site`, `operator`, `witness`, `reference_tests`.
  - Values are ints, strings and lists only.
- **IDs are kept out of the bytes.** Otherwise no development item could ever be byte-identical to a scored item, and line 38 would be empty. The ID is `<family>:<set>:<position>`, for example `testgen.mutant:scored:117`, with `set` either `dev` or `scored` and `position` a 3-digit number from 000.
- **Listing (reading R1).** `data-manifests/t2/scored-items.csv`, and `dev-items.csv` in the same format. It is UTF-8 with LF line endings and a final newline. The header is `item_id,draw,sha256,replaced_draws`, with one row per item, `recon.faulted` first, in position order.
  - `sha256` is the hex digest of the item bytes.
  - `replaced_draws` holds the draw numbers that line 38 replaced at that position, separated by spaces, and is usually empty. This is line 38's report.
  - The listing's own SHA-256 is the line 37 hash.
  - The scored listing holds no item bytes, so committing it does not show items to the author (line 39). The development items are committed in full in `data-manifests/t2/dev-items.jsonl`, one item's bytes per line, for every generator version (T2G-F1, Difficulty).

## T2G-F5: duplicates

- **Two scored items with identical bytes are both kept** (reading R2), as `replace_dev_duplicates` already does. Line 37 draws 200 items from the stream, and line 38 replaces only those identical to a development item. The count is printed by the draw and quoted in the pre-run ADR. With ids, constants and names drawn, either item space is far larger than 210 draws, so the expected count is near 0.
- **Line 38's order, as built:** positions are taken in order, each replaced by the next unused draw, and a replacement that is itself a development item is replaced again.
- **Would be (b):** dropping or replacing scored-to-scored duplicates. That would be a selection rule T2 does not state.

## T2G-F6: drawing the scored set

- **Entry point.** A future `tools/t2/draw.py scored` is treated as a scored-run entry point. Its first call is `bindline.prereg.guard.require_frozen("T2")`, which exits 3 on failure (COMMON §2).
  - It draws both families at `20261105` with one generator per family (line 37) and compares each scored item against the union of every generator version's committed development items for line 38 (n-2).
  - It writes only the scored listing and prints only the listing's SHA-256 and the replacement count. No item bytes reach the disk or the terminal.
  - That PR moves the scored-seed refusal in `draws` behind the guard. It does not delete the refusal.
- **The scored-run harness** is guarded too. It regenerates the items in memory and checks each item's SHA-256 against the committed listing. Any mismatch stops it before the first call.
  - The generators draw only through `rng.integers`. NEP 19 promises no stream stability for any `Generator` method, `integers` included, so the controls are the `uv.lock` pin, whose SHA-256 the receipt records (COMMON §2), and this per-item hash check.
- **No item content on error paths (line 39).** No error path in the draw or the harness prints item content; an exception is reported by its type only. A hash mismatch is reported by item ID and the two digests, and is diagnosed without anyone reading item bytes.
- **Who and where.** Elon runs the draw on this box from a clean clone of the merge commit, and opens the listing PR. An Opus session does not run it (lines 39 and 135). The items are synthetic, so the draw reads no data root. Jeff's merge Y on the pre-run ADR records the listing hash, the adjudicator and runner hashes, the template hashes and the pinned list (lines 37, 56, 88). Where the model calls run is decided with the pins at the smoke test (stage 4, Jeff).
- **Precondition.** The guard needs every amendment touching T2 in the newest tag's manifest (`guard.py`, `_untagged_amendment`). The annotated tags `prereg-v1`, `prereg-v1-a1` and `prereg-v1-a2` are signed and pushed (roadmap lines 19-20); A-0002, the one amendment touching T2, is in `prereg-v1-a2`'s manifest. `prereg-v1-a3` does not exist yet, but A-0003 affects T1 only, so it does not hold back T2's guard. `prereg/AMENDMENTS.md` lines 7-8 still call a1 and a2 unsigned; that index is stale, and correcting it is Jeff's (REVIEW-50 m-9, N-3).

## T2G-F7: answer format and template

- **Owner and form.** L writes one system prompt, `tools/t2/prompt/system.txt`, which is the same for both families and all five models (line 79). It has no slots and states both answer formats, including the testgen answer contract below. The item goes in the user message, rendered by a committed `tools/t2/render.py` that never renders the reference or the mutant.
  - The prompt is changed only on development items (line 73, void 2).
  - The SHA-256 of `system.txt` and of `render.py` are quoted with the adjudicators' hashes, which is one control beyond line 88. `render.py` shapes every user message, so its hash goes with the prompt's.
- **recon format.** Exactly one line of the answer matches `^\s*FAULT:\s*(\S+)\s+(R\d{4})\s*$` with ASCII character classes, and its kind, lower-cased, is one of the six. The parsed value `"<kind> <id>"` is compared with the reference. Zero matching lines, two or more, or an unknown kind is unparseable.
- **testgen format.** Exactly one fenced block whose opening line is ` ```python ` from the first column, closed by a line ` ``` `, whose text passes `ast.parse` and keeps the answer contract. Anything else is unparseable.
- **testgen answer contract.** `system.txt` states it, and the development set confirms each model can keep it (line 79):
  - the tests get the function by `from subject import <name>`; `subject.py` is in the working directory;
  - they import only the standard library and `subject`; no pytest or other third-party module is available;
  - each test is a module-level `def test_*()` with no parameters (no fixtures, no parametrize), and fails by raising, for example with `assert`.
- **Static contract check.** Before any run, the adjudicator checks the parsed module with `ast`. Each of the following is unparseable, reason `format`:
  - an `import` or `from … import` anywhere in the module whose top-level name is outside `sys.stdlib_module_names` of the pinned interpreter ∪ {`subject`}, or any relative import;
  - a module-level `test_*` function that takes any parameter;
  - a module-level `async def test_*` (n-6);
  - anything that reads the function's source, file or bytecode: an import of `inspect`, `dis`, `linecache`, `tokenize`, `ast`, `importlib`, `pathlib`, `io`, `codecs`, `mmap`, `marshal`, `runpy`, `zipimport`, `pkgutil`, `site`, `builtins`, `pydoc` or `traceback`; a call of `open`, `compile`, `exec`, `eval`, `__import__`, `globals`, `vars` or `locals` (as names they stay free, so a parameter named `vars` is fine); the names `__file__`, `__builtins__`, `__loader__`, `__spec__` or `__cached__`; or the attributes, or strings, `__code__`, `__file__`, `__spec__`, `__loader__`, `__cached__` or `__globals__`. Tests must call the function and check its results (Jeff, 2026-10-30 00:01 UTC, "Go with your defaults", on Fable's J-1 for #57). This is a partial fence against accidents, as T2G-F8 says of the sandbox;
  - no module-level `def test_*`.
  - The check is static only. What it cannot see, such as an alias of a banned call or a module reached through `sys.modules`, runs in the sandbox and the runner's result stands; it is a partial fence against accidents (T2G-F8).
  - Without this check, a family-correlated habit such as pytest style would be scored wrong, among the primary errors, where line 99's parsing sensitivity cannot see it.
- **Outcomes.** Each (model, item) is recorded as one of:
  - `correct`, `wrong` or `unparseable` (line 85), from the adjudicator;
  - `timeout`, recorded by the harness when the call runs to line 82's time-out while the model is responding (reading R5). There is no answer to adjudicate, and line 64 makes it an error, e = 1, directly.
  - PR-25's `adjudicate.Outcome` has the first three values; the build PR adds `timeout` with e = 1.
- **Thinking off for all five models** (Jeff, 2026-10-30 00:01 UTC, "Go with your defaults"). With thinking on, both local models used the whole 10-minute time-out on a test-seed `recon.faulted` item on the CPU of this build, about 3,200 to 3,500 tokens, without answering; with it off they answered in 4 to 43 s. The local models run with their chat template's `enable_thinking` off, and the CLI without extended thinking. The pinned list records both, and the smoke test checks them. It is a model setting fixed before the scored run (line 56), not a sampling setting.
- **Unparseable has a reason:** `empty` (the answer is empty or whitespace) or `format`.
  - **Empty answers count as unparseable (R4).** Line 85 defines unparseable as "no answer in the committed format", and an empty answer has none.
  - **Time-outs are not unparseable (R5).** A call that times out leaves no answer for line 85 to classify (n-5).
- **Counts and the parsing sensitivity.** Line 69's counts are reported per model as time-outs, and separately unparseable split by reason. Line 99's parsing sensitivity removes only items that some model left unparseable; items with a time-out stay in. Its "more than 10 unparseable" statement counts unparseable answers only.
  - If time-outs counted as unparseable, line 99 would drop every item on which the slowest model timed out. That is a selection on difficulty by one model, the kind F-a53 removed.

## T2G-F8: running the written tests

- **Where.** Adjudication is a separate offline step, after the answers are recorded and hashed into the receipt. It runs on this Linux box whichever machine made the calls. The Mac has no `bwrap`.
- **Isolation.** Each suite run gets a fresh temporary directory holding `subject.py` (the original or the mutant), `answer_tests.py` (the model's block, byte for byte) and the committed runner. The directory is under the system temporary directory, outside the repository and `$BINDLINE_DATA`.
  - It runs under `bwrap --unshare-all --die-with-parent --new-session --clearenv --setenv PYTHONHASHSEED 0`, which means no network and a fixed hash seed.
  - Mounts: `/usr` and the uv-managed interpreter's own directory read-only, never `~`; only the temporary directory is writable.
  - The interpreter is the uv-managed CPython 3.12 run as `python -P -s -S`, the parts of `-I` other than `-E`. `-I` would imply `-E`, which makes Python ignore `PYTHONHASHSEED` and leaves hash randomization on, so set and dict order over strings would vary between runs. `--clearenv` already does `-E`'s job. With `-P`, the runner puts the temporary directory on `sys.path` itself.
  - Limits: `RLIMIT_CPU` 10 s, `RLIMIT_AS` 1 GiB, `RLIMIT_FSIZE` 1 MiB, and a 30 s wall-clock kill of `bwrap`, which ends the pid namespace and every process in it. There is no `RLIMIT_NPROC`: the kernel does not enforce it for root and counts all of a user's processes otherwise, so it was inert or fatal (Fable B-1 on #58); the pid namespace ends every process of a suite with its run. The suite gets no stdin, and only Python 3.12, the pinned minor version, adjudicates. Captured stdout and stderr are each read up to 64 KiB and the rest discarded, since `RLIMIT_FSIZE` does not cover pipes.
  - Probe on this box, 2026-10-27: `/usr/bin/bwrap` is present and `unshare -rn true` succeeds.
  - This guards against accidents (network, writes outside the directory, runaways), not against a hostile model.
- **Runner.** The runner imports `answer_tests`, collects the module-level `def test_*` functions (`ast.FunctionDef` only; the static check uses the same rule, n-6) in source order, calls `random.seed(0)` before each one, and calls each with no arguments. A test passes if it returns without raising. The runner exits 0 and prints `ok <n>` last only if n ≥ 1 and every test passed, unless a test ends or replaces the process itself (not guarded; this is not a hostile-model sandbox). If `answer_tests` cannot be loaded, it prints `fail import: <type>` and exits 1. `<type>` is a built-in exception's name, else `Exception`. The suite's captured output is its own text and is never shown to the author (line 39); only the outcome is recorded.
- **Pass and fail.** A suite **passes** on a subject only with exit 0 and a last line of `ok <n>` within the limits. Anything else **does not pass**: a failed assertion, any exception, an import error, a limit or the wall kill.
  - The answer is correct if the suite passes on the original and does not pass on the mutant (reading R6). "Fail on the planted mutant" is read as "does not pass": at least one test fails or errors, or the run is stopped.
  - The original runs first, then the mutant, each in its own directory. The wall kill on the original is "does not pass", so the answer is wrong. This is the test run's limit, not line 82's call time-out.
- **Deterministic adjudication.** The hash seed and `random` are fixed, but the 30 s wall kill depends on load on the box. So suite runs are serial, and the first complete adjudication is the scored one: its per-answer outcomes are hashed into the receipt. A later re-run is a check, and any difference is reported.
- **Harness faults (reading R8).** The runner prints a fixed first line before it touches the suite; a run without that line is a harness fault, whatever its stderr says, and a run with it never is (Fable B-2 on #58). If `bwrap` or the interpreter cannot start, that is a harness fault in adjudication, not an item exclusion under line 61. No adjudication is complete, so it is fixed and the adjudication run; the recorded answers do not change.
- **Would be (b):** replacing at the draw an item whose reference fails its check. Line 61 removes and lists such items; it does not replace them.

## T2G-F9: numpy

- numpy stays in the dev dependency group, as pyarrow did in #12, and every T2 module stays under `tools/t2/`. ADR-0007's "pydantic v2 as the only runtime dependency" concerns `[project] dependencies`, which are unchanged. So no ADR is needed, and no accepted ADR changes.
- COMMON §2 requires `numpy.random.default_rng`, and the scored run's receipt pins numpy through `uv.lock`.
- If T2 code ever moves into `src/bindline/`, numpy becomes a runtime dependency, and that change needs an ADR superseding ADR-0007's line. It would not need a prereg amendment.

## Readings for Fable's review

Fable's review of PR #50 accepted R1 to R4 and R6, and rejected the first draft's R5. R5 below is Fable's reading, adopted. R7 to R9 were added on that review.

- **R1** (line 37): "the file listing the items" is a listing by ID and SHA-256, without item bytes. That keeps line 39 intact once the file is committed.
- **R2** (line 38): scored items identical to each other are kept, and replacement runs in position order.
- **R3** (line 7): the mutant is planted but not shown.
- **R4** (lines 66, 85): an empty answer is unparseable, reason `empty`.
- **R5** (lines 63-69, 85, 99): a time-out is its own recorded outcome with e = 1 (line 64), counted apart from unparseable answers (line 69). It is not unparseable, so line 99's parsing sensitivity does not remove its item and its "more than 10 unparseable" statement does not count it. The first draft read a time-out as unparseable; keeping that would change what a frozen sensitivity removes and reports, and needs an amendment (Jeff, REVIEW-50 N-1).
- **R6** (line 87): "fail on the planted mutant" means the suite does not pass on the mutant.
- **R7** (line 114): an unparseable smoke-test answer is not "an answer that the adjudicator can score", so it fails K10; a wrong answer passes. If this is contested, it is Jeff's call (REVIEW-50 N-2).
- **R8** (line 61): line 61 removes an item whose own adjudication cannot run, such as a reference that fails its check on a working harness. A box-level fault such as `bwrap` failing to start hits every item alike; it is fixed and the adjudication run, not an exclusion.
- **R9** (line 37): the within-draw rejection of equivalent mutants is bounded and fails loudly, so no position is silently skipped and the draw stays one stream per family.

If Fable rejects a reading, the choice it supports may become (b). That is Jeff's call, and no amendment is drafted here.

## Build notes from Fable's round 2 on PR #50

Fable signed off this design at `4beaa3a` with six points, all class (a), to fold into the build PRs before any draw or model call:
- **n-1:** an error in the draw names only the family and the position, never the template or other item content, so nothing of a scored item reaches the author through a fix (line 39). Fable asked this at the scored seed; it is built for every seed, which includes that case.
- **n-2:** development rows from different generator versions are keyed by the generator commit, and line 38 compares a scored item against the union of every version's development items.
- **n-3:** the item bytes do not depend on the hash seed. Templates avoid order-dependent sets and dicts, and a test regenerates the items in two processes with different `PYTHONHASHSEED` values and compares the bytes.
- **n-4:** any live call that reaches line 82's 10-minute time-out is `timeout` with e = 1; only line 60's faults are faults.
- **n-5:** R5 rests on there being no answer for line 85 to classify, not on time-outs being "listed separately".
- **n-6:** the static check and the runner collect tests by one rule, module-level `ast.FunctionDef` named `test_*`; an `async def test_*` is unparseable, reason `format`.
