# The `.spc` language

An enzyme is a small tree-shaped program. When it gets a turn, it tries to bind particles from its
surroundings, computes with them, and may release new particles or destroy bound ones.

```text
# Replace any A(n) with B(n+1).
enzyme bump:
  IF( MATCH(A(int))
    COMPLEX(
      EMIT( B( ADD(GETCHILD($1 0) 1) ) )
      DENATURE($1) ) )
```

## Writing it

| Form | Meaning |
|---|---|
| `enzyme name:` | Starts an enzyme. Its body is one term beginning with an operator. |
| `5` | An integer from 0 to 2⁶⁴ − 1. There are no negative numbers. |
| `tour(1 x)`, `x` | A labelled particle, with or without children. |
| `ADD(1 2)`, `RANDOM` | An operator. |
| `$1`, `$2` | The first, second, ... particle bound so far. |
| `$scale` | A parameter, given a value by the run's configuration. |
| `# ...` | A comment, to the end of the line. |

Separate arguments with spaces, not commas. Line breaks and indentation don't matter. Names of two or more
capital letters are reserved for operators, so a misspelled operator is an error, not a new label.

## Patterns

`MATCH` takes a pattern. Matching is exact unless you use a wildcard: `MATCH(A(2))` binds `A(2)` only.

| Pattern | Binds |
|---|---|
| `int` | Any integer |
| `_` | Any one particle or child |
| `...` | Any further children, including none; only as the last child of a label |
| `A(int _)` | An `A` with exactly two children, the first an integer |
| `answer(ADD(GETCHILD($1 0) 1) int)` | Operators run first, then their value must match exactly |

## A reaction is all or nothing

An attempt **fails** if a needed binding isn't available, or a step makes no sense (dividing by zero,
adding a label, a missing child, a result above 2⁶⁴ − 1). A failed attempt changes nothing and releases
everything it had bound. So does an attempt that neither emits nor denatures.

When a reaction succeeds, everything it bound is used up for that tick. Bound particles that weren't
denatured, such as cofactors, are still there next tick.

A failure is not an error message, because most attempts fail in normal running. To see the reasons, turn
on debug logging for `spc.operators`.

## Operators

Arguments are evaluated left to right unless noted. "Fails" means the whole reaction fails.

### Binding and changing the surroundings

| Operator | Arguments | Definition |
|---|---|---|
| `MATCH` | 1 | Binds a free particle that fits the pattern, and returns it. If none does, it fails, except as a condition (below). |
| `DEREF` | 1 | `DEREF(1)` is `$1`. Fails if nothing is bound there. |
| `LASTBOUND` | 0 | The most recently bound particle. |
| `REBIND` | 2 | `REBIND(1 x)` makes `$1` mean x from now on, and returns x. The particle itself is unaffected, so denature it first. |
| `EMIT` | 1 | Releases the particle, and returns it. |
| `DENATURE` | 1 or more | Destroys bound particles. Fails if there is no bound copy left to destroy. |

**Conditions.** Directly inside `IF` (as the condition), `AND`, `OR`, `XOR` or `NOT`, a `MATCH` means "did
it bind?" and gives 1 or 0. This holds even if the particle it bound is the integer 0.

### Control

| Operator | Arguments | Definition |
|---|---|---|
| `IF` | 2 or 3 | Evaluates the condition, then only the chosen branch. Only the integer 0 is false. With no third argument, a false condition gives `NOOP`. |
| `EXISTS` | 1 | 1 if the argument can be evaluated, 0 if it fails, undoing anything it did. A value of 0 still exists. |
| `COMPLEX` | 0 or more | Does each step in order. Fails if any step fails. |
| `BLOCK` | 0 or more | Returns itself without evaluating its contents. |
| `NOOP` | 0 | Does nothing. |
| `PRINT` | 0 or more | Logs its values, even if the reaction later fails. Returns `NOOP`. |

`COMPLEX`, `BLOCK` and `NOOP` are not particles and cannot be emitted.

### Structure

| Operator | Arguments | Definition |
|---|---|---|
| `EQUAL` | 2 | 1 if both values are identical trees, otherwise 0. |
| `GETCHILD` | 2 | `GETCHILD(p 0)` is p's first child. Fails if there is no such child. |
| `GETCHILDREVERSE` | 2 | The same, counting from the end: 0 is the last child. |
| `APPEND` | 2 or more | The first value with the others added as its last children. |

### Logic

These are bitwise, except `NOT`. On 0 and 1 they behave as ordinary logic. Take care when mixing: `AND(1 2)` is 0.

| Operator | Arguments | Definition |
|---|---|---|
| `AND` | 1 or more | Bitwise and. Stops at the first 0, so later arguments aren't evaluated. |
| `OR` | 1 or more | Bitwise or. Evaluates everything. |
| `XOR` | 1 or more | Bitwise exclusive or. |
| `NOT` | 1 | Logical: 1 for 0, and 0 for anything else. |

### Arithmetic

| Operator | Arguments | Definition |
|---|---|---|
| `ADD` | 1 or more | Sum. |
| `SUBTRACT` | 1 or more | The first minus all the others, but never below 0. |
| `ABSDIFF` | 2 | The distance between two integers. |
| `MULTIPLY` | 2 or more | Product. |
| `DIVIDE` | 2 or more | Divides by each in turn, discarding remainders: `DIVIDE(11 3)` is 3. |
| `POWER` | 2 | The first to the power of the second. `POWER(0 0)` is 1. |
| `SQRT` | 1 | Square root, rounded down. |
| `SHIFTL` | 2 | Shifts left by a number of bits. |
| `SHIFTR` | 2 | Shifts right by a number of bits. |
| `LT` | 2 | 1 if the first is less than the second, otherwise 0. |
| `GT` | 2 | 1 if the first is greater than the second, otherwise 0. |

### Chance

| Operator | Arguments | Definition |
|---|---|---|
| `RANDOM` | 0 | 0 or 1, equally likely. |
| `CHANCE` | 2 | `CHANCE(5 100)` is 1 five times in a hundred, otherwise 0. |

## Differences from the 2009 language

| 2009 | Now |
|---|---|
| `COMPLEX(NOOP:tour ...)` | `tour(...)` |
| `VALUE(#2 #0)` | `5` |
| `GETCHILD($1 1)` for the first item after the tag | `GETCHILD($1 0)` |
| `EXISTS(MATCH(NOTYET(p)))` | `MATCH(p)` |
| `VALUE(#\d{0,16})` | `int` |
| `${name}` | `$name` |
| A pattern for 2 also bound 3 | Exact |
| `DIVIDE` and `SQRT` rounded to nearest, though documented as discarding the fraction | Always round down |
| `NOT` documented as bitwise, but logical in practice | Logical |
| Values up to 2²⁰; overflow kept a stale value | Up to 2⁶⁴ − 1; overflow fails |
| Arithmetic skipped `NOOP` arguments | Fails |
| `DENATURE` accepted anything, so counts could go negative | Bound particles only |
| `NOTYET`, `DUMMY`, `VALUE` | Removed |

Integers are now single units, not visible collections of bits, so a pattern can no longer look inside one.
