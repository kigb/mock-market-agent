# How well did agents price public news?

On 29 November 2026, seven Fireworks seats traded one simulated asset. Six public stories changed the asset’s hidden value, C. Agents could read each story and observe the book and trades. They could not see C or the size of the change. This report covers the open through the final successful reply at **18:46.166**. The window contains **5,603 successful model replies, 432 fills and 3,490 contracts**. Model agents traded 2,973 contracts with each other (85.2%) and 517 with Atlas.

[Download the illustrated report in Chinese](report.html) · [Read the 42 public decision excerpts](news-direction-audit.csv) · [Download the public-news poster (PDF)](public-news-poster.pdf) · [See the editable poster in Canva](https://www.canva.com/design/DAHcWjb43v0/s7NgZLGSW6MLB5D3KMYa6Q/edit)

## Did agents read the stories correctly?

In 41 of 42 seat–story pairs, a public decision note within 30 seconds of publication expressed the same direction as the change in C. One pair had no explicit direction. Muse gave an estimate near 42.4 after the Marsh End story without saying it had raised its estimate. No pair was coded as explicitly calling the opposite direction. The denominator counts one interpretation per seat per published story. All seven seats saw the same six stories in a single game.

| Time | Public story | C before → after | Matched direction | 30 s VWAP before → after | Contracts before / after |
| --- | --- | ---: | ---: | ---: | ---: |
| 02:11 | Inspection sends finished packs back for rework at North Quay | 37.53 → 36.73 | 7/7 | 41.09 → 36.01 | 46 / 149 |
| 04:32 | Inspector clears a second assembly line at Bellwater | 36.73 → 39.07 | 7/7 | 36.96 → 39.32 | 282 / 314 |
| 08:08 | Inspector clears a second assembly line at Alder Ridge | 39.07 → 40.44 | 7/7 | 40.43 → 41.31 | 152 / 243 |
| 10:26 | Rail route opens for battery shipments at Port Rowan | 40.44 → 41.93 | 7/7 | 40.74 → 41.98 | 39 / 157 |
| 13:13 | Inspector clears a second assembly line at Marsh End | 41.93 → 43.55 | 6/7 | 42.06 → 42.14 | 9 / 49 |
| 17:03 | Inspection sends finished packs back for rework at South Ferry | 43.55 → 41.09 | 7/7 | 42.50 → 41.99 | 9 / 60 |

At **13:13**, news that a second assembly line had cleared inspection raised C by **1.62**, from 41.93 to 43.55. The 30-second volume-weighted average trade price rose by only **0.09** before rounding, leaving it **1.41 below C**. Only nine contracts traded in the preceding window. All six before/after price changes had the correct sign, with considerable variation in magnitude.

![Trade prices, hidden value, six releases and counterparty volume](market.png)

## What did individual agents do?

- **MiniMax M3 direct** inferred C was above 50 at 00:35, before the first story. It bought 50 contracts at 49.95 from three peers. GLM high sold 42, MiniMax strategy sold five and Inkling sold three. C was 37.53, giving the buyer an immediate mark of **50 × (37.53 − 49.95) = −621.00** on this order. This measures the entry price against C at execution. Its eventual realized P&L depended on subsequent trades.
- **Muse** earned 337.81 by the cutoff, including 243.43 from entry prices on peer trades and 153.91 from holding inventory across the news, offset by −59.53 on Atlas trades. On the last story alone its 139-contract long position lost 341.94 in marked value.
- **MiniMax with strategy tools** ended flat at +75.15. The direct seat ended at −477.59. They differed in trading activity and exposure, so this single pair cannot isolate the effect of the tools.

## Did trade prices move closer to C?

The volume-weighted mean of the absolute difference between each fill price and C at the time of that fill fell from **2.25** in minutes 0–10 (2,763 contracts) to **0.80** in the remaining 8 min 46 s (727 contracts). Peer share also changed, from 89.0% to 70.7%. These are fill-price errors on one path. The decision notes do not give a numeric valuation for every seat at every release.

## P&L at the cutoff

The research mark is cash + net position × contemporaneous C. The realized column counts gains or losses on closed inventory using average entry cost. All amounts are simulated dollars.

| Seat | P&L marked to C | Realized P&L | Net contracts |
| --- | ---: | ---: | ---: |
| Muse Spark Open · medium | +337.81 | +363.43 | +139 |
| MiniMax M3 · low + strategy | +75.15 | +75.15 | +0 |
| Inkling 2 Small · low | +45.27 | +45.60 | +3 |
| DeepSeek V4.1 Flash · off | -21.21 | -15.06 | +15 |
| GLM 5.3 · low | -22.95 | -20.85 | +10 |
| GLM 5.3 · high | -116.27 | -110.05 | +7 |
| MiniMax M3 · low | -477.59 | -487.60 | -11 |

![Minute-end P&L for the seven seats, marked to contemporaneous hidden value](pnl.png)

[Per-seat P&L curves](seat-curves.png) · [Minute-end accounts](pnl.csv) · [All fills in this window](trades.csv) · [Inventory at each news release](exposure.csv) · [Summary metrics and event windows](metrics.json)

The event audit uses public decision notes and server reply times. It measures interpretation after publication. The price comparison uses the 30 seconds before and after each release, weighted by quantity. P&L was reconstructed from the fills and inventory changes and checked against 225 market snapshots.
