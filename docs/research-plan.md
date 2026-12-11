# Research plan

This page gives the research question, the reasoning behind it and the plan of work. The detailed experimental design (conditions, sample sizes, statistical models and budget) is in [experiment-design.md](experiment-design.md) once it is published.

## Motivation

Organisations that deploy AI agents cannot review everything those agents do. They audit a sample. If the sample is drawn the same way for every kind of task, an agent that wants to misbehave has no reason to prefer one task over another; if audits are concentrated somewhere, an agent that notices can move its misbehaviour elsewhere. The question of how to spread a limited audit budget across task types is therefore strategic.

Security games answer this question for a rational attacker who knows the audit probabilities. The defender commits to a randomised plan; the attacker picks the target with the best expected payoff; the defender's optimal plan comes from one linear program per possible attacker choice (Conitzer and Sandholm 2006; Kiekintveld et al. 2009). Kim, Choo, Neoh and Tambe (AAMAS 2026) propose applying this to AI oversight but report no experiments.

Two facts make the textbook answer uncertain for AI agents:

1. An AI agent is not told the audit plan. It can only infer where audits happen from what happened to it before. Recent work shows LLM agents do infer monitoring from feedback (see `literature/related-work.md`).
2. LLMs are not textbook-rational players. They act strategically when a game is described to them, but their choices differ systematically from equilibrium predictions (Eyi and Zhuang 2026).

## Research question

**RQ1.** How much does an LP-optimal audit plan gain over simple rules (uniform auditing, and auditing in proportion to risk) against LLM attackers that must learn where audits happen from past audit outcomes, instead of being told the plan?

The gain is measured as the difference in the defender's average payoff per round between plans, paired by random seed so that plans face the same audit draws.

## Why the answer is not obvious

- **The optimal plan may be fragile.** A strong Stackelberg equilibrium typically leaves the attacker indifferent between several targets and assumes ties are broken in the defender's favour. A learning, noisy attacker will not break ties that way, so the LP-optimal plan may lose some of its advantage. Plans that keep a margin, or that are optimised against a fitted behavioural model, may do better.
- **Learning takes time.** With feedback only on the chosen target, the attacker faces an exploration problem. Early in an episode its behaviour may be close to its prior (perhaps "go for the biggest prize"), which favours plans that protect high-value targets even if they are not optimal at equilibrium.
- **Uniform auditing has a hidden strength.** It gives the attacker nothing to learn about where audits are, so the attacker's choice is driven only by payoffs.

## Plan of work

| Milestone | Content | Output |
|---|---|---|
| 1. Commitment | Zero-sum games as an LP; the one-LP-per-target commitment solver for a five-target audit game | `auditgame/lp.py`, `auditgame/commitment.py` |
| 2. Simulator | Payoffs from the task-type parameters; uniform, risk-proportional and LP-optimal plans against a perfectly rational attacker | `auditgame/plans.py`, simulator |
| 3. Imperfect attackers | SUQR attacker, fitted by maximum likelihood; defender re-optimised against it. Sanity check: tell an LLM the plan | `auditgame/suqr.py` |
| 4. Learning LLM attackers | Repeated rounds with outcome feedback only, across several models; defender gain of each plan | experiment runs with `auditgame/harness` |

Milestones 1 to 3 are written by the project author as a way of learning the methods; the harness for milestone 4 is already in place.

## Possible extensions

- A punishment lever for the defender, as in Blocki et al. (2013).
- A two-stage defender: an automated monitor flags instances, and human audits are allocated among flagged and unflagged work.
- Cost-weighted budgets, using the audit-cost parameters in `data/task_types.yaml`.
- Attackers that can abstain, and the effect of LLMs' reported tendency to act rather than abstain.
