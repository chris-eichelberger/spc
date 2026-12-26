"""Proteins: immutable, hashable trees that serve as both data and code."""

import re
from collections.abc import Iterator
from functools import lru_cache

MAX_INT = 2**64 - 1

# A label or operator, a wildcard (`_`, `...`), or a named parameter (`$scale`).
_HEAD = re.compile(r"[A-Za-z][A-Za-z0-9_-]*|_|\.\.\.|\$[A-Za-z][A-Za-z0-9_-]*")


@lru_cache(maxsize=4096)
def _is_valid_name(name: str) -> bool:
    return _HEAD.fullmatch(name) is not None


class Protein:
    """A tree node: either an integer leaf, or a name with zero or more children.

    Plain integers are accepted as children: `Protein("tour", 3, 7)`.
    """

    __slots__ = ("_hash", "children", "head")

    head: str | int
    children: tuple[Protein, ...]

    def __init__(self, head: str | int, *children: Protein | int) -> None:
        if isinstance(head, bool) or not isinstance(head, (str, int)):
            raise TypeError(f"a protein's head must be a name or an integer, not {head!r}")
        if isinstance(head, int):
            if children:
                raise ValueError(f"the integer {head} cannot have children")
            if not 0 <= head <= MAX_INT:
                raise ValueError(f"integers must be between 0 and {MAX_INT}, not {head}")
        elif not _is_valid_name(head):
            raise ValueError(f"{head!r} is not a valid name")
        kids = tuple(c if isinstance(c, Protein) else Protein(c) for c in children)
        object.__setattr__(self, "head", head)
        object.__setattr__(self, "children", kids)
        object.__setattr__(self, "_hash", hash((head, kids)))

    def __setattr__(self, name: str, value: object) -> None:
        raise AttributeError("proteins are immutable")

    def __delattr__(self, name: str) -> None:
        raise AttributeError("proteins are immutable")

    def __reduce__(self):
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
        """The protein as `.spc` source, on one line."""
        match self.head, self.children:
            case "DEREF", (Protein(head=int(index)),) if index > 0:
                return f"${index}"
        if not self.children:
            return str(self.head)
        return f"{self.head}({' '.join(map(str, self.children))})"

    def __repr__(self) -> str:
        return f"<Protein {self}>"
