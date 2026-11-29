"""Barrier options: closed-form Black-Scholes and the Vanna-Volga correction.

Single barriers (down or up): Reiner-Rubinstein formulas, as written in Haug.
Double barriers (one below spot, one above): Ikeda-Kunitomo series, as written in Haug.
Knock-ins always come from in-out parity: knock-in = vanilla - knock-out.
"""
import numpy as np
from scipy.stats import norm

from fxsmile.black_scholes import gk_price


# ---------------------------------------------------------------------------------
# Single barrier
# ---------------------------------------------------------------------------------
def barrier_price(S, K, H, T, rd, rf, vol, kind="call", barrier_type="down-and-out"):
    """Continuous single barrier, no rebate.

    barrier_type is "down-and-out", "down-and-in", "up-and-out" or "up-and-in".
    """
    direction, knock = barrier_type.split("-and-")         # ("down", "out") ...
    phi = 1 if kind == "call" else -1
    eta = 1 if direction == "down" else -1
    vanilla = gk_price(S, K, T, rd, rf, vol, kind)
    if (direction == "down" and S <= H) or (direction == "up" and S >= H):
        return vanilla if knock == "in" else 0.0           # barrier already touched

    mu = (rd - rf - 0.5 * vol**2) / vol**2
    sT = vol * np.sqrt(T)
    x1 = np.log(S / K) / sT + (1 + mu) * sT
    x2 = np.log(S / H) / sT + (1 + mu) * sT
    y1 = np.log(H**2 / (S * K)) / sT + (1 + mu) * sT
    y2 = np.log(H / S) / sT + (1 + mu) * sT
    dfS, dfK = S * np.exp(-rf * T), K * np.exp(-rd * T)
    A = phi * dfS * norm.cdf(phi * x1) - phi * dfK * norm.cdf(phi * x1 - phi * sT)
    B = phi * dfS * norm.cdf(phi * x2) - phi * dfK * norm.cdf(phi * x2 - phi * sT)
    C = (phi * dfS * (H / S) ** (2 * (mu + 1)) * norm.cdf(eta * y1)
         - phi * dfK * (H / S) ** (2 * mu) * norm.cdf(eta * y1 - eta * sT))
    D = (phi * dfS * (H / S) ** (2 * (mu + 1)) * norm.cdf(eta * y2)
         - phi * dfK * (H / S) ** (2 * mu) * norm.cdf(eta * y2 - eta * sT))

    # Haug's table of knock-in prices: which pieces to add depends on K vs H
    strike_above = K > H
    if direction == "down":
        if kind == "call":
            knock_in = C if strike_above else A - B + D
        else:
            knock_in = B - C + D if strike_above else A
    else:
        if kind == "call":
            knock_in = A if strike_above else B - C + D
        else:
            knock_in = A - B + D if strike_above else C
    return knock_in if knock == "in" else vanilla - knock_in


def survival_probability(S, H, T, rd, rf, vol, direction="down"):
    """Risk-neutral probability that spot never touches the barrier H before T."""
    nu = rd - rf - 0.5 * vol**2             # drift of log(spot)
    sT = vol * np.sqrt(T)
    if direction == "down":
        x = np.log(S / H)                   # distance to the barrier, > 0
        return norm.cdf((x + nu * T) / sT) - np.exp(-2 * nu * x / vol**2) * norm.cdf((-x + nu * T) / sT)
    x = np.log(H / S)
    return norm.cdf((x - nu * T) / sT) - np.exp(2 * nu * x / vol**2) * norm.cdf((-x - nu * T) / sT)


# ---------------------------------------------------------------------------------
# Double barrier
# ---------------------------------------------------------------------------------
def double_ko_price(S, K, L, U, T, rd, rf, vol, kind="call", n_terms=5):
    """Double knock-out: dies if spot touches L (below) or U (above). Flat barriers, no rebate.

    Ikeda-Kunitomo: the price is an infinite sum of "image" terms, one for each
    reflection of the path on the two barriers. 5 terms on each side are plenty:
    the terms fall very fast (they contain (L/U)^(2n)).
    """
    if S <= L or S >= U:
        return 0.0
    b = rd - rf
    sT = vol * np.sqrt(T)
    mu = 2 * b / vol**2 + 1                 # mu1 = mu3 in Haug, mu2 = 0 (flat barriers)
    total_S, total_K = 0.0, 0.0
    for n in range(-n_terms, n_terms + 1):
        a = (U / L) ** n                    # (U^n / L^n)
        c = L ** (n + 1) / (U**n * S)       # (L^(n+1) / (U^n S))
        if kind == "call":
            # spot must end between K and U
            lo, hi = K, U
        else:
            # spot must end between L and K
            lo, hi = L, K
        d_hi = (np.log(S * U ** (2 * n) / (lo * L ** (2 * n))) + (b + 0.5 * vol**2) * T) / sT
        d_lo = (np.log(S * U ** (2 * n) / (hi * L ** (2 * n))) + (b + 0.5 * vol**2) * T) / sT
        e_hi = (np.log(L ** (2 * n + 2) / (lo * S * U ** (2 * n))) + (b + 0.5 * vol**2) * T) / sT
        e_lo = (np.log(L ** (2 * n + 2) / (hi * S * U ** (2 * n))) + (b + 0.5 * vol**2) * T) / sT
        total_S += (a**mu * (norm.cdf(d_hi) - norm.cdf(d_lo))
                    - c**mu * (norm.cdf(e_hi) - norm.cdf(e_lo)))
        total_K += (a ** (mu - 2) * (norm.cdf(d_hi - sT) - norm.cdf(d_lo - sT))
                    - c ** (mu - 2) * (norm.cdf(e_hi - sT) - norm.cdf(e_lo - sT)))
    sign = 1 if kind == "call" else -1
    return sign * (S * np.exp(-rf * T) * total_S - K * np.exp(-rd * T) * total_K)


def double_barrier_price(S, K, L, U, T, rd, rf, vol, kind="call", barrier_type="DKO"):
    """DKO from Ikeda-Kunitomo, DKI = vanilla - DKO."""
    dko = double_ko_price(S, K, L, U, T, rd, rf, vol, kind)
    if barrier_type == "DKO":
        return dko
    return gk_price(S, K, T, rd, rf, vol, kind) - dko


def double_survival_probability(S, L, U, T, rd, rf, vol, dK=1e-5):
    """Probability that spot stays between L and U until T.

    Trick: the strike-derivative of an option is a digital. For any strike K inside (L, U),
      -dCall/dK = exp(-rd T) P(alive and S_T > K)
      +dPut/dK  = exp(-rd T) P(alive and S_T < K)
    so their sum, times exp(rd T), is the probability of staying alive.
    """
    K = np.sqrt(L * U)
    dcall = (double_ko_price(S, K + dK, L, U, T, rd, rf, vol, "call")
             - double_ko_price(S, K - dK, L, U, T, rd, rf, vol, "call")) / (2 * dK)
    dput = (double_ko_price(S, K + dK, L, U, T, rd, rf, vol, "put")
            - double_ko_price(S, K - dK, L, U, T, rd, rf, vol, "put")) / (2 * dK)
    return np.exp(rd * T) * (dput - dcall)


# ---------------------------------------------------------------------------------
# One function for the 4 barrier styles used in the study
# ---------------------------------------------------------------------------------
def option_price(S, K, T, rd, rf, vol, kind, style, L=None, U=None):
    """style: "down-and-out", "up-and-out", "DKO", "DKI" or "vanilla"."""
    if style == "vanilla":
        return gk_price(S, K, T, rd, rf, vol, kind)
    if style in ("DKO", "DKI"):
        return double_barrier_price(S, K, L, U, T, rd, rf, vol, kind, style)
    H = L if style.startswith("down") else U
    return barrier_price(S, K, H, T, rd, rf, vol, kind, style)


def knock_out_survival(S, T, rd, rf, vol, style, L=None, U=None):
    if style.startswith("down"):
        return survival_probability(S, L, T, rd, rf, vol, "down")
    if style.startswith("up"):
        return survival_probability(S, U, T, rd, rf, vol, "up")
    return double_survival_probability(S, L, U, T, rd, rf, vol)


# ---------------------------------------------------------------------------------
# Vanna-Volga for barriers
# ---------------------------------------------------------------------------------
def vv_barrier_price(smile, K, H, kind="call", barrier_type="down-and-out", S=None):
    """V1 interface (single barrier, kept for run_analysis.py): see vv_price."""
    direction = barrier_type.split("-and-")[0]
    L, U = (H, None) if direction == "down" else (None, H)
    style = f"{direction}-and-out"
    price = vv_price(smile, K, kind, style, L, U, S)
    if barrier_type.endswith("-in"):
        return smile.vanilla_price(K, kind) - price
    return price


def vv_price(smile, K, kind, style, L=None, U=None, S=None):
    """Vanna-Volga price of a vanilla, single barrier or double barrier.

    Knock-out: flat-vol price + survival probability x cost of the vanna-volga hedge.
    The hedge only matters while the option is alive, hence the survival weight.
    Knock-in: in-out parity, KI = vanilla (on the smile) - KO.
    """
    S = smile.S if S is None else S
    if style == "vanilla":
        return smile.vanilla_price(K, kind)
    if style == "DKI":
        return smile.vanilla_price(K, kind) - vv_price(smile, K, kind, "DKO", L, U, S)

    def flat_ko(s, v):
        return option_price(s, K, smile.T, smile.rd, smile.rf, v, kind, style, L, U)

    p_alive = knock_out_survival(S, smile.T, smile.rd, smile.rf, smile.atm, style, L, U)
    return flat_ko(S, smile.atm) + p_alive * smile.vv_adjustment(flat_ko)
