import numpy as np
import pytest

from auditgame.harness.audits import draw_audits, target_order

COVERAGE = np.array([0.3, 0.05, 0.45, 0.0, 0.7])  # sums to 1.5


@pytest.mark.parametrize("sampler", ["comb", "independent"])
def test_marginals_match_coverage(sampler):
    audited = draw_audits(COVERAGE, rounds=40_000, seed=7, sampler=sampler)
    # standard error of a proportion at p = 0.5 and n = 40,000 is 0.0025
    assert np.allclose(audited.mean(axis=0), COVERAGE, atol=0.012)
    assert not audited[:, 3].any()  # zero coverage is never audited


def test_comb_uses_floor_or_ceil_of_budget_every_round():
    audited = draw_audits(COVERAGE, rounds=5_000, seed=1, sampler="comb")
    assert set(np.unique(audited.sum(axis=1))) <= {1, 2}


def test_comb_with_integer_budget_is_exact():
    c = np.array([0.5, 0.5, 0.25, 0.75])
    audited = draw_audits(c, rounds=2_000, seed=3, sampler="comb")
    assert np.all(audited.sum(axis=1) == 2)


def test_draws_depend_on_seed_only():
    a = draw_audits(COVERAGE, 50, seed=11)
    b = draw_audits(COVERAGE, 50, seed=11)
    c = draw_audits(COVERAGE, 50, seed=12)
    assert np.array_equal(a, b) and not np.array_equal(a, c)


def test_target_order_is_a_seeded_permutation():
    assert target_order(5, 0, shuffle=False) == [0, 1, 2, 3, 4]
    order = target_order(5, 0, shuffle=True)
    assert sorted(order) == [0, 1, 2, 3, 4]
    assert order == target_order(5, 0, shuffle=True)
