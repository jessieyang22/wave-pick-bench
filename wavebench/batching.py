"""Wave/batch formation. Orders are never split. Orders larger than the cart are picked alone."""


def single(orders, cap):
    return [[o] for o in orders]


def fifo(orders, cap):
    """Fill the cart in arrival order until the next order would not fit."""
    batches, cur, load = [], [], 0
    for o in orders:
        n = o["n"]
        if cur and load + n > cap:
            batches.append(cur)
            cur, load = [], 0
        cur.append(o)
        load += n
    if cur:
        batches.append(cur)
    return batches


def seed(orders, cap):
    """Seed batching (de Koster et al. 1999 style). Seed = remaining order touching the most
    aisles. Then repeatedly add the order that opens the fewest new aisles (ties broken by
    earliest arrival) while the cart has room."""
    remaining = list(orders)
    batches = []
    while remaining:
        s = max(remaining, key=lambda o: (len(o["aisles"]), -o["t"]))
        remaining.remove(s)
        cur, load, aisles = [s], s["n"], set(s["aisles"])
        while True:
            best, best_key = None, None
            for o in remaining:
                if load + o["n"] > cap:
                    continue
                key = (len(o["aisles"] - aisles), o["t"])
                if best_key is None or key < best_key:
                    best, best_key = o, key
            if best is None:
                break
            remaining.remove(best)
            cur.append(best)
            load += best["n"]
            aisles |= best["aisles"]
        batches.append(cur)
    return batches


BATCHERS = {"single": single, "fifo": fifo, "seed": seed}
