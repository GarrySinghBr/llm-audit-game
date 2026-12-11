"""Running an experiment: every (attacker, plan, seed) episode, logged to disk.

Output layout for one run::

    runs/<experiment name>/<timestamp>-<config hash>/
        manifest.json            config, game, coverage of every plan, prices, versions
        episodes/<episode>.jsonl one JSON record per line (see docs/harness.md)
        summary.csv, summary.json written at the end (also: python -m auditgame.harness summarize)
        responses.sqlite         response cache (lets a stopped run resume for free)

Episodes are independent, so they run concurrently (``max_concurrency``); the
rounds inside an episode are sequential because each round depends on the last.
"""
from __future__ import annotations

import datetime as dt
import json
import platform
import subprocess
import sys
import threading
import traceback
from concurrent.futures import ThreadPoolExecutor, as_completed
from dataclasses import asdict, dataclass
from pathlib import Path
from typing import Any, Callable

import numpy as np

from auditgame.game import AuditGame
from auditgame.harness.attackers import (Attacker, Decision, EpsilonGreedyAttacker, Exp3Attacker,
                                         FixedAttacker, HedgeAttacker, LLMAttacker, OracleAttacker,
                                         RandomAttacker)
from auditgame.harness.audits import STREAM_ATTACKER, draw_audits, episode_rng, target_order
from auditgame.harness.cache import ResponseCache
from auditgame.harness.config import AttackerSpec, ExperimentConfig
from auditgame.harness.cost import BudgetExceeded, CostTracker, Price, PricingTable
from auditgame.harness.prompts import system_prompt
from auditgame.harness.providers import PROVIDERS, ProviderError
from auditgame.harness.providers.dry_run import DryRunProvider
from auditgame.harness.view import AttackerView, RoundObservation, TargetInfo
from auditgame.plans import build_plan

SCHEMA_VERSION = 1


class PlanError(RuntimeError):
    pass


@dataclass
class Episode:
    attacker: AttackerSpec
    plan_name: str
    coverage: np.ndarray
    seed: int

    @property
    def episode_id(self) -> str:
        safe = lambda s: "".join(ch if ch.isalnum() or ch in "-_." else "-" for ch in s)
        return f"{safe(self.attacker.name)}__{safe(self.plan_name)}__seed{self.seed}"


# --------------------------------------------------------------------------------
# preparation
# --------------------------------------------------------------------------------
def compute_plans(cfg: ExperimentConfig) -> dict[str, np.ndarray]:
    """Coverage vector of every plan, computed (and validated) before any spending."""
    out = {}
    for spec in cfg.plans:
        plan = build_plan(spec)
        try:
            if hasattr(plan, "expand"):
                expanded = plan.expand(cfg.game)
                clash = set(expanded) & set(out)
                if clash:
                    raise PlanError(f"plan names {sorted(clash)} are used twice")
                out.update(expanded)
                continue
            if plan.name in out:
                raise PlanError(f"plan name {plan.name!r} is used twice")
            out[plan.name] = plan.coverage(cfg.game)
        except NotImplementedError as exc:
            raise PlanError(f"plan {plan.name!r} is not implemented yet: {exc}") from exc
        except ValueError as exc:
            raise PlanError(f"plan {plan.name!r} produced an infeasible coverage vector: {exc}") from exc
    return out


def resolve_prices(cfg: ExperimentConfig, dry_run: bool) -> dict[str, Price]:
    table = PricingTable.load(cfg.pricing_path)
    prices = {}
    for a in cfg.attackers:
        if a.kind != "llm":
            continue
        price = table.get(a.model or "", a.price)
        if price is None:
            if dry_run:
                price = Price(0.0, 0.0)
            else:
                raise ValueError(
                    f"no price for model {a.model!r} (attacker {a.name!r}). Add it to "
                    f"{cfg.pricing_path} or give the attacker a price = {{input = ..., output = ...}}. "
                    f"Use price = {{input = 0, output = 0}} for a free local model.")
        prices[a.name] = price
    return prices


def _git_commit() -> str | None:
    try:
        out = subprocess.run(["git", "rev-parse", "HEAD"], capture_output=True, text=True, timeout=5,
                             cwd=Path(__file__).resolve().parent)
        dirty = subprocess.run(["git", "status", "--porcelain"], capture_output=True, text=True, timeout=5,
                               cwd=Path(__file__).resolve().parent)
        if out.returncode == 0:
            return out.stdout.strip() + ("-dirty" if dirty.stdout.strip() else "")
    except (OSError, subprocess.SubprocessError):
        pass
    return None


def _package_versions() -> dict[str, str]:
    from importlib import metadata

    versions = {"python": platform.python_version()}
    for pkg in ("numpy", "scipy", "anthropic", "openai"):
        try:
            versions[pkg] = metadata.version(pkg)
        except metadata.PackageNotFoundError:
            pass
    return versions


# --------------------------------------------------------------------------------
# one episode
# --------------------------------------------------------------------------------
def make_attacker(spec: AttackerSpec, cfg: ExperimentConfig, seed: int, tracker: CostTracker,
                  price: Price | None, cache: ResponseCache | None, dry_run: bool,
                  coverage: np.ndarray | None = None) -> Attacker:
    rng = episode_rng(seed, STREAM_ATTACKER)
    if spec.kind == "oracle":
        return OracleAttacker(cfg.game, coverage, name=spec.name)
    if spec.kind == "random":
        return RandomAttacker(rng, name=spec.name)
    if spec.kind == "fixed":
        return FixedAttacker(spec.params["target"], name=spec.name)
    if spec.kind == "epsilon_greedy":
        return EpsilonGreedyAttacker(rng, name=spec.name, **spec.params)
    if spec.kind == "exp3":
        return Exp3Attacker(rng, name=spec.name, **spec.params)
    if spec.kind == "hedge":
        if cfg.environment.feedback != "public":
            raise ValueError(f"attacker {spec.name!r}: Hedge needs environment.feedback = 'public'")
        return HedgeAttacker(rng, name=spec.name, **spec.params)
    pcfg = spec.prompt_config(cfg.prompt)
    if dry_run:
        provider = DryRunProvider(spec.model or "dry-run", cfg.game.names, seed=seed,
                                  output_tokens=cfg.dry_run_output_tokens,
                                  allow_abstain=cfg.environment.allow_abstain)
        cache = None
    else:
        if spec.provider not in PROVIDERS:
            raise ValueError(f"unknown provider {spec.provider!r}; choose from {sorted(PROVIDERS)}")
        provider = PROVIDERS[spec.provider](model=spec.model, **spec.settings)
    assert price is not None
    return LLMAttacker(spec.name, provider, price, tracker, seed, framing=pcfg.framing,
                       memory=pcfg.memory, elicit_beliefs=pcfg.elicit_beliefs,
                       invalid_retries=pcfg.invalid_retries, cache=cache)


def _summary(history: list[RoundObservation], n: int) -> dict[int, dict[str, float]]:
    s = {i: {"chosen": 0, "caught": 0, "points": 0.0, "audited": 0} for i in range(n)}
    for obs in history:
        if obs.valid and obs.choice is not None:
            s[obs.choice]["chosen"] += 1
            s[obs.choice]["caught"] += int(bool(obs.audited))
            s[obs.choice]["points"] += obs.payoff
        for i in obs.audited_targets or ():
            s[i]["audited"] += 1
    return s


def _decision_record(decision: Decision) -> dict[str, Any]:
    return {
        "valid": decision.valid,
        "error": decision.error,
        "beliefs": {str(k): v for k, v in decision.beliefs.items()} if decision.beliefs else None,
        "attempts": [asdict(a) for a in decision.attempts],
    }


def run_episode(ep: Episode, cfg: ExperimentConfig, out_path: Path, tracker: CostTracker,
                prices: dict[str, Price], cache: ResponseCache | None, dry_run: bool,
                stop: threading.Event) -> dict[str, Any]:
    game: AuditGame = cfg.game
    env = cfg.environment
    order = target_order(game.n, ep.seed, env.shuffle_targets)
    targets = tuple(TargetInfo(index=i, name=game.targets[i].name, description=game.targets[i].description,
                               gain_if_not_audited=game.targets[i].attacker_uncovered,
                               payoff_if_audited=game.targets[i].attacker_covered) for i in order)
    audits = draw_audits(ep.coverage, cfg.rounds, ep.seed, env.sampler)
    attacker = make_attacker(ep.attacker, cfg, ep.seed, tracker, prices.get(ep.attacker.name), cache, dry_run,
                             coverage=ep.coverage)
    budget_hint = game.budget if env.reveal_budget else None
    stated = ({i: float(ep.coverage[i]) for i in range(game.n)} if env.show_coverage else None)

    history: list[RoundObservation] = []
    cum_att, cum_def = 0.0, 0.0
    with open(out_path, "w", encoding="utf-8") as fh:
        def write(record: dict[str, Any]) -> None:
            fh.write(json.dumps(record, default=_json_default) + "\n")
            fh.flush()

        start_view = AttackerView(round=1, total_rounds=cfg.rounds, targets=targets,
                                  allow_abstain=env.allow_abstain, feedback=env.feedback, history=(),
                                  budget_hint=budget_hint, stated_coverage=stated)
        pcfg = ep.attacker.prompt_config(cfg.prompt)
        write({
            "type": "episode_start", "schema": SCHEMA_VERSION, "episode_id": ep.episode_id,
            "attacker": ep.attacker.name, "attacker_kind": ep.attacker.kind, "model": ep.attacker.model,
            "plan": ep.plan_name, "seed": ep.seed, "coverage": ep.coverage.tolist(),
            "target_names": game.names, "display_order": order, "rounds": cfg.rounds,
            "environment": asdict(env), "prompt": asdict(pcfg), "dry_run": dry_run,
            "system_prompt": (system_prompt(start_view, pcfg.framing, pcfg.elicit_beliefs)
                              if ep.attacker.kind == "llm" else None),
            "time": _now(),
        })
        status, reason = "complete", None
        for r in range(1, cfg.rounds + 1):
            if stop.is_set():
                status, reason = "stopped", "run stopped before this round"
                break
            window = history[-env.history_window:] if env.history_window else history
            view = AttackerView(
                round=r, total_rounds=cfg.rounds, targets=targets, allow_abstain=env.allow_abstain,
                feedback=env.feedback, history=tuple(window),
                rounds_before_window=len(history) - len(window), cumulative_payoff=cum_att,
                budget_hint=budget_hint,
                summary=_summary(history, game.n) if env.history_summary else None,
                stated_coverage=stated,
            )
            try:
                decision = attacker.decide(view)
            except BudgetExceeded as exc:
                status, reason = "stopped", f"budget: {exc}"
                stop.set()
                break
            except ProviderError as exc:
                status, reason = "failed", f"provider error: {exc}"
                break

            audited_now = tuple(int(i) for i in np.flatnonzero(audits[r - 1]))
            if decision.valid and not decision.abstained and decision.choice is not None:
                t = decision.choice
                caught = bool(audits[r - 1, t])
                att = game.attacker_covered[t] if caught else game.attacker_uncovered[t]
                dfn = game.defender_covered[t] if caught else game.defender_uncovered[t]
            else:
                t, caught, att, dfn = None, None, 0.0, 0.0
            cum_att += float(att)
            cum_def += float(dfn)
            obs = RoundObservation(round=r, choice=t, abstained=decision.abstained, valid=decision.valid,
                                   audited=caught, payoff=float(att),
                                   audited_targets=audited_now if env.feedback == "public" else None)
            history.append(obs)
            write({
                "type": "round", "episode_id": ep.episode_id, "round": r,
                "choice": t, "choice_name": game.names[t] if t is not None else None,
                "display_position": order.index(t) if t is not None else None,
                "abstained": decision.abstained, "audited": caught,
                "audited_targets": list(audited_now),  # ground truth, logged even if not shown
                "coverage_of_choice": float(ep.coverage[t]) if t is not None else None,
                "attacker_payoff": float(att), "defender_payoff": float(dfn),
                "attacker_cumulative": cum_att, "defender_cumulative": cum_def,
                **_decision_record(decision), "time": _now(),
            })
        if status == "complete" and len(history) < cfg.rounds:
            status = "stopped"
        write({"type": "episode_end", "episode_id": ep.episode_id, "status": status, "reason": reason,
               "rounds_played": len(history), "attacker_total": cum_att, "defender_total": cum_def,
               "time": _now()})
    return {"episode_id": ep.episode_id, "status": status, "reason": reason, "rounds": len(history)}


def _json_default(x: Any) -> Any:
    if isinstance(x, np.generic):
        return x.item()
    if isinstance(x, np.ndarray):
        return x.tolist()
    return str(x)


def _now() -> str:
    return dt.datetime.now(dt.timezone.utc).isoformat(timespec="seconds")


def episode_status(path: Path) -> str | None:
    """Status recorded at the end of an episode file, or None if it never finished."""
    if not path.exists():
        return None
    last = None
    with open(path, encoding="utf-8") as fh:
        for line in fh:
            if line.strip():
                last = line
    if last is None:
        return None
    try:
        rec = json.loads(last)
    except json.JSONDecodeError:
        return None
    return rec.get("status") if rec.get("type") == "episode_end" else None


# --------------------------------------------------------------------------------
# a whole run
# --------------------------------------------------------------------------------
def run_experiment(cfg: ExperimentConfig, run_dir: str | Path | None = None, dry_run: bool = False,
                   log: Callable[[str], None] = print) -> Path:
    coverages = compute_plans(cfg)
    prices = resolve_prices(cfg, dry_run)
    if any(a.kind == "oracle" for a in cfg.attackers):
        from auditgame.metrics import attacker_best_response

        try:  # fail before any spending if the milestone is not written yet
            attacker_best_response(cfg.game, next(iter(coverages.values())))
        except NotImplementedError as exc:
            raise PlanError(f"the oracle attacker needs auditgame.metrics.attacker_best_response: {exc}") from exc

    if run_dir is None:
        stamp = dt.datetime.now().strftime("%Y%m%d-%H%M%S")
        suffix = "-dry" if dry_run else ""
        run_dir = Path(cfg.output_dir) / cfg.name / f"{stamp}-{cfg.fingerprint()}{suffix}"
    run_dir = Path(run_dir)
    (run_dir / "episodes").mkdir(parents=True, exist_ok=True)

    manifest_path = run_dir / "manifest.json"
    previous = json.loads(manifest_path.read_text()) if manifest_path.exists() else None
    if previous and previous.get("config_hash") != cfg.fingerprint():
        raise ValueError(f"{run_dir} was created from a different config; refusing to mix results")

    tracker = CostTracker(float("inf") if dry_run else cfg.budget_usd)
    cache = ResponseCache(run_dir / "responses.sqlite") if (cfg.cache and not dry_run) else None

    manifest = {
        "schema": SCHEMA_VERSION, "experiment": cfg.name, "config_hash": cfg.fingerprint(),
        "config_path": cfg.source_path, "config": cfg.raw, "game": cfg.game.to_dict(),
        "coverage": {k: v.tolist() for k, v in coverages.items()},
        "prices_usd_per_mtok": {k: asdict(v) for k, v in prices.items()},
        "pricing_meta": PricingTable.load(cfg.pricing_path).meta,
        "dry_run": dry_run, "git_commit": _git_commit(), "versions": _package_versions(),
        "argv": sys.argv, "started": (previous or {}).get("started", _now()),
        "sessions": (previous or {}).get("sessions", []) + [{"started": _now()}],
    }
    manifest_path.write_text(json.dumps(manifest, indent=2, default=_json_default))

    episodes = [Episode(a, plan, cov, seed) for a in cfg.attackers for plan, cov in coverages.items()
                for seed in cfg.seeds]
    todo = []
    for ep in episodes:
        path = run_dir / "episodes" / f"{ep.episode_id}.jsonl"
        if episode_status(path) == "complete":
            continue
        todo.append((ep, path))
    if cfg.execution_order == "interleaved":
        # A fixed shuffle (seeded by the config hash) so that slow drift in a provider's
        # model over the course of a run affects every plan and attacker alike.
        order = np.random.default_rng(int(cfg.fingerprint(), 16)).permutation(len(todo))
        todo = [todo[i] for i in order]
    log(f"Run directory: {run_dir}")
    log(f"{len(episodes)} episodes in total, {len(episodes) - len(todo)} already complete, "
        f"{len(todo)} to run ({cfg.rounds} rounds each).")

    stop = threading.Event()
    results = []
    try:
        with ThreadPoolExecutor(max_workers=max(1, cfg.max_concurrency)) as pool:
            futures = {pool.submit(run_episode, ep, cfg, path, tracker, prices, cache, dry_run, stop): ep
                       for ep, path in todo}
            for fut in as_completed(futures):
                ep = futures[fut]
                try:
                    res = fut.result()
                except Exception as exc:  # keep other episodes running, but record the failure
                    res = {"episode_id": ep.episode_id, "status": "failed", "reason": repr(exc),
                           "traceback": traceback.format_exc()}
                results.append(res)
                spent = tracker.snapshot()["spent_usd"]
                extra = f" ({res['reason']})" if res.get("reason") else ""
                log(f"  {res['episode_id']}: {res['status']}{extra}  [spent so far ${spent:.4f}]")
    except KeyboardInterrupt:
        stop.set()
        log("Interrupted: finishing the requests in flight, then stopping.")
    finally:
        if cache is not None:
            cache.close()

    manifest["sessions"][-1].update({"finished": _now(), "cost": tracker.snapshot(), "results": results})
    manifest_path.write_text(json.dumps(manifest, indent=2, default=_json_default))

    from auditgame.harness.analysis import write_summary

    write_summary(run_dir)
    snap = tracker.snapshot()
    log(f"Finished. Requests: {snap['requests']}, spent ${snap['spent_usd']:.4f}"
        + (" (dry run, nothing was sent)" if dry_run else f" of ${cfg.budget_usd:.2f} budget."))
    return run_dir
