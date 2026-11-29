"""V2: single and double barriers on two pairs, EUR/USD (steep skew) vs USD/CAD (flat skew).

Run: python run_v2.py   (about 15 seconds)
Reads the 36 Bloomberg OVML prices of 27 Nov 2026 in data/ and writes charts and tables to results/v2/.
"""
import os

import numpy as np
import pandas as pd

from fxsmile import plots
from fxsmile.barrier import knock_out_survival, option_price, vv_price
from fxsmile.black_scholes import gk_price, vol_greeks
from fxsmile.market import MARKET_2026_11_27, load_ovml_v2
from fxsmile.monte_carlo import mc_barrier
from fxsmile.smile import Smile, pillar_vols

OUT = "results/v2"
os.makedirs(OUT, exist_ok=True)
pd.set_option("display.width", 160)
NOTIONAL = 1_000_000
STYLES = ["down-and-out", "up-and-out", "DKO", "DKI", "vanilla"]

ovml = load_ovml_v2()
smiles = {}

# ---------------------------------------------------------------------------------
# 1. Two markets on the same day
# ---------------------------------------------------------------------------------
rows = []
for pair, m in MARKET_2026_11_27.items():
    sm = Smile(m["spot"], m["T"], m["rd"], m["rf"], m["atm"], m["rr25"], m["bf25"])
    smiles[pair] = sm
    put10, call10 = pillar_vols(m["atm"], m["rr10"], m["bf10"])
    rows.append({"pair": pair, "spot": m["spot"], "forward": round(sm.F, 5),
                 "ATM %": m["atm"] * 100, "25D RR %": m["rr25"] * 100, "25D BF %": m["bf25"] * 100,
                 "25D put vol %": sm.vols[0] * 100, "25D call vol %": sm.vols[2] * 100,
                 "10D put: market %": put10 * 100,
                 "10D put: VV %": sm.vol(sm.strike_for_delta(0.10, "put")) * 100,
                 "10D call: market %": call10 * 100,
                 "10D call: VV %": sm.vol(sm.strike_for_delta(0.10, "call")) * 100,
                 "barriers": f'{m["low"]} / {m["high"]}'})
markets = pd.DataFrame(rows).set_index("pair").T
markets.to_csv(f"{OUT}/market_2026-11-27.csv")
print("6M market, 27 Nov 2026 (Bloomberg OVML / OVDV, mid)\n")
print(markets.to_string())
plots.two_smiles(smiles, MARKET_2026_11_27, f"{OUT}/06_two_smiles.png")


def inputs(row):
    """Market inputs of one OVML screen (spot and strike move a little during the session)."""
    m = MARKET_2026_11_27[row["pair"]]
    return row["spot"], row["strike"], m["T"], m["rd"], m["rf"], m["atm"], m["low"], m["high"]


# ---------------------------------------------------------------------------------
# 2. Black-Scholes: my closed forms vs OVML, 9 options x 2 pairs
# ---------------------------------------------------------------------------------
bs_rows = []
for _, r in ovml[ovml["model"] == "BS"].iterrows():
    S, K, T, rd, rf, vol, L, U = inputs(r)
    m = MARKET_2026_11_27[r["pair"]]
    if r["style"] == "vanilla":
        # OVML shows the vanilla at the ASK vol (client buys, 2-way vol on the screen),
        # while every barrier screen has a vol spread of 0, i.e. mid.
        vol = m["atm_ask"]

    def flat(s, v):
        return option_price(s, K, T, rd, rf, v, r["kind"], r["style"], L, U)
    h = 1e-4 * S
    price = flat(S, vol)
    gamma = (flat(S + h, vol) - 2 * price + flat(S - h, vol)) / h**2
    vega = (flat(S, vol + 1e-4) - flat(S, vol - 1e-4)) / 2e-4
    bs_rows.append({"pair": r["pair"], "option": f'{r["kind"]} {r["style"]}',
                    "mine %": price / S * 100, "OVML %": r["price_pct"],
                    "gap bp": (price / S * 100 - r["price_pct"]) * 100,
                    "gamma mine": gamma * S * 0.01 * NOTIONAL, "gamma OVML": r["gamma"],
                    "vega mine": vega * 0.01 / S * NOTIONAL, "vega OVML": r["vega"]})
bs = pd.DataFrame(bs_rows).set_index(["pair", "option"])
bs.round(4).to_csv(f"{OUT}/check_black_scholes.csv")
print("\nCheck 1: Black-Scholes barrier formulas vs OVML (price in % of notional, Greeks for 1M)")
print(bs.round(4).to_string())
print(f"Largest price gap: {bs['gap bp'].abs().max():.2f} bp")

# ---------------------------------------------------------------------------------
# 3. Monte Carlo check of the new formulas (up barrier and double barrier)
# ---------------------------------------------------------------------------------
mc_rows = []
m = MARKET_2026_11_27["EURUSD"]
S, K = m["spot"], 1.1026
for kind in ["call", "put"]:
    for style, L, U in [("down-and-out", m["low"], None), ("up-and-out", None, m["high"]),
                        ("DKO", m["low"], m["high"])]:
        closed = option_price(S, K, m["T"], m["rd"], m["rf"], m["atm"], kind, style, m["low"], m["high"])
        mc, err = mc_barrier(S, K, m["T"], m["rd"], m["rf"], m["atm"], kind, L, U, n_paths=100_000)
        mc_rows.append({"option": f"{kind} {style}", "closed form %": closed / S * 100,
                        "Monte Carlo %": mc / S * 100, "MC std error %": err / S * 100,
                        "gap in std errors": (mc - closed) / err})
mc_table = pd.DataFrame(mc_rows).set_index("option")
mc_table.round(4).to_csv(f"{OUT}/check_monte_carlo.csv")
print("\nCheck 2: closed forms vs Monte Carlo (EUR/USD, 100,000 paths, 250 steps + Brownian bridge)")
print(mc_table.round(4).to_string())

# ---------------------------------------------------------------------------------
# 4. Vanna-Volga vs OVML: the smile effect (VV - BS) on 8 barriers x 2 pairs
# ---------------------------------------------------------------------------------
vv_rows = []
for (pair, kind, style), trade in ovml.groupby(["pair", "kind", "style"], sort=False):
    if style == "vanilla":
        continue
    r_bs = trade[trade["model"] == "BS"].iloc[0]
    r_vv = trade[trade["model"] == "VV"].iloc[0]
    S, K, T, rd, rf, vol, L, U = inputs(r_bs)
    sm = Smile(S, T, rd, rf, vol, MARKET_2026_11_27[pair]["rr25"], MARKET_2026_11_27[pair]["bf25"])

    def flat(s, v):
        return option_price(s, K, T, rd, rf, v, kind, style, L, U)
    bs_price = flat(S, vol)
    vv = vv_price(sm, K, kind, style, L, U)

    # Split of the smile cost: skew (vanna x risk reversal) and convexity (volga x butterfly),
    # with no survival weight. Same simple 2-instrument split as in V1.
    vega, vanna, volga = vol_greeks(flat, S, vol)
    costs = sm.smile_costs()
    pillar_greeks = np.column_stack([vol_greeks(lambda s, v, i=i: sm.pillar_price(i, s, v), S, vol)
                                     for i in range(3)])
    rr, bf = np.array([-1, 0, 1.0]), np.array([0.5, -1, 0.5])
    skew_cost = vanna / (pillar_greeks @ rr)[1] * (costs @ rr)
    convexity_cost = volga / (pillar_greeks @ bf)[2] * (costs @ bf)
    vv_rows.append({"pair": pair, "option": f"{kind} {style}",
                    "BS %": bs_price / S * 100, "VV mine %": vv / S * 100, "VV OVML %": r_vv["price_pct"],
                    "smile effect mine bp": (vv - bs_price) / S * 10_000,
                    "smile effect OVML bp": (r_vv["price_pct"] - r_bs["price_pct"]) * 100,
                    "survival prob": knock_out_survival(S, T, rd, rf, vol, "DKO" if style == "DKI" else style, L, U),
                    "skew cost bp": skew_cost / S * 10_000,
                    "convexity cost bp": convexity_cost / S * 10_000})
vv_table = pd.DataFrame(vv_rows).set_index(["pair", "option"])
vv_table["gap bp"] = vv_table["smile effect mine bp"] - vv_table["smile effect OVML bp"]
vv_table.round(3).to_csv(f"{OUT}/vv_vs_ovml.csv")
print("\nVanna-Volga vs OVML, 6M, 27 Nov 2026 (bp of notional)")
print(vv_table.round(3).to_string())
plots.smile_effects(vv_table, f"{OUT}/07_smile_effect_vs_ovml.png")

# ---------------------------------------------------------------------------------
# 5. What does Bloomberg add on top of my Vanna-Volga?
# ---------------------------------------------------------------------------------
# My VV is below Bloomberg on all 16 barriers. Is the gap a constant per pair?
gap = vv_table["smile effect OVML bp"] - vv_table["smile effect mine bp"]
constant = gap.groupby(level="pair").mean()
vv_table["fit bp"] = vv_table["smile effect mine bp"] + constant.reindex(vv_table.index.get_level_values("pair")).values
y = vv_table["smile effect OVML bp"].values
# The constant looks like a half bid-ask: what does half the ATM vol spread cost on a 6M vanilla?
half_spread = {}
for pair, m in MARKET_2026_11_27.items():
    K = smiles[pair].F
    vega = (gk_price(m["spot"], K, m["T"], m["rd"], m["rf"], m["atm"] + 1e-4)
            - gk_price(m["spot"], K, m["T"], m["rd"], m["rf"], m["atm"] - 1e-4)) / 2e-4
    half_spread[pair] = vega * (m["atm_ask"] - m["atm_bid"]) / 2 / m["spot"] * 10_000
fit = pd.DataFrame({
    "Bloomberg - mine, average EURUSD (bp)": [constant["EURUSD"]],
    "Bloomberg - mine, average USDCAD (bp)": [constant["USDCAD"]],
    "half ATM spread EURUSD (bp)": [half_spread["EURUSD"]], "half ATM spread USDCAD (bp)": [half_spread["USDCAD"]],
    "mean abs error, my VV (bp)": [vv_table["gap bp"].abs().mean()],
    "mean abs error, my VV + constant (bp)": [np.abs(y - vv_table["fit bp"]).mean()]}, index=["value"]).T
fit.round(2).to_csv(f"{OUT}/ovml_fit.csv")
print("\nWhat Bloomberg adds on top of my Vanna-Volga (16 barriers)")
print(fit.round(2).to_string())
plots.ovml_fit(vv_table, f"{OUT}/08_ovml_fit.png")

# ---------------------------------------------------------------------------------
# 6. In-out parity: DKO + DKI = vanilla?
# ---------------------------------------------------------------------------------
# Buying a DKO and a DKI with the same barriers gives a vanilla in every path, so in
# any model the two prices must add up to the vanilla. Mine do by construction (KI = vanilla - KO).
par_rows = []
for pair, m in MARKET_2026_11_27.items():
    sm = smiles[pair]
    for kind in ["call", "put"]:
        t = ovml[(ovml["pair"] == pair) & (ovml["kind"] == kind)].set_index(["style", "model"])
        S, K = t.loc[("DKO", "BS"), "spot"], t.loc[("DKO", "BS"), "strike"]
        for model in ["BS", "VV"]:
            if model == "BS":
                vanilla = gk_price(S, K, m["T"], m["rd"], m["rf"], m["atm"], kind)
            else:
                vanilla = sm.vanilla_price(K, kind)
            ovml_sum = t.loc[("DKO", model), "price_pct"] + t.loc[("DKI", model), "price_pct"]
            par_rows.append({"pair": pair, "option": kind, "model": model,
                             "OVML DKO + DKI %": ovml_sum,
                             "vanilla at mid %": vanilla / S * 100,
                             "OVML excess bp": (ovml_sum - vanilla / S * 100) * 100})
parity = pd.DataFrame(par_rows).set_index(["pair", "option", "model"])
parity.round(4).to_csv(f"{OUT}/check_parity.csv")
print("\nIn-out parity: a DKO plus a DKI is a vanilla, in any model")
print("(USD/CAD: OVML took the DKO and DKI a few minutes apart, spot moved by 4 pips: about 1 bp of noise)")
print(parity.round(4).to_string())
print(f"\nCharts and tables written to {OUT}/")
