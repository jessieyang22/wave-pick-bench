"""Single-block parallel-aisle warehouse with front and back cross aisles.

The depot sits at the front end of aisle 0 (x = 0, y = 0). Every number here is an assumption,
not data from any real site.
"""
from dataclasses import dataclass

import numpy as np


@dataclass(frozen=True)
class Layout:
    n_aisles: int = 32
    bays_per_side: int = 40
    sides: int = 2
    levels: int = 2
    bay_width_m: float = 1.2
    aisle_pitch_m: float = 3.0  # center to center

    @property
    def aisle_length_m(self) -> float:
        return self.bays_per_side * self.bay_width_m

    @property
    def n_slots(self) -> int:
        return self.n_aisles * self.bays_per_side * self.sides * self.levels

    def slot_coords(self) -> tuple[np.ndarray, np.ndarray]:
        """Aisle index and depth (m from front cross aisle) of every slot, slot id = array index.

        Slot ids run aisle-major: aisle 0 bay 0 (both sides, both levels), aisle 0 bay 1, and so on.
        """
        per_bay = self.sides * self.levels
        ids = np.arange(self.n_slots)
        aisle = ids // (self.bays_per_side * per_bay)
        bay = (ids // per_bay) % self.bays_per_side
        depth = (bay + 0.5) * self.bay_width_m
        return aisle.astype(np.int32), depth

    def slot_rank(self, policy: str) -> np.ndarray:
        """Slot ids ordered best first for a velocity slotting policy."""
        aisle, depth = self.slot_coords()
        if policy == "aisle":  # fill whole aisles nearest the depot first, front to back
            return np.lexsort((depth, aisle))
        if policy == "dist":  # one-way walk from depot: along front cross aisle then into the aisle
            return np.lexsort((aisle, aisle * self.aisle_pitch_m + depth))
        raise ValueError(policy)
