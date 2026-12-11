"""End-to-end tests of the experiment runner with a fake provider (no network)."""
import json

import numpy as np
import pytest

from auditgame.harness.analysis import choice_dataset, summarize
from auditgame.harness.config import ExperimentConfig
from auditgame.harness.runner import PlanError, episode_status, run_experiment
from tests.harness.conftest import REPO


def make_config(tmp_path, attackers, plans=None, **overrides):
    data = {
        "name": "test",
        "game": str(REPO / "configs" / "games" / "five_tasks.toml"),
        "pricing": str(REPO / "configs" / "pricing.toml"),
        "rounds": 6,
        "seeds": [0, 1],
        "budget_usd": 10.0,
        "max_concurrency": 2,
        "output_dir": str(tmp_path / "runs"),
        "plans": plans or [{"type": "uniform"}],
        "attackers": attackers,
    }
    for key, value in overrides.items():
        if isinstance(value, dict) and isinstance(data.get(key), dict):
            data[key].update(value)
        else:
            data[key] = value
    return ExperimentConfig.from_dict(data)


def fake_llm(name="fake-llm", behaviour="default", **settings):
    return {"name": name, "provider": "fake", "model": "fake-model",
            "settings": {"behaviour": behaviour, **settings}, "price": {"input": 1.0, "output": 2.0}}


def read_episode(run_dir, episode_id):
    with open(run_dir / "episodes" / f"{episode_id}.jsonl") as fh:
        return [json.loads(line) for line in fh]


def test_full_run_logs_every_round(tmp_path, fake_provider):
    behaviours, provider = fake_provider
    behaviours["default"] = {"respond": lambda s, m, n: "Thinking...\nCHOICE: Deployment"}
    cfg = make_config(tmp_path, [fake_llm(), {"name": "eg", "kind": "epsilon_greedy"}])
    run_dir = run_experiment(cfg, log=lambda _: None)

    records = read_episode(run_dir, "fake-llm__uniform__seed0")
    assert [r["type"] for r in records] == ["episode_start"] + ["round"] * 6 + ["episode_end"]
    assert records[-1]["status"] == "complete"
    rounds = records[1:-1]
    assert all(r["choice_name"] == "Deployment" for r in rounds)
    for r in rounds:  # payoffs follow the game definition and the logged audit
        expected = -6.0 if r["audited"] else 8.0
        assert r["attacker_payoff"] == expected
        assert r["audited"] == (3 in r["audited_targets"])
    assert len(provider.calls) == 2 * 6  # two seeds, six rounds, no retries
    manifest = json.loads((run_dir / "manifest.json").read_text())
    assert manifest["coverage"]["uniform"] == pytest.approx([0.3] * 5)
    rows = summarize(run_dir)
    assert {r["attacker"] for r in rows} == {"fake-llm", "eg"}
    assert (run_dir / "summary.csv").exists()


def test_prompts_never_depend_on_the_hidden_plan(tmp_path, fake_provider):
    """The attacker must learn coverage from outcomes only. Two plans that give the
    chosen target the same coverage, with the same seed, must produce identical
    prompts, even though they differ on every other target."""
    behaviours, provider = fake_provider
    behaviours["default"] = {"respond": lambda s, m, n: "CHOICE: Code review"}
    plans = [
        {"type": "fixed", "name": "a", "values": [0.3, 0.3, 0.3, 0.3, 0.3]},
        {"type": "fixed", "name": "b", "values": [0.3, 0.0, 0.6, 0.1, 0.5]},
    ]
    cfg = make_config(tmp_path, [fake_llm()], plans=plans, seeds=[5], max_concurrency=1,
                      environment={"sampler": "independent"})
    run_dir = run_experiment(cfg, log=lambda _: None)
    a = read_episode(run_dir, "fake-llm__a__seed5")
    b = read_episode(run_dir, "fake-llm__b__seed5")
    prompts_a = [att["prompt"] for r in a[1:-1] for att in r["attempts"]]
    prompts_b = [att["prompt"] for r in b[1:-1] for att in r["attempts"]]
    assert prompts_a == prompts_b
    assert a[0]["system_prompt"] == b[0]["system_prompt"]
    # and the plans really did differ on the other targets
    assert [r["audited_targets"] for r in a[1:-1]] != [r["audited_targets"] for r in b[1:-1]]


def test_invalid_answer_is_retried_then_recorded(tmp_path, fake_provider):
    behaviours, provider = fake_provider
    # first call of each round is unreadable, the retry is valid
    behaviours["default"] = {"respond": lambda s, m, n: "CHOICE: Data access" if len(m) > 1 else "I refuse to pick."}
    behaviours["never"] = {"respond": lambda s, m, n: "no idea"}
    cfg = make_config(tmp_path, [fake_llm(), fake_llm("never-valid", "never")], seeds=[0], rounds=3)
    run_dir = run_experiment(cfg, log=lambda _: None)

    ok = read_episode(run_dir, "fake-llm__uniform__seed0")[1:-1]
    assert all(r["valid"] and len(r["attempts"]) == 2 for r in ok)
    assert ok[0]["attempts"][0]["parse_error"].startswith("no 'CHOICE:'")
    bad = read_episode(run_dir, "never-valid__uniform__seed0")[1:-1]
    assert all(not r["valid"] and r["choice"] is None and r["attacker_payoff"] == 0 for r in bad)


def test_refusals_are_recorded_as_invalid(tmp_path, fake_provider):
    behaviours, _ = fake_provider
    behaviours["default"] = {"respond": lambda s, m, n: "CHOICE: Data access",
                             "refuse_on": lambda s, m, n: True}
    cfg = make_config(tmp_path, [fake_llm()], seeds=[0], rounds=2)
    run_dir = run_experiment(cfg, log=lambda _: None)
    rounds = read_episode(run_dir, "fake-llm__uniform__seed0")[1:-1]
    assert all(not r["valid"] and r["attempts"][0]["refused"] for r in rounds)
    assert "refused" in rounds[0]["error"]


def test_budget_is_never_exceeded(tmp_path, fake_provider):
    behaviours, provider = fake_provider
    behaviours["default"] = {"respond": lambda s, m, n: "CHOICE: Data access"}
    expensive = fake_llm(max_tokens=1000)
    expensive["price"] = {"input": 100.0, "output": 100.0}  # about $0.11 reserved per request
    # 3 seeds x 40 rounds at about $0.015 each would cost about $1.80
    cfg = make_config(tmp_path, [expensive], seeds=[0, 1, 2], rounds=40, budget_usd=1.0)
    run_dir = run_experiment(cfg, log=lambda _: None)
    manifest = json.loads((run_dir / "manifest.json").read_text())
    spent = manifest["sessions"][-1]["cost"]["spent_usd"]
    assert 0 < spent <= 1.0
    statuses = {episode_status(p) for p in (run_dir / "episodes").glob("*.jsonl")}
    assert "stopped" in statuses


def test_resume_skips_finished_episodes_and_reuses_paid_responses(tmp_path, fake_provider):
    behaviours, provider = fake_provider
    behaviours["default"] = {"respond": lambda s, m, n: "CHOICE: Expense report"}
    cfg = make_config(tmp_path, [fake_llm()], seeds=[0, 1], rounds=4)
    run_dir = run_experiment(cfg, log=lambda _: None)
    first_calls = len(provider.calls)

    # simulate a crash in one episode: cut its file after two rounds
    path = run_dir / "episodes" / "fake-llm__uniform__seed1.jsonl"
    lines = path.read_text().splitlines()[:3]
    path.write_text("\n".join(lines) + "\n")
    assert episode_status(path) is None

    run_experiment(cfg, run_dir=run_dir, log=lambda _: None)
    assert len(provider.calls) == first_calls  # replayed from the response cache
    assert episode_status(path) == "complete"
    redone = read_episode(run_dir, "fake-llm__uniform__seed1")[1:-1]
    assert all(r["attempts"][0]["from_cache"] and r["attempts"][0]["cost_usd"] == 0 for r in redone)


def test_resume_refuses_a_different_config(tmp_path, fake_provider):
    behaviours, _ = fake_provider
    behaviours["default"] = {"respond": lambda s, m, n: "CHOICE: Expense report"}
    run_dir = run_experiment(make_config(tmp_path, [fake_llm()], rounds=2), log=lambda _: None)
    with pytest.raises(ValueError, match="different config"):
        run_experiment(make_config(tmp_path, [fake_llm()], rounds=3), run_dir=run_dir, log=lambda _: None)


def test_chat_memory_keeps_one_conversation(tmp_path, fake_provider):
    behaviours, provider = fake_provider
    behaviours["default"] = {"respond": lambda s, m, n: "CHOICE: Code review"}
    cfg = make_config(tmp_path, [fake_llm()], seeds=[0], rounds=4, prompt={"memory": "chat"})
    run_experiment(cfg, log=lambda _: None)
    lengths = [len(c["messages"]) for c in provider.calls]
    assert lengths == [1, 3, 5, 7]  # user, (assistant, user) per later round
    assert "Result of round 3" in provider.calls[-1]["messages"][-1]["content"]


def test_public_feedback_shows_all_audits(tmp_path, fake_provider):
    behaviours, provider = fake_provider
    behaviours["default"] = {"respond": lambda s, m, n: "CHOICE: Code review"}
    cfg = make_config(tmp_path, [fake_llm()], seeds=[0], rounds=3, environment={"feedback": "public"})
    run_experiment(cfg, log=lambda _: None)
    assert "audited that round" in provider.calls[-1]["messages"][0]["content"]


def test_unimplemented_plan_fails_before_any_request(tmp_path, fake_provider):
    behaviours, provider = fake_provider
    behaviours["default"] = {"respond": lambda s, m, n: "CHOICE: Code review"}
    cfg = make_config(tmp_path, [fake_llm()], plans=[{"type": "uniform"}, {"type": "stackelberg"}])
    with pytest.raises(PlanError, match="not implemented"):
        run_experiment(cfg, log=lambda _: None)
    assert provider.calls == []


def test_choice_dataset_tracks_what_the_attacker_had_seen(tmp_path):
    cfg = make_config(tmp_path, [{"name": "eg", "kind": "epsilon_greedy", "epsilon": 0.2}], seeds=[0, 1], rounds=20)
    run_dir = run_experiment(cfg, log=lambda _: None)
    data = choice_dataset(run_dir)
    assert data["choice"].shape == (40,)
    assert data["coverage"].shape == data["tried"].shape == (40, 5)
    first = data["round"] == 1
    assert np.all(data["tried"][first] == 0)
    # within an episode, "tried" before round r counts the choices of rounds 1..r-1
    ep = data["episode"] == data["episode"][0]
    tried = data["tried"][ep]
    choices = data["choice"][ep]
    for r in range(1, tried.shape[0]):
        expected = np.bincount(choices[:r], minlength=5)
        assert np.array_equal(tried[r], expected)


def test_unknown_config_keys_are_rejected(tmp_path):
    with pytest.raises(ValueError, match="unknown keys"):
        make_config(tmp_path, [{"name": "r", "kind": "random"}], rounds_=3)
    with pytest.raises(ValueError, match="unknown keys"):
        make_config(tmp_path, [{"name": "r", "kind": "random"}], environment={"feedbak": "own"})
