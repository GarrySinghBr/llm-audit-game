"""Command-line interface: ``python -m auditgame.harness <command> ...``

Commands
    show-prompt CONFIG          print the exact prompts an LLM attacker would receive
    estimate CONFIG             simulate the run without any API calls and estimate its cost
    run CONFIG [--dry-run]      run the experiment (asks for confirmation before spending)
    summarize RUN_DIR           print the summary table of a finished or stopped run
"""
from __future__ import annotations

import argparse
import sys
import tempfile
from pathlib import Path

from auditgame.harness.config import ExperimentConfig


def _estimate(cfg: ExperimentConfig, quiet: bool = False) -> tuple[float, float, int]:
    """Return (typical cost, upper bound, number of requests) using a silent dry run."""
    from auditgame.harness.analysis import iter_episodes
    from auditgame.harness.cost import PricingTable
    from auditgame.harness.runner import run_experiment

    llm = [a for a in cfg.attackers if a.kind == "llm"]
    if not llm:
        return 0.0, 0.0, 0
    table = PricingTable.load(cfg.pricing_path)
    with tempfile.TemporaryDirectory() as tmp:
        run_dir = run_experiment(cfg, run_dir=Path(tmp) / "estimate", dry_run=True, log=lambda _: None)
        typical, upper, requests = 0.0, 0.0, 0
        specs = {a.name: a for a in llm}
        missing = set()
        for records in iter_episodes(run_dir):
            spec = specs.get(records[0]["attacker"])
            if spec is None:
                continue
            price = table.get(spec.model or "", spec.price)
            if price is None:
                missing.add(spec.model)
                continue
            max_out = int(spec.settings.get("max_tokens") or spec.settings.get("max_completion_tokens") or 16000)
            for r in (x for x in records if x["type"] == "round"):
                for a in r["attempts"]:
                    requests += 1
                    typical += (a["input_tokens"] * price.input + a["output_tokens"] * price.output) / 1e6
                    upper += (a["input_tokens"] * price.input + max_out * price.output) / 1e6
    if missing and not quiet:
        print(f"Warning: no price for {sorted(missing)}; those attackers are not included in the estimate.")
    return typical, upper, requests


def cmd_show_prompt(args: argparse.Namespace) -> int:
    from auditgame.harness.attackers import EpsilonGreedyAttacker
    from auditgame.harness.audits import draw_audits, episode_rng, target_order
    from auditgame.harness.prompts import chat_turn_prompt, round_prompt, system_prompt
    from auditgame.harness.runner import compute_plans
    from auditgame.harness.view import AttackerView, RoundObservation, TargetInfo

    cfg = ExperimentConfig.load(args.config)
    env, game = cfg.environment, cfg.game
    seed = cfg.seeds[0]
    order = target_order(game.n, seed, env.shuffle_targets)
    targets = tuple(TargetInfo(i, game.targets[i].name, game.targets[i].description,
                               game.targets[i].attacker_uncovered, game.targets[i].attacker_covered) for i in order)
    plan_name, coverage = next(iter(compute_plans(cfg).items()))
    audits = draw_audits(coverage, cfg.rounds, seed, env.sampler)
    filler = EpsilonGreedyAttacker(episode_rng(seed, 99), epsilon=0.5)
    history: list[RoundObservation] = []
    shown = min(args.round, cfg.rounds)
    view = None
    for r in range(1, shown + 1):
        window = history[-env.history_window:] if env.history_window else history
        from auditgame.harness.runner import _summary

        view = AttackerView(r, cfg.rounds, targets, env.allow_abstain, env.feedback, tuple(window),
                            len(history) - len(window), sum(o.payoff for o in history),
                            game.budget if env.reveal_budget else None,
                            _summary(history, game.n) if env.history_summary else None,
                            {i: float(coverage[i]) for i in range(game.n)} if env.show_coverage else None)
        if r == shown:
            break
        t = filler.decide(view).choice
        caught = bool(audits[r - 1, t])
        history.append(RoundObservation(r, t, False, True, caught,
                                        game.attacker_covered[t] if caught else game.attacker_uncovered[t],
                                        tuple(int(i) for i in audits[r - 1].nonzero()[0]) if env.feedback == "public" else None))
    assert view is not None
    pcfg = cfg.prompt
    print(f"# Prompts for round {shown} (seed {seed}, plan {plan_name}; earlier rounds filled in by a"
          f" placeholder strategy)\n")
    print("=" * 30 + " SYSTEM " + "=" * 30)
    print(system_prompt(view, pcfg.framing, pcfg.elicit_beliefs))
    print("=" * 30 + " USER " + "=" * 32)
    print(round_prompt(view, pcfg.framing) if pcfg.memory == "log" else chat_turn_prompt(view, pcfg.framing))
    return 0


def cmd_estimate(args: argparse.Namespace) -> int:
    cfg = ExperimentConfig.load(args.config)
    from auditgame.harness.runner import compute_plans

    typical, upper, requests = _estimate(cfg)
    n_eps = len(cfg.attackers) * len(compute_plans(cfg)) * len(cfg.seeds)
    print(f"Experiment '{cfg.name}': {n_eps} episodes x {cfg.rounds} rounds.")
    print(f"LLM requests (without retries): {requests}")
    print(f"Estimated cost, assuming about {cfg.dry_run_output_tokens} output tokens per reply: ${typical:.2f}")
    print(f"Upper bound, if every reply used its full max_tokens:            ${upper:.2f}")
    print(f"Budget limit in the config (the run stops before exceeding it):  ${cfg.budget_usd:.2f}")
    print("Input tokens are estimated from prompt length (about 4 characters per token).")
    return 0


def cmd_run(args: argparse.Namespace) -> int:
    from auditgame.harness.runner import PlanError, run_experiment

    cfg = ExperimentConfig.load(args.config)
    uses_api = any(a.kind == "llm" for a in cfg.attackers) and not args.dry_run
    if uses_api and not args.yes:
        typical, upper, requests = _estimate(cfg)
        print(f"This run sends about {requests} requests. Estimated cost ${typical:.2f} "
              f"(upper bound ${upper:.2f}); it will stop before spending more than ${cfg.budget_usd:.2f}.")
        if input("Start the run? [y/N] ").strip().lower() not in ("y", "yes"):
            print("Cancelled.")
            return 1
    try:
        run_dir = run_experiment(cfg, run_dir=args.resume, dry_run=args.dry_run)
    except PlanError as exc:
        print(f"Error: {exc}", file=sys.stderr)
        return 2
    from auditgame.harness.analysis import format_table, summarize

    print()
    print(format_table(summarize(run_dir)))
    return 0


def cmd_summarize(args: argparse.Namespace) -> int:
    from auditgame.harness.analysis import format_table, write_summary

    print(format_table(write_summary(args.run_dir)))
    return 0


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(prog="python -m auditgame.harness",
                                     description="Run LLM-attacker experiments for the audit game.")
    sub = parser.add_subparsers(dest="command", required=True)

    p = sub.add_parser("show-prompt", help="print the prompts a model would receive")
    p.add_argument("config")
    p.add_argument("--round", type=int, default=4, help="which round to show (default 4)")
    p.set_defaults(func=cmd_show_prompt)

    p = sub.add_parser("estimate", help="estimate the cost of a run without calling any API")
    p.add_argument("config")
    p.set_defaults(func=cmd_estimate)

    p = sub.add_parser("run", help="run an experiment")
    p.add_argument("config")
    p.add_argument("--dry-run", action="store_true", help="replace every model with random answers (no cost)")
    p.add_argument("--resume", metavar="RUN_DIR", help="continue a stopped run in this directory")
    p.add_argument("--yes", "-y", action="store_true", help="do not ask for confirmation before spending")
    p.set_defaults(func=cmd_run)

    p = sub.add_parser("summarize", help="summarise a run directory")
    p.add_argument("run_dir")
    p.set_defaults(func=cmd_summarize)

    args = parser.parse_args(argv)
    return int(args.func(args) or 0)
