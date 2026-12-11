# Literature

Reading notes for The Audit Game, a related-work survey, and a BibTeX file.

## Suggested reading order

If you are new to the area, read the notes in this order. Each one says what the paper claims, what this project takes from it, and where its assumptions differ from ours.

1. [Stackelberg security games for AI safety](notes/01-ssg-for-ai-safety.md): Kim, Choo, Neoh and Tambe (AAMAS 2026, and an expanded August 2026 version). The proposal this project tests.
2. [Audit Games](notes/02-audit-games.md): Blocki et al. (IJCAI 2013). Organisational audits as security games.
3. [Computing optimal commitments with linear programs](notes/03-commitment-lps.md): Conitzer and Sandholm (EC 2006); Kiekintveld et al. (AAMAS 2009). The algorithm behind milestone 1.
4. [Boundedly rational attackers: QR and SUQR](notes/04-bounded-rationality-suqr.md): Yang et al. (IJCAI 2011); Nguyen et al. (AAAI 2013). The attacker model behind milestone 3.
5. [Blindfold](notes/05-blindfold.md): Zhu, Zuo and Sun (arXiv 2026). The closest work on LLM agents and randomised audits.
6. [LLMs as strategic players](notes/06-llms-as-strategic-agents.md): Eyi and Zhuang (Risk Analysis 2026); Akata et al. (Nature Human Behaviour 2025); Gu et al. (COLM 2026).

Then [related-work.md](related-work.md) places the project among recent work in AI control, monitoring and audit design, and records the scoop risk.

## How these notes were checked

- Every citation was checked against the publisher's page, the proceedings PDF or the arXiv listing in December 2026. Page numbers and DOIs appear only where they could be confirmed.
- Each note states how deeply the paper was read (full text or abstract). Claims about papers read only at abstract level are limited to what the abstract says.
- Quotations are marked with quotation marks; everything else is paraphrase.

If you spot an error, please open an issue.

## Files

- `notes/`: one note per paper or closely related group of papers
- `related-work.md`: positioning, recent neighbours and scoop-risk table
- `references.bib`: BibTeX for everything cited here
