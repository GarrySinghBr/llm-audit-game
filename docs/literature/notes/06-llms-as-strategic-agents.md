# LLMs as strategic players

Three papers on how language models behave in games. They inform what to expect from LLM attackers and which pitfalls to control for.

## Citations

1. Sabiha Unal Eyi and Jun Zhuang. "Can Large Language Models Reason Strategically? Evidence From Attacker–Defender Signaling Games." *Risk Analysis* 46(7), e70284, 2026. doi:10.1111/risa.70284.
   [Wiley](https://onlinelibrary.wiley.com/doi/10.1111/risa.70284)
2. Elif Akata, Lion Schulz, Julian Coda-Forno, Seong Joon Oh, Matthias Bethge and Eric Schulz. "Playing Repeated Games with Large Language Models." *Nature Human Behaviour* 9(7), 1380–1390, 2025. doi:10.1038/s41562-025-02172-y.
   [arXiv version](https://arxiv.org/abs/2305.16867)
3. Xiangming Gu, Soham De, Michalis K. Titsias, Larisa Markeeva, Petar Veličković and Razvan Pascanu. "The Illusion of Stochasticity in LLMs." *COLM 2026*.
   [PDF](https://proceedings.colm.cc/paper_files/paper/2026/file/32b8a612105de5c22db337b774ce7b61-Paper-Conference.pdf)

Depth of reading: abstracts of 1 and 2; full text of 3.

## Eyi and Zhuang (2026): attacker–defender signalling

GPT-4o plays the attacker in a signalling game: the defender makes announcements that may be deceptive, and the attacker chooses one of two targets or abstains. The model is compared with a Bayesian best-response benchmark and with matched human data across eight scenarios.

- The model's most common action matches the normative benchmark in seven of eight scenarios, but its full distribution of actions differs significantly from the benchmark in all eight, and from humans in all eight.
- It abstains far less than the benchmark recommends (6.7% against 25.6%).
- Its beliefs are more spread out than humans' in six of eight scenarios, yet its actions are more deterministic. It states uncertainty in 14–28% of its reasoning traces and then overrides it.

The authors conclude that LLMs are a distinct kind of strategic agent, neither equilibrium players nor human-like, with a "commission bias" that matters in adversarial settings.

**For us:** this is the main evidence that LLM attackers act strategically when the game is stated. It is why "tell the model the plan" is only a sanity check in our design, and why the research question focuses on learning. The abstention finding motivates the harness's optional ABSTAIN action, and the belief–action gap motivates optional belief elicitation.

## Akata et al. (2025): repeated games

Several LLMs play finitely repeated 2×2 games against each other, against simple human-like strategies and against people. They do well in games where self-interest pays (the iterated Prisoner's Dilemma) and poorly in coordination games (Battle of the Sexes). For GPT-4, giving information about the opponent or prompting it to reason about the other player's perspective improves coordination.

**For us:** LLMs do adapt across rounds of a repeated game, and how the history is presented matters. The harness therefore offers two memory modes (a fresh prompt with an outcome table, or one continuing conversation) and records which was used.

## Gu et al. (2026): LLMs cannot sample on demand

Across model families and prompts, LLMs fail to turn their own probability estimates into random choices: direct sampling is biased (for example toward particular numbers, positions or the option "C"), and neither decoding settings nor removing chain of thought fixes it. Models can transform a random seed they are given into a target distribution, and a code interpreter with a seeded generator works. The paper includes a security-patrol example where an LLM defender that should randomise uniformly is exploited by an adaptive attacker.

**For us:** two consequences. First, our *defender* never relies on an LLM for randomness; audits are drawn with a seeded generator. Second, LLM *attackers* will likely be more predictable than their stated reasoning suggests, and position effects are plausible, which is why the harness shuffles the display order of targets per episode and logs the position of each choice.
