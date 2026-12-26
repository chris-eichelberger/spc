import random
from collections import Counter

import pytest

from spc.protein import Protein
from spc.storage import ExactCounts

A, B, C = Protein("A"), Protein("B"), Protein("C", 1)


def filled(**counts: int) -> ExactCounts:
    store = ExactCounts()
    for particle in (A, B, C):
        store.add(particle, counts.get(str(particle.head), 0))
    return store


def test_adding_and_removing() -> None:
    store = filled(A=3, C=2)
    store.add(A)
    store.remove(C, 2)
    assert store.total == 4
    assert store.largest(10) == [(A, 4)]


@pytest.mark.parametrize(("particle", "copies"), [(A, 4), (B, 1), (A, -1)])
def test_counts_never_go_negative(particle: Protein, copies: int) -> None:
    store = filled(A=3)
    with pytest.raises(ValueError, match="cannot remove"):
        store.remove(particle, copies)
    assert store.total == 3
    assert store.largest(10) == [(A, 3)]


def test_cannot_add_a_negative_number() -> None:
    with pytest.raises(ValueError, match="cannot add"):
        filled().add(A, -1)


def test_count_and_largest() -> None:
    store = filled(A=3, B=5, C=4)
    assert store.count(lambda p: p in (A, C)) == 7
    assert store.largest(2) == [(B, 5), (C, 4)]


def test_minimum() -> None:
    values = {A: 5, B: None, C: -2}
    assert filled(A=3, B=5, C=4).minimum(values.get) == -2
    assert filled(A=1, B=1).minimum(values.get) == 5
    assert filled(B=1).minimum(values.get) is None


def test_sum() -> None:
    values = {A: 5, B: None, C: -2}
    assert filled(A=3, B=5, C=4).sum(values.get) == 7
    assert filled(B=1).sum(values.get) == 0


def test_sampling_is_without_replacement_and_leaves_the_store_alone() -> None:
    store = filled(A=3, B=2)
    assert Counter(store.sample(99, random.Random(0))) == {A: 3, B: 2}
    assert store.total == 5
    assert filled().sample(5, random.Random(0)) == []


def test_sampling_is_fair() -> None:
    store, rng = filled(A=60, B=30, C=10), random.Random(1)
    seen = Counter(p for _ in range(3000) for p in store.sample(10, rng))
    first = Counter(store.sample(10, rng)[0] for _ in range(3000))
    for particle, share in ((A, 0.6), (B, 0.3), (C, 0.1)):
        assert seen[particle] / 30000 == pytest.approx(share, abs=0.015)
        assert first[particle] / 3000 == pytest.approx(share, abs=0.035)
