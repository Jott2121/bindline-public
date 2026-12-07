# Pre-registration: commands

This file lists the commands and formats only, so it is not in the manifest and can take typo fixes. The binding rules (what is frozen, what an amendment needs, what counts as a deviation) live in `COMMON.md`, which is frozen.

## Freeze (operator, after the freeze approval)

1. On the PR-08 branch, write the manifest:

   ```sh
   uv run --locked python tools/prereg_freeze.py manifest
   ```

   It covers `prereg/COMMON.md`, `prereg/T1-*.md` to `prereg/T7-*.md`, `docs/adr/0009-*.md` and `vocab/task_class.yaml`, in `sha256sum` format over LF-normalized bytes with paths sorted, and it refuses to overwrite an existing manifest.
2. After PR-08 is squash-merged (commit `C`), from a fresh clone on the operator's machine:

   ```sh
   git fetch && git switch --detach C && git status --porcelain
   shasum -a 256 -c prereg/MANIFEST.sha256
   git -c gpg.format=ssh -c user.signingkey=$HOME/.ssh/bindline_prereg tag -s prereg-v1 C -m "prereg v1 · manifest sha256=<digest> · <UTC time> · T1–T7 + COMMON · approval <id>"
   git -c gpg.ssh.allowedSignersFile=.github/allowed_signers tag -v prereg-v1
   git push origin prereg-v1
   ```

   `git status --porcelain` must print nothing, every manifest line must report `OK`, and `tag -v` must report a good signature for `prereg-operator`. The tag message never names the product.

## Verify (the CI `prereg` job)

```sh
uv run --locked python tools/prereg_freeze.py verify
```

- **(a)** No manifest and no `prereg-*` tag: passes with a notice.
- **(b)** A manifest and no tag: every line must match its file, and every file in the frozen scope must be listed.
- **(c)** `prereg-*` tags exist: (b) holds, every tag verifies against `.github/allowed_signers`, and every file a tag lists is unchanged since the newest tag that lists it.

Exit 0 pass, 1 failure, 2 fail closed.

## Amend

1. Write `prereg/amendments/A-NNNN-<slug>.md` with the fields `COMMON.md` requires, including one line `Tests affected: T1, T3`. An amendment without that line is treated as touching every test.
2. Append its manifest line (the base lines are never rewritten):

   ```sh
   uv run --locked python tools/prereg_freeze.py amend prereg/amendments/A-NNNN-<slug>.md
   ```

3. Add its row to `prereg/AMENDMENTS.md`, merge, and sign a new tag `prereg-v1-aN` on the merge commit as in the freeze.

## Runner guard

Every scored-run entry point first calls `bindline.prereg.guard.require_frozen("<test id>")`. It exits 3 with `REFUSED: protocol <file> not frozen (<reason>)` unless all of these hold:

- the newest `prereg-*` tag whose manifest lists the protocol verifies;
- every file in that manifest hashes at HEAD to its manifest line (COMMON, ADR-0009 and the vocabulary file included);
- the whole working tree is clean (`git status --porcelain` prints nothing);
- `uv lock --check` passes;
- every amendment touching the test is in the newest tag's manifest.

## `.github/allowed_signers`

One line per key that may freeze:

```text
prereg-operator namespaces="git" ssh-ed25519 AAAA…
```

Changing this file changes who can freeze, so it changes only in a PR whose merge request names the key.
