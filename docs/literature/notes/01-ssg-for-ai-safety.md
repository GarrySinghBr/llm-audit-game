# Stackelberg security games for AI safety (Kim, Choo, Neoh and Tambe, 2026)

Two closely related papers by the same Harvard group. They are the direct starting point for this project.

## Citations

1. Cheol Woo Kim, Davin Choo, Tzeh Yuan Neoh and Milind Tambe. "Incentive-Aware AI Safety via Strategic Resource Allocation: A Stackelberg Security Games Perspective." *Proceedings of the 25th International Conference on Autonomous Agents and Multiagent Systems (AAMAS 2026)*, Blue Sky Ideas track, pp. 3887–3892. arXiv:2602.07259. The first two authors contributed equally.
   [arXiv](https://arxiv.org/abs/2602.07259) · [proceedings PDF](https://www.ifaamas.org/Proceedings/aamas2026/pdfs/JUJH9710.pdf)
2. Cheol Woo Kim, Davin Choo, Tzeh Yuan Neoh and Milind Tambe. "Strategic Oversight for AI Safety: A Stackelberg Security Games Perspective." Manuscript dated 8 August 2026; no venue is stated in the PDF.
   [PDF](https://bpb-us-e1.wpmucdn.com/sites.harvard.edu/dist/3/796/files/2026/08/SSG_for_AI_Safety.pdf)

Depth of reading: full text of both.

## Summary

Both papers argue that AI safety needs more than model-level alignment: the people and processes that collect training data, evaluate models and deploy them also have to be overseen, and oversight capacity is scarce. They propose treating this as a Stackelberg security game (SSG). A defender with limited resources commits to a possibly randomised allocation; an attacker observes it and picks one target. Payoffs depend only on which target is attacked and whether it was covered, with the usual assumptions that coverage helps the defender and hurts the attacker.

They sketch three applications across the AI lifecycle:

- **Training-time auditing.** Targets are data samples or annotators; the attacker poisons preference data; the defender decides what to recheck.
- **Pre-deployment evaluation.** Targets are task domains; the defender allocates scarce reviewers (humans, weaker models, test harnesses) to find unsafe behaviour.
- **Deployment.** Targets are tasks or models; the defender allocates monitoring or model capacity.

Neither paper reports experiments. The AAMAS version is a short Blue Sky paper; the August version is longer, adds related work on SSG deployments (air marshals, the US Coast Guard, LAX) and on AI safety failure modes, and lists research challenges for each application.

## What we take from it

- The framing: audit allocation across task types as an SSG, with the defender committing first. Our game definition follows their notation (U_d^c, U_d^u, U_a^c, U_a^u).
- The gap. Their conclusion calls for "building empirical testbeds that capture the dynamics of real-world AI systems". Our harness is such a testbed, for the deployment-time auditing case.
- A pointer to our central question. The expanded version notes that which items "tend to be rechecked" are "often partially learnable", and that "even limited leakage or structural regularities can give attackers enough information to exploit deterministic patterns". It also lists "learning attacker models from limited adversarial data" as a challenge. Our attackers learn audit patterns from outcomes, which is exactly this concern made measurable.

## Caveats

- The papers do not commit to a particular attacker model. Classic SSG theory assumes the attacker observes the defender's mixed strategy; the authors call the Stackelberg assumption "a conservative design principle". Our attackers do not observe it, so the classic optimality guarantee does not automatically carry over. That is part of what we test.
- The examples are illustrative; there are no payoff estimates. Our parameter choices therefore need their own justification (see `docs/task-type-parameters.md`).

## Scoop risk

High. This group has the expertise and the motivation to build the testbed they call for. See `../related-work.md`.
