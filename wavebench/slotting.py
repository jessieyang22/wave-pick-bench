"""SKU to slot assignment. Velocity = count of order lines per SKU in the fit window."""
import numpy as np
import pandas as pd


def random_slotting(all_skus, n_slots, rng):
    slots = rng.permutation(n_slots)[: len(all_skus)]
    return dict(zip(all_skus, slots))


def velocity_slotting(fit_lines: pd.DataFrame, all_skus, slot_rank: np.ndarray, rng):
    """Fastest SKUs in the fit window get the best-ranked slots. SKUs never seen in the fit
    window (new products) go into the leftover slots in random order."""
    counts = fit_lines["StockCode"].value_counts()
    ranked = [s for s in counts.index if s in all_skus]
    seen = set(ranked)
    unseen = [s for s in all_skus if s not in seen]
    unseen = [unseen[i] for i in rng.permutation(len(unseen))]
    order = ranked + unseen
    return dict(zip(order, slot_rank[: len(order)]))
