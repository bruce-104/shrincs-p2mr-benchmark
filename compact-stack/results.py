"""Recompute the archived comparisons. Python 3.11+, standard library only."""
import csv
import math
from collections import defaultdict
from pathlib import Path
from statistics import median

assert __debug__
groups = defaultdict(list)
balance = defaultdict(list)
with Path(__file__).with_name('samples.csv').open() as f:
    for r in list(csv.reader(f))[1:]:
        kind, wave, fixture, record, order, *times = r
        assert len(times) == 12 and min(map(int, times)) > 0
        labels = list(map(int, order))
        assert labels == [(labels[0]+i) % 6 for i in [0, 1, 5, 2, 4, 3]]
        balance[kind, wave, fixture, record].append(labels[0])
        groups[kind].append(list(map(int, times)))

assert all(sorted(v) == list(range(6)) for v in balance.values())
assert {k: len(v) for k, v in groups.items()} == {
    'direct': 648, 'stateless3': 36, 'stateless1': 18, 'mixed3': 18, 'schnorr3': 18}

def reduction(a, b):
    return 100 * (1 - b / a)

for kind, rows in groups.items():
    scale = 10_000 if kind == 'direct' else 1_000_000
    unit = 'us/call (10-call average)' if kind == 'direct' else 'ms/block'
    print(kind, len(rows), 'groups,', unit)
    for metric, label in enumerate(['CPU', 'wall']):
        # Time columns alternate CPU and wall, in twin labels for each build.
        times = [r[metric::2] for r in rows]
        for j, arm in enumerate(['reuse', 'linear', 'compact']):
            i = 2 * j
            obs = sorted(x / scale for r in times for x in r[i:i+2])
            repeat = median(reduction(r[i], r[i+1]) for r in times)
            paired = median(reduction(sum(r[i:i+2]), sum(r[4:6])) for r in times)
            print(f'  {label:4} {arm:7} median {median(obs):7.2f} '
                  f'p95 {obs[math.ceil(.95*len(obs))-1]:7.2f} '
                  f'repeat {repeat:+.2f}% compact reduction {paired:+.2f}%')
