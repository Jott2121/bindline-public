# Pilot protocol: ap.invoice-match (SYNTHETIC EXAMPLE)

Every figure in this example is invented to show the kit. It is not a measurement.

## Task and population

- Task class: `ap.invoice-match`, declared in `examples/kit/rules/task_classes.toml`.
- The work items in scope: supplier invoices that arrive with a purchase order and a goods receipt, to be matched three ways before payment.
- The pilot period: 2026-10-05 to 2026-10-25 (UTC).

## Sampling

- Simple random draw from the queue: each working hour, one waiting item picked by a random
  number.
- The draw log is kept with the pilot records.
- Sample size: 40 items.

## Outcomes, decided before the pilot

- **Accepted:** a reviewer keeps the agent's output with at most 20% of it redone. This is the
  kit's definition of `success_at_80`.
- **Reworked:** an accepted item corrected later, before 2026-11-01.
- **Verify minutes:** reviewer time per item, from opening it to the decision.
- Reviewers: the four accounts-payable analysts, assigned in rotation.

## Performer

- example-vendor, invoice-agent, release 1.4.0 of 2026-10-01.
- Settings: the vendor's default configuration, unchanged through the pilot.

## Exclusions

- Invoices above the manual-approval limit, which policy routes to a person first.
- An item the agent could not attempt counts as not accepted.
