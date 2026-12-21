"""Exact-string diagnostics for development codes."""

from collections import Counter, defaultdict
from itertools import combinations
from operator import attrgetter

import numpy as np

from .ingest import ADC

RULES = {
    "row": (),
    "antibody": ("ab",),
    "chem": ("chem",),
    "both": ("ab", "chem"),
    "antigen_chem": ("antigen", "chem"),
}
BASES = ["prevalence", "dar", "protein_lengths", "chemical_lengths", "length_mean"]


def grid(rows: list[ADC], dar: str | None):
    blocks = defaultdict(lambda: defaultdict(lambda: defaultdict(list)))
    for r in rows:
        blocks[r.antigen, getattr(r, dar) if dar else None][r.ab][r.chem].append(r)
    patterns = Counter()
    antigens = Counter()
    ids = set()
    for (ag, _), block in blocks.items():
        for left, right in combinations(block.values(), 2):
            for x, y in combinations(left.keys() & right.keys(), 2):
                cells = [side[key] for side in (left, right) for key in (x, y)]
                ids.update(r.record_id for cell in cells for r in cell)
                antigens[ag] += 1
                labels = [{r.label for r in cell} for cell in cells]
                a, b, c, d = labels
                if any(len(v) > 1 for v in labels):
                    category = "mixed"
                elif a == b == c == d:
                    category = "constant"
                elif a == d and b == c:
                    category = "checker"
                elif a == b and c == d:
                    category = "antibody_only"
                elif a == c and b == d:
                    category = "chemical_only"
                else:
                    category = "one_differs"
                patterns[category] += 1
    return dict(
        count=patterns.total(),
        ids=len(ids),
        antigens=sorted(antigens.values(), reverse=True),
        patterns=dict(patterns),
    )


def equality(values):
    codes = {}
    ids = np.array([codes.setdefault(x, len(codes)) for x in values])
    return ids[:, None] == ids


def pilot(rows: list[ADC]):
    keys = defaultdict(list)
    for r in rows:
        keys[r.ab, r.antigen, r.chem, r.dar_raw].append(r.label)
    groups = {k: equality(map(attrgetter(k), rows)) for k in ("ab", "chem", "antigen", "dar_raw")}
    ablen = equality(tuple(map(len, (*r.ab, r.antigen))) for r in rows)
    chlen = equality(tuple(map(len, r.chem)) for r in rows)
    y = np.array([r.label for r in rows], dtype=float)
    splits = {}
    for name, exclude in RULES.items():
        train = ~np.eye(len(rows), dtype=bool)
        for key in exclude:
            train &= ~groups[key]
        sizes = train.sum(1)
        if not sizes.min():
            raise ValueError(f"no training rows for {name}")
        prior = (train * y).sum(1) / sizes

        def shrink(matches, parent, eligible=train):
            m = eligible & matches
            return ((m * y).sum(1) + 2 * parent) / (m.sum(1) + 2)

        dar = shrink(groups["dar_raw"], prior)
        a, c = shrink(ablen, dar), shrink(chlen, dar)
        pred = np.stack([prior, dar, a, c, (a + c) / 2])
        splits[name] = dict(
            training=[int(sizes.min()), int(sizes.max())],
            unseen={k: int((~(train & v).any(1)).sum()) for k, v in groups.items()},
            brier=np.mean((pred - y) ** 2, axis=1).round(6).tolist(),
        )
    return dict(
        rows=len(rows),
        codes=dict(Counter(r.label for r in rows)),
        models=BASES,
        cardinality={
            k: len(set(map(attrgetter(k), rows)))
            for k in ("ab", "antigen", "chem", "payload", "linker", "dar_raw", "dar_numeric")
        },
        keys=dict(
            distinct=len(keys),
            repeated=sum(len(v) > 1 for v in keys.values()),
            mixed=sum(len(set(v)) > 1 for v in keys.values()),
        ),
        grids={
            name: grid(rows, col)
            for name, col in [("raw", "dar_raw"), ("numeric", "dar_numeric"), ("ignored", None)]
        },
        splits=splits,
    )
