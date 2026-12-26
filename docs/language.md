# The `.spc` language

An enzyme is a rule. When it gets a turn, it tries to bind particles from its surroundings, checks a
condition, then destroys some of what it bound and releases new particles.

```text
# Replace any A(n) with B(n + 1).
enzyme bump():
  consume  A(n)
  emit     B(n + 1)
```

## Particles

A particle is a label with values in parentheses: `wolf(20)`, `tour(3, 120, 2, 1)`, `stop()`. Values are
integers or other particles. Integers may be negative and must fit in 64 bits.

The parentheses are always needed. `stop()` is a particle; `stop` on its own is a name.

## Rules

A rule has these lines, in this order. Only the first is always needed.

| Line | Meaning |
|---|---|
| `enzyme name(parameters):` | Starts a rule. |
| `consume  A(x)  B(y)` | Bind these particles, and destroy them if the reaction succeeds. |
| `consume one  A(x)  A(y)` | Bind them all, but destroy only one, chosen at random. |
| `keep  C(z)` | Bind this particle, but don't destroy it. |
| `when  x < y` | React only if this is true. 0 is false; any other integer is true. |
| `emit  D(x)  E(y)` | Release these particles. |

- Particles on a line are separated by spaces; values inside a particle, by commas.
- `consume` and `keep` lines can be repeated and mixed. They bind from left to right and top to bottom,
  each taking the first free particle that fits.
- For several outcomes, repeat `when` and `emit`. The first true `when` is used and the rest are ignored.
  A `when` with no `emit` just consumes.
- `#` starts a comment. Line breaks and indentation don't matter.
- `$name` is a constant, given a value by the run's configuration.

## Patterns

Particles after `consume` and `keep` are patterns. Matching is exact: `A(2)` binds `A(2)` only.

| Inside a particle | Fits |
|---|---|
| `x`, a new name | Anything, and gives x that value |
| `x`, a name that has a value | That value only, so `A(x, x)` needs two equal values |
| `x + 1`, `5` | That value only |
| `_` | Anything |
| `B(x, _)` | A nested particle |
| `...` | Any remaining values, including none. Must come last. |
| `rest...` | The same, and names them. Write `rest...` inside an emitted particle to put them back. |

A name can stand for a whole particle, as in `consume p`, only if it already has a value. So a mistyped
particle is an error, not something that binds everything.

## Expressions

From tightest to loosest:

| Operators | Meaning |
|---|---|
| `-x` | Negative |
| `*` `/` | Multiply; divide, discarding any remainder: `-11 / 3` is -3 |
| `+` `-` | Add, subtract |
| `&` | Bitwise and |
| `\|` | Bitwise or |
| `==` `!=` `<` `<=` `>` `>=` | Compare, giving 1 or 0. `==` and `!=` also compare particles. |
| `not` | 1 for 0, and 0 for any other integer |
| `and` | 1 if both are true, otherwise 0. The right side is skipped if the left decides it. |
| `or` | 1 if either is true, otherwise 0. Skips the same way. |

| Function | Meaning |
|---|---|
| `abs(x)` | Distance from 0 |
| `min(x, y)`, `max(x, y)` | The smaller, the larger |
| `chance(5, 100)` | 1 five times in a hundred, otherwise 0. Not allowed in patterns. |

These words are reserved: `enzyme`, `consume`, `one`, `keep`, `when`, `emit`, `and`, `or`, `not`, and the
function names.

## A reaction is all or nothing

A reaction **fails** if a pattern finds nothing to bind, no `when` is true, or a step makes no sense:
dividing by zero, adding a particle to a number, or an integer that doesn't fit in 64 bits. A failed
reaction changes nothing and releases everything it had bound.

When a reaction succeeds, everything it bound is used up for that tick. Kept particles are still there
next tick.

Failure is normal, because most attempts find nothing to do. To see the reasons, turn on debug logging for
`spc.reactions`.

## Enzymes are particles too

An enzyme particle is its rule's name and parameters. One rule can serve many enzymes: `nand(0, 1)` and
`nand(1, 2)` share this one.

```text
enzyme nand(from, to):
  consume one  wire(from, x)  wire(from, y)
  emit         wire(to, not (x and y))
```

**To build an enzyme, emit it.** From `blueprint(0, 3)`, this one builds a chain of three NAND stages:

```text
enzyme builder():
  consume  blueprint(k, last)
  when     k < last
  emit     nand(k, k + 1)  blueprint(k + 1, last)
```

**Parameters can be particles**, which allows reactions nobody wrote in advance. For example,
`react(key(1), lock(1), open(1))` turns a key and a lock into an open lock.

```text
enzyme react(a, b, c):
  consume  a  b
  emit     c
```

**Enzymes can be bound**, and so destroyed or replaced:

```text
enzyme shut_down():
  keep     stop(stage)
  consume  nand(stage, _)
```

- An enzyme cannot bind itself, but it can bind another copy of itself.
- A label belongs either to an enzyme or to data. Using an enzyme with the wrong number of parameters is
  an error when the program is loaded.
- An enzyme can choose the values in a new enzyme, but cannot invent a new rule.

## Differences from the 2009 language

| 2009 | Now |
|---|---|
| `COMPLEX(NOOP:tour VALUE(#2 #0))` | `tour(5)` |
| `IF(AND(EXISTS(MATCH(...)) test) COMPLEX(...))` | `consume` or `keep`, then `when`, then `emit` |
| `VALUE(#\d{0,16})`, then `GETCHILD($1 1)` | A name |
| `DENATURE($1)` | `consume` |
| `IF(RANDOM DENATURE($1) DENATURE($2))` | `consume one` |
| `ADD`, `LT`, `EQUAL` and so on | `+`, `<`, `==` |
| `${name}` | `$name` |
| A pattern for 2 also bound 3 | Exact |
| `DIVIDE` rounded to nearest, though documented as discarding the remainder | Discards the remainder |
| No negative numbers: `SUBTRACT` stopped at 0 | Signed; write `max(0, x - y)` to stop at 0 |
| `AND` and `OR` were both logical and bitwise | `and` and `or` are logical; `&` and `\|` are bitwise |
| Overflow kept the old value | The reaction fails |
| `PRINT` to announce a reaction | Reactions are recorded by the engine (Phase 2) |
| Any enzyme could be built or taken apart as a tree | Enzymes are built by giving a rule its parameters |
| `APPEND`, `BLOCK`, `DUMMY`, `GETCHILDREVERSE`, `LASTBOUND`, `NOTYET`, `POWER`, `REBIND`, `SHIFTL`, `SHIFTR`, `SQRT`, `XOR` | Removed |
