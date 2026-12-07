# Pilot protocol: <task class>

Fill this in and commit it before the pilot starts. `bindline cards measure` writes its SHA-256 into
the card as `sampling_protocol_hash`, so an edit after the pilot no longer matches the card.

## Task and population

- Task class (as declared in `rules/task_classes.toml`):
- The work items in scope, and where they come from:
- The pilot period (UTC dates):

## Sampling

- How items are drawn (simple random from the queue is the default):
- The seed or method, recorded so the draw can be repeated:
- Sample size (at least 30; 40 or more is better):

## Outcomes, decided before the pilot

- **Accepted:** a reviewer keeps the agent's output with at most 20% of it redone. This is the
  kit's definition of `success_at_80`.
- **Reworked:** an accepted item corrected later, within the pilot window.
- **Verify minutes:** reviewer time per item, from opening it to the decision.
- Who reviews, and how reviewers are assigned:

## Performer

- Model family, model, and the exact version or release date:
- Settings that could change the result (prompts, tools, thresholds):

## Exclusions

- Items excluded before sampling, and why:
- An item the agent could not attempt counts as not accepted.
