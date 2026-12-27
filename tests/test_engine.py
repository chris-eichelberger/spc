import random
from collections import Counter
from collections.abc import Mapping

import pytest
from hypothesis import given, settings
from hypothesis import strategies as st

from spc.engine import Compartment, LimitReached, Limits
from spc.language import parse_particle, parse_program
from spc.protein import Protein
from spc.storage import ExactCounts


def compartment(
    source: str,
    contents: Mapping[str, int],
    places: int = 1,
    seed: int = 0,
    limits: Limits | None = None,
) -> Compartment:
    rules = parse_program(source)
    made = Compartment(rules, ExactCounts(), places, random.Random(seed), limits)
    for text, copies in contents.items():
        made.add(parse_particle(text, rules), copies)
    return made


def contents(made: Compartment) -> Counter[Protein]:
    return Counter(dict(made.store.largest(10**9)))


def as_text(counts: Counter[Protein]) -> dict[str, int]:
    return {str(p): n for p, n in counts.items()}


def run_until_stopped(made: Compartment) -> None:
    for _ in range(1000):
        made.tick()


def test_a_tick_applies_every_reaction() -> None:
    made = compartment("enzyme bump(): consume A(n) emit A(n + 1)", {"bump()": 3, "A(1)": 5})
    events = made.tick()
    assert len(events) == 3
    # New particles wait for the next tick, so nothing reaches A(3).
    assert as_text(contents(made)) == {"bump()": 3, "A(1)": 2, "A(2)": 3}


def test_a_kept_particle_serves_one_enzyme_per_tick() -> None:
    source = "enzyme use(): keep helper() consume A()"
    made = compartment(source, {"use()": 5, "helper()": 2, "A()": 9})
    assert len(made.tick()) == 2
    assert as_text(contents(made)) == {"use()": 5, "helper()": 2, "A()": 7}


def test_an_enzyme_cannot_bind_itself_but_can_bind_a_copy() -> None:
    source = "enzyme eat(): consume eat()"
    alone = compartment(source, {"eat()": 1})
    assert alone.tick() == []
    pair = compartment(source, {"eat()": 2})
    assert len(pair.tick()) == 1  # the eaten one gets no turn of its own
    assert as_text(contents(pair)) == {"eat()": 1}


def test_an_enzyme_that_did_nothing_can_still_be_bound() -> None:
    source = "enzyme idle(): consume nothing()\nenzyme eat(): consume idle()"
    for seed in range(10):  # whichever gets the first turn
        assert len(compartment(source, {"idle()": 1, "eat()": 1}, seed=seed).tick()) == 1


def test_every_enzyme_gets_a_turn_wherever_it_is() -> None:
    made = compartment("enzyme make(): emit A()", {"make()": 50}, places=8)
    assert len(made.tick()) == 50


@pytest.mark.parametrize("places", [1, 4, 20])
def test_particles_meet_only_if_they_land_in_the_same_place(places: int) -> None:
    source = "enzyme eat(): consume A()"
    met = sum(
        len(compartment(source, {"eat()": 1, "A()": 1}, places, seed).tick())
        for seed in range(4000)
    )
    assert met / 4000 == pytest.approx(1 / places, abs=0.03)


def test_built_enzymes_join_in() -> None:
    source = """
    enzyme builder(): consume blueprint(k) emit bump(k)
    enzyme bump(by): consume A(n) emit A(n + by)
    """
    made = compartment(source, {"builder()": 1, "blueprint(5)": 1, "A(1)": 1})
    made.tick()
    assert "bump(5)" in as_text(contents(made))
    made.tick()
    assert "A(6)" in as_text(contents(made))


def test_population_limit() -> None:
    made = compartment(
        "enzyme copy(): keep copy() emit copy()", {"copy()": 2}, limits=Limits(particles=100)
    )
    with pytest.raises(LimitReached, match="more than 100 particles"):
        run_until_stopped(made)
    assert made.store.total == 100


def test_size_limit() -> None:
    made = compartment(
        "enzyme grow(): consume A(r...) emit A(r..., 1)", {"grow()": 1, "A()": 1},
        limits=Limits(size=20),
    )  # fmt: skip
    with pytest.raises(LimitReached, match="21 parts, above the limit of 20"):
        run_until_stopped(made)


def test_depth_limit_is_what_the_parser_can_read_back() -> None:
    source, start = "enzyme wrap(): consume A(x) emit A(B(x))", {"wrap()": 1, "A(1)": 1}
    made = compartment(source, start)
    with pytest.raises(LimitReached, match="nested more than 50 deep"):
        run_until_stopped(made)
    made = compartment(source, start)
    for _ in range(48):
        made.tick()
    deepest = next(p for p in contents(made) if p.head == "A")
    assert deepest.depth == 50
    assert parse_particle(str(deepest)) == deepest


# --- any program at all --------------------------------------------------------------------------

LABELS = ("A", "B", "C")
ENZYMES = ("e0", "e1", "e2")


@st.composite
def programs(draw: st.DrawFn) -> str:
    """Three enzymes that bind, emit, copy and destroy data and each other."""
    rules = []
    for enzyme in ENZYMES:
        lines, names = [], ["k"]
        for _ in range(draw(st.integers(1, 3))):
            kind = draw(st.sampled_from(["consume", "consume one", "keep"]))
            patterns = []
            for _ in range(draw(st.integers(2 if kind == "consume one" else 1, 2))):
                inside = draw(st.sampled_from(["_", "1", "new", *names]))
                if inside == "new":
                    names.append(inside := f"x{len(names)}")
                patterns.append(f"{draw(st.sampled_from(LABELS + ENZYMES))}({inside})")
            lines.append(f"{kind} {' '.join(patterns)}")
        value = st.sampled_from(names)
        products = [
            f"{draw(st.sampled_from(LABELS + ENZYMES))}(({draw(value)} + 1) & 3)"
            for _ in range(draw(st.integers(0, 3)))
        ]
        if draw(st.booleans()):
            lines.append(f"when {draw(value)} < 2 or chance(1, 2)")
        lines.append(f"emit {' '.join(products or ['A(0)'])}")
        rules.append(f"enzyme {enzyme}(k):\n  " + "\n  ".join(lines))
    return "\n".join(rules)


@settings(max_examples=150)
@given(programs(), st.integers(0, 2**32), st.integers(1, 40))
def test_the_population_changes_by_exactly_what_reactions_say(
    source: str, seed: int, places: int
) -> None:
    start = {f"{label}({n})": 4 for label in LABELS + ENZYMES for n in range(3)}
    made = compartment(source, start, places, seed)
    for _ in range(8):
        before = contents(made)
        used: Counter[Protein] = Counter()
        consumed: Counter[Protein] = Counter()
        emitted: Counter[Protein] = Counter()
        for enzyme, reaction in made.tick():
            assert Counter(reaction.consumed) <= Counter(reaction.bound)
            used.update([enzyme, *reaction.bound])
            consumed.update(reaction.consumed)
            emitted.update(reaction.emitted)
        assert used <= before  # nothing is used twice
        after = contents(made)
        assert after == before - consumed + emitted
        assert made.store.total == after.total()
