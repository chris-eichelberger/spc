"""Does the clock of `kai_switch.py` match real ones, with different amounts of KaiA?

    uv run python spikes/kai_periods.py   (takes about a minute)

Lin and others (PNAS 111, E3937, 2014) ran the clock in test tubes with 3.5 uM of KaiC and KaiB,
and 0.5 to 6 uM of KaiA. Their Fig. 4E also gives periods from Nakajima and others (2010). None of
these numbers went into `kai_switch.py`, so this is a test of it. Nothing here is fitted.

The supplement of that paper has a model that runs with 1 to 4 uM. It differs from ours in one
rule: KaiB leaves a ring at the same slow rate whatever its shape. It is solved here too, as they
printed it. Its energies, and how soon KaiB leaves, were chosen to give about 24 hours, so its
periods are not predictions. Our first rules are here as well, for comparison.
"""

import statistics
from concurrent.futures import ProcessPoolExecutor
from dataclasses import dataclass

import numpy as np
from kai_2013 import BINDING
from kai_clock import Series, periods, swing
from kai_rings import ROOM, STEP
from kai_switch import JOINS, LEAVES, SECOND, model, sample

TUBE = 3.5  # uM of KaiC
# From the coordinates of the drawing in the PDF: hours in a cycle, by uM of KaiA
LIN = {1: 23.9, 2: 25.8, 3: 22.5, 4: 23.3}
NAKAJIMA = {0.6: 28.4, 1.2: 23.1, 2.4: 21.7, 3.6: 23.3}
# From the curves of Fig. 4B, after the first 10 hours: the least and most % of KaiC with a
# phosphate. The clock fades with 0.5 and 6 uM.
RANGE = {1: (16, 44), 2: (29, 62), 3: (31, 65), 4: (48, 67)}
FADES = (0.5, 6)
AMOUNTS = sorted({*LIN, *NAKAJIMA, *FADES})


# Their model (Supplementary Table 1): energies for neither, t, both and s, and uM of KaiC
THEIRS, THEIR_TUBE = np.array([1, 2, -1, -3.5]), 3.6
# Hours that it gives, from the curve in Fig. 4E
THEIR_HOURS = {1: 22.7, 2: 26.2, 3: 26.8, 4: 26.6}


@dataclass(frozen=True)
class Rules:
    """How rings bind KaiB and KaiA. As they stand, those of `kai_switch.py`."""

    room: float = ROOM
    binding: float = JOINS
    leaves: tuple[float, float] | None = LEAVES
    reaches: bool = True
    speeds: tuple[float, ...] = (1,)
    exchange: float = 0
    second: float = SECOND


OURS = Rules()
AS_PRINTED = Rules(binding=0.15, leaves=(0.03, 0.03), second=0)
PULLED = Rules(binding=BINDING)  # KaiB joins as slowly as in tests that pulled it out
AIDED = Rules(second=0)  # KaiC gains no phosphate at all without KaiA
# As in both of those, and KaiB leaves at once when no KaiC has s
FIRST = Rules(binding=BINDING, leaves=None, reaches=False, second=0)


def settled(
    energies: Series, kaia: float, rules: Rules = OURS, kaic: float = TUBE
) -> tuple[float, float, float]:
    """Hours in a cycle, or nan if it stops, and the least and most % with a phosphate."""
    series = model(
        energies,
        kaia=kaia,
        kaic=kaic,
        room=rules.room,
        binding=rules.binding,
        leaves=rules.leaves,
        reaches=rules.reaches,
        speeds=rules.speeds,
        exchange=rules.exchange,
        second=rules.second,
        hours=400,
    )
    _, _, before, last = np.split(series, 4)
    cycles = periods(np.split(series, 2)[1], STEP)
    runs = swing(last) > 0.9 * swing(before) and swing(last) > 0.02 and cycles
    hours = statistics.mean(cycles) if runs else np.nan
    return hours, 100 * float(last.min()), 100 * float(last.max())


def spread(values: Series) -> str:
    """The middle, and the range that holds two thirds."""
    if not len(values):
        return "-"
    low, middle, high = np.percentile(values, [16, 50, 84])
    return f"{middle:.0f} ({low:.0f} to {high:.0f})"


def row(found: Series) -> str:
    """How many sets of energies run, and what those that run give."""
    running = found[np.isfinite(found[:, 0])]
    share = f"{len(running) / len(found):.0%}"
    return f"{share:<11}" + "".join(f"{spread(part):<16}" for part in running.T)


def measured(kaia: float) -> str:
    if kaia in FADES:
        return "fades"
    hours = f"{(LIN | NAKAJIMA)[kaia]} h"
    if kaia not in RANGE:
        return hours
    least, most = RANGE[int(kaia)]
    return f"{hours}, {least} to {most}"


def main() -> None:
    sets = list(sample(80))
    columns = f"{'KaiA':<6}{'sets run':<11}{'hours':<16}{'least %':<16}{'most %':<16}measured"
    predictions: list[tuple[str, Rules, int, list[float]]] = [
        ("Our rules, with measured numbers alone", OURS, 80, AMOUNTS),
        ("The same, but KaiA can't act on rings with KaiB", Rules(reaches=False), 40, [1, 2, 3]),
        ("The same, but KaiB joins at half the rate", PULLED, 40, [1, 2, 3, 4]),
        ("The same, but KaiC gains nothing without KaiA", AIDED, 40, [1, 2, 3, 4]),
        ("Our first rules", FIRST, 40, [1, 2, 3]),
        ("Our rules, if a ring held 24 KaiA, not 12", Rules(room=24), 40, [1, 4, 6]),
    ]
    with ProcessPoolExecutor(20) as pool:
        print("\nTheir model, solved here: hours, and least and most %")
        for kaia, theirs in (*THEIR_HOURS.items(), (4.5, "stops")):
            job = pool.submit(settled, THEIRS, kaia, AS_PRINTED, THEIR_TUBE)
            print("{:<6}{:.1f}, {:.0f} to {:.0f}".format(kaia, *job.result()), f"  graph: {theirs}")
        for name, rules, many, amounts in predictions:
            print(f"\n{name}\n{columns}")
            for kaia in amounts:
                found = pool.map(settled, sets[:many], [kaia] * many, [rules] * many, chunksize=2)
                print(f"{kaia:<6}{row(np.array(list(found)))}{measured(kaia)}")


if __name__ == "__main__":
    main()
