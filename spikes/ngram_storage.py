"""Measure n-gram (transition tree) storage when almost every particle is distinct.

Throwaway evidence for PLAN.md, not production code. Particles are random complete
12-city tours: total length, then 12 cities. Each integer is a single token, which is
kinder to n-grams than the Java bit encoding.

    uv run python spikes/ngram_storage.py
"""

import itertools
import random
from collections import Counter, defaultdict
from concurrent.futures import ProcessPoolExecutor

type Token = int | str

CITIES, SAMPLES = 12, 3000
START, END = "^", "$"
_layout = random.Random(7)
POINTS = [(_layout.randrange(100), _layout.randrange(100)) for _ in range(CITIES)]


def length(tour: list[tuple[int, int]]) -> int:
    legs = itertools.pairwise(tour)
    return sum(round(((ax - bx) ** 2 + (ay - by) ** 2) ** 0.5) for (ax, ay), (bx, by) in legs)


def encode(cities: list[int]) -> tuple[Token, ...]:
    return (START, length([POINTS[c] for c in cities]), *(1 << c for c in cities), END)


def is_tour(seq: list[Token]) -> bool:
    stops = seq[2:-1]
    return seq[-1] == END and len(stops) == CITIES and len(set(stops)) == CITIES


def measure(args: tuple[int, int]) -> tuple[int, int, float, float]:
    particles, depth = args
    rng = random.Random(particles)
    population = [encode(rng.sample(range(CITIES), CITIES)) for _ in range(particles)]
    nodes: Counter[tuple[Token, ...]] = Counter()
    for particle in population:
        for i in range(max(1, len(particle) - depth + 1)):
            window = particle[i : i + depth]
            nodes.update(window[:j] for j in range(1, len(window) + 1))
    children: defaultdict[tuple[Token, ...], list[Token]] = defaultdict(list)
    for path in nodes:
        if len(path) > 1:
            children[path[:-1]].append(path[-1])

    valid = 0
    for _ in range(SAMPLES):
        seq: list[Token] = [START]
        while seq[-1] != END and len(seq) < 300:
            context = tuple(seq if len(seq) < depth else seq[len(seq) - depth + 1 :])
            options = children.get(context)
            if not options:
                break
            seq.append(rng.choices(options, [nodes[(*context, x)] for x in options])[0])
        valid += is_tour(seq)
    return particles, depth, len(nodes) / sum(map(len, population)), valid / SAMPLES


if __name__ == "__main__":
    jobs = [(n, d) for n in (2_000, 20_000, 100_000) for d in (3, 5, 7, 9)]
    print("particles  depth  tree nodes / stored tokens  valid tours")
    with ProcessPoolExecutor(6) as pool:
        for particles, depth, ratio, valid in pool.map(measure, jobs):
            print(f"{particles:9,}  {depth:5}  {ratio:26.2f}  {valid:11.1%}")
