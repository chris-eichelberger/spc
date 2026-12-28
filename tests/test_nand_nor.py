"""NAND and NOR competing for the same wires, in `programs/nand_nor.json`."""

import itertools
import json
import math
import statistics
from collections.abc import Iterator, Sequence
from concurrent.futures import ProcessPoolExecutor
from pathlib import Path

import pytest

from spc.config import parse_config
from spc.language import parse_particle
from spc.runner import load
from spc.space import Connected, Layout

PROGRAM = Path(__file__).parent.parent / "programs/nand_nor.json"
SHEET = Layout(10, 10)
[NAND], [NOR] = SHEET.region((1, 1), (4, 4)), SHEET.region((8, 8), (5, 5))
LEFT, RIGHT = SHEET.region((0, 4)), SHEET.region((5, 9))
RUNS, TICKS, SETTLED = 16, 400, 200
FIGURES = ("NAND's place", "NOR's place", "NAND's side", "NOR's side")

type Amounts = list[float]  # in every place


def shares(ones: Amounts, wires: Amounts) -> list[float]:
    """The share of ones in each of the `FIGURES`."""
    regions = ([NAND], [NOR], LEFT, RIGHT)
    return [sum(ones[p] for p in r) / sum(wires[p] for p in r) for r in regions]


def spread(amounts: Amounts, chance: float) -> Amounts:
    """What diffusion alone does in one tick, on average."""
    return [
        here + chance * sum(amounts[n] - here for n in SHEET.neighbours(place))
        for place, here in enumerate(amounts)
    ]


def reactions(wires: float, enzymes: int) -> float:
    """Each needs an enzyme and two wires. How many wires there are varies as a Poisson count."""
    if wires > 8 * enzymes:
        return enzymes
    chances = (math.exp(n * math.log(wires) - wires - math.lgamma(n + 1)) for n in range(200))
    return sum(chance * min(enzymes, n // 2) for n, chance in enumerate(chances))


def expected(enzymes: int) -> Iterator[tuple[Amounts, Amounts]]:
    """Ones, and all wires, in every place after each tick, if wires in a place are independent."""
    wires = [2000.0 * (place in (NAND, NOR)) for place in range(100)]
    ones = [n / 2 for n in wires]
    while True:
        yield ones, wires
        ones, wires = spread(ones, 0.1), spread(wires, 0.1)
        x, y = ones[NAND] / wires[NAND], ones[NOR] / wires[NOR]
        ones[NAND] += reactions(wires[NAND], enzymes) * (1 - x - x * x)
        ones[NOR] += reactions(wires[NOR], enzymes) * ((1 - y) ** 2 - y)


def run(job: tuple[int, int, int]) -> tuple[Amounts, list[float]]:
    """All wires in every place after 20 ticks, then the shares of ones once settled."""
    enzymes, enzyme_drift, seed = job
    data = json.loads(PROGRAM.read_text())
    data |= {"seed": seed, "ticks": TICKS, "observe_every": 5}
    data["constants"] |= {"enzymes": enzymes, "enzyme_drift": enzyme_drift}
    simulation = load(PROGRAM, parse_config(json.dumps(data)))
    space = simulation.compartment.space
    assert isinstance(space, Connected)
    one, zero = (parse_particle(f"wire({value})").__eq__ for value in (1, 0))
    early: Amounts = []
    all_ones, all_wires = [0.0] * 100, [0.0] * 100
    for row in simulation.rows():
        ones: Amounts = [store.count(one) for store in space.stores]
        wires = [n + store.count(zero) for n, store in zip(ones, space.stores, strict=True)]
        tick = row["tick"]
        assert tick is not None
        if tick == 20:
            early = wires
        if tick >= SETTLED:
            all_ones = [a + b for a, b in zip(all_ones, ones, strict=True)]
            all_wires = [a + b for a, b in zip(all_wires, wires, strict=True)]
    return early, shares(all_ones, all_wires)


type Results = dict[tuple[int, int], list[tuple[Amounts, list[float]]]]


@pytest.fixture(scope="module")
def results() -> Results:
    kinds = [(20, 0), (3, 0), (20, 100)]
    jobs = [(*kind, seed) for kind in kinds for seed in range(RUNS)]
    with ProcessPoolExecutor(12) as pool:
        found = pool.map(run, jobs)
        return {kind: list(itertools.islice(found, RUNS)) for kind in kinds}


def check(measured: Sequence[float], predicted: float) -> None:
    error = statistics.stdev(measured) / math.sqrt(len(measured))
    assert error < 0.01
    assert statistics.mean(measured) == pytest.approx(predicted, abs=4 * error + 0.001)


def test_wires_spread_as_if_there_were_no_enzymes(results: Results) -> None:
    """Every reaction replaces a wire where it was, so only movement changes how many there are."""
    _, wires = next(itertools.islice(expected(20), 20, None))
    for runs in results.values():
        # In units of the variation expected by chance, squared, this averages 1.
        errors = [
            (statistics.mean(early[p] for early, _ in runs) - n) ** 2 * RUNS / (n * (1 - n / 4000))
            for p, n in enumerate(wires)
        ]
        assert statistics.mean(errors) == pytest.approx(1, abs=0.6)


@pytest.mark.parametrize("enzymes", [20, 3])
def test_each_side_settles_where_reactions_balance_movement(results: Results, enzymes: int) -> None:
    ones, wires = next(itertools.islice(expected(enzymes), TICKS, None))
    for i, predicted in enumerate(shares(ones, wires)):
        check([settled[i] for _, settled in results[enzymes, 0]], predicted)


def test_wandering_enzymes_end_in_a_draw(results: Results) -> None:
    """NAND adds 1 - x - x² ones per reaction, and NOR (1 - x)² - x. Together that is 2 - 4x."""
    for i in range(len(FIGURES)):
        check([settled[i] for _, settled in results[20, 100]], 0.5)


@pytest.mark.parametrize("nands", [0, 250, 500, 1000])
def test_when_mixed_the_share_of_each_enzyme_sets_the_balance(nands: int) -> None:
    f = nands / 1000
    low, high = 0.0, 1.0
    while high - low > 1e-9:  # find where as many ones are made as destroyed
        x = (low + high) / 2
        gain = f * (1 - x - x * x) + (1 - f) * ((1 - x) ** 2 - x)
        low, high = (x, high) if gain > 0 else (low, x)
    data = json.loads(PROGRAM.read_text())
    del data["space"]
    infuse = {"wire(0)": 2000, "wire(1)": 2000, "nand()": nands, "nor()": 1000 - nands}
    data |= {
        "ticks": 150,
        "infuse": [{"copies": n, "particles": [p]} for p, n in infuse.items() if n],
        "observe": [{"name": "ones", "count": "wire(1)"}],
    }
    rows = list(load(PROGRAM, parse_config(json.dumps(data))).rows())
    ones = [n for row in rows[30:] if (n := row["ones"]) is not None]
    assert statistics.mean(ones) / 4000 == pytest.approx(low, abs=0.006)
