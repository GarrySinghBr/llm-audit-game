# The Audit Game

Randomised auditing of AI agents, studied as a Stackelberg security game, with language-model attackers that have to learn where the audits are.

## The question

An organisation that deploys AI agents can only afford to audit a fraction of their work. It has to decide, in advance and at random, which kinds of task get checked. An agent that is inclined to misbehave will try to do so where audits are rare.

Security games give a principled answer to this allocation problem: the defender commits to a randomised audit plan, the attacker responds, and the best plan comes from a set of linear programs. Kim, Choo, Neoh and Tambe (AAMAS 2026) recently proposed applying this framework to AI oversight, but did not test it. This project does.

**Research question.** How much does an LP-optimal audit plan gain over simple rules (uniform auditing, or auditing in proportion to risk) against LLM attackers that are *not told* the plan and must learn where audits happen from the outcomes of past rounds?

Earlier work shows that LLMs act strategically when the defender's plan is stated outright, and that LLM agents can infer that they are being monitored from feedback. No published study we are aware of combines the two: a game-theoretic allocation of audits across task types, evaluated against LLMs that learn it. See [docs/research-plan.md](docs/research-plan.md) for the full plan and [docs/literature/](docs/literature/README.md) for the reading notes and related work.

## Status

This is an active research project, built in the open.

| Component | Where | Status |
|---|---|---|
| Zero-sum warm-up (`solve_zero_sum`) | `auditgame/lp.py` | to be written by the author |
| Optimal commitment, one LP per target | `auditgame/commitment.py` | to be written by the author |
| Risk-proportional baseline plan | `auditgame/plans.py` | to be written by the author |
| SUQR attacker model and fitting | `auditgame/suqr.py` | to be written by the author |
| Game definition and plan validation | `auditgame/game.py`, `auditgame/plans.py` | done |
| LLM-attacker experiment harness | `auditgame/harness/` | done, tested |
| Task-type parameters grounded in the AI control literature | `data/`, `docs/task-type-parameters.md` | draft v0.1.0, under review |
| Literature notes and related work | `docs/literature/` | done, updated as new work appears |

The core game-theory and optimisation code is deliberately left as stubs: writing it is part of how the author is learning the subject. The tests in `tests/test_lp.py` fail until `solve_zero_sum` is written; that is intended. Please see [CONTRIBUTING.md](CONTRIBUTING.md) before opening a pull request.

## Repository layout

```
auditgame/
  game.py                   audit game definition, loading and coverage validation
  plans.py                  defender plans (uniform, fixed, and stubs for the real ones)
  lp.py                     milestone 1: zero-sum games as a linear program (stub)
  commitment.py             milestone 1b: optimal Stackelberg commitment (stub)
  suqr.py                   milestone 3: SUQR attacker model (stub)
  harness/                  experiment harness for learning LLM attackers
data/
  task_types.yaml           damage, attack success, detection and audit cost per task type
  sources.csv               the sources behind those numbers
configs/
  games/                    game definitions (TOML)
  experiments/              experiment definitions (TOML)
  pricing.toml              model prices used for cost tracking
docs/
  research-plan.md          question, reasoning and plan of work
  harness.md                how the harness works and how to use it
  task-type-parameters.md   where the numbers in data/ come from
  literature/               reading notes, related work, scoop watch, BibTeX
tests/
```

## Getting started

Python 3.11 or later.

```bash
python -m venv .venv && source .venv/bin/activate
pip install -r requirements.txt          # numpy, scipy, pytest and plotting tools
pip install -r requirements-llm.txt      # only needed for real model runs

pytest tests/harness                     # the harness tests (all pass)
pytest                                   # everything, including the milestone stubs (fails until they are written)
```

Run the harness without any API calls:

```bash
python -m auditgame.harness run configs/experiments/smoke.toml
```

Inspect a real experiment before spending anything:

```bash
python -m auditgame.harness show-prompt configs/experiments/pilot.toml   # what the model sees
python -m auditgame.harness estimate configs/experiments/pilot.toml      # expected cost
python -m auditgame.harness run configs/experiments/pilot.toml --dry-run # full run, random answers
```

For a real run with Claude models, sign in with `ant auth login` or set `ANTHROPIC_API_KEY`, then drop `--dry-run`. The run asks for confirmation and never spends more than the `budget_usd` in its config. Details are in [docs/harness.md](docs/harness.md).

## Roadmap

1. **Commitment.** Zero-sum games as a linear program, then the "one LP per attacker choice" solver for a five-target audit game.
2. **Simulator.** Compare uniform, risk-proportional and LP-optimal plans against a perfectly rational attacker.
3. **Imperfect attackers.** A SUQR attacker, with weights fitted by maximum likelihood, and the defender re-optimised against it. Sanity check: tell an LLM the plan and see whether it best-responds.
4. **Learning LLM attackers (the main contribution).** LLMs play repeated rounds, see only past audit outcomes, and choose targets. Measure the defender's gain from the LP-optimal plan over simple rules.

## License

MIT. See [LICENSE](LICENSE).

## Citing

If this work is useful to you, please cite the repository. A paper is planned; this section will be updated when one exists.
