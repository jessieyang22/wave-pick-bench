"""Picker routing heuristics for a single-block warehouse (Roodbergen and de Koster 2001).

A pick list is a dict {aisle index: array of depths in meters}. Return value is meters walked
from the depot and back.
"""
import numpy as np


def _horizontal(aisles, pitch):
    return 2.0 * max(aisles) * pitch


def s_shape(picks: dict, L: float, pitch: float) -> float:
    """Traverse every aisle with a pick fully. With an odd count, the last aisle is a return trip."""
    if not picks:
        return 0.0
    aisles = sorted(picks)
    n = len(aisles)
    if n % 2 == 0:
        vertical = n * L
    else:
        vertical = (n - 1) * L + 2.0 * float(np.max(picks[aisles[-1]]))
    return _horizontal(aisles, pitch) + vertical


def largest_gap(picks: dict, L: float, pitch: float) -> float:
    """Leftmost and rightmost pick aisles traversed fully, middle aisles entered from both
    cross aisles up to the largest gap between adjacent picks (or a cross aisle)."""
    if not picks:
        return 0.0
    aisles = sorted(picks)
    if len(aisles) == 1:
        return _horizontal(aisles, pitch) + 2.0 * float(np.max(picks[aisles[0]]))
    vertical = 2.0 * L
    for a in aisles[1:-1]:
        y = np.sort(np.asarray(picks[a], dtype=float))
        gaps = np.diff(np.concatenate(([0.0], y, [L])))
        vertical += 2.0 * (L - float(gaps.max()))
    return _horizontal(aisles, pitch) + vertical


ROUTERS = {"s_shape": s_shape, "largest_gap": largest_gap}
