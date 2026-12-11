"""Milestone 1: safe play.

A is the row player's payoff matrix: A[i, j] is what you win when you play
row i and the opponent plays column j (they lose the same amount).

A *mix* p is a list of probabilities over your rows. Against column j a mix
earns  sum_i p[i] * A[i, j]  =  (p @ A)[j].  The opponent will pick the column
that is worst for you, so your *guarantee* is  min_j (p @ A)[j].

Goal: find the p with the biggest guarantee. That "max of a min" is not a
linear program yet. The trick: add one extra variable v and say
    maximise v
    such that  (p @ A)[j] >= v   for every column j
               sum(p) == 1,  p >= 0
Now every line is linear in (p, v). That's the whole idea of milestone 1.
"""
import numpy as np
from scipy.optimize import linprog


def solve_zero_sum(A):
    """Return (p, v): your safest mix and the value it guarantees.

    Hints, in order (peek one at a time):
    1. linprog *minimises* c @ x. Your variables x are [p_1, ..., p_m, v].
       What c makes "minimise c @ x" mean "maximise v"?
    2. linprog wants "<=" rows:  A_ub @ x <= b_ub.  Rewrite
       (p @ A)[j] >= v  as  v - (p @ A)[j] <= 0.  Row j of A_ub is then
       [-A[0, j], ..., -A[m-1, j], 1].  Can you build all rows at once with A.T?
    3. sum(p) == 1 goes in A_eq / b_eq.
    4. Bounds: p_i in (0, None), but v can be negative: (None, None).
    """
    A = np.asarray(A, dtype=float)
    m, n = A.shape
    raise NotImplementedError("Your turn: build c, A_ub, b_ub, A_eq, b_eq, bounds and call linprog")
