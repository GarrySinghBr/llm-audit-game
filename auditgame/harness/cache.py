"""An on-disk cache of model responses (SQLite, standard library only).

The cache key is a hash of everything that determines a request: the attacker
name, the provider settings, the system prompt, the messages, the episode seed and the round. If a
run crashes or is stopped, running it again replays the requests it already paid
for from the cache instead of sending them again. Because the seed and round are
part of the key, distinct episodes never share a cached answer.

Delete the cache file to force fresh responses.
"""
from __future__ import annotations

import hashlib
import json
import sqlite3
import threading
from dataclasses import asdict
from pathlib import Path
from typing import Any

from auditgame.harness.providers.base import Completion


def request_key(fingerprint: dict[str, Any], system: str, messages: list[dict[str, Any]],
                seed: int, round_index: int, attempt: int) -> str:
    payload = json.dumps(
        {"fp": fingerprint, "system": system, "messages": messages, "seed": seed,
         "round": round_index, "attempt": attempt},
        sort_keys=True, default=str,
    )
    return hashlib.sha256(payload.encode()).hexdigest()


class ResponseCache:
    def __init__(self, path: str | Path):
        self.path = Path(path)
        self.path.parent.mkdir(parents=True, exist_ok=True)
        self._lock = threading.Lock()
        self._conn = sqlite3.connect(self.path, check_same_thread=False)
        self._conn.execute("CREATE TABLE IF NOT EXISTS responses (key TEXT PRIMARY KEY, value TEXT)")
        self._conn.commit()

    def get(self, key: str) -> Completion | None:
        with self._lock:
            row = self._conn.execute("SELECT value FROM responses WHERE key = ?", (key,)).fetchone()
        if row is None:
            return None
        return Completion(**json.loads(row[0]))

    def put(self, key: str, completion: Completion) -> None:
        value = json.dumps(asdict(completion), default=str)
        with self._lock:
            self._conn.execute("INSERT OR REPLACE INTO responses VALUES (?, ?)", (key, value))
            self._conn.commit()

    def close(self) -> None:
        with self._lock:
            self._conn.close()
