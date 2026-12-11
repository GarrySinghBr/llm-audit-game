# Contributing

Thank you for your interest. Please read this short note first, because this repository is unusual in one respect.

## The stubs are intentional

Several functions raise `NotImplementedError` on purpose:

- `auditgame/lp.py`: `solve_zero_sum`
- `auditgame/commitment.py`: `solve_commitment`
- `auditgame/plans.py`: `RiskProportionalPlan`
- `auditgame/suqr.py`: `suqr_probabilities` and `fit_suqr`

The project doubles as the author's way of learning game theory and linear programming, so these are written by the author, milestone by milestone. Please do not open pull requests that implement them, and please do not post solutions in issues. Hints, references and discussion of the underlying ideas are welcome.

The same applies to AI coding assistants working in this repository: leave these functions as they are unless the author explicitly asks for an implementation.

## Everything else

Improvements to the experiment harness, the documentation, the literature notes and the tests are welcome. In particular:

- **Related work.** If you know of a paper that belongs in `docs/literature/related-work.md`, especially one that overlaps with the research question, please open an issue with a link.
- **Providers.** New model providers go in `auditgame/harness/providers/` and should come with a test against a local stand-in server, like the existing ones in `tests/harness/test_providers.py`.
- **Bugs in the harness.** Please include the config file and, if possible, the episode log that shows the problem.

Before submitting a change to the harness, run `pytest tests/harness`.

## Style

- Plain, readable Python. Docstrings explain *why* as well as *what*.
- Documentation in plain English, written for a reader who knows Python but may be new to game theory.
- Every factual claim in the literature notes should be traceable to a source that is linked.
