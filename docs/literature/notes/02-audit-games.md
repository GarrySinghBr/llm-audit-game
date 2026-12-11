# Audit Games (Blocki, Christin, Datta, Procaccia and Sinha, IJCAI 2013)

## Citation

Jeremiah Blocki, Nicolas Christin, Anupam Datta, Ariel D. Procaccia and Arunesh Sinha. "Audit Games." *Proceedings of the Twenty-Third International Joint Conference on Artificial Intelligence (IJCAI 2013)*, pp. 41–47. Also arXiv:1303.0356.
[PDF](https://www.andrew.cmu.edu/user/nicolasc/publications/BCDPS-IJCAI13.pdf) · [arXiv](https://arxiv.org/abs/1303.0356)

Depth of reading: full text.

## Summary

The paper models internal audits in organisations that hold personal data (hospitals, banks, web services) as a security game with one extra decision: the punishment level. The defender chooses a probability p_i of auditing each target and a punishment rate x in [0, 1]. Punishment deters violations but costs the defender a·x regardless of outcome (for example, the cost of a punitive culture or of losing staff).

With target t* attacked and audit probability p* on it:

- defender utility: p*·U_D^a(t*) + (1 − p*)·U_D^u(t*) − a·x
- attacker utility: p*·(U_A^a(t*) − x) + (1 − p*)·U_A^u(t*)

The defender commits first; the attacker best-responds (a Stackelberg equilibrium). Following Conitzer and Sandholm, the authors solve one problem per target: assume t* is the attacker's best response and optimise under that assumption. Because x multiplies p, the constraints become non-convex quadratic, so the problem is no longer a set of LPs. For a fixed x it is an LP, but binary search over x fails because the objective is not single-peaked, and simple discretisation of x does not give a fully polynomial approximation. Their main result is an additive FPTAS (running time O(n^5 K + n^4 log(1/ε)), with K the bit precision of the inputs). When the optimum is rational it can be found exactly in polynomial time.

Section 4 discusses extensions that the paper does not analyse: several audit resources with schedules (for example, managers auditing their own reports), budgets, attackers who hit several targets, and repeated audits.

## What we take from it

- The name and the setting: organisational audits as security games. Our game is the same model without the punishment lever (x = 0), which keeps the defender's problem a set of LPs.
- A natural extension once the base experiments work: let the defender also choose a punishment level, and ask whether LLM attackers respond to it the way the model predicts.
- The modelling choice that an audit of the attacked target always catches the violation. Real audits miss things; the task-type parameters in `data/` include a detection probability that can relax this.

## Caveats

- One attacker type and one audit resource. The attacker attacks exactly once per round.
- The attacker is perfectly rational and knows the audit probabilities. This is the assumption our experiments drop.
