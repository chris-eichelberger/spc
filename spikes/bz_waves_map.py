"""Draws waves crossing a sheet, from `programs/bz_waves.json`.

Run with: uv run python spikes/bz_waves_map.py [picture.png] [seed]   (takes about a minute)

The brighter a place, the more of its cerium has changed colour.
"""

import sys
from pathlib import Path

from matplotlib.figure import Figure

from spc.config import parse_config
from spc.language import parse_particle
from spc.runner import load
from spc.space import Layout

PROGRAM = Path(__file__).parent.parent / "programs/bz_waves.json"
TICKS = (0, 40, 80, 120, 160, 200, 240)


def main(picture: str = "runs/bz_waves.png", seed: str = "2") -> None:
    config = parse_config(PROGRAM.read_text()).model_copy(update={"seed": int(seed)})
    simulation = load(PROGRAM, config)
    assert config.space is not None
    assert config.space.width is not None
    layout = Layout(config.space.width, config.places // config.space.width)
    x, y, _ = zip(*map(layout.position, range(layout.places)), strict=True)
    changed = parse_particle("cerium(4)").__eq__
    figure = Figure(figsize=(14, 2.3), layout="constrained")
    maps = iter(figure.subplots(1, len(TICKS)))
    for row in simulation.rows():
        if row["tick"] in TICKS:
            axes = next(maps)
            amounts = simulation.compartment.by_place(changed)
            axes.scatter(x, y, c=amounts, s=4.5, marker="h", cmap="viridis", vmin=0, vmax=12)
            axes.set_title(f"tick {row['tick']}", fontsize=9)
            axes.set_aspect("equal")
            axes.axis("off")
    Path(picture).parent.mkdir(parents=True, exist_ok=True)
    figure.savefig(picture, dpi=130)
    print(f"Drawn in {picture}")


if __name__ == "__main__":
    main(*sys.argv[1:])
