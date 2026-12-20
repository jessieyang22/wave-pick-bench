# wave-pick-bench

A small, reproducible bench for the three warehouse levers that decide how far pickers walk. How orders are grouped into waves, where SKUs are slotted, and what route the picker takes. It replays a year of real e-commerce orders through a simulated warehouse and scores every combination in meters walked per order line, with slotting fit only on data available before each pick.

## Why this, and who it is for

[Haladir](https://www.haladir.com) (YC Winter 2026, San Francisco) builds Nomos, an AI system that plans and executes operational decisions for 3PLs, distributors, and manufacturers. Per its [site](https://www.haladir.com) and [YC page](https://www.ycombinator.com/companies/haladir), Nomos models an operation from the customer's data with digital twins, event simulation, or backtesting, then writes decisions such as wave planning, labor planning, routing, and purchasing back into the WMS, TMS, and ERP. The site also describes stock relocation as a lever alongside wave planning.

Customer data is private, so this repo builds the same kind of decision study on a public order log. The goal is a worked example of how much each lever is worth on its own and stacked, and how much of a slotting result depends on fitting only on the past.

## Data

[UCI Online Retail II](https://archive.ics.uci.edu/dataset/502/online+retail+ii) (Chen 2012, CC BY 4.0). Every transaction of a UK online gift wholesaler from 2009-12-01 to 2011-12-09. `fetch_data.py` downloads it, checks its sha256, and writes `data/lines.parquet`. The raw data is not stored in this repo.

Cleaning drops cancellations, non-positive quantities, and non-product codes (postage, fees, manual entries), and keeps one line per invoice and SKU. That leaves 994,424 order lines on 41,353 orders across 4,773 SKUs. Each invoice is treated as one order to pick, and each order line as one pick.

- Fit year is 2009-12-01 to 2010-11-30.
- Test year is 2010-12-01 to 2011-12-09. Every number below is measured on the test year only.

## What I built

1. `wavebench/layout.py` is a single-block warehouse with 32 parallel aisles, 40 bays per side, 2 sides, and 2 levels (5,120 slots), 1.2 m bays, 3.0 m aisle pitch, front and back cross aisles, and the depot at the front of aisle 0. These dimensions are assumptions, not a real site.
2. `wavebench/slotting.py` has random slotting and velocity slotting. Velocity ranks SKUs by order-line count in the fit window and gives the fastest SKUs the best slots, either aisle-major (fill the aisles nearest the depot first, front to back) or nearest-first (shortest one-way walk from the depot). SKUs with no history go into leftover slots at random.
3. Three slotting fits. Fit once on the fit year. Re-slot monthly using all orders before each month. Look-ahead, which fits on the test orders themselves and is only there to show what a leaked backtest would report.
4. `wavebench/batching.py` forms waves per picking day. One order per tour, FIFO (fill the cart in arrival order), and seed batching (start from the order touching the most aisles, then add the order that opens the fewest new aisles). Cart capacity is 60 lines and orders are never split.
5. `wavebench/routing.py` has S-shape and largest-gap routing (Roodbergen and de Koster 2001).
6. `run.py` runs every combination, 3 random seeds for random slotting, and a cart-size check at 30, 60, and 120 lines. It writes `results/all_runs.csv`, `results/main_table.csv`, and `results/summary.json`. `report.py` writes the block below from those files.

## Results

<!-- results:start -->
Test window has 20,538 orders, 518,383 order lines, and 305 picking days. 19.1% of test lines are SKUs that never sold in the fit year.

- Baseline (random slotting, one order per tour, S-shape) walks **30.68 m per order line**.
- Seed batching alone cuts walking **36.5%** (FIFO batching 27.0%). Monthly velocity slotting alone cuts **34.7%**. Largest-gap routing alone cuts **21.2%**.
- Best honest stack (velocity, monthly re-slot, aisle-major, seed batching, largest gap routing) walks **11.73 m per line**, a **61.8%** cut.
- The same stack with slotting fit on the test orders themselves (look-ahead) shows a **67.7%** cut (9.9 m per line).
- With seed batching and S-shape, slotting fit once walks 13.03 m per line, monthly re-slotting 12.83, and look-ahead 10.04. Honest monthly re-slotting walks **27.8%** more than look-ahead.
- Random-slotting seeds differ by at most 1.92% in any cell.

Meters per order line, cart capacity 60 lines:

| slotting | single, S-shape | single, largest gap | FIFO, S-shape | FIFO, largest gap | seed, S-shape | seed, largest gap |
|---|---|---|---|---|---|---|
| random (avg of 3 seeds) | 30.68 | 24.19 | 22.39 | 18.24 | 19.48 | 16.76 |
| velocity, fit once, aisle-major | 21.18 | 18.07 | 14.93 | 13.09 | 13.03 | 11.88 |
| velocity, fit once, nearest-first | 24.81 | 19.10 | 18.04 | 14.03 | 15.73 | 12.72 |
| velocity, monthly re-slot, aisle-major | 20.03 | 16.97 | 14.65 | 12.82 | 12.83 | 11.73 |
| velocity, monthly re-slot, nearest-first | 22.19 | 17.57 | 16.13 | 13.16 | 14.10 | 12.02 |
| LOOK-AHEAD velocity, aisle-major | 16.35 | 14.48 | 11.50 | 10.84 | 10.04 | 9.90 |
| LOOK-AHEAD velocity, nearest-first | 18.72 | 15.31 | 13.15 | 11.26 | 11.42 | 10.26 |

Cart size check for the best honest stack. At 30, 60, and 120 lines per cart it walks 14.34, 11.73, and 8.71 m per line.
<!-- results:end -->

What the data shows.

- **Every lever matters, and they stack.** Batching, slotting, and routing each cut a large share of the walk on their own, and the best honest stack cuts well over half of it.
- **Batching is the biggest single lever here.** These orders are wholesale baskets with a median of 15 lines, so grouping orders that share aisles saves more than in a one-item-per-order operation. Picking which orders go together beats picking them in arrival order.
- **Aisle-major slotting beats nearest-first slotting** under both routers. Concentrating fast movers in the aisles nearest the depot cuts how many aisles a tour has to enter, and aisle count drives S-shape distance.
- **The fit window is the trap.** About a fifth of test-year lines are SKUs that never sold in the fit year. Slotting fit on the same orders it is scored on looks far better than any slotting that could have been set up in advance. Monthly re-slotting closes only a small part of that gap. Any slotting or stock relocation backtest needs a strict fit-then-score split to give a number a site would actually see.

## How this could plug into a decision engine

- `evaluate()` takes any batcher and any router as plain functions, so a solver-based batcher or an optimal router can drop in and be scored against these baselines on the same days.
- The look-ahead arm is a built-in check. A new slotting policy that beats the honest arms by a lot but sits near the look-ahead arm is worth checking for leaked future demand.
- The same harness can take a customer's own order log and rack layout in place of the public data.

## How to run

```
python3.12 -m venv .venv && .venv/bin/pip install pandas numpy openpyxl pyarrow pytest
.venv/bin/python fetch_data.py     # about 30 seconds
.venv/bin/python run.py            # about 40 seconds on a laptop CPU
.venv/bin/python report.py         # rewrites the results block in this README
.venv/bin/python -m pytest -q      # unit tests plus README-vs-results checks
```

## Limits

- The warehouse is simulated. Real sites have multiple blocks, pick faces of different sizes, replenishment, congestion, and pick time per line, none of which are modeled. Results are walking distance only.
- One retailer with wholesale-sized baskets. A store with one or two items per order would get much less from batching.
- Order lines stand in for picks. Quantities, case sizes, and cart volume are ignored, and capacity is counted in lines.
- New SKUs are slotted at random. A smarter rule for new products could help. A quick probe placing them at a fixed velocity rank changed the walk by under 1%, so it is not included.
- Routing uses two standard heuristics, not an optimal router, so every number is an upper bound on what better routing alone could reach.
