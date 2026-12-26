import os
import pickle
import subprocess
import sys

import pytest

from spc.protein import MAX_INT, MIN_INT, Protein


def test_equal_trees_are_equal_and_hash_alike() -> None:
    a, b = Protein("tour", 1, Protein("x")), Protein("tour", 1, Protein("x"))
    assert a == b
    assert hash(a) == hash(b)
    assert len({a, b}) == 1


def test_order_nesting_and_kind_matter() -> None:
    assert Protein("p", 1, 2) != Protein("p", 2, 1)
    assert Protein("p", Protein("q", 1)) != Protein("p", Protein("q"), 1)
    assert Protein("p") != "p"


def test_immutable() -> None:
    protein = Protein("p", 1)
    with pytest.raises(AttributeError):
        protein.head = "q"
    with pytest.raises(AttributeError):
        del protein.children


@pytest.mark.parametrize("head", ["", "two words", "a(b)", "9lives", "$1", "a,b", "a-b", "_"])
def test_invalid_names(head: str) -> None:
    with pytest.raises(ValueError, match="valid label"):
        Protein(head)


@pytest.mark.parametrize("value", [MIN_INT - 1, MAX_INT + 1])
def test_integers_out_of_range(value: int) -> None:
    with pytest.raises(ValueError, match="64 bits"):
        Protein(value)


def test_other_misuse() -> None:
    with pytest.raises(ValueError, match="cannot have children"):
        Protein(3, 4)
    with pytest.raises(TypeError):
        Protein(True)
    with pytest.raises(TypeError):
        Protein(1.5)  # type: ignore[arg-type]


def test_walk_is_depth_first() -> None:
    tree = Protein("a", Protein("b", 1), 2)
    assert [n.head for n in tree.walk()] == ["a", "b", 1, 2]


def test_pickles_between_processes_with_different_string_hashes() -> None:
    script = (
        "import pickle, sys; from spc.protein import Protein;"
        "sys.stdout.buffer.write(pickle.dumps(Protein('tour', 1, Protein('x'))))"
    )
    for seed in ("1", "2"):
        env = os.environ | {"PYTHONHASHSEED": seed}
        out = subprocess.run(
            [sys.executable, "-c", script], env=env, capture_output=True, check=True
        )
        assert pickle.loads(out.stdout) in {Protein("tour", 1, Protein("x"))}


def test_text() -> None:
    assert str(Protein("key")) == "key()"
    assert str(Protein("tour", 1, Protein("x", -2))) == "tour(1, x(-2))"
