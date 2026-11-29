"""Bloomberg market data: EUR/USD of 29 Oct 2026 (V1), EUR/USD and USD/CAD of 27 Nov 2026 (V2)."""
import numpy as np
import pandas as pd

SPOT = 1.11625            # mid of 1.1162 / 1.1163 (BGN, 14:52 New York)
TRADE_DATE = "2026-10-29"


def load_quotes(path="data/eurusd_vol_quotes.csv"):
    """One row per tenor, with mid quotes, the forward and both interest rates."""
    q = pd.read_csv(path)
    for col in ["atm", "rr25", "bf25", "rr10", "bf10", "fwd_pts"]:
        q[col] = (q[f"{col}_bid"] + q[f"{col}_ask"]) / 2
    for col in ["atm", "rr25", "bf25", "rr10", "bf10", "usd_rate"]:
        q[col] = q[col] / 100                      # vols and rates in decimals
    q["T"] = q["days"] / 365
    q["forward"] = SPOT + q["fwd_pts"] / 10_000     # forward points are in pips
    q["rd"] = np.log(1 + q["usd_rate"] * q["days"] / 360) / q["T"]   # USD deposit, ACT/360
    # EUR rate implied by covered interest parity: F = S * exp((rd - rf) * T)
    q["rf"] = q["rd"] - np.log(q["forward"] / SPOT) / q["T"]
    return q.set_index("tenor")


def load_ovml(path="data/ovml_barriers.csv"):
    return pd.read_csv(path)


# Inputs shown on the Bloomberg OVML screens of the 4 barrier prices (6M, 29 Oct 2026).
# I reuse exactly these inputs so that my prices can be compared with Bloomberg's.
OVML_MARKET = {
    "spot": 1.1163,
    "T": 182 / 365,        # 29 Oct 2026 -> expiry 29 Apr 2027
    "rd": 0.04180,         # USD deposit (SOFR)
    "rf": 0.02638,         # EUR deposit implied by the forward
    "atm": 0.06457,        # 6M ATM vol, mid
    "rr25": -0.00748,      # 6M 25D risk reversal (EUR call - EUR put), mid
    "bf25": 0.00267,       # 6M 25D butterfly, mid
}
NOTIONAL_EUR = 1_000_000


# ---------------------------------------------------------------------------------
# V2: two pairs on the same day, Bloomberg close of Friday 27 Nov 2026
# ---------------------------------------------------------------------------------
# Inputs shown on the OVML screens (6M, ATMF strike, barriers at spot -5% and +5%).
# In both pairs the notional is in the FIRST currency (EUR, USD), which is the
# "foreign" one: rf is its rate, rd the rate of the second currency (USD, CAD).
MARKET_2026_11_27 = {
    "EURUSD": {
        "spot": 1.0936, "T": 182 / 365,        # expiry 28 May 2027
        "rd": 0.04379, "rf": 0.02734,          # USD SOFR depo, EUR depo implied by the forward
        "atm": 0.06447, "rr25": -0.00635, "bf25": 0.00250,
        "atm_bid": 0.06360, "atm_ask": 0.06535,
        "rr10": -0.01200, "bf10": 0.00930,     # OVDV 6M mid (not used to build the smile)
        "low": 1.0389, "high": 1.1483,
    },
    "USDCAD": {
        "spot": 1.4251, "T": 181 / 365,        # expiry 27 May 2027
        "rd": 0.02726, "rf": 0.04366,          # CAD depo implied, USD SOFR depo
        "atm": 0.04835, "rr25": 0.00045, "bf25": 0.00178,
        "atm_bid": 0.04750, "atm_ask": 0.04920,
        "rr10": 0.00090, "bf10": 0.00617,
        "low": 1.3538, "high": 1.4964,
    },
}


def load_ovml_v2(path="data/ovml_2026-11-27.csv"):
    """36 OVML prices: 2 pairs x 9 options x (Black-Scholes, Vanna-Volga)."""
    return pd.read_csv(path)
