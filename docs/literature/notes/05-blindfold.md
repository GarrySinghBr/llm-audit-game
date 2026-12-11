# Blindfold: keeping the audit coin secret (Zhu, Zuo and Sun, 2026)

## Citation

Wei Zhu, Meiyun Zuo and Huiping Sun. "Blindfold: Keeping the Audit Coin Secret from LLM Agents." arXiv:2610.37055, submitted 28 October 2026 (cs.CR, cs.AI, cs.LG).
[arXiv](https://arxiv.org/abs/2610.37055)

Depth of reading: abstract.

## Summary

Audit-based certification bounds how often an LLM agent breaks a rule by auditing a random fraction ε of its actions and reweighting the audited labels. The paper argues that this only works if the agent cannot tell, before it commits to an action, whether that action will be audited. The authors call this property pre-commit noninterference (PNI) and measure its violation by the total-variation distance D_A between the agent's views under the two outcomes of the audit coin.

Results reported in the abstract:

- PNI is necessary and sufficient for an unbiased certificate against adaptive agents.
- The worst-case bias is (1 − ε)·D_A, and no method that uses only the audited labels can do better.
- Leakage accumulates over steps, and shared resources across episodes can create side channels. Raising the audit rate does not restore validity.
- On a monitor the authors built, a "silent" audit changes no output but adds latency visible in tool timestamps, which the agent can amplify. With a real LLM agent, an injected instruction that referred to a visible audit notice was followed and broke the plain certificate; a silent audit restored it. Drawing a fresh coin for each audited call closes the timing channel; padding only narrows it.

## How it relates to this project

Blindfold is the closest published work on LLM agents and randomised audits, but it asks a different question. It is about whether a single audit decision *leaks before* the agent acts. We assume it does not leak (the harness draws audits independently of anything the attacker sees, and reveals only outcomes after the choice) and ask what the attacker can learn *afterwards*, across many rounds, about where audits are concentrated, and how the defender should allocate audits across task types knowing this. Blindfold has no allocation across targets and no game-theoretic defender.

The two lines of work fit together: Blindfold's PNI is the within-round condition, and our experiments probe the across-round learning that remains even when PNI holds.

## Scoop risk

Medium. A follow-up that adds non-uniform audit rates across action types would move toward our question.
