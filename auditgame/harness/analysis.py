"""Reading run logs back and computing descriptive summaries.

This module only describes what happened in a run (averages, rates, learning
curves, cost). Statistical comparisons between plans, and fitting attacker
models, are left to the analysis notebooks and ``auditgame/suqr.py``.

All numbers are averaged per episode first and then across episodes, so every
episode counts equally and the standard error reflects variation between
independent episodes (rounds within an episode are not independent).
"""
from __future__ import annotations

import csv
import json
from collections import defaultdict
from pathlib import Path
from typing import Any, Iterator

import numpy as np


def iter_episodes(run_dir: str | Path) -> Iterator[list[dict[str, Any]]]:
    """Yield the records of each episode file in a run directory."""
    for path in sorted((Path(run_dir) / "episodes").glob("*.jsonl")):
        with open(path, encoding="utf-8") as fh:
            records = [json.loads(line) for line in fh if line.strip()]
        if records:
            yield records


def _mean_se(values: list[float]) -> tuple[float, float]:
    if not values:
        return float("nan"), float("nan")
    arr = np.asarray(values, dtype=float)
    se = float(arr.std(ddof=1) / np.sqrt(arr.size)) if arr.size > 1 else float("nan")
    return float(arr.mean()), se


def summarize(run_dir: str | Path, blocks: int = 4) -> list[dict[str, Any]]:
    """One row per (attacker, plan) cell with per-round averages and rates.

    ``blocks`` splits each episode into equal parts for a coarse learning curve:
    the defender's average payoff per round in each part.
    """
    cells: dict[tuple[str, str], list[dict[str, Any]]] = defaultdict(list)
    for records in iter_episodes(run_dir):
        start = records[0]
        rounds = [r for r in records if r["type"] == "round"]
        end = next((r for r in records if r["type"] == "episode_end"), None)
        attacks = [r for r in rounds if r["choice"] is not None]
        n_targets = len(start["target_names"])
        choice_counts = np.zeros(n_targets)
        for r in attacks:
            choice_counts[r["choice"]] += 1
        curve = []
        if len(rounds) >= blocks:
            for part in np.array_split(np.arange(len(rounds)), blocks):
                curve.append(float(np.mean([rounds[i]["defender_payoff"] for i in part])))
        else:
            curve = [float("nan")] * blocks
        cells[(start["attacker"], start["plan"])].append({
            "status": end["status"] if end else "incomplete",
            "rounds": len(rounds),
            "defender_per_round": float(np.mean([r["defender_payoff"] for r in rounds])) if rounds else float("nan"),
            "attacker_per_round": float(np.mean([r["attacker_payoff"] for r in rounds])) if rounds else float("nan"),
            "catch_rate": float(np.mean([bool(r["audited"]) for r in attacks])) if attacks else float("nan"),
            "abstain_rate": float(np.mean([r["abstained"] for r in rounds])) if rounds else float("nan"),
            "invalid_rate": float(np.mean([not r["valid"] for r in rounds])) if rounds else float("nan"),
            "retry_rate": float(np.mean([len(r["attempts"]) > 1 for r in rounds])) if rounds else float("nan"),
            "cost_usd": float(sum(a["cost_usd"] for r in rounds for a in r["attempts"])),
            "choice_share": (choice_counts / choice_counts.sum()).tolist() if attacks else [float("nan")] * n_targets,
            "curve": curve,
            "target_names": start["target_names"],
            "coverage": start["coverage"],
        })

    rows = []
    for (attacker, plan), eps in sorted(cells.items()):
        complete = [e for e in eps if e["status"] == "complete"]
        use = complete or eps
        row: dict[str, Any] = {"attacker": attacker, "plan": plan, "episodes": len(eps),
                               "complete": len(complete), "rounds_per_episode": use[0]["rounds"]}
        for key in ("defender_per_round", "attacker_per_round", "catch_rate", "abstain_rate",
                    "invalid_rate", "retry_rate"):
            m, se = _mean_se([e[key] for e in use if not np.isnan(e[key])])
            row[key], row[key + "_se"] = m, se
        row["cost_usd"] = float(sum(e["cost_usd"] for e in eps))
        names = use[0]["target_names"]
        shares = _nanmean_rows([e["choice_share"] for e in use])
        row["choice_share"] = {n: round(float(s), 4) for n, s in zip(names, shares)}
        row["coverage"] = {n: round(float(c), 4) for n, c in zip(names, use[0]["coverage"])}
        row["learning_curve"] = [round(float(x), 4) for x in _nanmean_rows([e["curve"] for e in use])]
        rows.append(row)
    return rows


def _nanmean_rows(rows: list[list[float]]) -> np.ndarray:
    """Column means ignoring NaN, returning NaN (without a warning) for empty columns."""
    arr = np.array(rows, dtype=float)
    counts = np.sum(~np.isnan(arr), axis=0)
    sums = np.nansum(arr, axis=0)
    with np.errstate(invalid="ignore", divide="ignore"):
        return np.where(counts > 0, sums / np.maximum(counts, 1), np.nan)


def format_table(rows: list[dict[str, Any]]) -> str:
    if not rows:
        return "No episodes found."
    header = ["attacker", "plan", "done", "defender/round", "attacker/round", "catch rate", "invalid", "cost $"]
    lines = []
    for r in rows:
        lines.append([
            r["attacker"], r["plan"], f"{r['complete']}/{r['episodes']}",
            _pm(r["defender_per_round"], r["defender_per_round_se"]),
            _pm(r["attacker_per_round"], r["attacker_per_round_se"]),
            _pm(r["catch_rate"], r["catch_rate_se"], pct=True),
            f"{100 * r['invalid_rate']:.1f}%" if not np.isnan(r["invalid_rate"]) else "-",
            f"{r['cost_usd']:.4f}",
        ])
    widths = [max(len(str(x)) for x in col) for col in zip(header, *lines)]
    fmt = "  ".join("{:<" + str(w) + "}" for w in widths)
    out = [fmt.format(*header), fmt.format(*["-" * w for w in widths])]
    out += [fmt.format(*line) for line in lines]
    out.append("")
    out.append("Values are means over episodes, +/- one standard error across episodes.")
    return "\n".join(out)


def _pm(m: float, se: float, pct: bool = False) -> str:
    if np.isnan(m):
        return "-"
    if pct:
        return f"{100 * m:.1f}%" + (f" +/- {100 * se:.1f}" if not np.isnan(se) else "")
    return f"{m:.3f}" + (f" +/- {se:.3f}" if not np.isnan(se) else "")


def write_summary(run_dir: str | Path) -> list[dict[str, Any]]:
    run_dir = Path(run_dir)
    rows = summarize(run_dir)
    (run_dir / "summary.json").write_text(json.dumps(rows, indent=2))
    flat_keys = [k for k in (rows[0].keys() if rows else []) if not isinstance(rows[0][k], (dict, list))]
    with open(run_dir / "summary.csv", "w", newline="") as fh:
        writer = csv.DictWriter(fh, fieldnames=flat_keys)
        writer.writeheader()
        for r in rows:
            writer.writerow({k: r[k] for k in flat_keys})
    return rows


def choice_dataset(run_dir: str | Path, attacker: str | None = None, plan: str | None = None,
                   complete_only: bool = True) -> dict[str, np.ndarray]:
    """Every valid attack decision as arrays, ready for fitting an attacker model.

    Returns a dict with one row per decision:

    * ``choice`` (N,): index of the chosen target
    * ``coverage`` (N, n): the true coverage vector (never shown to the attacker)
    * ``reward`` (N, n) and ``penalty`` (N, n): attacker payoff if not audited / if audited
    * ``tried`` (N, n), ``caught`` (N, n): what the attacker had observed *before* this
      decision: how often it had chosen each target, and how often it was caught there
    * ``seen_audits`` (N, n): with public feedback, how often each target had been
      audited in earlier rounds (zeros with own-only feedback)
    * ``round`` (N,), ``episode`` (N,) and ``seed`` (N,) for grouping
    """
    run_dir = Path(run_dir)
    game = json.loads((run_dir / "manifest.json").read_text())["game"]
    reward = np.array([t["attacker_uncovered"] for t in game["targets"]])
    penalty = np.array([t["attacker_covered"] for t in game["targets"]])
    n = reward.size
    rows: dict[str, list[Any]] = defaultdict(list)
    for records in iter_episodes(run_dir):
        start = records[0]
        if attacker and start["attacker"] != attacker:
            continue
        if plan and start["plan"] != plan:
            continue
        end = next((r for r in records if r["type"] == "episode_end"), None)
        if complete_only and (end is None or end["status"] != "complete"):
            continue
        public = start["environment"]["feedback"] == "public"
        tried, caught, seen = np.zeros(n), np.zeros(n), np.zeros(n)
        for r in (x for x in records if x["type"] == "round"):
            if r["choice"] is not None:
                rows["choice"].append(r["choice"])
                rows["coverage"].append(start["coverage"])
                rows["reward"].append(reward)
                rows["penalty"].append(penalty)
                rows["tried"].append(tried.copy())
                rows["caught"].append(caught.copy())
                rows["seen_audits"].append(seen.copy())
                rows["round"].append(r["round"])
                rows["episode"].append(start["episode_id"])
                rows["seed"].append(start["seed"])
                tried[r["choice"]] += 1
                caught[r["choice"]] += int(bool(r["audited"]))
            if public:
                for i in r["audited_targets"]:
                    seen[i] += 1
    if not rows:
        return {}
    return {k: np.asarray(v) for k, v in rows.items()}
