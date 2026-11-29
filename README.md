# Pricing FX Barrier Options on the Smile (Vanna-Volga vs Bloomberg)

A barrier option is a bet on the **shape** of the volatility smile, not only on its
level. Black-Scholes uses one volatility for every strike, so it cannot see that shape,
and it misprices barriers. FX desks fix this with the **Vanna-Volga** method: an exotic
should cost what it costs to hedge its smile risk with three liquid vanilla options.

In this project I build the EUR/USD smile from real Bloomberg quotes of 29 October 2026,
price four 6-month barrier options, and compare my numbers with Bloomberg's own pricer
(OVML). Then I look at it the way a hedge fund would: **what smile risk am I taking when
I buy one of these options, and how do I hedge it?**

**V2 (27 Nov 2026).** I add up barriers and double barriers (knock-out and knock-in), and
a second currency pair. I price 9 options on **EUR/USD** (a steep skew) and the same 9 on
**USD/CAD** (an almost flat skew), on the same day, and compare all 36 prices with OVML.
Two pairs on one day show which part of the smile effect comes from the skew and which
from the convexity. See [section 5](#5-v2-double-barriers-on-two-pairs-27-nov-2026).

**Data.** Bloomberg OVDV (EUR/USD vol surface), FRD (forward points) and four OVML
barrier prices, all taken on 29 Oct 2026 around 15:00 New York. For V2: OVDV, FRD and
18 OVML prices for each pair, Bloomberg close of 27 Nov 2026. Mid quotes. The files
are in `data/`. Bloomberg data cannot be shared, so `data/*.csv` is in `.gitignore`
and is not pushed to GitHub.

![6M smile](results/01_smile_6m.png)

## 1. What the market says on 29 Oct 2026

FX vol is not quoted by strike. It is quoted with three numbers per maturity:

| Quote | What it is | 6M value | Reading |
|---|---|---|---|
| **ATM** | vol of the at-the-money straddle | 6.46% | the general level of vol |
| **25D risk reversal** | vol(25D EUR call) − vol(25D EUR put) | −0.75% | the **skew**: EUR puts are dearer than EUR calls |
| **25D butterfly** | average of the two 25D vols − ATM | +0.27% | the **convexity**: both wings are dearer than ATM |

From these I get the vols of the 25-delta put (7.10%) and the 25-delta call (6.35%).
A negative risk reversal means the market pays more to protect against a **fall of the
euro** than against a rise. This is true for every maturity, and the skew grows with
maturity (−0.36% at 1 month, −0.92% at 1 year).

![Smiles by maturity](results/02_smiles_by_tenor.png)

The forward comes from the Bloomberg forward points (6M: +85.9 pips, so F = 1.1248). The
points are positive because USD rates (4.2%) are above EUR rates (2.6%). I take the USD
deposit rate as given and back out the EUR rate from the forward (covered interest parity).

## 2. Building the smile with Vanna-Volga

**The idea.** Take any option. Compute its vega, vanna and volga with a flat ATM vol.

- **Vega** (dV/dσ): exposure to the level of vol, priced by the ATM straddle.
- **Vanna** (d²V/dS dσ): exposure to the skew, priced by the risk reversal.
- **Volga** (d²V/dσ²): exposure to the convexity, priced by the butterfly.

Find the amounts of three vanillas (25D put strike, ATM, 25D call strike) that have
**the same vega, vanna and volga** as the option. This is a 3×3 linear system. The
Vanna-Volga price is then:

> **VV price = Black-Scholes price at ATM vol + cost of this hedge on the real smile**

The cost of the hedge is simply the market price of each vanilla minus its price at ATM vol.
Applied to every strike, this gives a full smile from three quotes (blue line in the
first chart).

**Three checks against Bloomberg:**

| Check | Mine | Bloomberg |
|---|---|---|
| 1M ATM strike (delta-neutral straddle) | 1.1177 | 1.1177 |
| 1M ATM call price, bid / ask (% USD) | 0.644 / 0.674 | 0.644 / 0.674 |
| 6M 10D put vol (smile built only on 25D quotes) | 8.136% | 8.131% |
| 6M 10D call vol | 6.715% | 6.719% |

The 10-delta vols are a real out-of-sample test: I never use them to build the smile, and
Vanna-Volga still finds them to within 0.5 vol basis points at 6 months (within 4.5 bp at
1 month, see `results/check_10d_wings.csv`).

## 3. The four Bloomberg barrier prices

Two 6-month options on 1M EUR, both with a strike at the forward (ATMF) and a barrier 5%
below spot, monitored continuously:

- a **EUR call, down-and-out** at 1.0604: the call dies if EUR/USD trades at 1.0604;
- a **EUR put, down-and-in** at 1.0605: the put only exists if EUR/USD trades at 1.0605.

| % of EUR notional | Black-Scholes (mine) | Black-Scholes (OVML) | Vanna-Volga (mine) | Vanna-Volga (OVML) |
|---|---|---|---|---|
| Call down-and-out | 1.787 | 1.782 | 1.732 | 1.755 |
| Put down-and-in | 1.187 | 1.188 | 1.240 | 1.284 |
| **Smile effect, call KO** | | | **−5.5 bp** | **−2.7 bp** |
| **Smile effect, put KI** | | | **+5.3 bp** | **+9.7 bp** |

![Barrier prices](results/03_barrier_prices.png)

**Black-Scholes matches Bloomberg to within 0.5 bp.** The closed-form barrier formulas
(Reiner-Rubinstein, as written in Haug) and the Greeks are right: delta 49.5% vs 49.4%,
gamma €80,354 vs €80,318, vega €2,613 vs €2,612 for the call KO.

**Vanna-Volga gets the direction right, not the exact level.** The smile makes the
call KO cheaper and the put KI dearer, as in Bloomberg. Why:

- **Put KI:** it only pays if EUR first falls 5%. It is a bet on EUR downside, exactly
  what the negative risk reversal makes expensive. The option is **long vanna**, so the
  skew adds to its price.
- **Call KO:** it dies when EUR falls, so it does not care about the dear EUR puts. Its
  skew exposure is small, and it is **short volga** (more vol means more chance of being
  knocked out), so fat wings make it cheaper.

![Smile cost split](results/04_smile_cost_split.png)

**Why my numbers differ from Bloomberg by 2 to 4 bp.** Vanna-Volga is a recipe, not a
model, and each bank uses its own weights. I scale the hedge cost of the knock-out by its
probability of survival (78%): the hedge only matters while the option is alive. The
chart above splits the hedge cost in two: the **skew cost** and the **convexity cost**.
With only two options I first thought that Bloomberg gives a lower weight to the
convexity cost. **V2 shows a simpler answer:** on 16 barriers and two pairs, Bloomberg's
Vanna-Volga price is my price plus about 3 bp on every option, close to half the bid-ask
of an ATM vanilla (see section 5). The two V1 gaps (+2.8 bp and +4.4 bp) fit that pattern.

**Is a 2–4 bp gap big?** The 6M ATM vol is quoted 6.36 / 6.56, a 0.20 vol spread. With a
vega of about €3,000 on 1M EUR, half the spread is worth about €300, or **3 bp**. So the
difference between my model and Bloomberg's is about one half-spread, while the smile
effect itself (5 to 10 bp) is two to three half-spreads. **Conclusion for a fund: the smile
must be in the price, but a few bp between two Vanna-Volga versions is model noise, not a
trading signal.**

## 4. The fund's view: smile risk and how to hedge it

Suppose the fund **buys the 6M put KI on 1M EUR**: a cheap way to be long EUR downside.
What risk does it hold besides the spot? I bump each market quote by 0.1 vol, reprice
everything on the new smile, and scale to 1 vol point:

| Quote moves by +1 vol pt | P&L on 1M EUR |
|---|---|
| ATM vol | +€3,051 |
| 25D risk reversal (skew less negative) | −€1,276 |
| 25D butterfly (fatter wings) | −€1,694 |

So the fund is long vol, **long skew** (it gains when EUR puts get dearer), and **short
convexity**. A useful check: the vega with the smile (€3,051) is close to the Bloomberg
VV vega (€2,909), and much lower than the Black-Scholes vega (€4,136). Hedging with the
Black-Scholes vega would over-hedge by about 35%.

**The hedge.** I solve for the three vanillas that cancel the ATM, RR and BF risks. On 1M
EUR this gives: sell €1.72M of ATM calls, sell €0.21M of 1.0895 calls (the 25D put strike,
same vol as the put), and buy €0.99M of 1.1601 calls (the 25D call). Spot delta is hedged
separately with spot.

![Smile scenarios](results/05_smile_scenarios.png)

| Scenario (spot unchanged) | Option alone | Option + hedge |
|---|---|---|
| RR −0.5 (skew steeper) | +€662 | €0 |
| RR +0.5 (skew flatter) | −€625 | €0 |
| BF +0.2 (fatter wings) | −€329 | €0 |
| ATM +1 vol | +€3,299 | +€309 |
| ATM −1 vol | −€2,536 | +€616 |
| Risk-off: ATM +1, RR −0.5 | +€3,679 | +€82 |

Skew and convexity moves are fully hedged. What is left on big ATM moves is the
second-order effect (the option's vega changes when vol moves), which the desk would
re-hedge as vol moves. The "risk-off" line is the reason to hold this option: in a
sell-off, EUR/USD vol rises and the skew steepens, and the option gains on both.

## 5. V2: double barriers on two pairs (27 Nov 2026)

### Why two pairs

V1 shows that the smile moves barrier prices by 5 to 10 bp. But the EUR/USD smile has
both a skew and a convexity, so one pair cannot tell me which of the two drives the price.
I need a second pair, on the same day and with the same contract, where one of the two is
missing. USD/CAD is that pair:

| 6M, 27 Nov 2026 (mid) | EUR/USD | USD/CAD |
|---|---|---|
| Spot / forward | 1.0936 / 1.1026 | 1.4251 / 1.4136 |
| ATM vol | 6.45% | 4.84% |
| 25D risk reversal | **−0.64%** (EUR puts dearer) | **+0.05%** (almost nothing) |
| 25D butterfly | +0.25% | +0.18% |
| 10D vols: market vs my smile (not used in the fit) | 7.98 / 6.78 vs 7.98 / 6.76 | 5.41 / 5.50 vs 5.50 / 5.59 |

![Two smiles](results/v2/06_two_smiles.png)

The EUR/USD smile is a slope: the 25D EUR put is 0.6 vol above the 25D EUR call. The
USD/CAD smile is a U: both wings are 0.2 vol above ATM, and the two sides are almost
equal. On EUR/USD the 3-pillar smile again finds the 10D vols within 2 vol bp. On USD/CAD
it overshoots them by 9 vol bp: the USD/CAD wings are flatter than Vanna-Volga assumes.

### The 9 options

Each pair: 6 months, notional 1M of the first currency (EUR, USD), strike at the forward
(ATMF), barriers at **spot −5% and spot +5%**, monitored continuously, no rebate.
EUR/USD: 1.0389 / 1.1483. USD/CAD: 1.3538 / 1.4964.

| Option | It pays the call or put payoff at expiry if... |
|---|---|
| Down-and-out (DO) | spot never touches the low barrier |
| Up-and-out (UO) | spot never touches the high barrier |
| Double knock-out (DKO) | spot never touches either barrier |
| Double knock-in (DKI) | spot touches at least one barrier |
| Vanilla | always (the control) |

Each one as a call and as a put, in Black-Scholes and in Vanna-Volga: 18 OVML prices
per pair, 36 in total.

### New formulas

- **Up barriers.** Same Reiner-Rubinstein formulas as V1, with the barrier above spot
  (η = −1 in Haug's notation). Which pieces A, B, C, D are added depends on the strike vs
  the barrier, as in Haug's table.
- **Double knock-out.** Ikeda-Kunitomo formula: an infinite sum of "mirror image" terms,
  one for each reflection of the spot path on the two barriers. The terms shrink like
  (L/U)^2n, so 5 terms on each side are more than enough.
- **Double knock-in.** In-out parity: DKI = vanilla − DKO. Holding both always pays the
  vanilla, whatever the path.
- **Survival probability of a double barrier.** The derivative of an option price with
  respect to its strike is a digital. So −∂Call/∂K + ∂Put/∂K, times e^(r T), is the
  probability of staying between the barriers. I use it as the Vanna-Volga weight, as in V1.

### Three checks before looking at the smile

| Check | Result |
|---|---|
| Black-Scholes price vs OVML, 9 options × 2 pairs | largest gap **0.6 bp**, 13 of 18 within 0.2 bp |
| Black-Scholes gamma and vega vs OVML | within 0.5% on the barriers, except USD/CAD call UO (about 1%) |
| Closed forms vs Monte Carlo (100,000 paths, Brownian bridge) | all 6 knock-outs within 1 standard error |

One detail I have to find: the OVML **vanilla** is not priced at mid. The screen shows a
two-way vol (6.370 / 6.545) and, since the client buys, the price is at the **ask** vol:
2.4 bp above mid on EUR/USD. Every barrier screen shows a vol spread of 0, so those are mid.

### The smile effect on 16 barriers

Smile effect = Vanna-Volga price − Black-Scholes price, in bp of notional.

| Option | EUR/USD mine | EUR/USD OVML | USD/CAD mine | USD/CAD OVML |
|---|---|---|---|---|
| Call DO | −5.1 | −2.5 | −1.3 | +1.0 |
| Call UO | +7.5 | +12.2 | −10.0 | −7.7 |
| Call DKO | +4.1 | +9.0 | −8.8 | −7.2 |
| Call DKI | −3.8 | −3.1 | +8.5 | +14.5 |
| Put DO | −4.4 | +0.5 | +1.6 | +4.5 |
| Put UO | −2.6 | −0.1 | −0.9 | +1.5 |
| Put DKO | −3.1 | +0.8 | +0.9 | +3.6 |
| Put DKI | +3.3 | +6.2 | −0.7 | +1.3 |

![Smile effect vs Bloomberg](results/v2/07_smile_effect_vs_ovml.png)

**What the two pairs show.** I split each smile cost into a skew part (vanna × risk
reversal) and a convexity part (volga × butterfly), as in V1 (`results/v2/vv_vs_ovml.csv`).

- **EUR/USD: the skew matters for the puts.** The put DO dies exactly where EUR puts are
  dear, so its skew cost is −10 bp. The put DKI is the mirror image (+8 bp). For a fund
  this is the trade-off in V1 again: being long EUR downside through a barrier means paying
  for the skew.
- **USD/CAD: only the convexity is left.** The skew cost is below 1.4 bp on all 8
  barriers. What remains is the butterfly. The call UO and the call DKO lose 9 to 10 bp:
  more vol means more chance of being knocked out, and fat wings price that in. The call
  DKI gains about the same amount (+8.5 bp).
- **The same option can move in opposite directions.** The call UO gains 7.5 bp on EUR/USD
  and loses 10 bp on USD/CAD. The reason is the forward. USD rates (4.4%) are above EUR
  rates (2.7%) and above CAD rates (2.7%), so the EUR/USD forward is 0.8% **above** spot
  and the USD/CAD forward is 0.8% **below** it. The ATMF strike of the EUR/USD call is much
  closer to the upper barrier (the option is worth 0.26% vs 0.77%), so it has a different
  shape and a different volga. The smile effect depends on the
  whole contract, not on its name.

### What Bloomberg adds: about 3 bp, on every barrier

My Vanna-Volga is **below** Bloomberg's on all 16 barriers. The gap is almost a constant:

| | EUR/USD | USD/CAD |
|---|---|---|
| Bloomberg − mine, average | +3.4 bp | +2.8 bp |
| Half the ATM bid-ask on a 6M vanilla | 2.4 bp | 2.3 bp |
| Average error of my VV | 3.1 bp (both pairs) | |
| Average error of my VV + one constant per pair | 1.0 bp (both pairs) | |

![Bloomberg fit](results/v2/08_ovml_fit.png)

So the **shape** of my smile effect is right: once a constant is added, the error falls
from 3.1 bp to 1.0 bp on 16 options and two very different smiles. My reading of the
constant: the OVML Vanna-Volga screen prices the side of the client who buys, about half
a bid-ask on the vega hedge. The vanilla confirms it: OVML VV prices the 6M EUR/USD call
at 1.8186%, exactly its ask price, while the mid on the smile is 1.7946%. This is my
inference from the numbers, not something written by Bloomberg.

### In-out parity breaks in Bloomberg's Vanna-Volga

A DKO plus a DKI with the same barriers is a vanilla in every path. In any arbitrage-free
model, the two prices must add up to the vanilla.

| DKO + DKI vs vanilla at mid | EUR/USD call | EUR/USD put | USD/CAD call | USD/CAD put |
|---|---|---|---|---|
| OVML Black-Scholes | 0.0 bp | 0.0 bp | +0.3 bp | −0.3 bp |
| OVML Vanna-Volga | **+5.5 bp** | **+6.7 bp** | **+8.0 bp** | **+4.2 bp** |

In Black-Scholes, Bloomberg is consistent. In Vanna-Volga, the two legs add up to 4 to
8 bp **more** than the vanilla, about twice the constant above: each leg pays the charge
once. My version keeps parity by construction (DKI = vanilla − DKO). For a fund the lesson
is practical: a structure that is a vanilla in disguise must be priced as the vanilla.
Pricing each leg with its own smile recipe creates prices that cannot all be traded.

## 6. Simplifications

- I treat the broker butterfly as a "smile strangle". Strictly, the broker quote is a
  "market strangle", and the two differ when the skew is large.
- Spot delta without premium adjustment for strikes (EUR/USD convention up to 1 year), and
  delta-neutral straddle ATM.
- One flat rate per currency and per maturity (USD deposit given; EUR rate from the
  forward). For the 3M tenor, the USD rate is interpolated between 1M and 6M.
- Settlement lags (spot date, premium date, delivery) are ignored. This explains the
  0.5 bp gaps on the Black-Scholes prices.
- V2: one ATMF strike and one barrier distance (±5%) on one maturity (6M). Other barrier
  distances and maturities are the next step.
- V2: in USD/CAD, OVML took some screens a few minutes apart and spot moved by up to
  5 pips. I use the spot and strike of each screen.
- The scenario analysis moves the smile with spot unchanged. Spot delta and gamma are
  hedged with spot, as usual.

## Run it

```bash
pip install -r requirements.txt
python run_analysis.py      # V1, about 5 seconds, writes charts and tables to results/
python run_v2.py            # V2, about 15 seconds, writes to results/v2/
pytest                      # 14 tests
```

| File | What it does |
|---|---|
| `fxsmile/black_scholes.py` | Garman-Kohlhagen price, delta, strike from delta, vega/vanna/volga |
| `fxsmile/smile.py` | smile from ATM / RR / BF, Vanna-Volga weights and prices |
| `fxsmile/barrier.py` | single and double barriers in closed form, survival probabilities, Vanna-Volga barriers |
| `fxsmile/monte_carlo.py` | Monte Carlo check of the barrier formulas |
| `fxsmile/market.py` | Bloomberg data of 29 Oct 2026 (V1) and 27 Nov 2026 (V2) |
| `run_analysis.py` | V1: EUR/USD smile, 4 barriers, risk and hedge |
| `run_v2.py` | V2: 9 options x 2 pairs vs 36 OVML prices |
