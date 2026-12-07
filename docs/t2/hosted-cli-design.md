# T2's Claude tiers through the Claude Code CLI: design (stage 4)

Status: proposal, second draft after Fable's review of #150 (B-1, B-2, F-1 to F-10). The probe (D-0) ran on 2026-11-12, after the tag `prereg-v1-a5`; its results and the decisions they raise are at the end. No Claude tier has been called on a T2 item.
Sources: T2 lines 37–39, 43–56, 60–67, 77–83, 89, 106–107, 113–116 and 120–124, as A-0002 and A-0004 word them; ADR-0021; `docs/roadmap.md` stage 4; `docs/t2/generator-design.md`; `claude --help` and the CLI reference, version 2.1.322, read 2026-11-11.

## What stage 4 still owes

Roadmap stage 4 is done when one development item has run end to end on both local models (done: K10 pass, #96), the CLI checks have run, token counts are measured, and the pinned list records the two-size branch (done: "no"). Each check below has a pass rule that is fixed before the first Claude call.

- **H1. The committed template is the only system prompt (line 50), and every model sees the same prompt (line 79).**
  - Pass: the `init` event shows no CLAUDE.md, memory, skills, plugins, hooks or output style.
  - Pass: the measured fixed overhead is no more than chat framing, about 20 input tokens given the doubled-message method's join error. The probe measures this baseline before the rule is applied.
    - The overhead is a differential: the same user message with the template and with a one-word system prompt, plus two user messages of known length.
    - The input fields are summed, cache write and cache read included.
  - Fail: any text the CLI adds, on the system side (an identity line, for example) or on the user side (date, environment, reminders), seen through the overhead test or the stream.
  - Any overhead beyond framing is an H1 question for Jeff, never a silent pass.
- **H2. Tools are disabled (line 50).** Pass: `init` lists no tools, no MCP servers and no slash commands.
- **H3. Every message that answers comes from the pin (lines 50, 83).** Pass: the `model` of every assistant message in the stream equals the pin, and per-model usage carries no other key.
  - Any other model, including an auxiliary small-model call or a refusal fallback, is an H3 failure and goes to Jeff. Nothing is tuned after the data is seen.
  - On a scored item, a different model answering is void 3 (line 124): the run stops and is repeated in full, never dropped or retried.
  - On a scored item, any other model key, where the answering messages are all the pin, stops the run and goes to Jeff. It is not void 3 and not a repeat, because a repeat would give every model a second attempt (line 78).
- **H4. The pinned list (lines 49, 56; A-0004 Change 2).** For each tier it records:
  - the identifier string the CLI reports, which H3 establishes;
  - `claude --version`;
  - the UTC date;
  - the effort level (D-3);
  - sampling as "CLI default, not settable".

  The CLI version is pinned. Auto-update is off (`DISABLE_AUTOUPDATER` is in the allowlist), and a version that differs at the start or end of any run stops it. A stopped run resumes only on the pinned version.
- **H5. Two runs on the development items (lines 79, 107).** Every development item runs twice on all five models at the scored settings. Reported per model: the outcomes, the two-run agreement, and whether the model produces the answer format, which is line 79's "every model can produce that format".
- **H6. Calls (lines 60–67, 78–82).**
  - One attempt per item, plus up to 2 retries for faults only.
  - A 10-minute time-out, after which the process group is killed.
  - The CLI's own internal API retries are recorded, or capped if the CLI allows it.
  - Every token field is recorded: input, cache write, cache read and output. Line 52 needs them.

If H1, H2 or H3 fails, the CLI branch is not available. Current Claude models reject `temperature`, so the API branch is probably not usable as written either (Fable, area 4, finding 3). A failure would then need a further amendment, not only a cost Y.

## The call

Each call is one fresh print-mode session, run one at a time:

```
claude -p --output-format stream-json --verbose --include-partial-messages --model <pinned id> --effort <D-3 level>
       --system-prompt <template text> --tools "" --strict-mcp-config --mcp-config <empty>
       --disable-slash-commands --setting-sources "" --no-session-persistence [--safe-mode, D-5]
```

- **Input:** the item text goes on stdin, never in argv.
- **Working directory:** a new empty directory outside any repository.
- **Environment:** an allowlist only.
  - Allowed: `PATH`, `HOME`, the locale, the proxy and CA variables, and `DISABLE_AUTOUPDATER=1`.
  - Not allowed: any `ANTHROPIC_*` or `CLAUDE_*` variable, and any thinking or effort variable.
  - Additions the probe shows are needed (for example `USER` or `TMPDIR` for the macOS keychain) are recorded by name.
- **Model output:** the first API stream event of the answering message, thinking included. `--include-partial-messages` makes it visible, which the time-out rows need.
- **Not used:**
  - `--bare` (Jeff's rule);
  - `--fallback-model`;
  - `--system-prompt-file` and `--max-turns`. Both are documented in the CLI reference but not listed by `--help`. `--max-turns` is redundant with no tools.
- **Verified in `--help` (2.1.322):** every flag shown above.

## Outcome table (line 60 and lines 63–67)

Results are classified from the stream's structured fields, never from their text. Only a cause outside the model is a fault; a fault excludes the item for all models after 2 retries.

| What the stream shows | Outcome |
| --- | --- |
| A final answer, refused or truncated included | answer, adjudicated (unparseable or empty: e = 1) |
| The model tries a tool, or ends with no final text, under `--tools ""` | answer, unparseable (e = 1) |
| The time-out after the first model output event | error (e = 1), line 64 |
| The time-out before any model output, a crash, a connection or HTTP error, an API error result | fault: retried, then line 60 |
| A usage-limit result | fault (an API refusal). The run halts and the retry waits for the reset. After 2 retries the item is excluded for all models (line 60) and the run resumes from the next item after the reset. The run is paced so that this is rare |
| An answering message from a model other than the pin | H3 failure; void 3 on a scored item |
| Any other model key, the answer all from the pin | H3 failure; on a scored item, the run stops and goes to Jeff (not void 3) |

**The CLI's own behaviour inside one call** (found in review of #168 from CLI 2.1.323's code, not yet all seen in a run). One reply is one `message.id`, the first being the first the stream starts (a reply with no content block has no message of its own), and only the model's first reply is ever scored, so no text the CLI writes or prompts for is scored and the local models see the same prompt (line 79). The first reply's own stop decides first, whatever the CLI did next; the CLI's own signals count only when the first reply has no stop of its own and stands alone (no other reply started, no re-ask). The rows apply in this order, and every answer row needs a result or the time-out:

| What the stream shows | Outcome |
| --- | --- |
| The first reply's own stop is a refusal (`refusal`), with no refusal fallback | answer, empty (refused, e = 1) |
| The first reply's own stop is a cut (`max_tokens` or `model_context_window_exceeded`) | answer, truncated: the first reply's text |
| The first reply's own stop is the model ending it (`end_turn`, `stop_sequence`, or `tool_use`: a tool attempt is the empty answer), even with no content block, whatever the CLI does next (it nudges and re-asks after an empty reply, or resends once) | answer: the first reply's text, empty if blank (e = 1) |
| With no stop of its own: a model reply without its stream start or `message.id` | fault (fail closed) |
| With no stop of its own: the CLI's refusal notice (`model_refusal_no_fallback`), at most one reply started, and no refusal fallback | answer, empty (refused, e = 1) |
| With no stop of its own: the first reply alone and the CLI's marker with `cut` `output_limit` or `context_window` | answer, truncated: the first reply's text |
| With no stop of its own: one reply alone, no message of the CLI's own, a success result, and exit 0 or the time-out | answer: its text, empty if blank |
| A refusal fallback to another model (`model_refusal_fallback`) | H3 failure, as an answer from another model |
| A resent reply, or a re-ask, when the first reply has no stop of its own | fault (lines 60 and 78: a re-ask is a second attempt), before the time-out rows |
| A message of the CLI's own (`<synthetic>`, or marked `is_api_error_message` or `error`), when no row above applies, result or not | fault (line 60), before the time-out rows |
| A first-reply stop the table does not name | fault, before the time-out rows |

These rows are the reading of lines 60, 63–67 and 78 for the CLI branch. Because they decide error against exclusion on scored items, the next amendment (A-0006, or whichever number it takes) will declare them, and no Claude tier is called on a T2 item before it is tagged.

## Box, billing and blinding (lines 39, 53)

- **Same box for everything.** H1–H4 are properties of a box and a CLI version. The checks, the H5 runs, the pin and the scored calls all run on the same machine with the same `claude --version`.
- **Billing.**
  - The receipt records the auth source the CLI reports.
  - The run refuses if it is not the subscription.
  - Paid extra usage: the CLI probably does not report it, so the receipt records Jeff's attestation that it is off, or a Y that covers it.
  - Proving which identity this cloud box bills is open, which is one reason for D-2.
- **Blinding.**
  - Not nested inside a Claude Code session. On this cloud box that cannot hold, because a child process could report into the parent session.
  - The receipt checks that `~/.claude/projects` gained no files, by count, never by contents.
- **Item file on two boxes.** If the local models stay on this box while the Claude calls run on Jeff's Mac, both receipts quote the scored listing's SHA-256, and each box checks the bytes against it before any call.

## Tool plan, after the probe

- **0. Probe (D-0).** At most 12 calls with a fixed non-item prompt, committed before the first call, on the chosen box. They learn what `--help` cannot show:
  - the stream's shape: `init` fields, per-message `model`, the usage keys, and the auth-source and limit subtypes;
  - whether `--setting-sources ""` or `--safe-mode` stops the user CLAUDE.md and memory;
  - whether `--effort` takes effect on each tier (one call per tier);
  - `--setting-sources ""` against `--safe-mode` (one call each);
  - the H1 baseline and differential;
  - when the first stream event arrives, thinking included;
  - whether persistence writes anything.

  No item is sent.
- **`tools/t2/hosted.py`:** `chat(tier, system, user) -> Call` builds the call, classifies by the table and returns the answer, the per-message models, every token field, seconds and attempts.
- **`tools/t2/cli_check.py`:**
  - H1 (the `init` evidence and the differential overhead) and H2;
  - H3 on development item 000 of each family per tier;
  - the H5 runs for all five models;
  - a receipt `data-manifests/t2/cli/<UTC stamp>.json` with every answer and outcome, the version at start and end, the auth source, and the SHA-256 of every file in play.
- **Pinned list:** a `claude_tiers` block in `data-manifests/t2/local-models.json`.
- **Tests:** a fake `claude` executable on `PATH`, all synthetic, covering:
  - each row of the outcome table;
  - the pin refusal and a second model;
  - the environment allowlist;
  - a version change mid-run;
  - the process-group kill.

  No test calls a hosted model.

## Probe results (D-0, run on Jeff's Mac 2026-11-12)

Receipts: `data-manifests/t2/cli/probe-20261112T230410Z.json`, `probe-20261112T232328Z.json` and `probe-20261112T232359Z.json`. They hold counts, keys and model names only; no reply text was kept. Thirteen launches made the 12 checks (cap 14, Y A-74). No T2 item was sent.

- **Run 1 (23:04 UTC) did not reach a model.** The CLI was not logged in, and its `<synthetic>` reply was first read as a call; #163 fixed that, and the call is counted as a launch only.
- **Billing.** The CLI reported auth source `none` on every call, including run 1, when it was not logged in, so the value alone does not show the subscription. That it is the subscription's login, not an API key, rests on Jeff's confirmation after `/login` and his attestation that paid extra usage is off.
- **CLI version.** Run 1 was on 2.1.316 and runs 2 and 3 on 2.1.323; each run was stable from start to end. The update happened between runs, outside the probe, when Jeff logged in interactively. `DISABLE_AUTOUPDATER` in the call's environment does not stop his own sessions updating the CLI, so H4's pin needs auto-update off in Jeff's own settings for the whole run, checked at start and end as designed.
- **H2 passes.** `init` lists no tools, no MCP servers and no slash commands.
- **H3 passes.** Every assistant message and every per-model usage key is exactly the pinned tier (`claude-haiku-5-5`, `claude-sonnet-5-5`, `claude-opus-5-5`); no auxiliary model appeared.
- **Persistence.** `~/.claude/projects` held 1867 files before and after runs 2 and 3.
- **Effort (one low and one high call per tier, the rule fixed before the calls).**

  | Tier | Output tokens, low / high | Thought at low | Verdict |
  | --- | --- | --- | --- |
  | Haiku | 102 / 103 | yes, both (5 of its 6 other `low` calls, all on `READY`, did not think) | not shown |
  | Sonnet | 3 / 121 | no | takes effect |
  | Opus | 19 / 104 | briefly | takes effect |

  A-0005's Read-as fails closed here: on Haiku `--effort low` has no shown effect, so a further amendment is needed before any Claude T2 call.
- **Context controls.** With neither `--safe-mode` nor `--setting-sources ""`, each call carries about 4,918 more input tokens; either flag alone removes them. The canary was never echoed, so the comparison is formally invalid, though the sizes agree.
- **H1 fails as written.**
  - `init` with both flags still lists plugins and 4 agents, and output style `default`. The plugin count varied with both flags on the same box: 3 in run 1, 5 in run 2's call and 4 in run 3. Run 3's other calls: safe-mode only 13 plugins and 4 agents; setting-sources only 4 and 5; neither 14 and 8.
  - Input totals: one-word system prompt about 597, template about 1553, template plus a 200-token pad about 1753. The pad added exactly 200, so the method is calibrated.
  - The CLI adds about 585 tokens the caller did not write, about 565 beyond the framing of about 20 tokens that H1 allows. Cache fields place about 31 on the system side next to the template, about 188 in the segment that holds the user message, and about 340–367 after it, rewritten on every call.
  - The first 1198 tokens count the same on all three tiers; the tail differs by tier (Haiku 365–367, Sonnet 344–346, Opus 338–340). The one-word baseline ran on Haiku only.
  - What the text is has not been read. The likely contents are an identity line and per-session context (environment, working directory, date, model name, the agent list), which is a guess, not a finding.
- **Template:** 2,820 characters, 534 words.

Both open questions go to Jeff (below, "Decisions after the probe"). No Claude tier is called on a T2 item before they are settled by amendment.

## Decisions for Jeff

- **D-0. The probe:** at most 12 non-item calls on the chosen box (above).
- **D-1. The three tiers:** `claude-haiku-5-5`, `claude-sonnet-5-5` and `claude-opus-5-5`, one family at three sizes.
  - They are fixed, with the effort level, before any Claude development call, and are not changed on development outcomes.
  - Risk: a tier that answers every item correctly has no defined φ (line 89). With two such tiers, T2 is not evaluable.
- **D-2. Where everything runs:** Jeff's Mac, outside any Claude Code session. That covers the probe, the checks, the Claude H5 runs and the scored Claude calls, all on one CLI version. The local models' runs stay on this box. Jeff operates the Mac run.
- **D-3. Thinking.**
  - Fable reads it as not a sampling setting and not covered by A-0004. Thinking on for the Claude tiers only is a shared within-family treatment, so it favours H1 (line 106's direction).
  - Opus 5.5 cannot turn thinking off, and the tiers' default efforts differ. `local-models.json` records "thinking off for all five models" (Jeff, 2026-10-30).
  - Options:
    - (a) a short amendment declaring thinking on for the Claude tiers, at one explicit effort level for all three, `low`;
    - (b) local models with thinking on too;
    - (c) thinking off where a tier allows it. That is not uniform, and Opus cannot.
  - Proposal: (a), at `low`, the closest available setting to Jeff's recorded "thinking off".
  - The amendment is drafted and tagged before any Claude development call, so its "Data seen" stays empty. The H5 runs use the scored settings, so the level is fixed by then.
- **D-4. Usage limits:** treated as faults, as in the outcome table, with halt and resume at the reset. No reinterpretation of line 60 is needed.
- **D-5. `--safe-mode`:** it disables CLAUDE.md, skills, plugins, hooks, MCP and output styles, while auth and model selection work normally. Is it allowed under the no-`--bare` rule? Proposal: yes. It is the clean way to meet H1.

## Decisions after the probe (for Jeff)

Fable set out the options and a recommendation on 2026-11-13; the build lead agrees. No Claude tier is called on a T2 item until both are settled.

- **P-1. Haiku at effort `low`.** A-0005's Read-as fails closed, so an amendment is needed whatever is chosen.
  1. **Recommended:** keep `--effort low` on all three tiers and declare that on Haiku the probe showed no effect, so the label is nominal there. Each call's thinking tokens are already recorded. The direction of the effect stays unknown (A-0005's three channels), and a less uniform treatment can spread error rates and lower within-family φ (line 104). No calls needed.
  2. Probe Haiku again on harder prompts. That needs calls, and the pass rule was fixed before the first look, so a second look is weak; an amendment is still needed.
  3. Drop Haiku. One within-family pair is left, which guts T2.
  4. No `--effort` at all, each tier's default declared. That departs from Y A-69.
- **P-2. The CLI's added text (about 585 tokens, H1).**
  1. Declare it as it is: the template is the only system prompt the caller sets, and the CLI adds text the local models do not see (line 79 is not met), read under line 106. A pass is then weaker and a fail stronger. No calls, but it declares text nobody has read.
  2. **Recommended:** read it first, then declare it. Up to 4 more non-item calls on the Mac (Jeff, Y A-80; the 12 calls of Y A-66 are used up): one that records what the CLI adds, by a method reviewed before any call that reads no credential, and the one-word baseline on Sonnet and Opus. The amendment then declares the exact text, its SHA-256 and each tier's size.
  3. Give the same text to the local models. It is per call and specific to the CLI, and it changes prompts already smoke-tested.
  4. The API branch (lines 51–52). No harness text, but it needs a cost approval and amendments for temperature and thinking.
- **Then one amendment, A-0006,** covering P-1 and P-2, with Fable's refute-first review, Jeff's HIGH-STAKES Y and the tag `prereg-v1-a6`. If Jeff wants no more calls, P-2 option 1 goes into the same amendment.
- **P-3. The CLI pin.** Auto-update off in Jeff's own Claude Code settings for the whole run, as well as in the call's environment; the version is checked at the start and end of every run (H4).

## Decided after the probe, and the capture (Y A-80)

- **Decided (2026-11-13, one message at about 01:20 UTC):** P-1 option 1 (Jeff, Y A-82): `--effort low` stays on all three tiers, and A-0006 declares it nominal on Haiku. P-2 option 2 (Jeff, Y A-80): read the added text first, with up to 4 more non-item calls, then declare it in A-0006.
- **The method.** The CLI keeps a transcript of a session unless `--no-session-persistence` is set. The transcript stores the context it adds on the user side as entries apart from the caller's message, as structured records (for example the date, environment and model entries). Most also carry `rendered`, the exact text the CLI put in the request, and `renderedRole`, the side it went on. It holds no request header. So one call with persistence on shows which kinds of context are added and the text they added. A `prompt_snapshot` entry may also hold the system prompt; if it does, the system side is read too, and otherwise it is declared by size only (about 31 tokens).
- **The calls: at most 4 launches in all (Y A-80), on the Mac, outside any session, with the probe's flags otherwise.**
  - **C-1, the one read:** Haiku, the template and `READY`, with persistence on.
  - **C-2 and C-3:** the probe's `haiku-one-word-system` call on Sonnet and on Opus, persistence off, so each tier has its own baseline.
  - **C-4:** only a repeat of a call that reached no model, never a second read. If C-1 reached no model, its folder is removed under the guards below without being read, and C-4 replaces it as the one read.
- **The transcript, with guards.** The CLI, not the tool, creates the folder.
  - Before C-1 the tool computes the folder the CLI will use for its new empty directory, and checks that the folder does not exist.
  - After C-1 it goes on only if that folder is a direct child of `~/.claude/projects`, is not a symlink, and holds exactly one file, named after the `session_id` in C-1's `init` event. Otherwise it stops, reads nothing and removes nothing.
  - It reads only that file, never lists or opens another folder, then removes the folder, and checks that `~/.claude/projects` holds the same number of files as before.
- **What is kept: an allowlist.**
  - Entries of the kinds `date`, `environment`, `session_context`, `model`, `skill_listing`, `deferred_tools_record` and `prompt_snapshot` keep their kind, their length, the role and length of their rendered text, and that text redacted; the SHA-256 is of the redacted text. Only `date`, `model` and `skill_listing` keep that text; the others keep their safe fields instead (fail closed), since their text can name a folder, a project or a branch, and `session_context`'s `userEmail` is a whole sentence around the address. `rendered` is a list of messages; their text is joined by newlines. Redaction replaces with fixed placeholders, emails and ids first, then each secret in any case, longest first:
    - the home directory, the user name and the session id;
    - the temporary path in both spellings macOS uses (`/var/folders/…` and `/private/var/folders/…`), and every directory field of `environment` (`workingDirectory`, `scratchpadDirectory`, `additionalWorkingDirectories`);
    - anything shaped like an email address, which `session_context` can hold, or a UUID, in every kept text.
  - `prompt_snapshot` keeps its system prompt and `cliPrefix` redacted, and its `tools` by name and count only. `skill_listing` can name Jeff's plugins, and the tool names in `deferred_tools_record` and `prompt_snapshot` can name his MCP connectors: these are private names, not credentials, and the printed check below covers them, as it does a bare `@handle` or a field a newer CLI adds, which redaction does not catch.
  - Every other kind (`credential_org`, for example, which holds an organization id) keeps its kind, its length and its rendered text's role and length only; its body is never read.
  - The tool prints what it keeps, and Jeff reads it before he commits the receipt. He can turn any entry to kind and length only, and the receipt records that he did. No reply text is kept beyond the probe's `READY` check.
- **What the cross-check shows.** C-1's input total must equal the probe's template call within 5 tokens. That shows only that C-1 sent what the probe's call sent; it does not show that the transcript holds all of it. A-0006 says so, and compares the rendered lengths of all entries, those kept by length only included, with the 585 tokens measured.
- **Found on the first run (2026-11-15, receipt in #176).** C-1 totalled 1582 tokens, against the probe's 1553. The likely cause is `total_tokens_reminder`, a system reminder (86 characters rendered) that the CLI adds on Haiku: in the 2.1.325 code Fable read, it is on by default for a model with that capability, and a server-side setting can change it. The environment variable `CLAUDE_CODE_TOTAL_TOKENS_REMINDER` overrides both. Jeff confirms that 2.1.323 holds the same variable before the run.
  - From then on, every CLI call (the capture's, the probe's and the scored calls) sets that variable to `off` (`probe.PINNED`), so the server cannot change the added text in the middle of the work.
  - The capture adds a control call: C-1 again, with persistence off and nothing read, checked against the probe's template call within 5 tokens. It runs before C-2 and C-3. The launch cap rises from 4 to 5, which needs Jeff's high-stakes Y.
  - C-1's read stands. Its entries, minus the reminder, are taken as the added text that the pinned calls get. The control's total is consistent with that by size only: it cannot show that the variable worked, nor separate the reminder from persistence. About 1553 fits; about 1582 means the pin was not honoured; about 1524 means the probe had the reminder too, and something else accounts for the 29 tokens.
  - The control gates C-2 and C-3 across runs: once launched, a control that did not pass (its total off, or the call itself not a success on the expected auth source) stops every later run. C-1's own check is superseded by the control: its failure on 2026-11-15 does not stop the next run.
  - A-0006 adds a drift check to scored runs.
- **Per tier.** C-1 runs on Haiku only. The probe showed the first 1198 tokens count the same on all three tiers, while the tail differs by about 20–27 tokens. A-0006 therefore declares Haiku's added entries as read, and the Sonnet and Opus differences by size, from C-2, C-3 and the probe.
- **Then A-0006** declares the added entries' kinds, sizes and SHA-256 (with the redacted bodies in the amendment), the per-tier sizes, the system side, and P-1. It gets Fable's refute-first review, Jeff's HIGH-STAKES Y and the tag `prereg-v1-a6` before any Claude call on a T2 item.

## Hours estimate 45 min (design), 30 min (this draft), 3 h (tool and tests) · actual pending
