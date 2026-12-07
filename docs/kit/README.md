# The evidence-card kit: from a pilot to a card

`bindline check` blocks a load-bearing AI-savings claim unless a live LAB or FIELD card of its task
class supports it. Most teams start with no cards, so on day one nearly every claim blocks. This
kit is how a team records its own pilot as a card the gate accepts and an auditor can trace.

A card records one pilot: what was measured, on which work, by which agent version, and until when
it stays valid. It is not a forecast. The gate checks a card's grade, dates and provenance, not
whether the pilot was run well. That is what the protocol and the signer (below) are for.

## Which grade fits

| Grade | Use it for | It needs | It lives at most |
| --- | --- | --- | --- |
| FIELD | a pilot on your own work | `receipt_hash`, `org_scope`, and a sampling protocol if the task class requires one | 180 days |
| LAB | a controlled harness, run the same way each time | `receipt_hash`, `sampling_protocol_hash`, `harness_commit`, at least 30 items | 90 days |
| PRIOR | a vendor's or a paper's figure | a `source_ref` | 365 days |

A PRIOR card never supports a load-bearing claim. A card whose agent version is unknown counts as
PRIOR whatever it says (ADR-0009), so the kit refuses to write one. Record the exact version.

## The steps

1. **Name the work.** In your rules folder's `task_classes.toml`, declare the task class and the
   team that owns the evidence, and map your plan's work stream to the class:

   ```toml
   [work_streams]
   invoices = "ap.invoice-match"

   [classes]
   "ap.invoice-match" = { sampling_protocol = true }

   [owner_roles]
   AP-OPS = "accounts payable operations"
   ```

2. **Write the protocol before the pilot.** Copy `templates/kit/protocol.md` and fill it in: the
   work in scope, how items are sampled (at least 30, drawn at random), what counts as accepted,
   reworked and verify time, the agent and its exact version, and what is excluded. Commit it. Its
   SHA-256 goes into the card, so editing it afterwards breaks the match.

3. **Run the pilot and log every sampled item.** One row per item in a copy of
   `templates/kit/trials.csv`:

   | Column | Meaning |
   | --- | --- |
   | `item_id` | your own reference for the work item, never a person's name |
   | `sampled_at` | when it was drawn, UTC, like `2026-10-05T09:00:00Z` |
   | `accepted` | `Y` if the reviewer kept the output with at most 20% redone |
   | `reworked` | `Y` if an accepted item was corrected later; `N` otherwise |
   | `verify_minutes` | reviewer time on the item, in minutes |

   Log every sampled item, including the ones the agent failed. An item it could not attempt is
   `accepted = N`.

4. **Write the card.** Copy `templates/kit/header.toml`, fill in what the log cannot know, and run:

   ```sh
   uv run bindline cards measure trials.csv --protocol protocol.md --header header.toml \
     --task-classes rules/task_classes.toml --out cards/C-0101.json
   ```

   It computes the card's metrics from the log, hashes the log and the protocol into the card,
   and checks the card exactly as `bindline cards validate` does. It refuses, and writes nothing,
   on any problem: a repeated item, a reworked item that was never accepted, fewer than 30 rows, an
   item sampled after `measured_at`, an unknown agent version, a card that would break a card rule.
   It never overwrites a card.

5. **Have it signed** by the person who vouches for the pilot, with their staff ID and role:

   ```sh
   uv run bindline cards sign cards/C-0101.json --signer ap-lead-04 --role AP-OPS \
     --at 2026-11-03T09:00:00Z --task-classes rules/task_classes.toml
   ```

   It adds `signed_by` and nothing else. A signature is an attestation your own process stands
   behind: bindline records who signed and when, it does not check who they are. Gate check G-10
   (`card_signed`) then finds any supporting card a claim cites that is unsigned. Run it at FLAG
   while you start, and at BLOCK in production.

6. **Run the gate again** with the new card in your card folder.

## What the card's numbers mean

- **`success_at_80`:** the share of sampled items the reviewer accepted, with at most 20% redone.
  This is the kit's own definition, fixed in the protocol and repeated in the card's notes.
- **`rework_rate`:** the share of all sampled items a reviewer did not finally keep, because they
  were not accepted or were reworked later.
- **`verify_minutes_median` and `verify_minutes_p90`:** reviewer time per item, middle and slow
  end.

Each share carries a 95% Wilson interval and its sample size. Forty items give an interval twenty
to thirty points wide, which is why the kit asks for at least 30 and suggests 40 or more.

## When to measure again

A card expires at its `expires_at`, or earlier when an event it lists happens, such as the vendor
releasing a new agent version (`performer_version_change`) or the protocol changing
(`protocol_change`). Record such events in the card folder's `events.csv`, one `event,instant` row
each, like `performer_version_change,2027-01-15T00:00:00Z`. An event row ends every card that lists
that event and was measured before it, not only the card you had in mind, so a card folder holds
the cards of one performer and protocol, or each card lists only the events that concern it.

## A worked example

`examples/kit` has two synthetic pilots: invoice matching in accounts payable and new-hire packs
in onboarding. Each has a protocol, a forty-row trial log and a header. The cards in
`examples/kit/cards` are exactly what `cards measure` writes from them, and the plan beside them
passes the gate:

```sh
uv run bindline check examples/kit/plan.csv --cards examples/kit/cards \
  --rules examples/kit/rules --as-of 2026-12-01T00:00:00Z --out out
```

Every figure in the example is invented to show the kit. None is a measurement.
