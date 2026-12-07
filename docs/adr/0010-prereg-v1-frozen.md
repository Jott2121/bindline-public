# ADR-0010: Pre-registration v1 frozen

- Status: Accepted
- Date (UTC): 2026-10-20 · Deciders: Jeff (approver: the freeze by H-6, this record via the PR-12 merge Y A-14, its values via the PR-12b merge Y A-15) · Proposer: bot lead
- Item / step: M1 · W1-29, W1-30, W1-31, W1-32 · Sources: [W1 §2.4 steps 4–6, §5.2], [RM §4 wk 1]

## Context

Roadmap week 1 asks for T1–T7 "committed with hashes" [RM §4 wk 1]. PR-08 sets every protocol to `Status: FROZEN v1` and adds `prereg/MANIFEST.sha256`, which lists COMMON, T1–T7, ADR-0009 and `vocab/task_class.yaml` in `sha256sum` format over LF-normalized bytes. After PR-08 is squash-merged as commit C, Jeff signs the tag `prereg-v1` on C, on his Mac, with the key whose public line is `prereg-operator` in `.github/allowed_signers`. The private key never leaves his Mac. T1's split salt is the full SHA of the commit that `prereg-v1` points to, and T1 says this record holds it.

## Decision

Pre-registration v1 is the content listed below, fixed at commit C. A change to any listed file needs an amendment under COMMON and a new signed tag `prereg-v1-aN`; without one, the runner guard refuses every scored run.

| Field | Value |
|---|---|
| Tag | `prereg-v1`, annotated, object `2d605239929e20745a89f51d484060a25df31451` |
| Commit C, the T1 split salt | `a3f666d6d9bc289fef2a9773a6508538db18b803` |
| Tag time (UTC) | 2026-10-20T19:05:39Z (tagger the repository owner, epoch 1792523139); pushed about 19:08 |
| `MANIFEST.sha256` SHA-256 | `8f8c9b28a92e38f5757b15a7f890d56ae1fe806054f885f55c7cffac054de102` |
| Freeze approval | H-6, relayed 2026-10-20 18:38 UTC as "Y H-6, N H-7" |
| Signer | `prereg-operator` (Jeff); `git tag -v` with `.github/allowed_signers`: Good "git" signature, ED25519 key `SHA256:u/ddidYbEtaX9M+VSlkGS3IV0blZ7eKXjSHKzdumpKo` (operator, fresh GitHub clone, 19:09 UTC); `prereg_freeze.py verify` state (c) (L) |
| Timestamps | None under cut 2, the default: H-7 is N |

File hashes, recomputed by L with `sha256sum -c prereg/MANIFEST.sha256` in a fresh clone at C, not copied from the tool's output. This block equals the manifest; a diff of the two is empty.

```text
305000e96643e32d07f3607817370c7864be06f53e86b489906f23bb95b2886c  docs/adr/0009-version-unknown-caps-at-prior.md
5f53e202184ae425354072f2c58872a7dc2f8d356254c31b29f2dbb230f65309  prereg/COMMON.md
9c0558271fdc39465e80a94cb2d52b7e6086b0cab0e496f02e28816d9e000a34  prereg/T1-field-backtest.md
ebb11bfd047f5bb41e62f91820d097ce6207d5f4f2644908745e7c9796b472d2  prereg/T2-common-mode.md
c39c04c970b712279a6c484b501da9e7c26bdfe95697996ecbac005480d7d103  prereg/T3-frontier-fidelity.md
aa0a029ea6393d899ceb5105d4452a8a1018f3d653f4895c734a2ac2f22b9192  prereg/T4-repro-runtime.md
0829fb85aca751b6f597bb8706018e9d14f23455c2917daca442e0256efa5405  prereg/T5-break-even-utilization.md
027d4457e99ba2205d7b7d507349071cb487f2be64ed1a0b7aa69a9a344f42bd  prereg/T6-gate-acceptance-and-adversarial.md
79b9362d9799536ee87d3e3ef57071dd8f48f963b88085f7b7b0d52470f21e1f  prereg/T7-calibration-check.md
7f074a78ec8743aa2bc947ba74784f332882fced2eab7f7507f47b9dcd143d72  vocab/task_class.yaml
```

## Consequences

- From C on, the CI `prereg` job runs in state (c): it checks the tag's signature and that no listed file changed since the newest tag that lists it.
- ADR-0009 is Accepted as frozen at C: its Status line already reads "Accepted when PR-08 merges on Jeff's freeze Y", so its file stays unedited and the index records the status.
- Revisit: only through an amendment and a new signed tag. After merge this record changes only to fill its hours.

## Alternatives considered

An unsigned tag: anyone who can push could re-point it, and nothing would notice. Timestamps by default: they send the manifest hash to third parties, so cut 2 makes them opt-in by H-7.

## Hours estimate 10 min · actual 9 min, bot-attended, from the hour log (H-20261019-opus-27, H-20261020-opus-40)
