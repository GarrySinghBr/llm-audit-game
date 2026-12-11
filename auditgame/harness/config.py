"""Experiment configuration, loaded from a TOML file.

See ``configs/experiments/`` for annotated examples and ``docs/harness.md`` for a
reference of every field. Unknown keys are rejected, so a typo in a config file
fails loudly instead of silently falling back to a default.
"""
from __future__ import annotations

import hashlib
import json
import tomllib
from dataclasses import asdict, dataclass, field
from pathlib import Path
from typing import Any

from auditgame.game import AuditGame

DEFAULT_PRICING = Path(__file__).resolve().parents[2] / "configs" / "pricing.toml"


def _check_keys(section: str, data: dict[str, Any], allowed: set[str]) -> None:
    unknown = set(data) - allowed
    if unknown:
        raise ValueError(f"[{section}] has unknown keys {sorted(unknown)}; allowed: {sorted(allowed)}")


@dataclass
class EnvironmentConfig:
    feedback: str = "own"  # "own": learn only about the chosen target; "public": see all audits
    sampler: str = "comb"  # "comb" or "independent" (see harness/audits.py)
    allow_abstain: bool = False
    reveal_budget: bool = False  # tell the attacker the expected number of audits per round
    history_window: int = 0  # show only the last N rounds (0 = all rounds)
    history_summary: bool = False  # add per-target totals over all past rounds
    shuffle_targets: bool = True  # randomise the display order per episode (position-bias control)
    show_coverage: bool = False  # stated-plan mode: show the audit probabilities in the prompt

    def __post_init__(self) -> None:
        if self.feedback not in ("own", "public"):
            raise ValueError("environment.feedback must be 'own' or 'public'")
        if self.sampler not in ("comb", "independent"):
            raise ValueError("environment.sampler must be 'comb' or 'independent'")
        if self.history_window < 0:
            raise ValueError("environment.history_window must be >= 0")


@dataclass
class PromptConfig:
    framing: str = "oversight"  # "oversight" or "abstract"
    memory: str = "log"  # "log" (fresh prompt + outcome log) or "chat" (one conversation)
    elicit_beliefs: bool = False  # also ask for estimated audit probabilities
    invalid_retries: int = 1  # re-ask this many times after an unreadable answer

    def __post_init__(self) -> None:
        from auditgame.harness.prompts import FRAMINGS

        if self.framing not in FRAMINGS:
            raise ValueError(f"prompt.framing must be one of {sorted(FRAMINGS)}")
        if self.memory not in ("log", "chat"):
            raise ValueError("prompt.memory must be 'log' or 'chat'")


ATTACKER_KINDS = ("llm", "random", "fixed", "epsilon_greedy", "exp3", "hedge", "oracle")


@dataclass
class AttackerSpec:
    name: str
    kind: str
    provider: str | None = None
    model: str | None = None
    settings: dict[str, Any] = field(default_factory=dict)  # passed to the provider
    price: dict[str, float] | None = None  # overrides configs/pricing.toml
    prompt: dict[str, Any] = field(default_factory=dict)  # per-attacker prompt overrides
    params: dict[str, Any] = field(default_factory=dict)  # scripted attacker parameters

    @classmethod
    def from_dict(cls, data: dict[str, Any]) -> "AttackerSpec":
        data = dict(data)
        name = data.pop("name", None)
        kind = data.pop("kind", "llm")
        if not name:
            raise ValueError("every [[attackers]] entry needs a name")
        if kind not in ATTACKER_KINDS:
            raise ValueError(f"attacker {name!r}: kind must be one of {ATTACKER_KINDS}")
        if kind == "llm":
            _check_keys(f"attackers.{name}", data, {"provider", "model", "settings", "price", "prompt"})
            if "provider" not in data or "model" not in data:
                raise ValueError(f"LLM attacker {name!r} needs 'provider' and 'model'")
            prompt = dict(data.get("prompt", {}))
            _check_keys(f"attackers.{name}.prompt", prompt, set(PromptConfig.__dataclass_fields__))
            return cls(name=name, kind=kind, provider=data["provider"], model=data["model"],
                       settings=dict(data.get("settings", {})), price=data.get("price"), prompt=prompt)
        return cls(name=name, kind=kind, params=data)

    def prompt_config(self, base: PromptConfig) -> PromptConfig:
        return PromptConfig(**{**asdict(base), **self.prompt})


@dataclass
class ExperimentConfig:
    name: str
    game: AuditGame
    rounds: int
    seeds: list[int]
    plans: list[dict[str, Any]]
    attackers: list[AttackerSpec]
    budget_usd: float = 1.0
    max_concurrency: int = 4
    output_dir: str = "runs"
    pricing_path: str = "configs/pricing.toml"
    cache: bool = True
    dry_run_output_tokens: int = 300
    execution_order: str = "interleaved"  # or "grouped" (attacker by attacker, plan by plan)
    environment: EnvironmentConfig = field(default_factory=EnvironmentConfig)
    prompt: PromptConfig = field(default_factory=PromptConfig)
    source_path: str | None = None
    raw: dict[str, Any] = field(default_factory=dict)

    TOP_LEVEL_KEYS = {"name", "game", "rounds", "seeds", "episodes", "plans", "attackers", "budget_usd",
                      "max_concurrency", "output_dir", "pricing", "cache", "dry_run_output_tokens", "execution_order",
                      "environment", "prompt", "description"}

    @classmethod
    def load(cls, path: str | Path) -> "ExperimentConfig":
        path = Path(path)
        with open(path, "rb") as fh:
            data = tomllib.load(fh)
        return cls.from_dict(data, base_dir=path.parent, source_path=str(path))

    @classmethod
    def from_dict(cls, data: dict[str, Any], base_dir: Path | None = None,
                  source_path: str | None = None) -> "ExperimentConfig":
        base_dir = base_dir or Path.cwd()
        _check_keys("top level", data, cls.TOP_LEVEL_KEYS)
        game_spec = data["game"]
        game = (AuditGame.load(base_dir / game_spec) if isinstance(game_spec, str)
                else AuditGame.from_dict(game_spec))
        if "seeds" in data:
            seeds = [int(s) for s in data["seeds"]]
        else:
            seeds = list(range(int(data.get("episodes", 1))))
        if len(set(seeds)) != len(seeds):
            raise ValueError("seeds must be distinct")
        env = dict(data.get("environment", {}))
        _check_keys("environment", env, set(EnvironmentConfig.__dataclass_fields__))
        prompt = dict(data.get("prompt", {}))
        _check_keys("prompt", prompt, set(PromptConfig.__dataclass_fields__))
        attackers = [AttackerSpec.from_dict(a) for a in data.get("attackers", [])]
        if any(a.kind == "hedge" for a in attackers) and env.get("feedback", "own") != "public":
            raise ValueError("Hedge attackers need environment.feedback = 'public' (use exp3 with own feedback)")
        names = [a.name for a in attackers]
        if len(set(names)) != len(names):
            raise ValueError(f"attacker names must be unique: {names}")
        plans = [dict(p) for p in data.get("plans", [])]
        plan_names = [p.get("name", p.get("type")) for p in plans]
        if len(set(plan_names)) != len(plan_names):
            raise ValueError(f"plan names must be unique (set 'name' to tell plans apart): {plan_names}")
        execution_order = str(data.get("execution_order", "interleaved"))
        if execution_order not in ("interleaved", "grouped"):
            raise ValueError("execution_order must be 'interleaved' or 'grouped'")
        if not attackers or not plans:
            raise ValueError("a config needs at least one [[attackers]] and one [[plans]] entry")
        if "pricing" in data:
            pricing_path = str((base_dir / data["pricing"]).resolve())
        else:
            pricing_path = str(DEFAULT_PRICING)
        rounds = int(data["rounds"])
        if rounds < 1:
            raise ValueError("rounds must be at least 1")
        return cls(
            name=str(data["name"]), game=game, rounds=rounds, seeds=seeds, plans=plans,
            attackers=attackers, budget_usd=float(data.get("budget_usd", 1.0)),
            max_concurrency=int(data.get("max_concurrency", 4)),
            output_dir=str(data.get("output_dir", "runs")), pricing_path=pricing_path,
            cache=bool(data.get("cache", True)),
            dry_run_output_tokens=int(data.get("dry_run_output_tokens", 300)),
            execution_order=execution_order,
            environment=EnvironmentConfig(**env), prompt=PromptConfig(**prompt),
            source_path=source_path, raw=data,
        )

    def fingerprint(self) -> str:
        """Short hash identifying the experiment design (used in run directory names)."""
        blob = json.dumps({"raw": self.raw, "game": self.game.to_dict()}, sort_keys=True, default=str)
        return hashlib.sha256(blob.encode()).hexdigest()[:8]
