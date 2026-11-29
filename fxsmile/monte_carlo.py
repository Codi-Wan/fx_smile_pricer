"""Monte Carlo check of the barrier formulas (flat vol, continuous monitoring).

Spot follows a lognormal path. Between two dates the path can touch a barrier
even if both end points are inside: the Brownian-bridge probability of a touch
corrects for that, so a few hundred steps give the continuous-barrier price.
"""
import numpy as np


def mc_barrier(S, K, T, rd, rf, vol, kind, L=None, U=None, n_paths=200_000, n_steps=250, seed=0):
    """Price of a knock-out with barrier L (below), U (above), or both. Returns (price, std error)."""
    rng = np.random.default_rng(seed)
    dt = T / n_steps
    drift, sd = (rd - rf - 0.5 * vol**2) * dt, vol * np.sqrt(dt)
    log_s = np.full(n_paths, np.log(S))
    alive = np.ones(n_paths)                       # probability that the path is still alive
    for _ in range(n_steps):
        new = log_s + drift + sd * rng.standard_normal(n_paths)
        for barrier, side in ((L, 1), (U, -1)):
            if barrier is None:
                continue
            h = np.log(barrier)
            a, b = side * (log_s - h), side * (new - h)   # distances to the barrier (> 0 = alive side)
            p_touch = np.where((a > 0) & (b > 0), np.exp(-2 * a * b / (vol**2 * dt)), 1.0)
            alive *= 1 - p_touch
        log_s = new
    phi = 1 if kind == "call" else -1
    payoff = alive * np.maximum(phi * (np.exp(log_s) - K), 0) * np.exp(-rd * T)
    return payoff.mean(), payoff.std() / np.sqrt(n_paths)
