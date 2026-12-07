# Pilot protocol: hr.onboarding-pack (SYNTHETIC EXAMPLE)

Every figure in this example is invented to show the kit. It is not a measurement.

## Task and population

- Task class: `hr.onboarding-pack`, declared in `examples/kit/rules/task_classes.toml`.
- The work items in scope: new-hire document packs (contract, policies, equipment and access forms) assembled from the offer record.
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
- Reviewers: the three onboarding coordinators, assigned in rotation.

## Performer

- example-vendor, onboarding-agent, release 2.1.0 of 2026-09-20.
- Settings: the vendor's default configuration, unchanged through the pilot.

## Exclusions

- Hires under a works-council agreement, whose packs follow a separate process.
- An item the agent could not attempt counts as not accepted.
