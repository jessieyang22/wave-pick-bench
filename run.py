"""Run the wave/slotting/routing bench on UCI Online Retail II and write results/.

Fit window: 2009-12-01 to 2010-11-30. Test window: 2010-12-01 to 2011-12-09.
"""
import json
import time
from collections import defaultdict
from pathlib import Path

import numpy as np
import pandas as pd

from wavebench.batching import BATCHERS
from wavebench.layout import Layout
from wavebench.routing import ROUTERS
from wavebench.slotting import random_slotting, velocity_slotting

ROOT = Path(__file__).parent
SPLIT = pd.Timestamp("2010-12-01")
CAP = 60  # order lines per cart
CAPS_SENS = [30, 60, 120]
RANDOM_SEEDS = [0, 1, 2]


def build_orders(test: pd.DataFrame, slot_of, aisle_of, depth_of):
    """Per day, a list of orders with their pick locations under one SKU->slot mapping.
    slot_of is either a dict (static) or a function month->dict (monthly re-slot)."""
    days = []
    for day, g in test.groupby("day", sort=True):
        month = g["month"].iloc[0]
        mapping = slot_of(month) if callable(slot_of) else slot_of
        slots = g["StockCode"].map(mapping).to_numpy()
        a = aisle_of[slots]
        y = depth_of[slots]
        orders = []
        for inv, idx in g.groupby("Invoice", sort=False).indices.items():
            picks = defaultdict(list)
            for ai, yi in zip(a[idx], y[idx]):
                picks[int(ai)].append(float(yi))
            orders.append({"id": inv, "n": len(idx), "t": g["t"].iloc[idx[0]],
                           "aisles": set(picks), "picks": dict(picks)})
        orders.sort(key=lambda o: (o["t"], o["id"]))
        days.append(orders)
    return days


def evaluate(days, batcher, router, layout, cap):
    L, pitch = layout.aisle_length_m, layout.aisle_pitch_m
    meters, lines, tours = 0.0, 0, 0
    for orders in days:
        for batch in BATCHERS[batcher](orders, cap):
            picks = defaultdict(list)
            for o in batch:
                for a, ys in o["picks"].items():
                    picks[a].extend(ys)
                lines += o["n"]
            meters += ROUTERS[router](picks, L, pitch)
            tours += 1
    return {"meters": meters, "lines": lines, "tours": tours,
            "m_per_line": meters / lines}


def main():
    t0 = time.time()
    layout = Layout()
    aisle_of, depth_of = layout.slot_coords()
    df = pd.read_parquet(ROOT / "data" / "lines.parquet")
    all_skus = sorted(df["StockCode"].unique())
    assert len(all_skus) <= layout.n_slots
    train = df[df["InvoiceDate"] < SPLIT]
    test = df[df["InvoiceDate"] >= SPLIT].copy()
    test["day"] = test["InvoiceDate"].dt.normalize()
    test["month"] = test["InvoiceDate"].dt.to_period("M")
    test["t"] = test["InvoiceDate"].astype("int64")

    data = {
        "fit_lines": int(len(train)), "test_lines": int(len(test)),
        "test_orders": int(test["Invoice"].nunique()), "test_days": int(test["day"].nunique()),
        "skus": len(all_skus), "slots": layout.n_slots,
        "test_lines_new_sku_share": float((~test["StockCode"].isin(set(train["StockCode"]))).mean()),
    }

    slottings = {}
    for s in RANDOM_SEEDS:
        slottings[f"random_s{s}"] = random_slotting(all_skus, layout.n_slots, np.random.default_rng(s))
    for pol in ["aisle", "dist"]:
        rank = layout.slot_rank(pol)
        slottings[f"static_{pol}"] = velocity_slotting(train, all_skus, rank, np.random.default_rng(0))
        cache = {}

        def monthly(month, rank=rank, cache=cache):
            if month not in cache:
                fit = df[df["InvoiceDate"] < month.start_time]
                cache[month] = velocity_slotting(fit, all_skus, rank, np.random.default_rng(0))
            return cache[month]

        slottings[f"monthly_{pol}"] = monthly
        slottings[f"oracle_{pol}"] = velocity_slotting(test, all_skus, rank, np.random.default_rng(0))

    rows = []
    for sname, mapping in slottings.items():
        days = build_orders(test, mapping, aisle_of, depth_of)
        for b in BATCHERS:
            for r in ROUTERS:
                res = evaluate(days, b, r, layout, CAP)
                rows.append({"slotting": sname, "batching": b, "routing": r, "cap": CAP, **res})
        if sname in ("random_s0", "monthly_aisle"):
            for cap in CAPS_SENS:
                if cap == CAP:
                    continue
                for b in ("fifo", "seed"):
                    for r in ROUTERS:
                        res = evaluate(days, b, r, layout, cap)
                        rows.append({"slotting": sname, "batching": b, "routing": r, "cap": cap, **res})
        print(f"{sname} done {time.time()-t0:.0f}s", flush=True)

    tab = pd.DataFrame(rows)
    tab["slot_family"] = tab["slotting"].str.replace(r"_s\d+$", "", regex=True)
    tab.to_csv(ROOT / "results" / "all_runs.csv", index=False)

    main_tab = (tab[tab["cap"] == CAP]
                .groupby(["slot_family", "batching", "routing"], as_index=False)["m_per_line"].mean())
    main_tab.to_csv(ROOT / "results" / "main_table.csv", index=False)

    def m(sf, b, r):
        return float(main_tab.query("slot_family==@sf and batching==@b and routing==@r")["m_per_line"].iloc[0])

    base = m("random", "single", "s_shape")
    honest = main_tab[main_tab["slot_family"].str.startswith(("static", "monthly"))]
    best_h = honest.loc[honest["m_per_line"].idxmin()]
    orac = main_tab[main_tab["slot_family"].str.startswith("oracle")]
    best_o = orac.loc[orac["m_per_line"].idxmin()]
    rand_seed_spread = tab.query("slot_family=='random' and cap==@CAP").groupby(
        ["batching", "routing"])["m_per_line"].agg(lambda s: (s.max() - s.min()) / s.mean())

    def pct(new, old):
        return round(100.0 * (1 - new / old), 1)

    summary = {
        "data": data,
        "cap_lines": CAP,
        "baseline": {"config": "random slotting, one order per tour, S-shape", "m_per_line": round(base, 2)},
        "batching_only_cut_pct": pct(m("random", "seed", "s_shape"), base),
        "fifo_batching_only_cut_pct": pct(m("random", "fifo", "s_shape"), base),
        "slotting_only_cut_pct": pct(m("monthly_aisle", "single", "s_shape"), base),
        "routing_only_cut_pct": pct(m("random", "single", "largest_gap"), base),
        "best_honest": {"config": f"{best_h.slot_family}, {best_h.batching}, {best_h.routing}",
                        "m_per_line": round(float(best_h.m_per_line), 2),
                        "cut_pct": pct(float(best_h.m_per_line), base)},
        "best_lookahead": {"config": f"{best_o.slot_family}, {best_o.batching}, {best_o.routing}",
                           "m_per_line": round(float(best_o.m_per_line), 2),
                           "cut_pct": pct(float(best_o.m_per_line), base)},
        "static_vs_monthly_seed_sshape": {
            "static_aisle": round(m("static_aisle", "seed", "s_shape"), 2),
            "monthly_aisle": round(m("monthly_aisle", "seed", "s_shape"), 2),
            "oracle_aisle": round(m("oracle_aisle", "seed", "s_shape"), 2)},
        "random_seed_max_spread_pct": round(100.0 * float(rand_seed_spread.max()), 2),
        "runtime_s": round(time.time() - t0, 1),
    }
    (ROOT / "results" / "summary.json").write_text(json.dumps(summary, indent=2) + "\n")
    print(json.dumps(summary, indent=2))
    print(main_tab.pivot_table(index="slot_family", columns=["batching", "routing"], values="m_per_line").round(2))


if __name__ == "__main__":
    main()
