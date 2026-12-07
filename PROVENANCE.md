# Provenance

This repository is an export of a private repository, which stays the record of provenance.
Each commit on `main` is one export, made by `tools/release/export_public.py` (ADR-0039,
ADR-0041), and this file describes the latest. It also marks the export:
`tools/prereg_freeze.py verify` runs in provenance mode, and tests marked `history` skip.

## Export

- Private export commit: `e0e24f5837948fd29063d11bbce26e522825da89`
- Its tree: `69152e567e6b7e0e5675e2c87736c67c75cddb01`
- SHA-256 of `prereg/MANIFEST.sha256`: `873d4d589f9db1582a6b0f548bd241304cce0b9d5c7b96192e1f881147924e0a`

## Pre-registration tags

One line per `prereg-*` tag of the private repository, oldest first: the tag object id,
its target commit, the number of lines its manifest had, and the SHA-256 of that many
leading lines of `prereg/MANIFEST.sha256`. `tools/prereg_freeze.py verify` checks the
last two against this tree.

```text
prereg-v1 object=2d605239929e20745a89f51d484060a25df31451 commit=a3f666d6d9bc289fef2a9773a6508538db18b803 manifest_lines=10 manifest_prefix_sha256=8f8c9b28a92e38f5757b15a7f890d56ae1fe806054f885f55c7cffac054de102
prereg-v1-a1 object=53164059f7fc75c97413ec061c331eb3acda2653 commit=41eb4c77a72bba17d7ec4e453666a1bea01dd21c manifest_lines=11 manifest_prefix_sha256=dfe31eac1c26250e3f91998d978b45f94ea184870d55bd201940f68bdf92fbc9
prereg-v1-a2 object=c0f08e5ea9d4e9fb68632ff747412bacb395bb27 commit=d499c8e05cf67e2ab787b61bc22499b4c9f4a6ad manifest_lines=12 manifest_prefix_sha256=b8d290254427a3989f3de01793fe210105d10fe1586a22bcbdaed67ee3a4cb5f
prereg-v1-a3 object=db6caaaa453f36332860a34c36e4125aff93365f commit=13ef05f0b2f0212b1e3957e1fe6492414932ef3f manifest_lines=13 manifest_prefix_sha256=00b3167959e54282ca29304e6185a0efae0347bfc7597fd023d82b8cf68ab5b0
prereg-v1-a4 object=ff34ddc97fa29fee1ad7698a0cb115877b4d3685 commit=71e24cb3130006e6c945bc33d83cdf429cccf272 manifest_lines=14 manifest_prefix_sha256=e799623c26e82caf84e073db129a0f2604bcd82af29b7691c9b1d2edc764c298
prereg-v1-a5 object=16cef8c1d90aa05a12126a3216bc99b1fb6599f9 commit=b22379e5ee4b8704afde3423ff1f402a57df9e2a manifest_lines=15 manifest_prefix_sha256=19946461e05b09e0ffd0b261201523a4322b23efb83e65c276b9370fd327ee19
prereg-v1-a6 object=9dc20ae6a34674b361de9970ab2c4efb8abcae82 commit=3ffcfde3bbfadbc8225b11022d7945c0f5656486 manifest_lines=16 manifest_prefix_sha256=873d4d589f9db1582a6b0f548bd241304cce0b9d5c7b96192e1f881147924e0a
```

## What provenance mode does not check

Provenance mode checks `prereg/MANIFEST.sha256` against the files here, and each recorded tag's
line count and prefix digest against that manifest. It does not check the tag names, tag object
ids or commit ids above, which name objects in the private repository only. Nor does it check the
tag signatures, or the order of events: that each tag came after the files it froze and before
the runs it governs. Those checks run only in the private repository.

## Withheld files

Two T2 capture receipts are withheld: they name the owner's private plugins and connectors. Their
SHA-256, as A-0006 quotes them (`prereg/amendments/A-0006-gate-first-scope.md`, lines 139-140):

- `data-manifests/t2/cli/capture-20261115T150843Z.json` `a6cbf0e9ed7665166ef766652839fc01cd11fdf6e8ba1228bc2f5c346ce4907a`
- `data-manifests/t2/cli/capture-20261115T210423Z.json` `51115bb3bd04e3f7d43e7b6979f95c06c3945eeb7a6f1355556bd9c30312c8b4`

`tools/t2/capture.py` counts its launches from the capture receipts in `data-manifests/t2/cli/`,
so here its launch count is short by the launches those two receipts record.

## Excluded files

The withheld files, and files that work only in the private repository:

- `data-manifests/t2/cli/capture-20261115T150843Z.json`
- `data-manifests/t2/cli/capture-20261115T210423Z.json`
- `CLAUDE.md`
- `.claude/`
- `.github/CODEOWNERS`
- `.github/dependabot.yml`
- `.github/workflows/main-audit.yml`
- `.github/workflows/t4.yml`
- `tools/blocked_terms.hmac`

## Changed files

By name only; no private hash is given.

- `.github/workflows/ci.yml`, a variant: the keyed `scan` job removed, `ci-ok`'s `needs`
  without it, zizmor not given `.github/dependabot.yml`, and the header comment updated.
- Private-repository wording rewritten: `README.md`, `WRITEUP.md`, `docs/guide/install.md`.
- `SECURITY.md`, replaced by a public version without the private secrets inventory.
- Scrubbed (the owner's surname, home-folder paths, the key-file location, the tagger lines' names
  and UTC offsets, local times, and ADR-0005's Context paragraph):
  - `docs/adr/0005-clearance-record-rejected.md`
  - `docs/adr/0010-prereg-v1-frozen.md`
  - `docs/adr/0014-build-paced-roadmap.md`
  - `docs/adr/0015-prereg-amendment-a1-stage-triggers.md`
  - `docs/adr/0016-prereg-amendment-a2-event-triggers.md`
  - `docs/adr/0018-prereg-amendment-a3-keyed-pull-manifest.md`
  - `docs/adr/0021-prereg-amendment-a4-t2-cli-sampling.md`
  - `docs/adr/0028-prereg-amendment-a5-t2-claude-thinking.md`
  - `docs/adr/0030-prereg-amendment-a6-gate-first.md`
  - `docs/data/derived-export.md`
  - `docs/data/mac-session.md`
  - `docs/killlog/hours/wk01/PR-15.csv`
  - `docs/killlog/hours/wk01/PR-20.csv`
  - `docs/killlog/hours/wk01/PR-24.csv`
  - `docs/killlog/hours/wk01/PR-27.csv`
  - `docs/killlog/hours/wk01/PR-28.csv`
  - `docs/killlog/hours/wk01/lead-20261020.csv`
  - `docs/killlog/hours/wk01/lead-20261021.csv`
  - `docs/killlog/hours/wk02/PR-25b.csv`
  - `docs/killlog/status-wk01.md`
  - `docs/killlog/status-wk03.md`
  - `docs/roadmap.md`
  - `tests/tools/test_receipts_check.py`
  - `tests/tools/test_vocab_lint.py`
- The four frozen amendments `prereg/amendments/A-0001` to `A-0004` keep their original local times: they are hash-locked.

## Statements

- Commit ids, PR numbers and Actions run URLs in the records refer to the private repository.
- Freeze-before-run ordering and the tag signatures can be checked only there.
- No scored run can be repeated from the public repository: `require_frozen`
  (`src/bindline/prereg/guard.py`) refuses without the tags, so T1, T3, T4 (its machine step
  included) and T6 do not run here.
- Process records (`CONTRIBUTING.md`, `docs/roadmap.md`, `docs/video-script.md`, the ADRs) keep
  their wording, but for the changes above, and describe the private build.
- If the private repository is ever deleted, the records' citations lose their referent.
