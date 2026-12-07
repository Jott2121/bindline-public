# K7: the name hand checks

- Kill rule: COMMON §7, K7. It fires when both name candidates fail the name hand checks. If it fires, the repository keeps a descriptive private name and nothing goes public until a name clears. It is not a build stop. A-0002 makes the trigger "the name hand checks", run by stage 15 at the latest.
- Outcome: **K7 did not fire. Bindline clears.** Jeff, 2026-12-06 16:36 UTC: "Bindline clears K7".
- Candidates: one, Bindline. Jeff, 2026-12-06 16:36 UTC: "Only Bindline". K7's text assumes two candidates; with one, K7 fires if that one fails, and it did not.
- Who ran what: Jeff asked the lead to run the searches first ("You run searches first", 16:33 UTC). The lead ran them on 2026-12-06 between 16:33 and 16:36 UTC and reported them to Jeff. Jeff made the call.

## What the searches found

1. **US trademarks.** The USPTO Trademark Search shows no application or registration, live or dead, for BINDLINE (basic word-mark search) or BIND LINE (phrase search), in any class.
2. **Package names.** PyPI has no project named `bindline` or `bind-line`, so the package name is free. npm has no `bindline` either.
3. **GitHub.**
   - No conflicting project. The one other `bindline` repository with stars is a small C++ function-composition library (3 stars, last updated 2025-02), in a different field.
   - Two other repositories have the word in their names: one with no description, and one for account registration.
   - The account name `bindline` is held by a GitHub user, so the name is not available for an organization. This repository's own name is unaffected.
4. **Web.** One live product shares the name: BindLine (bindline.ai), described as an AI-native broker operating system for Canadian commercial insurance. Its domain was registered on 2026-03-24. Its market is insurance brokerage, not checking the claims behind AI capacity plans, and no trademark for it shows in the US search above. The other results are industrial book-binding lines, which are no conflict.
5. **Domains.**
   - `bindline.com` is registered (since 2010, parked, no product site).
   - `bindline.ai` is the product above.
   - `bindline.io` and `bindline.dev` showed no registration.

## The judgment

- Found: no trademark, a free package name, and one same-name AI product in a different market.
- Risks to stage 16 and later:
  - the other company may later file a mark or object;
  - "BindLine AI" searches may surface it first.
- What clearing means: Jeff judged the name clear with those risks in view. This record does not make the name public; that is stage 17, Jeff's alone.
- Consequence: stage 15 exits (ADR-0037, Decision: "Stage 15 exits"), and stage 16's entry "a name has cleared the hand checks (K7)" holds. Stage 16 still needs an ADR, with Jeff's Y, that fixes its scope and hour estimate.
