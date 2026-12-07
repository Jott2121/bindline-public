# Blocked-terms key setup (runbook)

Jeff runs this on his own Mac from the repository root (ADR-0008, Isolation). It makes a fresh `tools/blocked_terms.hmac` under a new key. Use it the first time, after a lost key, or to rotate the key. Nothing here prints a term, the canary or a digest. Only counts are printed.

1. **Generate a key** in this terminal and keep a copy in your password manager:

   ```sh
   export BLOCKED_TERMS_KEY="$(openssl rand -hex 32)"
   ```

2. **Run one setup command:**

   ```sh
   python3 tools/scan_blocked_terms.py setup --replace
   ```

   `--replace` confirms that the old digest file goes. Its entries were made under the old key, so they are useless now. No backup is kept. Without the flag, setup stops with exit 2 if the file exists. The canary from `tests/fixtures/scan/canary.txt` is enrolled automatically.

3. **Type the terms**, one per prompt. Input is hidden. An entry may have at most 5 words. A longer entry, or one with no letters or digits, asks you to try again. An entry that is already enrolled is skipped with a note.

4. **Press Enter on an empty line** to finish. Setup writes the file, then runs the same check CI runs (`--require-key` with `canary.expected.json`) and prints `setup: check PASSED` or `setup: check FAILED (exit N)`. A hit means an enrolled term is in a tracked file, and the scan output lists where.

5. **Run the check again** at any time:

   ```sh
   python3 -I -S tools/scan_blocked_terms.py --require-key --canary tests/fixtures/scan/canary.expected.json
   ```

Then commit `tools/blocked_terms.hmac` on a branch and open a PR. CI runs `main`'s scanner and digest file, so the PR is still checked under the current secret. After the merge, set the new key as both secrets and re-run the scan on `main`:

```sh
printf %s "$BLOCKED_TERMS_KEY" | gh secret set BLOCKED_TERMS_KEY
printf %s "$BLOCKED_TERMS_KEY" | gh secret set BLOCKED_TERMS_KEY --app dependabot
```

To add terms later under the same key, run `python3 tools/scan_blocked_terms.py enroll`. It adds to the existing file and also makes sure the canary is enrolled. `--kind canary` enrols the entries you type as canaries, and `--digests PATH` points at another file. A malformed `BLOCKED_TERMS_KEY` (anything but 64 hex characters) always exits 2.
