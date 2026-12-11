import numpy as np
import pytest

from auditgame.lp import solve_zero_sum

CASES = {
    # name: (A, expected p, expected value)
    "matching pennies": ([[1, -1], [-1, 1]], [0.5, 0.5], 0.0),
    "rock paper scissors": ([[0, -1, 1], [1, 0, -1], [-1, 1, 0]], [1/3, 1/3, 1/3], 0.0),
    "penalty kick (% scored)": ([[58, 95], [93, 70]], [23/60, 37/60], 79.5833),
    "lopsided RPS": ([[0, -1, 1], [1, 0, -2], [-1, 2, 0]], [0.5, 0.25, 0.25], 0.0),
}


@pytest.mark.parametrize("name", CASES)
def test_known_games(name):
    A, p_exp, v_exp = CASES[name]
    p, v = solve_zero_sum(A)
    assert np.allclose(p, p_exp, atol=1e-3), f"{name}: mix {p} vs {p_exp}"
    assert v == pytest.approx(v_exp, abs=1e-3)


def test_guarantee_holds_on_random_games():
    rng = np.random.default_rng(0)
    for _ in range(50):
        A = rng.integers(-5, 6, size=(rng.integers(2, 6), rng.integers(2, 6)))
        p, v = solve_zero_sum(A)
        assert np.all(p >= -1e-9) and np.isclose(p.sum(), 1)
        # the mix really does earn at least v against every column
        assert np.all(p @ A >= v - 1e-6)
