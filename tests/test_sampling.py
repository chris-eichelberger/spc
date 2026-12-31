"""A capped sample: it holds its limit, and what it says of the whole volume is right on average."""

import collections
import statistics
from math import sqrt
from pathlib import Path

import pytest

from spc.config import Config, ConfigError, parse_config, with_setting
from spc.engine import LimitReached
from spc.fast import FastCompartment
from spc.language import parse_particle, parse_program
from spc.runner import load, run_to_folder
from spc.space import Chances, Connected, Layout, Mixed
from spc.storage import ExactCounts

PROGRAMS = Path(__file__).parent.parent / "programs"
FAR = 4.5  # standard errors


def volume(
    source: str, contents: dict[str, int], places: int, sample: int | None, seed: int = 1
) -> FastCompartment:
    rules = parse_program(source, {})
    made = FastCompartment(rules, Mixed(ExactCounts(), places), seed, sample=sample)
    for text, copies in contents.items():
        made.add(parse_particle(text, rules, {}), copies)
    return made


def test_growth_without_end_fits_in_the_cap() -> None:
    """Every copier makes one more in each tick, so there are 10 x 2^12 after 12 ticks."""
    ends = []
    for seed in range(20):
        run = volume("enzyme copier(): emit copier()", {"copier()": 10}, 100_000, 1000, seed)
        for _ in range(12):
            run.advance()
            assert run.total <= 1000
        ends.append(run.store.total / (10 * 2**12))
    assert statistics.mean(ends) == pytest.approx(1, abs=0.01)


def test_each_kind_keeps_its_share() -> None:
    contents = {f"A({n})": n for n in range(1, 60)}
    run = volume("enzyme rest(): consume B() emit B()", contents, 1000, 5000)
    before = run.counts()
    run._thin(10_000)
    share = run.places / run.all_places
    assert share == 0.25
    after = run.counts()
    for particle, copies in before.items():
        assert abs(after.get(particle, 0) - copies * share) < 1
    assert run.total == pytest.approx(sum(before.values()) * share, abs=1)


def test_a_rare_kind_is_lost_as_often_as_derived() -> None:
    """With n copies and a share s, n x s are kept on average: none or one, if that is below 1."""
    runs = 2000
    found: collections.Counter[int] = collections.Counter()
    for seed in range(runs):
        run = volume(
            "enzyme rest(): consume B() emit B()", {"rare()": 3, "B()": 997}, 1000, 1000, seed
        )
        run._thin(2500)  # keep a fifth
        found[run.counts().get(parse_particle("rare()", run.rules, {}), 0)] += 1
    assert set(found) == {0, 1}
    kept = found[1] / runs
    assert abs(kept - 0.6) < FAR * sqrt(0.6 * 0.4 / runs)


def test_reactions_go_as_fast_as_in_the_whole_volume() -> None:
    source = "enzyme eat(): consume A() emit B()"
    contents = {"eat()": 4000, "A()": 4000, "C()": 4000}
    whole, part = (
        [volume(source, contents, 4000, cap, seed).advance()["eat"] for seed in range(100)]
        for cap in (None, 3000)
    )
    error = sqrt((statistics.variance(whole) + statistics.variance(part)) / 100)
    assert abs(statistics.mean(whole) - statistics.mean(part)) < FAR * error
    assert error < 0.02 * statistics.mean(whole)


def test_nand_settles_at_the_golden_ratio() -> None:
    path = PROGRAMS / "nand.json"
    config = with_setting(parse_config(path.read_text(encoding="utf-8")), "sample", 1000)
    shares = []
    for seed in range(40):
        run = load(path, config.model_copy(update={"seed": seed, "ticks": 40}))
        *_, last = run.rows()
        assert run.sample is not None
        assert run.sample["particles"] <= 1000
        assert last["particles"] == pytest.approx(3000, rel=0.01)
        ones, zeros = last["ones"], last["zeros"]
        assert ones is not None
        assert zeros is not None
        shares.append(ones / (ones + zeros))
    error = statistics.stdev(shares) / sqrt(len(shares))
    assert abs(statistics.mean(shares) - (sqrt(5) - 1) / 2) < FAR * error


def test_energy_balances_on_average() -> None:
    path = PROGRAMS / "predation.json"
    config = with_setting(parse_config(path.read_text(encoding="utf-8")), "sample", 5000)
    gaps = []
    for seed in range(20):
        run = load(path, config.model_copy(update={"seed": seed, "ticks": 60}))
        first = run.energy
        for _ in run.rows():
            pass
        last = run.energy
        assert first is not None
        assert last is not None
        moved = run.compartment.absorbed + run.compartment.heat
        assert moved > 0
        gaps.append((first + run.compartment.absorbed - run.compartment.heat - last) / moved)
    assert abs(statistics.mean(gaps)) < 0.01


def test_a_cap_that_is_not_reached_changes_nothing() -> None:
    path = PROGRAMS / "tsp.json"
    config = parse_config(path.read_text(encoding="utf-8"))
    whole, capped = (
        list(load(path, config.model_copy(update={"ticks": 10, "sample": cap})).rows())
        for cap in (None, 100_000)
    )
    assert whole == capped


def test_the_same_seed_gives_the_same_sample() -> None:
    path = PROGRAMS / "tsp.json"
    config = parse_config(path.read_text(encoding="utf-8"))
    config = config.model_copy(update={"ticks": 10, "sample": 1500})
    first, second = (list(load(path, config).rows()) for _ in range(2))
    assert first == second


def test_a_sample_smaller_than_one_place() -> None:
    contents = {"copier()": 50}
    run = volume("enzyme copier(): emit copier()", contents, 5, 60)
    with pytest.raises(LimitReached, match="less than one place"):
        collections.deque((run.advance() for _ in range(9)), maxlen=0)


def test_the_summary_says_that_it_is_a_sample(tmp_path: Path) -> None:
    path = PROGRAMS / "nand.json"
    config = parse_config(path.read_text(encoding="utf-8"))
    assert (
        run_to_folder(load(path, config.model_copy(update={"ticks": 1})), tmp_path)["sample"]
        is None
    )
    config = config.model_copy(update={"ticks": 1, "sample": 1000})
    summary = run_to_folder(load(path, config), tmp_path)
    assert summary["sample"] is not None
    assert summary["sample"]["each_stands_for"] > 2
    assert summary["particles"] == pytest.approx(3000, rel=0.01)


BASE = {
    "enzymes": "x.spc",
    "ticks": 1,
    "places": 4,
    "infuse": [{"copies": 1, "particles": ["A()"]}],
}


@pytest.mark.parametrize(
    ("extra", "problem"),
    [
        ({"space": {"layout": "line", "moves_per_1000": {"others": 1}}}, "well-mixed"),
        ({"engine": "reference"}, "fast engine"),
        ({"limits": {"particles": 5}}, "limits.particles"),
    ],
)
def test_where_a_sample_cannot_be_used(extra: dict[str, object], problem: str) -> None:
    with pytest.raises(ValueError, match=problem):
        Config.model_validate(BASE | {"sample": 10} | extra)


def test_the_engine_refuses_to_sample_places_that_keep_their_contents() -> None:
    space = Connected(Layout(4), Chances(1, {}), ExactCounts)
    with pytest.raises(ValueError, match="well-mixed"):
        FastCompartment({}, space, 1, sample=10)


def test_sample_as_both_a_setting_and_a_constant() -> None:
    config = Config.model_validate(BASE | {"constants": {"sample": 1}})
    with pytest.raises(ConfigError, match="both a setting and a constant"):
        with_setting(config, "sample", 5)
