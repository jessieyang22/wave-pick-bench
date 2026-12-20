import json
import sys
from pathlib import Path

import numpy as np
import pandas as pd
import pytest

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from report import block, readme_block  # noqa: E402
from wavebench.batching import BATCHERS  # noqa: E402
from wavebench.layout import Layout  # noqa: E402
from wavebench.routing import largest_gap, s_shape  # noqa: E402
from wavebench.slotting import velocity_slotting  # noqa: E402

L, P = 10.0, 3.0


def test_one_aisle():
    assert s_shape({0: [2.0]}, L, P) == 4.0
    assert largest_gap({0: [2.0]}, L, P) == 4.0


def test_two_aisles_hand():
    picks = {0: [2.0], 2: [5.0]}
    assert s_shape(picks, L, P) == 12 + 20
    assert largest_gap(picks, L, P) == 12 + 20


def test_three_aisles_hand():
    picks = {0: [2.0], 1: [1.0, 9.0], 3: [4.0]}
    assert s_shape(picks, L, P) == 18 + 2 * 10 + 2 * 4  # 46
    assert largest_gap(picks, L, P) == 18 + 20 + 2 * (10 - 8)  # 42


def test_empty():
    assert s_shape({}, L, P) == 0.0 and largest_gap({}, L, P) == 0.0


def _orders(n, rng):
    out = []
    for i in range(n):
        k = int(rng.integers(1, 80))
        aisles = set(int(a) for a in rng.integers(0, 10, size=min(k, 5)))
        out.append({"id": str(i), "n": k, "t": i, "aisles": aisles})
    return out


@pytest.mark.parametrize("name", list(BATCHERS))
def test_batching_covers_and_respects_cap(name):
    rng = np.random.default_rng(1)
    orders = _orders(200, rng)
    batches = BATCHERS[name](orders, 60)
    ids = [o["id"] for b in batches for o in b]
    assert sorted(ids) == sorted(o["id"] for o in orders)
    for b in batches:
        assert len(b) == 1 or sum(o["n"] for o in b) <= 60


def test_velocity_slotting_puts_fastest_first():
    lay = Layout()
    rank = lay.slot_rank("aisle")
    fit = pd.DataFrame({"StockCode": ["A"] * 5 + ["B"] * 2 + ["C"]})
    m = velocity_slotting(fit, ["A", "B", "C", "D"], rank, np.random.default_rng(0))
    assert m["A"] == rank[0] and m["B"] == rank[1] and m["C"] == rank[2] and m["D"] == rank[3]
    assert len(set(m.values())) == 4


def test_slot_ranks_are_permutations():
    lay = Layout()
    for pol in ("aisle", "dist"):
        r = lay.slot_rank(pol)
        assert sorted(r.tolist()) == list(range(lay.n_slots))


# ---- README numbers must match the result files the code wrote ----

def test_readme_block_matches_results():
    readme = (ROOT / "README.md").read_text()
    assert readme_block(readme) == block(), "README results block is stale, run python report.py"


def test_main_table_matches_all_runs():
    s = json.loads((ROOT / "results" / "summary.json").read_text())
    allr = pd.read_csv(ROOT / "results" / "all_runs.csv")
    main = pd.read_csv(ROOT / "results" / "main_table.csv")
    agg = (allr[allr["cap"] == s["cap_lines"]]
           .groupby(["slot_family", "batching", "routing"], as_index=False)["m_per_line"].mean())
    merged = main.merge(agg, on=["slot_family", "batching", "routing"], suffixes=("", "_re"))
    assert len(merged) == len(main) == 42
    assert np.allclose(merged["m_per_line"], merged["m_per_line_re"])
    base = main.query("slot_family=='random' and batching=='single' and routing=='s_shape'")["m_per_line"].iloc[0]
    assert round(base, 2) == s["baseline"]["m_per_line"]
    best = main[main.slot_family.str.startswith(("static", "monthly"))]["m_per_line"].min()
    assert round(100 * (1 - best / base), 1) == s["best_honest"]["cut_pct"]
    # every run walked every test line exactly once
    assert (allr["lines"] == s["data"]["test_lines"]).all()
