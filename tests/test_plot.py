"""Plots show what was saved, and say what they leave out."""

import csv
import json
import math
import subprocess
import sys
from pathlib import Path

import pytest

from spc.cli import main
from spc.config import ConfigError
from spc.plot import COLOURS, Line, Panel, Picture, draw, read_picture, save

ENZYMES = """
enzyme make():
  keep  seed()
  when  chance($percent, 100)
  emit  thing(3)
"""


def make(folder: Path, *command: str, **changes: object) -> Path:
    """Run a small program in which things appear one by one, and return its results folder."""
    config = {
        "enzymes": "make.spc", "seed": 5, "ticks": 7, "places": 1, "constants": {"percent": 60},
        "infuse": [{"copies": 1, "particles": ["seed()", "make()"]}],
        "observe": [
            {"name": "things", "count": "thing(_)"},
            {"name": "seeds", "count": "seed()"},
            {"name": "$size_", "sum": "thing(n)"},
            {"name": "_least", "minimum": "thing(n)"},
        ],
    }  # fmt: skip
    (folder / "make.spc").write_text(ENZYMES)
    (folder / "make.json").write_text(json.dumps(config | changes))
    main([command[0], str(folder / "make.json"), "--out", str(folder / "out"), *command[1:]])
    [made] = (folder / "out").iterdir()
    return made


def rows(path: Path) -> list[dict[str, str]]:
    with path.open(newline="") as file:
        return list(csv.DictReader(file))


def same(drawn: object, saved: list[float]) -> bool:
    return drawn == pytest.approx(saved, nan_ok=True)


def test_a_run_shows_every_observation_at_every_tick(tmp_path: Path) -> None:
    folder = make(tmp_path, "run")
    picture = read_picture(folder)
    lines = {line.name: line for panel in picture.panels for line in panel.lines}
    saved = rows(folder / "series.csv")
    assert list(lines) == ["things", "seeds", "$size_", "_least"]
    for name, line in lines.items():
        assert list(line.x) == list(range(8))
        assert same(line.y, [float(row[name] or "nan") for row in saved])
    assert math.isnan(lines["_least"].y[0])  # nothing to measure yet, which is not zero
    assert picture.notes == ["One run, seed 5"]


def test_only_measurements_with_the_same_unit_share_an_axis(tmp_path: Path) -> None:
    show = ["things", "$size_", "make reactions", "seeds", "_least"]
    panels = read_picture(make(tmp_path, "run"), show).panels
    assert [(p.unit, [line.name for line in p.lines]) for p in panels] == [
        ("particles", ["things", "seeds"]),
        ("sum", ["$size_"]),
        ("reactions per tick", ["make reactions"]),
        ("minimum", ["_least"]),
    ]


def test_reactions_are_shown_per_tick_even_when_the_last_interval_is_short(tmp_path: Path) -> None:
    folder = make(tmp_path, "run", observe_every=3, constants={"percent": 100})
    [panel] = read_picture(folder, ["make reactions"]).panels
    [line] = panel.lines
    assert [row["make reactions"] for row in rows(folder / "series.csv")] == ["0", "3", "3", "1"]
    assert list(line.x) == [0, 3, 6, 7]
    assert same(line.y, [math.nan, 1, 1, 1])


def test_a_sweep_shows_averages_and_their_ranges(tmp_path: Path) -> None:
    folder = make(tmp_path, "sweep", "--runs", "3", "--jobs", "2")
    picture = read_picture(folder, ["things"])
    [line] = picture.panels[0].lines
    saved = [row for row in rows(folder / "series.csv") if row["measurement"] == "things"]
    for drawn, column in ((line.y, "mean"), (line.low, "low"), (line.high, "high")):
        assert same(drawn, [float(row[column]) for row in saved])
    assert "Average of 3 runs. Shading: 95% range for the average" in picture.notes[0]


def test_a_varied_sweep_shows_how_each_value_ended(tmp_path: Path) -> None:
    folder = make(tmp_path, "sweep", "--runs", "3", "--jobs", "2", "--vary", "percent=100,0,50")
    picture = read_picture(folder, ["things", "make reactions"])
    assert (picture.x_label, picture.notes[0]) == ("percent", "At tick 7")
    ends = rows(folder / "ends.csv")
    for panel, name in zip(picture.panels, ["things", "make reactions"], strict=True):
        [line] = panel.lines
        saved = {int(r["$percent"]): float(r["mean"]) for r in ends if r["measurement"] == name}
        assert list(line.x) == [0, 50, 100]
        assert same(line.y, [saved[x] for x in (0, 50, 100)])
        assert (line.y[0], line.y[2]) == (0, 7)

    over_time = read_picture(folder, ["things", "make reactions"], over_time=True)
    assert [p.title for p in over_time.panels] == ["things", "make reactions"]
    for panel in over_time.panels:
        assert (panel.legend, [line.name for line in panel.lines]) == (
            "percent",
            ["0", "50", "100"],
        )
    assert list(over_time.panels[0].lines[2].y) == list(range(8))
    assert same(over_time.panels[1].lines[2].y, [math.nan, *[1] * 7])


def test_places_can_be_what_varied(tmp_path: Path) -> None:
    folder = make(tmp_path, "sweep", "--runs", "2", "--jobs", "2", "--vary", "places=1,2")
    assert list(read_picture(folder).panels[0].lines[0].x) == [1, 2]


def test_averages_that_leave_out_runs_say_so(tmp_path: Path) -> None:
    folder = make(tmp_path, "sweep", "--runs", "6", "--jobs", "2")
    notes = read_picture(folder).notes
    partial = any(0 < int(r["runs"]) < 6 for r in rows(folder / "series.csv"))
    assert partial
    assert notes[-1] == "Some averages leave out runs with nothing to measure: _least"


def test_stopping_early_is_mentioned(tmp_path: Path) -> None:
    limits = {"limits": {"particles": 5}, "constants": {"percent": 100}}
    for command in ("run", "sweep"):
        (tmp_path / command).mkdir()
    run = make(tmp_path / "run", "run", **limits)
    assert read_picture(run).notes[1].startswith("Stopped early: tick 4: ")
    sweep = make(
        tmp_path / "sweep",
        "sweep",
        "--runs",
        "2",
        "--jobs",
        "2",
        "--vary",
        "percent=0,100",
        **limits,
    )
    notes = read_picture(sweep).notes
    assert "2 runs hit a limit, so averages end at ticks 3 to 7, depending on percent" in notes
    assert not any(note.startswith("At tick") for note in notes)


def test_values_an_interrupted_sweep_never_reached_are_mentioned(tmp_path: Path) -> None:
    folder = make(tmp_path, "sweep", "--runs", "2", "--jobs", "2", "--vary", "percent=0,50")
    for name in ("ends.csv", "series.csv"):
        kept = [x for x in (folder / name).read_text().splitlines() if not x.startswith("50,")]
        (folder / name).write_text("\n".join(kept) + "\n")
    assert "Not finished, so not shown: percent = 50" in read_picture(folder).notes


def picture(*panels: Panel, tested: bool = False) -> Picture:
    return Picture("title", ["note"], "tick", list(panels), tested)


def test_names_are_written_as_given_and_do_not_collide() -> None:
    names = ["$a_1$", "_b"]
    apart = draw(
        picture(Panel("", "particles", [Line(n, [0, 1], [0, i]) for i, n in enumerate(names)]))
    )
    assert [text.get_text() for text in apart.axes[0].texts] == names
    assert apart.axes[0].get_legend() is None

    together = draw(
        picture(Panel("", "particles", [Line(n, [0, 1], [i, 9]) for i, n in enumerate(names)]))
    )
    legend = together.axes[0].get_legend()
    assert legend is not None
    assert [text.get_text() for text in legend.get_texts()] == names
    assert not together.axes[0].texts


def test_panels_line_up_and_lone_points_are_visible() -> None:
    nan = math.nan
    late = Line("late", [0, 1, 2, 3, 4], [nan, 5, nan, 6, 7])
    early = Line("early", [0, 1, 2, 3, 4], [1, 2, 3, 4, 5])
    figure = draw(picture(Panel("", "minimum", [late]), Panel("", "particles", [early])))
    top, bottom = figure.axes
    assert top.get_xlim() == bottom.get_xlim()
    assert [axes.lines[0].get_markevery() for axes in (top, bottom)] == [[1], []]
    assert bottom.get_ylim()[0] == 0


@pytest.mark.parametrize("count", [1, 2, 8, 9, 30])
def test_any_number_of_values_can_be_drawn(count: int) -> None:
    lines = [Line(str(i), [0, 1], [i, i]) for i in range(count)]
    axes = draw(picture(Panel("things", "particles", lines, legend="percent"))).axes[0]
    legend = axes.get_legend()
    assert legend is not None
    keys = [text.get_text() for text in legend.get_texts()]
    assert len(axes.lines) == count
    assert len(keys) == min(count, len(COLOURS))
    assert (keys[0], keys[-1]) == ("0", str(count - 1))
    assert len({line.get_color() for line in axes.lines}) == count


def test_the_command_saves_in_each_format(
    tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    folder = make(tmp_path, "run", "--plot")
    assert (folder / "plot.png").read_bytes().startswith(b"\x89PNG")
    assert f"Drawn in {folder / 'plot.png'}" in capsys.readouterr().out
    for name, start in (("a.svg", b"<?xml"), ("a.pdf", b"%PDF")):
        assert main(["plot", str(folder), "--out", str(tmp_path / name)]) == 0
        assert (tmp_path / name).read_bytes().startswith(start)


def test_each_view_of_a_sweep_has_its_own_file(tmp_path: Path) -> None:
    options = ("--runs", "2", "--jobs", "2", "--vary", "percent=0,50", "--plot")
    folder = make(tmp_path, "sweep", *options)
    assert main(["plot", str(folder), "--over-time"]) == 0
    assert {p.name for p in folder.glob("*.png")} == {"plot.png", "plot-over-time.png"}


def test_mistakes_are_explained(tmp_path: Path, capsys: pytest.CaptureFixture[str]) -> None:
    folder = make(tmp_path, "run")
    assert main(["plot", str(tmp_path)]) == 2
    assert "not a results folder" in capsys.readouterr().err
    assert main(["plot", str(folder), "--show", "cows"]) == 2
    assert "there is no 'cows' to show; choose from things, seeds," in capsys.readouterr().err
    assert main(["plot", str(folder), "--out", str(tmp_path / "a.jpg")]) == 2
    assert "should end in .png, .svg, .pdf" in capsys.readouterr().err
    (folder / "summary.json").write_text("{}")
    with pytest.raises(ConfigError, match=r"summary\.json is damaged"):
        read_picture(folder)
    make_empty = folder / "series.csv"
    make_empty.write_text(make_empty.read_text().splitlines()[0] + "\n")
    (folder / "summary.json").unlink()
    assert main(["plot", str(folder)]) == 2


def test_nothing_observed_still_gives_a_plot(tmp_path: Path) -> None:
    folder = make(tmp_path, "run", observe=[], ticks=0)
    picture = read_picture(folder)
    assert [line.name for line in picture.panels[0].lines] == ["particles"]
    save(picture, tmp_path / "one-point.png")


def test_matplotlib_is_loaded_only_to_draw() -> None:
    code = "import sys, spc.cli; sys.exit('matplotlib' in sys.modules)"
    assert subprocess.run([sys.executable, "-c", code]).returncode == 0
