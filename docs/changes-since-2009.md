# Changes since 2009

History, for anyone comparing with the Java version or its incomplete documentation. None of it is needed to use the
language, and nothing in the simulator or `programs/` depends on it.

## Language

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

## Simulator

| 2009 | Now |
|---|---|
| Each tick looked at one window with a fixed number of particles, so adding enzymes, or anything else, pushed substrate out and could slow a reaction | A fixed volume: every particle lands in one of a number of places each tick, and meets what is there. More enzyme makes reactions faster, and bystanders make no difference |

## Programs

| Program | 2009 | Now |
|---|---|---|
| Fibonacci | Joining used up only one of two answers, so spare answers piled up for ever; and a match for answer 2 could bind answer 3 | Each split leaves a sum to be done, so every query ends as exactly one answer |
| Oscillator | Each particle worked out its own swing, and none affected another | Replaced by the Belousov-Zhabotinsky reaction (`bz`), whose rhythm comes from particles reacting |
| TSP | Found the shortest path through every city, without returning | Finds the shortest round trip |
| Predation | Energy stopped at 0 because negative numbers didn't exist, and hunting and growing grass created energy | Rewritten as Lotka's three reactions: grass + sheep gives 2 sheep, sheep + wolf gives 1 or 2 wolves, and a wolf dies. Mass and energy balance, all energy comes from light, and the two species cycle. (The saved run shows 7 of each surviving, but [they weren't there](results-since-2009.md#predation).) |

Because of these changes, results differ from the saved 2009 runs; [results-since-2009.md](results-since-2009.md) compares
them, program by program.
