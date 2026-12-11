# Boundedly rational attackers: QR and SUQR

## Citations

1. Rong Yang, Christopher Kiekintveld, Fernando Ordóñez, Milind Tambe and Richard John. "Improving Resource Allocation Strategy against Human Adversaries in Security Games." *Proceedings of the 22nd International Joint Conference on Artificial Intelligence (IJCAI 2011)*, pp. 458–463. doi:10.5591/978-1-57735-516-8/IJCAI11-084.
   [IJCAI](https://ijcai.org/proceedings/2011/84)
2. Thanh H. Nguyen, Rong Yang, Amos Azaria, Sarit Kraus and Milind Tambe. "Analyzing the Effectiveness of Adversary Modeling in Security Games." *Proceedings of the 27th AAAI Conference on Artificial Intelligence (AAAI 2013)*, pp. 718–724. doi:10.1609/aaai.v27i1.8599.
   [AAAI](https://ojs.aaai.org/index.php/AAAI/article/view/8599) · [PDF](https://u.cs.biu.ac.il/~sarit/data/articles/aaai2013_suqr.pdf)

Depth of reading: full text of Nguyen et al.; abstract of Yang et al.

## Background: quantal response (Yang et al., 2011)

Human attackers in experiments do not best-respond perfectly. Quantal response (QR) models the attacker as choosing each target with probability proportional to exp(λ · expected utility), so better targets are more likely but not certain. Yang et al. showed that defender strategies computed against a QR attacker (BRQR) outperform those assuming perfect rationality against human subjects.

## SUQR (Nguyen et al., 2013)

SUQR replaces expected utility inside the softmax with a *subjective* utility that weighs the parts of a target separately:

    SU(t) = w1 · x_t + w2 · R_t + w3 · P_t
    q_t   = exp(SU(t)) / Σ_t' exp(SU(t'))

where x_t is the coverage probability, R_t the attacker's reward if not caught and P_t its penalty if caught. (λ is absorbed into the weights; the paper sets λ = 1.) The weights are learned by maximum likelihood. The log-likelihood is concave, so the maximum is unique and easy to find.

Findings:

- Human subjects weigh coverage very heavily. Learned weights were, for example, (−9.85, 0.37, 0.15) for Amazon Mechanical Turk workers on 8-target games, (−11.0, 0.54, 0.35) for security experts and (−15.29, 0.53, 0.34) on 24-target games.
- SUQR fits behaviour much better than QR: in a goodness-of-fit test over 100 payoff structures it fit 51% of them, against 8% for QR.
- The defender strategy optimised against SUQR (SU-BRQR) beat MATCH, the leading robust method that avoids modelling the attacker, in 13 of 22 payoff structures with statistical significance and lost once. The experiments involved 547 subjects and 11,102 games. With security experts as subjects, SU-BRQR beat the perfect-rationality solution (DOBSS) in all 22 structures.
- Re-estimating the weights on more data improved performance further.

## What we take from it

- Milestone 3: implement `suqr_probabilities` and `fit_suqr`, then re-optimise the defender against the fitted model.
- The harness's `choice_dataset` produces the inputs SUQR needs: coverage, reward and penalty per target, and the chosen target, for every decision.
- An open modelling question unique to our setting. In these papers subjects were *shown* the coverage. Our attackers are not. Two options: fit SUQR on the true coverage (asking how behaviour relates to the real plan), or on the coverage the attacker could have estimated from its own history (asking how it relates to what the attacker believed). `choice_dataset` provides both the true coverage and the attacker's observed counts, and the harness can optionally elicit stated beliefs.

## Caveats

- The weights are specific to the populations and games studied. LLMs are a different population; their weights may differ substantially, and may differ between models.
