"""Charts for the README."""
import matplotlib.pyplot as plt
import numpy as np

plt.rcParams.update({"figure.dpi": 120, "axes.grid": True, "grid.alpha": 0.3,
                     "axes.spines.top": False, "axes.spines.right": False})
BLUE, ORANGE, GREY, RED, GREEN = "#1f4e79", "#e07b00", "#8c8c8c", "#b22222", "#2e7d32"


def smile_6m(smile, wings, strike, barrier, path):
    """wings: list of (label, strike, market vol) for the 10D checks."""
    K = np.linspace(1.04, 1.205, 90)
    fig, ax = plt.subplots(figsize=(8, 4.5))
    ax.plot(K, [smile.vol(k) * 100 for k in K], color=BLUE, lw=2, label="Vanna-Volga smile")
    ax.axhline(smile.atm * 100, color=GREY, ls="--", label="Flat ATM vol (Black-Scholes)")
    ax.scatter(smile.strikes, smile.vols * 100, color=BLUE, s=60, zorder=3,
               label="Market pillars: 25D put, ATM, 25D call")
    for name, k, v in wings:
        ax.scatter(k, v * 100, color=ORANGE, marker="x", s=80, zorder=3)
        ax.annotate(name, (k, v * 100), textcoords="offset points", xytext=(6, 4), color=ORANGE)
    ax.scatter([], [], color=ORANGE, marker="x", label="Market 10D vols (not used in the fit)")
    ax.axvline(barrier, color=RED, lw=1, label=f"Barrier {barrier}")
    ax.axvline(strike, color=GREEN, lw=1, label=f"Strike {strike}")
    ax.set(title="EUR/USD 6M smile, 29 Oct 2026", xlabel="Strike (USD per EUR)", ylabel="Implied vol (%)")
    ax.legend(fontsize=8)
    fig.tight_layout(); fig.savefig(path); plt.close(fig)


def smiles_by_tenor(curves, path):
    """curves: dict tenor -> (deltas_label_x, vols)."""
    fig, ax = plt.subplots(figsize=(8, 4.5))
    for tenor, (x, vols) in curves.items():
        ax.plot(x, vols * 100, marker="o", label=tenor)
    ax.set_xticks(range(5), ["10D put", "25D put", "ATM", "25D call", "10D call"])
    ax.set(title="EUR/USD smile by maturity: EUR puts are always richer", ylabel="Implied vol (%)")
    ax.legend()
    fig.tight_layout(); fig.savefig(path); plt.close(fig)


def barrier_prices(table, path):
    labels = ["BS (mine)", "BS (OVML)", "VV (mine)", "VV (OVML)"]
    colors = [GREY, "#c8c8c8", BLUE, ORANGE]
    fig, axes = plt.subplots(1, 2, figsize=(10, 4.2))
    for ax, (name, row) in zip(axes, table.iterrows()):
        vals = [row["bs_mine"], row["bs_ovml"], row["vv_mine"], row["vv_ovml"]]
        bars = ax.bar(labels, vals, color=colors)
        ax.bar_label(bars, fmt="%.3f", fontsize=8)
        ax.set_ylim(min(vals) * 0.95, max(vals) * 1.03)
        ax.set(title=name, ylabel="Price (% of EUR notional)")
        ax.tick_params(axis="x", labelsize=8)
    fig.suptitle("6M barriers: the smile makes the KO cheaper and the KI dearer")
    fig.tight_layout(); fig.savefig(path); plt.close(fig)


def vv_split(split, path):
    fig, ax = plt.subplots(figsize=(8, 4.2))
    x = np.arange(len(split))
    ax.bar(x - 0.27, split["vanna_bp"], 0.27, color=BLUE, label="Skew cost (vanna x risk reversal)")
    ax.bar(x, split["volga_bp"], 0.27, color=ORANGE, label="Convexity cost (volga x butterfly)")
    ax.bar(x + 0.27, split["ovml_bp"], 0.27, color=GREY, label="Bloomberg VV - BS")
    ax.axhline(0, color="black", lw=0.8)
    ax.set_xticks(x, split.index)
    ax.set(title="Where the smile adjustment comes from (bp of notional)", ylabel="bp of EUR notional")
    ax.legend(fontsize=8)
    fig.tight_layout(); fig.savefig(path); plt.close(fig)


def scenarios(table, path):
    fig, ax = plt.subplots(figsize=(9, 4.5))
    x = np.arange(len(table))
    ax.bar(x - 0.2, table["unhedged_eur"], 0.4, color=GREY, label="Option alone")
    ax.bar(x + 0.2, table["hedged_eur"], 0.4, color=BLUE, label="Option + vanna-volga hedge")
    ax.axhline(0, color="black", lw=0.8)
    ax.set_xticks(x, table.index, fontsize=8)
    ax.set(title="Long 1M EUR of the 6M KI put: P&L when the smile moves (EUR)", ylabel="P&L (EUR)")
    ax.legend()
    fig.tight_layout(); fig.savefig(path); plt.close(fig)


# ---------------------------------------------------------------------------------
# V2 charts
# ---------------------------------------------------------------------------------
def two_smiles(smiles, markets, path):
    """6M smiles of both pairs, x axis in % of spot so that they can share a chart."""
    fig, ax = plt.subplots(figsize=(8, 4.5))
    for (pair, sm), color in zip(smiles.items(), [BLUE, ORANGE]):
        S = markets[pair]["spot"]
        K = np.linspace(0.93, 1.07, 60) * S
        ax.plot(K / S * 100, [sm.vol(k) * 100 for k in K], color=color, lw=2, label=f"{pair} 6M")
        ax.scatter(sm.strikes / S * 100, sm.vols * 100, color=color, s=40, zorder=3)
    for x in (95, 105):
        ax.axvline(x, color=RED, lw=1, ls=":")
    ax.text(95.2, ax.get_ylim()[1] * 0.98, "barriers", color=RED, fontsize=8, va="top")
    ax.set(title="27 Nov 2026: EUR/USD has a skew, USD/CAD is almost flat",
           xlabel="Strike (% of spot)", ylabel="Implied vol (%)")
    ax.legend()
    fig.tight_layout(); fig.savefig(path); plt.close(fig)


def smile_effects(table, path):
    """Smile effect (VV - BS) in bp: mine vs Bloomberg, one panel per pair."""
    fig, axes = plt.subplots(1, 2, figsize=(12, 4.5), sharey=True)
    for ax, pair in zip(axes, ["EURUSD", "USDCAD"]):
        t = table.loc[pair]
        x = np.arange(len(t))
        ax.bar(x - 0.2, t["smile effect mine bp"], 0.4, color=BLUE, label="My Vanna-Volga")
        ax.bar(x + 0.2, t["smile effect OVML bp"], 0.4, color=ORANGE, label="Bloomberg OVML")
        ax.axhline(0, color="black", lw=0.8)
        ax.set_xticks(x, [o.replace("down-and-out", "DO").replace("up-and-out", "UO") for o in t.index],
                      rotation=45, ha="right", fontsize=8)
        ax.set(title=pair, ylabel="Smile effect, VV - BS (bp of notional)")
    axes[0].legend(fontsize=8)
    fig.suptitle("Smile effect on 16 barriers: my Vanna-Volga sits about 3 bp below Bloomberg")
    fig.tight_layout(); fig.savefig(path); plt.close(fig)


def ovml_fit(table, path):
    fig, ax = plt.subplots(figsize=(6, 5))
    for pair, color in [("EURUSD", BLUE), ("USDCAD", ORANGE)]:
        t = table.loc[pair]
        ax.scatter(t["smile effect mine bp"], t["smile effect OVML bp"], color=color, marker="o",
                   label=f"{pair}: my VV (survival weight)")
        ax.scatter(t["fit bp"], t["smile effect OVML bp"], color=color, marker="x",
                   label=f"{pair}: my VV + a constant")
    lim = [table[["smile effect mine bp", "smile effect OVML bp", "fit bp"]].min().min() - 1,
           table[["smile effect mine bp", "smile effect OVML bp", "fit bp"]].max().max() + 1]
    ax.plot(lim, lim, color=GREY, ls="--", lw=1)
    ax.set(xlabel="Model smile effect (bp)", ylabel="Bloomberg smile effect (bp)",
           title="Bloomberg = my Vanna-Volga + about 3 bp")
    ax.legend(fontsize=7)
    fig.tight_layout(); fig.savefig(path); plt.close(fig)
