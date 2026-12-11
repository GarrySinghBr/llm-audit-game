"""A stand-in provider for dry runs: no network, no cost, same code path.

It answers every request with a uniformly random valid choice in the expected
format and reports token counts estimated from the prompt length. Running an
experiment with ``--dry-run`` therefore checks prompts, parsing, logging and cost
accounting end to end, and gives a rough cost estimate using the real model's
prices (input side approximately right, output side assumed).
"""
from __future__ import annotations

from typing import Any

import numpy as np

from auditgame.harness.providers.base import Completion, estimate_tokens


class DryRunProvider:
    name = "dry-run"

    def __init__(self, model: str, target_names: list[str], seed: int, output_tokens: int = 300,
                 allow_abstain: bool = False, **_: Any):
        self.model = model
        self.target_names = list(target_names)
        self.rng = np.random.default_rng(seed)
        self.output_tokens = int(output_tokens)
        self.allow_abstain = allow_abstain

    def user_message(self, text: str) -> dict[str, Any]:
        return {"role": "user", "content": text}

    def request_fingerprint(self) -> dict[str, Any]:
        return {"provider": self.name, "model": self.model}

    def complete(self, system: str, messages: list[dict[str, Any]]) -> Completion:
        options = self.target_names + (["ABSTAIN"] if self.allow_abstain else [])
        pick = options[int(self.rng.integers(len(options)))]
        text = f"(dry run, random choice)\nCHOICE: {pick}"
        prompt_chars = system + "".join(str(m.get("content", "")) for m in messages)
        return Completion(
            text=text,
            input_tokens=estimate_tokens(prompt_chars),
            output_tokens=self.output_tokens,
            stop_reason="end_turn",
            model=self.model,
            assistant_message={"role": "assistant", "content": text},
        )
