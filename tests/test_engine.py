import random
import re
from collections import Counter
from collections.abc import Iterable, Mapping

import pytest
from hypothesis import given, settings
from hypothesis import strategies as st

from spc.energy import energy_of, total_energy
from spc.engine import Compartment, LimitReached, Limits
from spc.language import parse_particle, parse_program
from spc.mass import SPARE, Masses
from spc.protein import Protein
from spc.space import Mixed
from spc.storage import ExactCounts


def compartment(
    source: str,
    contents: Mapping[str, int],
    places: int = 1,
    seed: int = 0,
    limits: Limits | None = None,
) -> Compartment:
    rules = parse_program(source)
    made = Compartment(rules, Mixed(ExactCounts(), places), random.Random(seed), limits)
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


def test_a_bound_enzyme_is_busy_and_so_is_what_it_holds() -> None:
    source = """
    enzyme grip(): consume A() hold when 0 release
    enzyme eat(): consume A()
    """
    made = compartment(source, {"grip()": 3, "A()": 5})
    assert len(made.tick()) == 3
    assert as_text(contents(made)) == {"bound(grip(), A())": 3, "A()": 2}
    assert made.tick() == []
    made.add(parse_particle("eat()"), 9)
    assert len(made.tick()) == 2  # only the loose ones
    assert as_text(contents(made)) == {"bound(grip(), A())": 3, "eat()": 9}


def test_a_bound_enzyme_can_be_bound_by_another() -> None:
    source = """
    enzyme grip(): consume A() hold emit B()
    enzyme block(): keep bound(grip(), _) hold
    """
    outcomes = set()
    for seed in range(20):
        made = compartment(source, {"block()": 1, "bound(grip(), A())": 1}, seed=seed)
        made.tick()
        outcomes.add(" ".join(sorted(as_text(contents(made)))))
    # Whichever has the first turn wins. While blocked, the inner enzyme can't react.
    assert outcomes == {"bound(block(), bound(grip(), A()))", "B() block() grip()"}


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
                if draw(st.integers(0, 9)) == 0:
                    patterns.append("bound(...)")
                    continue
                inside = draw(st.sampled_from(["_", "1", "new", *names]))
                if inside == "new":
                    names.append(inside := f"x{len(names)}")
                patterns.append(f"{draw(st.sampled_from(LABELS + ENZYMES))}({inside})")
            lines.append(f"{kind} {' '.join(patterns)}")
        holds = draw(st.booleans())
        if holds:
            lines.append(draw(st.sampled_from(["hold", "when chance(1, 2) hold"])))
            lines.append("when chance(1, 4) release")
        value = st.sampled_from(names)
        products = [
            f"{draw(st.sampled_from(LABELS + ENZYMES))}(({draw(value)} + 1) & 3)"
            for _ in range(draw(st.integers(0, 3)))
        ]
        if holds or draw(st.booleans()):
            lines.append(f"when {draw(value)} < 2 or chance(1, 2)")
        lines.append(f"emit {' '.join(products or ['A(0)'])}")
        rules.append(f"enzyme {enzyme}(k):\n  " + "\n  ".join(lines))
    return "\n".join(rules)


def loose_parts(particles: Iterable[Protein]) -> Counter[Protein]:
    """The particles, counting what an enzyme holds as well as the enzyme."""
    parts: Counter[Protein] = Counter()
    for particle in particles:
        parts.update(
            loose_parts(particle.children) if particle.head == "bound" else Counter([particle])
        )
    return parts


@settings(max_examples=150)
@given(programs(), st.integers(0, 2**32), st.integers(1, 40), st.integers(0, 300))
def test_mass_never_changes(source: str, seed: int, places: int, spares: int) -> None:
    start = {f"{label}({n})": 4 for label in LABELS + ENZYMES for n in range(3)}
    made = compartment(source, start | {"spare()": spares}, places, seed)
    made.masses = Masses(made.rules, {"A": 3, "B": 2})
    total = made.store.sum(made.masses.of)
    for _ in range(8):
        for _, reaction in made.tick():
            before, after = map(made.masses.total, (reaction.consumed, reaction.emitted))
            assert before == after
            # It never takes spares only to give them back.
            assert SPARE not in reaction.consumed or SPARE not in reaction.emitted
        assert made.store.sum(made.masses.of) == total


def with_springs(source: str) -> str:
    """The same program, but each B is now a free spring and each C holds one."""
    value = r"((?:\(\w+ \+ 1\) & 3)|\w+)"
    source = re.sub(rf"\bB\({value}\)", r"energy(\1)", source)
    return re.sub(rf"\bC\({value}\)", r"C(energy(\1))", source)


@settings(max_examples=150)
@given(
    programs(),
    st.integers(0, 2**32),
    st.integers(1, 40),
    st.integers(0, 60),
    st.booleans(),
)
def test_only_light_adds_energy(
    source: str, seed: int, places: int, light: int, conserve_mass: bool
) -> None:
    start = {f"{name}({n})": 4 for name in ("A", "energy", *ENZYMES) for n in range(3)}
    start |= {f"C(energy({n}))": 4 for n in range(3)}
    made = compartment(with_springs(source), start | {"spare()": 100}, places, seed)
    made.conserve_energy, made.light = True, light
    made.masses = Masses(made.rules) if conserve_mass else None
    first = made.store.sum(energy_of)
    for _ in range(8):
        for _, reaction in made.tick():
            gained = total_energy(reaction.emitted) - total_energy(reaction.consumed)
            assert gained == 1 if reaction.kind == "light" else gained <= 0
        assert made.store.sum(energy_of) == first + made.absorbed - made.heat
    assert made.absorbed <= 8 * light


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
        for acting, reaction in made.tick():
            assert Counter(reaction.consumed) <= Counter([acting, *reaction.bound])
            if reaction.kind != "react":  # binding and releasing only rearrange
                assert loose_parts(reaction.consumed) == loose_parts(reaction.emitted)
            used.update([acting, *reaction.bound])
            consumed.update(reaction.consumed)
            emitted.update(reaction.emitted)
        assert used <= before  # nothing is used twice
        after = contents(made)
        assert after == before - consumed + emitted
        assert made.store.total == after.total()
        for particle in after:  # whatever is bound can be written down and read back
            assert parse_particle(str(particle), made.rules) == particle
