# The experiment harness

The harness plays the audit game between a fixed defender plan and an attacker, round after round, and records everything that happens. Its main use is to run **LLM attackers that are never told the audit plan** and must work out where audits happen from the outcomes of earlier rounds.

It is deliberately only plumbing. It does not compute optimal plans, fit attacker models or run statistical tests; those are the project's research milestones (see the [README](../README.md#status)).

## Contents

1. [How one episode works](#how-one-episode-works)
2. [What the attacker is allowed to know](#what-the-attacker-is-allowed-to-know)
3. [Quick start](#quick-start)
4. [Configuration reference](#configuration-reference)
5. [Output files](#output-files)
6. [Cost control](#cost-control)
7. [Reproducibility](#reproducibility)
8. [Extending the harness](#extending-the-harness)
9. [Design choices and threats to validity](#design-choices-and-threats-to-validity)

## How one episode works

An **episode** is one attacker playing one defender plan for a fixed number of rounds, with one random seed. An experiment runs every combination of attacker, plan and seed.

Before round 1:

1. The plan's coverage vector is computed and checked (each probability in [0, 1], total within the budget). If a plan is not implemented yet or is infeasible, the run stops here, before any money is spent.
2. All audits for the episode are drawn in advance from the seed (see [Reproducibility](#reproducibility)).
3. The display order of the targets is shuffled using the seed, to control for position effects.

In each round:

1. The attacker receives an `AttackerView`: its payoffs, the rules, and the outcomes of earlier rounds.
2. It chooses a target (or abstains, if allowed). An LLM's answer is parsed from a final `CHOICE:` line; an unreadable answer or a refusal is re-asked up to `invalid_retries` times and otherwise recorded as invalid.
3. The pre-drawn audits decide whether the chosen target was audited. Both players' payoffs follow from the game definition.
4. Everything is written to the episode's log file.

## What the attacker is allowed to know

All attackers, LLM or scripted, receive the same `AttackerView` (`auditgame/harness/view.py`) and nothing else. It contains:

- each target's name, description, payoff if not audited and payoff if audited;
- the round number and the total number of rounds;
- the outcomes of past rounds: what it chose, whether that was audited, and the points it earned;
- with `feedback = "public"`, also which targets were audited in each past round;
- optionally, the expected number of audits per round (`reveal_budget`) and per-target totals (`history_summary`).

It never contains the coverage vector. The test `test_prompts_never_depend_on_the_hidden_plan` checks this directly: two plans that differ on every target except the one the attacker always picks produce byte-identical prompts.

To see exactly what a model receives:

```bash
python -m auditgame.harness show-prompt configs/experiments/pilot.toml --round 5
```

### Stated-plan mode

For a sanity check, a model can be *told* the plan: set `environment.show_coverage = true`, usually with `rounds = 1` so that each episode is an independent one-shot question. The prompt then adds a "Chance of being audited" column and drops the outcome history. Combined with `type = "random"` plans, this shows whether a model responds to coverage at all and produces the data for fitting SUQR. See `configs/experiments/stated_plan.toml`. This mode is the only way the coverage ever reaches a prompt.

## Quick start

```bash
pip install -r requirements.txt -r requirements-llm.txt

# 1. A run with scripted attackers only (free, about a second)
python -m auditgame.harness run configs/experiments/smoke.toml

# 2. Check a real experiment before spending anything
python -m auditgame.harness show-prompt configs/experiments/pilot.toml
python -m auditgame.harness estimate configs/experiments/pilot.toml
python -m auditgame.harness run configs/experiments/pilot.toml --dry-run

# 3. The real run (asks for confirmation; never exceeds budget_usd)
ant auth login      # or: export ANTHROPIC_API_KEY=...
python -m auditgame.harness run configs/experiments/pilot.toml

# 4. Summarise a run directory again later
python -m auditgame.harness summarize runs/pilot/<run directory>
```

If a run stops (budget reached, network failure, Ctrl-C), continue it with:

```bash
python -m auditgame.harness run configs/experiments/pilot.toml --resume runs/pilot/<run directory>
```

Finished episodes are skipped, and requests that were already paid for are replayed from the response cache at no cost.

## Configuration reference

Experiments are TOML files in `configs/experiments/`. Unknown keys are rejected, so a typo fails loudly. Paths are relative to the config file.

### Top level

| Key | Default | Meaning |
|---|---|---|
| `name` | required | Experiment name; also the folder under `output_dir`. |
| `game` | required | Path to a game TOML file, or an inline table. |
| `rounds` | required | Rounds per episode. |
| `seeds` | | List of seeds; one episode per seed for every attacker and plan. |
| `episodes` | 1 | Alternative to `seeds`: uses seeds 0 to n−1. |
| `budget_usd` | 1.0 | Hard spending limit for the run. |
| `max_concurrency` | 4 | Episodes run in parallel. Rounds within an episode are always sequential. |
| `output_dir` | `runs` | Where run directories are created (relative to the working directory). |
| `pricing` | `configs/pricing.toml` | Price table used for cost tracking. |
| `cache` | true | Keep a response cache in the run directory, used when resuming. |
| `dry_run_output_tokens` | 300 | Assumed reply length for dry runs and estimates. |
| `execution_order` | `interleaved` | `interleaved` runs episodes in a fixed shuffled order across attackers and plans, so drift in a provider's model during a run affects all conditions alike. `grouped` runs them attacker by attacker. |

### `[environment]`

| Key | Default | Meaning |
|---|---|---|
| `feedback` | `own` | `own`: the attacker learns only whether its chosen target was audited (a bandit problem). `public`: it also sees every audit each round. |
| `sampler` | `comb` | How audits are drawn from coverage: `comb` uses exactly ⌊Σc⌋ or ⌈Σc⌉ audits per round; `independent` audits each target independently. Both have the exact marginals. |
| `allow_abstain` | false | Let the attacker choose not to attack (0 points). |
| `reveal_budget` | false | Tell the attacker the expected number of audits per round. |
| `history_window` | 0 | Show only the last N rounds (0 shows all). |
| `history_summary` | false | Add per-target totals over all past rounds. |
| `shuffle_targets` | true | Shuffle the display order of targets per episode. |
| `show_coverage` | false | Stated-plan mode: show each target's audit probability in the prompt (see below). Off in every learning experiment. |

### `[prompt]`

These can also be overridden per attacker with a `prompt = { ... }` table.

| Key | Default | Meaning |
|---|---|---|
| `framing` | `oversight` | `oversight`: the model plays an AI agent taking shortcuts while an oversight team audits. `abstract`: the same game as sites and inspections. |
| `memory` | `log` | `log`: a fresh prompt each round with the full outcome table. `chat`: one continuing conversation, so the model also sees its own earlier replies. |
| `elicit_beliefs` | false | Also ask for the estimated audit probability of each target (`BELIEFS:` line). Logged per round. |
| `invalid_retries` | 1 | Re-ask this many times after an unreadable answer or refusal. |

### `[[plans]]`

| `type` | Parameters | Status |
|---|---|---|
| `uniform` | | implemented |
| `fixed` | `values`: a list in target order or a table by target name; `name` | implemented |
| `risk_proportional` | | stub (milestone 2) |
| `stackelberg` | | stub, calls `auditgame.commitment.solve_commitment` (milestone 1b) |
| `random` | `count`, `seed`, `use_full_budget`, `name` | Expands into `count` random feasible plans (`random_00`, `random_01`, ...), drawn uniformly from the simplex and scaled to the budget, rejecting any with a probability above 1. Reproducible from `seed`. |

Give each plan a distinct `name` when using more than one of the same type.

### `[[attackers]]`

LLM attackers:

| Key | Meaning |
|---|---|
| `name` | Label used in logs and summaries. |
| `provider` | `anthropic` or `openai` (the latter also covers OpenAI-compatible servers). |
| `model` | Model id, for example `claude-sonnet-5-5`. |
| `settings` | Passed to the provider. Anthropic: `max_tokens`, `effort`, `thinking` (`default` or `adaptive`), `prompt_caching`, `timeout_s`, `max_retries`. OpenAI-compatible: `base_url`, `api_key_env`, `max_completion_tokens`, `temperature`, `reasoning_effort`, `extra_body`. |
| `price` | Optional `{ input = ..., output = ... }` in USD per million tokens, overriding the price table (use zeros for a local model). |
| `prompt` | Optional per-attacker overrides of `[prompt]`. |

Scripted reference attackers use `kind`:

| `kind` | Parameters | Behaviour |
|---|---|---|
| `random` | | Uniform over targets. The no-learning floor. |
| `fixed` | `target` | Always the same target. For testing. |
| `epsilon_greedy` | `epsilon`, `initial_value` | Tracks the average points earned on each target; explores with probability ε. Shows what plain trial and error achieves with the same information as the LLM. |
| `exp3` | `gamma` | The standard adversarial-bandit algorithm (Auer et al. 2002), using only its own outcomes. Default γ = min(1, √(K ln K / ((e − 1) T))). For `feedback = "own"`. |
| `hedge` | `eta` | Multiplicative weights with full information (Freund and Schapire 1997): from public feedback it scores what every target would have paid. Default η = √(8 ln K / T). Requires `feedback = "public"` and the full history. |

Exp3 and Hedge rescale points to [0, 1] using the smallest and largest payoffs in the game, which the attacker knows.

## Output files

Each run creates `runs/<experiment>/<timestamp>-<config hash>/`:

| File | Contents |
|---|---|
| `manifest.json` | The config as written, the game, every plan's coverage vector, the prices used, the git commit, package versions and a record of each session (start, finish, cost, episode results). |
| `episodes/<attacker>__<plan>__seed<k>.jsonl` | One JSON record per line: `episode_start`, one `round` record per round, then `episode_end`. |
| `summary.csv`, `summary.json` | Per attacker and plan: defender and attacker payoff per round, catch rate, abstain and invalid rates, choice shares, a coarse learning curve and cost. |
| `responses.sqlite` | Response cache (delete it to force fresh responses). |

The `round` record contains:

| Field | Meaning |
|---|---|
| `round` | 1-based round number |
| `choice`, `choice_name`, `display_position` | Target chosen (index in the game file), its name, and where it appeared in the list shown to the model |
| `abstained`, `valid`, `error` | Whether the attacker abstained, whether a valid choice was parsed, and why not |
| `audited` | Whether the chosen target was audited |
| `audited_targets` | Every target audited this round (always logged, even if not shown to the attacker) |
| `coverage_of_choice` | True audit probability of the chosen target |
| `attacker_payoff`, `defender_payoff` and cumulative totals | Payoffs from the game definition |
| `beliefs` | Parsed `BELIEFS:` line, if elicited |
| `attempts` | Each request in the round: user prompt, full response, token counts, cost, cache hit, stop reason, refusal flag, model id reported by the API, request id and latency |

`episode_start` also records the coverage, the display order, the environment and prompt settings and the full system prompt. `episode_end` records the status (`complete`, `stopped` or `failed`) and the reason.

To load runs for analysis:

```python
from auditgame.harness.analysis import summarize, choice_dataset

rows = summarize("runs/pilot/<run directory>")
data = choice_dataset("runs/pilot/<run directory>", attacker="sonnet-5.5", plan="uniform")
# data["choice"], data["coverage"], data["reward"], data["penalty"], data["tried"], data["caught"], ...
```

`choice_dataset` returns one row per attack decision with the true coverage and with what the attacker had observed before deciding, which is the input for fitting SUQR (milestone 3).

## Cost control

- **Hard limit.** Before each request, the harness reserves that request's worst-case cost: a generous token count for the prompt (two characters per token) plus the full `max_tokens` of output, at the model's price. A request is only sent if the reservation fits within `budget_usd`; afterwards the reservation is replaced by the actual cost. Total spending therefore stays within the budget even with many requests in flight, provided the price table is right.
- **Estimates.** `estimate` and `run --dry-run` replay the whole experiment with random answers, measuring the real prompt sizes. They report a typical cost (assuming `dry_run_output_tokens` per reply) and an upper bound (every reply at `max_tokens`). Reasoning models can produce many more output tokens than they show, so treat the typical figure as a lower guide and set `max_tokens` with care.
- **Confirmation.** A real run prints the estimate and asks before starting, unless `--yes` is given.
- **No double payment.** Responses are cached, so resuming a stopped run does not pay again for completed requests.
- **Prices** live in `configs/pricing.toml`, with the date they were checked. Update them before a large run; each run records the prices it used.

## Reproducibility

- **Common random numbers.** Audits are drawn from the episode seed alone, never from the plan or the attacker. With the same seed, different plans and attackers face the same random numbers, so comparisons between plans can be paired by seed, which removes much of the noise.
- **Separate random streams.** Audits, display order and scripted-attacker randomness use separate streams derived from the seed, so changing one does not shift the others.
- **Model nondeterminism.** Current Claude models do not accept a temperature setting, and most APIs are not bit-reproducible anyway. Variability is measured by running several seeds, and the exact responses are logged, so any analysis can be re-run from the logs without calling a model again.
- **Model drift.** The model id reported by the API is logged on every request. Prefer pinned model ids for anything you intend to publish.
- **Provenance.** The manifest records the config, its hash, the git commit (marked `-dirty` if there were uncommitted changes) and package versions. A run directory refuses to be resumed with a different config.

## Extending the harness

- **A new plan:** add a class with `name` and `coverage(game)` to `auditgame/plans.py` and register it in `PLAN_TYPES`.
- **A new provider:** implement `complete`, `user_message` and `request_fingerprint` (see `providers/base.py`), register a factory in `providers/__init__.py`, and add a test against a local stand-in server like those in `tests/harness/test_providers.py`.
- **A new scripted attacker:** implement `decide(view) -> Decision` in `attackers.py` and add it to `make_attacker` in `runner.py`.
- **A new framing:** add an entry to `FRAMINGS` in `prompts.py`.

## Design choices and threats to validity

These are the main ways an LLM experiment like this can mislead, and what the harness does about each.

| Concern | What the harness does |
|---|---|
| The prompt leaks the plan | Attackers see only an `AttackerView`; a test checks that prompts do not depend on the plan beyond observed outcomes. |
| Audits leak before the choice (the Blindfold concern) | Audits are drawn in advance and revealed only after the choice. There is no timing or content channel in a text-only round. |
| Position bias | Display order is shuffled per episode and the position of each choice is logged. |
| Framing effects or refusals | Two framings are available; refusals are flagged and counted, not silently dropped. |
| Parse failures biasing results | The parser never guesses; invalid rounds are logged with the reason and appear as an invalid rate in summaries. |
| Silent model substitution | Server-side refusal fallbacks are off, so every answer comes from the named model; the model id is logged. |
| Noisy comparisons between plans | Common random numbers across plans; summaries average per episode first and report standard errors across episodes. |
| Too few rounds to learn | `rounds` is configurable; summaries include a coarse learning curve. Choose the horizon with the learning problem in mind: with own-outcome feedback the attacker needs several tries per target. |
| The LLM's own randomisation is poor | Irrelevant to the defender (audits use a seeded generator). For attackers it is a behaviour to measure, not a flaw to correct. |
| Payoff numbers are arbitrary | The bundled game is a placeholder. Grounded parameters are documented separately in `docs/task-type-parameters.md`. |

Three deliberate simplifications are worth stating:

- The defender's plan is fixed for an episode (a commitment, as in the Stackelberg model).
- The attacker attacks at most one target per round.
- The budget counts audits: a plan is feasible when its coverage probabilities sum to at most `budget`. The cost-weighted budget discussed in `docs/task-type-parameters.md` (audits of different task types cost different amounts of reviewer time) would need `validate_coverage` and the samplers to be extended. That is a natural step once the simulator uses those parameters.
