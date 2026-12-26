"""Proteins: immutable, hashable trees. Data particles and enzymes are both proteins."""

import re
from collections.abc import Iterator
from functools import lru_cache

MIN_INT = -(2**63)
MAX_INT = 2**63 - 1
MAX_DEPTH = 50  # how deeply particles and expressions may nest

_LABEL = re.compile(r"[A-Za-z][A-Za-z0-9_]*")


@lru_cache(maxsize=4096)
def _is_label(text: str) -> bool:
    return _LABEL.fullmatch(text) is not None


class Protein:
    """A tree node: either an integer leaf, or a label with zero or more children.

    Plain integers are accepted as children: `Protein("tour", 3, 7)`.
    """

    __slots__ = ("_hash", "children", "depth", "head", "size")

    head: str | int
    children: tuple[Protein, ...]
    size: int  # nodes in the tree
    depth: int  # nodes on its longest branch
    _hash: int

    def __init__(self, head: str | int, *children: Protein | int) -> None:
        if isinstance(head, bool) or not isinstance(head, (str, int)):
            raise TypeError(f"a protein's head must be a label or an integer, not {head!r}")
        if isinstance(head, int):
            if children:
                raise ValueError(f"the integer {head} cannot have children")
            if not MIN_INT <= head <= MAX_INT:
                raise ValueError(f"{head} does not fit in 64 bits")
        elif not _is_label(head):
            raise ValueError(f"{head!r} is not a valid label")
        kids = tuple(c if isinstance(c, Protein) else Protein(c) for c in children)
        object.__setattr__(self, "head", head)
        object.__setattr__(self, "children", kids)
        object.__setattr__(self, "_hash", hash((head, kids)))
        object.__setattr__(self, "size", 1 + sum(k.size for k in kids))
        object.__setattr__(self, "depth", 1 + max((k.depth for k in kids), default=0))

    def __setattr__(self, name: str, value: object) -> None:
        raise AttributeError("proteins are immutable")

    def __delattr__(self, name: str) -> None:
        raise AttributeError("proteins are immutable")

    def __reduce__(self) -> tuple[type[Protein], tuple[str | int | Protein, ...]]:
        # Rebuild on unpickling: string hashes differ between processes.
        return Protein, (self.head, *self.children)

    @property
    def is_int(self) -> bool:
        return isinstance(self.head, int)

    def walk(self) -> Iterator[Protein]:
        """Yield this node, then every descendant, depth first."""
        yield self
        for child in self.children:
            yield from child.walk()

    def __eq__(self, other: object) -> bool:
        if self is other:
            return True
        if not isinstance(other, Protein):
            return NotImplemented
        return (
            self._hash == other._hash
            and self.head == other.head
            and self.children == other.children
        )

    def __hash__(self) -> int:
        return self._hash

    def __str__(self) -> str:
        """The protein as `.spc` source."""
        return (
            str(self.head) if self.is_int else f"{self.head}({', '.join(map(str, self.children))})"
        )

    def __repr__(self) -> str:
        return f"<Protein {self}>"
