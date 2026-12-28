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
| `hold` | Stay bound to these particles until an outcome happens. See [below](#holding-on). |
| `when  x < y` | React only if this is true. 0 is false; any other integer is true. |
| `emit  D(x)  E(y)` | Produce these particles. |
| `release` | Let go of everything held, unchanged. |

- Particles on a line are separated by spaces; values inside a particle, by commas.
- `consume` and `keep` lines can be repeated and mixed. They bind from left to right and top to bottom,
  each taking a free particle that fits, chosen at random. If a later one then finds nothing, the enzyme goes
  back and tries other particles, so it finds a combination if there is one in its surroundings.
- If no `when` is true, the enzyme does nothing more in this tick. It doesn't look for other particles.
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

These words are reserved: `enzyme`, `consume`, `one`, `keep`, `hold`, `when`, `emit`, `release`, `and`, `or`, `not`, and the
function names.

## A reaction is all or nothing

A reaction **fails** if no combination of free particles fits its patterns, no `when` is true, or a step makes no sense:
dividing by zero, adding a particle to a number, or an integer that doesn't fit in 64 bits. A failed
reaction changes nothing. The enzyme frees what it had bound, unless its rule says `hold`.

When a reaction succeeds, everything it bound is used up for that tick. Kept particles are still there
next tick.

Failure is normal, because most attempts find nothing to do. To see the reasons, turn on debug logging for
`spc.reactions`.

## Holding on

Without `hold`, an enzyme binds and reacts at once, and is ready again in the next tick. Real enzymes stay
bound for a while, and their speeds depend on how long. With `hold`, an enzyme binds in one tick and its
outcomes wait until the next:

```text
enzyme convert():
  consume  substrate()
  when     chance(500, 1000)
  hold
  when     chance(20, 1000)
  emit     product()
  when     chance(30, 1000)
  release
```

- A `when` before `hold` decides whether to bind. Leave it out to bind whatever fits.
- In every later tick, the outcomes are tried in order. If no `when` is true, the enzyme goes on holding.
  With no outcomes at all, it never lets go.
- An outcome with `emit`, or with only `when`, is a reaction: consumed particles are destroyed, kept ones let
  go. `release` lets everything go and is not counted as a reaction.
- The second `when` is reached only if the first is false. So here the chance of release is 98% of 3%.

**While bound, they are one particle:** `bound(convert(), substrate())`, the enzyme first, then what it holds in
the order of its rule. So a pattern for `substrate()` or `convert()` finds only free ones, and an observer
can count `bound(convert(), _)`. Only binding makes such a particle, so an enzyme can't emit one it writes
out itself, but a run may start with some.

**An inhibitor is an enzyme that holds another enzyme.** This one competes with the substrate, as `convert()` fits
only a free enzyme. One that binds after the substrate would hold `bound(convert(), _)` instead.

```text
enzyme block():
  consume  convert()
  hold
  when     chance(30, 1000)
  release
```

`programs/michaelis_menten.spc` gives the speeds that follow from these chances.

## Spare parts

If a run [conserves mass](configuration.md#conserving-mass), a reaction also takes up or gives off `spare()`
particles to make up any difference in mass. You don't write this in the rule. Without enough spares in the same place, the
reaction fails, or a bound enzyme goes on holding.

## Energy

If a run [conserves energy](configuration.md#conserving-energy), `energy(n)` is a spring holding n units, and a rule must
get its energy from something it consumes:

```text
enzyme grass_grows():
  consume  grass(energy(e))  energy(1)
  emit     grass(energy(e + 1))  energy(0)
```

A reaction that would create energy, or take a spring below 0, fails. Otherwise `energy` is a label like any other.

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
