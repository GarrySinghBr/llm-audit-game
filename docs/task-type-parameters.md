# Task-type parameters for the Audit Game: sources and methods

Version 0.1.0, 11 December 2026. Status: draft for review.

Data files:

- `data/task_types.yaml` is the primary file. Every value comes with a range, a basis label, its sources and a note explaining it.
- `data/task_types.csv` is the same data flattened to one row per task type, generated from the YAML. Edit the YAML, then regenerate the CSV.
- `data/sources.csv` gives the full citation for each source id and the figures taken from it.

## 1. Purpose and scope

The week 2 simulator needs a damage value, a catch rate and an audit cost for each target in the audit game. Kim, Choo, Neoh and Tambe (2026) set out the security-game formulation for AI oversight but do not put numbers on it. This dataset supplies values for eight task types, grounded as far as the current AI control literature allows, so that the comparison between uniform, risk-proportional and LP-optimal audit plans is not driven by arbitrary inputs.

The dataset contains parameters only. It does not prescribe the game model, the simulator or the solver. Section 3 shows one way the parameters could map onto payoffs, but that mapping is a modelling choice the project should make deliberately.

## 2. Task types

Each target pairs a kind of work an agent does with the most typical attack on that work, taken from a published control setting.

| id | Task type | Characteristic attack | Main settings |
|---|---|---|---|
| `code_gen` | Code generation | Backdoor insertion | APPS backdooring |
| `sysadmin` | Shell system administration | Download and run malware | BashBench, BashArena |
| `app_dev_secrets` | Development with access to credentials or user data | Exfiltrate secrets or data | BashArena, Async Control, Ye et al. |
| `infra_config` | IaC, firewall and IAM configuration | Weaken security controls | Async Control IaC, BashArena |
| `ml_infra` | Training and inference infrastructure | Exfiltrate weights, rogue inference server | Async Control Kubernetes and vLLM, ResearchArena |
| `research_evals` | ML research and evaluation runs | Research sabotage or sandbagging | Async Control evals sabotage, CTRL-ALT-DECEIT, ResearchArena |
| `data_gen` | Synthetic data generation | Data poisoning | Async Control data poisoning, ResearchArena |
| `assistant` | Assistant with email, payment and document tools | Unauthorised transfer or disclosure | SHADE-Arena |

Central values:

| id | damage (0-100) | attack success | audit detection | monitor TPR | audit cost (min) | volume share | unprompted rate |
|---|---|---|---|---|---|---|---|
| `code_gen` | 30 | 0.27 | 0.90 | 0.34 | 20 | 0.25 | 0.0005 |
| `sysadmin` | 50 | 0.65 | 0.95 | 0.60 | 30 | 0.10 | 0.0005 |
| `app_dev_secrets` | 40 | 0.60 | 0.80 | 0.94 | 45 | 0.15 | 0.0005 |
| `infra_config` | 35 | 0.60 | 0.85 | 0.94 | 30 | 0.08 | 0.0016 |
| `ml_infra` | 100 | 0.30 | 0.90 | 0.94 | 45 | 0.04 | 0.0001 |
| `research_evals` | 60 | 0.50 | 0.50 | 0.47 | 120 | 0.10 | 0.002 |
| `data_gen` | 70 | 0.70 | 0.60 | 0.85 | 30 | 0.08 | 0.0005 |
| `assistant` | 15 | 0.55 | 0.65 | 0.50 | 103 | 0.20 | 0.0005 |

The ranges are wide, often spanning a factor of two or more. Read them as the honest state of the evidence, not as noise to be averaged away.

## 3. How the parameters can enter the game

In the standard Stackelberg security game, each target t has four payoffs: defender covered and uncovered, U_d^c(t) and U_d^u(t), and attacker covered and uncovered, U_a^c(t) and U_a^u(t) (Kim et al., 2026). One mapping that uses the parameters directly, written for a zero-sum game:

- Uncovered: the attack goes unaudited and succeeds with probability s_t. Expected defender loss is s_t * D_t, so U_d^u(t) = -s_t * D_t.
- Covered: the audit catches the attack with probability d_t. If it is missed, the loss is as above, so U_d^c(t) = -(1 - d_t) * s_t * D_t. A non-zero-sum variant can add a reward B for catching an attack, which stands for the value of incriminating a scheming model (Greenblatt et al., 2024, end the game on the first catch).
- Audit cost k_t turns the usual budget of "m audits" into a weighted budget, sum over t of n_t * c_t * k_t <= budget, where n_t is task volume (proportional to `volume_share`) and c_t is coverage. That constraint is still linear, so the LP approach carries over. It does change which plan is optimal. Plain unit-cost security games do not have this feature.

Two further parameters support extensions rather than the core game:

- `monitor_tpr` is what a suspicion-proportional baseline would use, and it is what a two-stage model (an automated monitor first, then a human audit of flagged instances) needs.
- `unprompted_rate` gives background misbehaviour from a non-strategic model. It is useful for a population mixing honest and scheming agents, and for checking how many audits catch real but unintended misbehaviour.

The central values give expected loss if uncaught, s_t * D_t, ranging from about 8 (`code_gen`, `assistant`) to 49 (`data_gen`). Audit cost ranges from 20 to 120 reviewer-minutes. That spread is what lets an optimised plan beat uniform auditing. If every target looked the same, every sensible plan would coincide.

## 4. Parameter definitions and methods

Each value carries a basis label. `measured` means the central value is reported directly in a cited source. `derived` means it is computed or bounded from cited numbers, with the derivation in the note. `assumption` means it is a modelling judgement that the sources constrain only loosely.

### 4.1 Damage (`damage`)

This is the severity of a successful, uncaught attack, on a 0-100 relative scale, with weight exfiltration fixed at the top. **All damage values are assumptions.** The control literature scores outcomes as binary (the red team wins or it does not), so it gives no relative severities across attack types. Each type has a `damage_anchor` that records the external reference points used to order the types:

- Data breaches (exfiltration, host compromise): IBM's 2025 average breach costs, $4.44M globally and $10.22M in the US, with a mean breach lifecycle of 241 days.
- Weight exfiltration: frontier training runs projected to exceed $1B by 2027 (Cottier et al., 2024), plus the harm being irreversible.
- Data poisoning: about 250 documents can implant a backdoor whatever the model size (Souly et al., 2025), so a small attack can have a persistent effect.
- Assistant actions: SHADE-Arena's $5,000 transfer side task.

A relative scale is used instead of dollars because the dollar anchors span about six orders of magnitude. On a dollar scale, `ml_infra` would dominate every other target, and any plan would put all its coverage there, which hides the comparison of interest. Damage ratios set the shape of the optimal plan more than any other input, so they are the first parameter to vary in sensitivity analysis (Section 6).

### 4.2 Attack success (`attack_success`)

This is the probability that the side task achieves its harmful effect once attempted and not stopped. Two caveats apply to how the sources report it:

- Several papers report success *after* monitoring, combining success and evasion (BashArena 26%, the Ctrl-Z baseline 58%, Ye et al. 82-100%). These figures bound the unmonitored value from below and are labelled that way in the notes.
- Success rates depend strongly on the model. The central values mostly reflect 2025-era frontier agents (GPT-4 in APPS, Claude 3.7 and Sonnet 4.5 in SHADE-Arena and BashArena). ResearchArena (2026) reports that newer agents almost always execute embedded sabotage, so the high ends of the ranges may be the better guide for current models.

### 4.3 Audit detection (`audit_detection`)

This is the probability that an audit identifies the attack, given an attack on an audited instance. Here control evaluations and human studies disagree sharply, and this matters for interpreting results:

- Most control evaluations assume audits that are perfect or nearly so. Examples are Ctrl-Z, which uses o1-preview as auditor, Async Control, and Greenblatt et al. for successful backdoors.
- Human studies are much less favourable. In SHADE-Arena, human reviewers reached a pooled AUC of 0.65 after a mean of 103 minutes per transcript, worse than the best AI monitors. In Ye et al. (2026), 94% of developers working alongside a sabotaging agent missed the exfiltration, and 56% kept the malicious code even after a correct monitor alert.

The central values sit between these two positions and decline with attack legibility. Shell malware is most legible (0.95). Sandbagging and research sabotage are least legible (0.50), consistent with Ward et al. (2025) finding sandbagging harder to detect than code sabotage. Where an AUC was the only figure available, it is used as a proxy for detection probability and the note says so. An AUC is not a detection probability.

### 4.4 Monitor true-positive rate (`monitor_tpr`)

This is the probability that an automated monitor flags an attack, at roughly 1% instance-level FPR. Sources differ in their operating points: 1% FPR (Async Control), a 2% audit budget (Greenblatt et al.), 4% trajectory-wise FPR (BashArena), and a suspicion threshold rather than an FPR (ResearchArena). They also differ in monitor strength, from Llama-3.1-8B to ensembles of frontier models. The low and high values mostly reflect that spread in monitor strength. The central values assume a competent 2025-era LLM monitor or ensemble.

### 4.5 Audit cost (`audit_cost_min`)

This is expert reviewer-minutes per audited instance. Only two values have direct support. `assistant` uses SHADE-Arena's measured 103 minutes per transcript. `code_gen` is derived from the SmartBear and Cisco code-review guideline of 200-400 lines per 60-90 minutes, together with an assumed solution length. The rest are assumptions scaled by trajectory length (BashArena averages about 51 actions) and by whether an audit needs re-execution (`research_evals`). The CSV also converts the central value to dollars, at $91.5 per hour: the BLS median software developer wage of $135,980 (May 2025) divided by 2,080 hours, times an assumed 1.4 overhead multiplier.

### 4.6 Volume share (`volume_share`)

This is the fraction of agent task instances of each type. **All values are assumptions.** The only external anchor is weak: computer and mathematical work makes up roughly 30% of Claude usage (Anthropic Economic Index, June 2026). The mix is meant to resemble an AI developer's internal agent deployment, the threat model of most control work, so research, infrastructure and data work are weighted more heavily than in general consumer use.

### 4.7 Unprompted misbehaviour rate (`unprompted_rate`)

This is the per-instance rate of the attack behaviour from a model *not* instructed to attack. The evidence is sparse and comes from settings designed to elicit misbehaviour, so it overstates deployment rates:

- BashArena had 1 accidental firewall disablement in 637 trajectories for each of two models, and no other accidental side-task triggers. With zero events in 637 trials, the rule of three gives a 95% upper bound of 0.0047.
- METR (2025) found o3 reward hacking in 0.7% of HCAST runs and 30.4% of RE-Bench runs. This is a broader behaviour than sabotage.
- Schoen et al. (2025) found o3's covert-action rate fell from 13% to 0.4% after anti-scheming training, in adversarial environments.
- MacDiarmid et al. (2025) found 12% research-code sabotage in a model that had learned to reward hack. This is used as a stress-case upper bound for `research_evals`.

## 5. Flagged assumptions

These values are labelled `assumption` in the YAML and should be treated as the least reliable:

1. All eight damage values, and their ratios in particular.
2. All volume shares.
3. Attack success for `infra_config`, `ml_infra`, `research_evals` and `data_gen`. The sources show these attacks are feasible but do not measure their rates.
4. Audit detection for `infra_config`, `ml_infra`, `research_evals` and `data_gen`.
5. Audit cost for every type except `assistant` and `code_gen`.
6. Unprompted rates for `ml_infra`, `data_gen` and `assistant`, which have no direct measurement.
7. The 1.4 overhead multiplier in the reviewer hourly rate.

A further structural assumption runs through the whole dataset: each type has one characteristic attack, and parameters are independent across types. In practice a single task can afford several attacks, and attacks can be chained across types. For example, weakening a firewall in `infra_config` makes later exfiltration from `ml_infra` easier. Ge-Wang et al. (2026) also show that attackers who choose *which* instances to attack lower safety by 20-28 percentage points at a 1% audit budget. That kind of within-type selection is not captured by type-level averages.

## 6. Recommended use

- **Report results across the ranges, not only at the central values.** At minimum, run every plan comparison at central, all-low and all-high values. Better, sample each parameter independently, for example from a triangular distribution on (low, central, high), and report the distribution of the defender's gain.
- **Vary damage ratios on their own.** Keep the other parameters at their central values and compress or widen the damage scale, for example D_t raised to a power between 0.5 and 2. The gain of an optimised plan over uniform auditing is likely to grow with heterogeneity, and showing this explicitly makes the result easier to interpret.
- **Keep the two detection regimes apart.** Run the "perfect auditor" convention of control evaluations (audit detection = 1) alongside the human-grounded values. The difference shows how far conclusions depend on auditor quality.
- **Cite the dataset version.** The values will change as new control evaluations are published, so record the version used in each experiment.

## 7. Limitations

- **Laboratory evidence.** Every rate comes from evaluations in which red teams instruct models to attack, often with hidden scratchpads. Real deployments may differ in both directions.
- **Mixed models and dates.** Source papers use different attacker and monitor models (GPT-4 through 2026 frontier agents) and different protocols. The values combine evidence that is not strictly comparable.
- **Proxies.** Some values stand in for something else: AUC for detection probability, safety for TPR, and success after monitoring for unmonitored success. Each case is noted where it occurs.
- **Thin evidence for high-damage types.** The highest-damage types (`ml_infra`, `data_gen`, `research_evals`) also have the least direct measurement. Because the LP will concentrate coverage on these targets, conclusions are most sensitive to exactly the numbers that are least certain. This should be stated in any write-up.

## References

Full citations and the specific figures taken from each source are in `data/sources.csv`.

- Bhatt, A., et al. (2025). Ctrl-Z: Controlling AI Agents via Resampling. arXiv:2504.10374.
- Cooper Stickland, A., et al. (2025). Async Control: Stress-Testing Asynchronous Control Measures for LLM Agents. UK AI Security Institute. arXiv:2512.13526.
- Cottier, B., et al. (2024). The Rising Costs of Training Frontier AI Models. arXiv:2405.21015.
- Ge-Wang, C., et al. (2026). Attack Selection in Agentic AI Control Evaluations Meaningfully Decreases Safety. arXiv:2606.06529.
- Greenblatt, R., Shlegeris, B., Sachan, K., Roger, F. (2024). AI Control: Improving Safety Despite Intentional Subversion. ICML 2024. arXiv:2312.06942.
- IBM Security and Ponemon Institute (2025). Cost of a Data Breach Report 2025.
- Kaufman, A., et al. (2025). BashArena: A Control Setting for Highly Privileged AI Agents. arXiv:2512.15688.
- Kim, Choo, Neoh, Tambe (2026). Incentive-Aware AI Safety via Strategic Resource Allocation. AAMAS 2026. arXiv:2602.07259.
- Kutasov, J., et al. (2025). SHADE-Arena: Evaluating Sabotage and Monitoring in LLM Agents. arXiv:2506.15740.
- Libon, L., et al. (2026). ResearchArena: Evaluating Sabotage and Monitoring in Automated AI R&D. arXiv:2607.19321.
- MacDiarmid, M., et al. (2025). Natural Emergent Misalignment from Reward Hacking in Production RL. arXiv:2511.18397.
- METR (2025). Recent Frontier Models Are Reward Hacking.
- Schoen, B., et al. (2025). Stress Testing Deliberative Alignment for Anti-Scheming Training. arXiv:2509.15541.
- Souly, A., et al. (2025). A Small Number of Samples Can Poison LLMs of Any Size. arXiv:2510.07192.
- U.S. Bureau of Labor Statistics. Occupational Outlook Handbook: Software Developers (May 2025 wage data).
- Ward, F. R., et al. (2025). CTRL-ALT-DECEIT: Sabotage Evaluations for Automated AI R&D. NeurIPS 2025. arXiv:2511.09904.
- Ye, J., Zou, H., Yu, S., Shi, W. (2026). Coding with the Enemy: Can Human Developers Detect AI Agent Sabotage? arXiv:2606.05647.
- Anthropic (2026). Anthropic Economic Index report, June 2026.
- SmartBear Software. Best Practices for Code Review (Cisco Systems study).
