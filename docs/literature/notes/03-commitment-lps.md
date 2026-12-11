# Computing optimal commitments with linear programs

Two papers that give the algorithm at the heart of milestone 1.

## Citations

1. Vincent Conitzer and Tuomas Sandholm. "Computing the Optimal Strategy to Commit to." *Proceedings of the 7th ACM Conference on Electronic Commerce (EC 2006)*, pp. 82–90. doi:10.1145/1134707.1134717.
   [Duke listing](https://scholars.duke.edu/publication/766184) · [full version, course page](https://courses.cs.duke.edu/fall20/compsci590.7/commitment_full.pdf)
2. Christopher Kiekintveld, Manish Jain, Jason Tsai, James Pita, Fernando Ordóñez and Milind Tambe. "Computing Optimal Randomized Resource Allocations for Massive Security Games." *Proceedings of the 8th International Conference on Autonomous Agents and Multiagent Systems (AAMAS 2009)*.
   [author page](https://www.cs.utep.edu/kiekintveld/papers/2009/kjtpot-massive-security-games.htm)

Depth of reading: abstracts and the standard textbook presentation of both algorithms. The algorithm summaries below are the well-known formulations; check details against the full papers before relying on them in writing.

## Conitzer and Sandholm (2006)

In a Stackelberg game one player (the leader) commits to a strategy before the other (the follower) responds. Conitzer and Sandholm study how to compute the leader's best commitment. Their key positive result: in a two-player normal-form game, the optimal *mixed* strategy to commit to can be computed in polynomial time by solving one linear program per follower action. The LP for follower action j maximises the leader's expected utility subject to the constraint that j is a best response for the follower; the leader then takes the best of these LPs. The paper also shows that some related problems, notably Bayesian games with several follower types, are NP-hard.

The convention used throughout security games is the *strong* Stackelberg equilibrium: when the follower is indifferent between several best responses, it breaks the tie in the leader's favour. The one-LP-per-action method computes exactly this.

## Kiekintveld et al. (2009)

Security games have structure that the general method ignores: payoffs depend only on which target is attacked and whether it is covered. Kiekintveld et al. introduce a compact representation in which the defender's strategy is a *coverage vector* (the probability that each target is covered) instead of a distribution over every possible assignment of resources. This shrinks the problem dramatically and is the representation used by deployed systems and by this project. The paper also gives faster algorithms for common payoff structures and handles scheduling constraints, and shows scaling to problems orders of magnitude larger than earlier solvers on random and realistic instances (air marshals and LAX).

## What we take from them

- Milestone 1b is the Conitzer–Sandholm method applied to the compact form: for each target t, an LP over the coverage vector that assumes t is the attacker's best response.
- `auditgame.game.validate_coverage` checks exactly the constraints of the compact form: each coverage probability in [0, 1] and the sum within the budget.
- The harness's comb sampler turns a coverage vector into concrete audits with exactly the right marginals, which is the step from the compact form back to an implementable schedule (with one resource type and no scheduling constraints this is always possible).

## Caveats for our setting

- Strong Stackelberg equilibria leave the attacker *indifferent* among several targets and rely on tie-breaking in the defender's favour. A real attacker, and certainly a learning one, will not break ties that way. Robust variants exist (see the SUQR note for MATCH). How much this indifference costs the defender against LLM attackers is one of the things our experiments can measure.
