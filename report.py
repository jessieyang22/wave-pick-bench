"""Write the README results block from results/summary.json and results/main_table.csv."""
import json
import re
from pathlib import Path

import pandas as pd

ROOT = Path(__file__).parent
START, END = "<!-- results:start -->", "<!-- results:end -->"

NAMES = {"random": "random (avg of 3 seeds)", "static_aisle": "velocity, fit once, aisle-major",
         "static_dist": "velocity, fit once, nearest-first", "monthly_aisle": "velocity, monthly re-slot, aisle-major",
         "monthly_dist": "velocity, monthly re-slot, nearest-first", "oracle_aisle": "LOOK-AHEAD velocity, aisle-major",
         "oracle_dist": "LOOK-AHEAD velocity, nearest-first"}


def block() -> str:
    s = json.loads((ROOT / "results" / "summary.json").read_text())
    t = pd.read_csv(ROOT / "results" / "main_table.csv")
    d = s["data"]
    sv = s["static_vs_monthly_seed_sshape"]
    gap = round(100.0 * (sv["monthly_aisle"] / sv["oracle_aisle"] - 1), 1)
    def cfg(c):
        fam, b, r = [x.strip() for x in c.split(",")]
        return f"{NAMES[fam]}, {b} batching, {r.replace('_', ' ')} routing"

    lines = [
        START,
        f"Test window has {d['test_orders']:,} orders, {d['test_lines']:,} order lines, and {d['test_days']} picking days. "
        f"{100*d['test_lines_new_sku_share']:.1f}% of test lines are SKUs that never sold in the fit year.",
        "",
        f"- Baseline ({s['baseline']['config']}) walks **{s['baseline']['m_per_line']} m per order line**.",
        f"- Seed batching alone cuts walking **{s['batching_only_cut_pct']}%** (FIFO batching {s['fifo_batching_only_cut_pct']}%). "
        f"Monthly velocity slotting alone cuts **{s['slotting_only_cut_pct']}%**. Largest-gap routing alone cuts **{s['routing_only_cut_pct']}%**.",
        f"- Best honest stack ({cfg(s['best_honest']['config'])}) walks **{s['best_honest']['m_per_line']} m per line**, "
        f"a **{s['best_honest']['cut_pct']}%** cut.",
        f"- The same stack with slotting fit on the test orders themselves (look-ahead) shows a **{s['best_lookahead']['cut_pct']}%** cut "
        f"({s['best_lookahead']['m_per_line']} m per line).",
        f"- With seed batching and S-shape, slotting fit once walks {sv['static_aisle']} m per line, monthly re-slotting "
        f"{sv['monthly_aisle']}, and look-ahead {sv['oracle_aisle']}. Honest monthly re-slotting walks **{gap}%** more than look-ahead.",
        f"- Random-slotting seeds differ by at most {s['random_seed_max_spread_pct']}% in any cell.",
        "",
        f"Meters per order line, cart capacity {s['cap_lines']} lines:",
        "",
        "| slotting | single, S-shape | single, largest gap | FIFO, S-shape | FIFO, largest gap | seed, S-shape | seed, largest gap |",
        "|---|---|---|---|---|---|---|",
    ]
    for fam in NAMES:
        g = t[t["slot_family"] == fam].set_index(["batching", "routing"])["m_per_line"]
        cells = [f"{g[(b, r)]:.2f}" for b in ("single", "fifo", "seed") for r in ("s_shape", "largest_gap")]
        lines.append(f"| {NAMES[fam]} | " + " | ".join(cells) + " |")
    allr = pd.read_csv(ROOT / "results" / "all_runs.csv")
    cs = allr.query("slotting=='monthly_aisle' and batching=='seed' and routing=='largest_gap'").sort_values("cap")
    v = [f"{x:.2f}" for x in cs["m_per_line"]]
    c = [str(int(x)) for x in cs["cap"]]
    lines += ["", f"Cart size check for the best honest stack. At {c[0]}, {c[1]}, and {c[2]} lines per cart it walks "
              f"{v[0]}, {v[1]}, and {v[2]} m per line."]
    lines.append(END)
    return "\n".join(lines)


def readme_block(text: str) -> str:
    m = re.search(re.escape(START) + r".*?" + re.escape(END), text, re.S)
    return m.group(0) if m else ""


def main():
    p = ROOT / "README.md"
    text = p.read_text()
    old = readme_block(text)
    p.write_text(text.replace(old, block()) if old else text + "\n" + block() + "\n")


if __name__ == "__main__":
    main()
