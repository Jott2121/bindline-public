# Bindline guide

Six short guides, and the dataset card.

- [Quickstart, claim by claim](quickstart.md): the example plan's eight claims, what each verdict means and what would clear it, `bindline realized` after the quarter, Docker, and how to try your own plan.
- [Concepts](concepts.md): cells, claims, cards and load-bearing claims, the evidence grades, every check the gate runs, and what it does not check.
- [Install](install.md): from a clone, from the wheel, or in Docker.
- [Run](run.md): `bindline check` on your own plan, the outputs, `bindline view`, the exit codes, and a CI step.
- [Adapter](adapter.md): call any LLM, local or hosted, from helpers outside the gate through one interface in `tools/models`. Nothing in the lab harness takes a `Model` yet.
- [Limits](limits.md): what Bindline does not do, each with its source.
- [Dataset card](../../examples/sample/DATA_CARD.md): the synthetic sample plans in `examples/sample`.
- Data and licence: [release audit](../data/release-audit.md), which `data-manifests/` files meet data card §2 rule 1.

Start with `README.md` at the repository root, then [quickstart.md](quickstart.md), and `WRITEUP.md` for what was tested.
