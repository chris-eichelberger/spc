import csv
import json
from collections.abc import Iterator
from pathlib import Path

import pytest

from spc.bands import band
from spc.cli import main
from spc.config import ConfigError, parse_config, with_setting
from spc.sweep import Run, Sweep, Vary, averages, ends

SOURCE = """
enzyme bump(step): consume A(n) emit A(n + step)
enzyme spare(): consume nothing()
"""
BASE = {
    "enzymes": "bump.spc",
    "seed": 5,
    "ticks": 6,
    "places": 4,
    "constants": {"many": 30},
    "infuse": [
        {"copies": "$many", "particles": ["A(0)"]},
        {"copies": 10, "particles": ["bump(1)"]},
    ],
    "observe": [{"name": "start", "count": "A(0)"}, {"name": "least", "minimum": "A(n)"}],
}
type Table = list[dict[str, str]]


@pytest.fixture
def config_file(tmp_path: Path) -> Path:
    (tmp_path / "bump.spc").write_text(SOURCE)
    path = tmp_path / "bump.json"
    path.write_text(json.dumps(BASE))
    return path


def table(path: Path) -> Table:
    with path.open() as file:
        return list(csv.DictReader(file))


def sweep(config_file: Path, out: Path, *options: str) -> Path:
    assert main(["sweep", str(config_file), "--out", str(out), "--runs", "4", *options]) == 0
    return max(out.glob("bump-sweep-*"))


def test_averages_agree_with_the_runs_themselves(config_file: Path, tmp_path: Path) -> None:
    folder = sweep(config_file, tmp_path / "out", "--vary", "many=10,30")
    runs, final = table(folder / "runs.csv"), table(folder / "ends.csv")
    assert [run["$many"] for run in runs] == ["10"] * 4 + ["30"] * 4
    assert [int(run["seed"]) for run in runs] == list(range(5, 13))  # no two runs share a seed
    for value in ("10", "30"):
        for name in ("start", "least", "particles", "bump reactions", "spare reactions"):
            [row] = [r for r in final if (r["$many"], r["measurement"]) == (value, name)]
            expected = band([int(run[name]) for run in runs if run["$many"] == value])
            assert row["tick"] == "6"
            assert float(row["mean"]) == expected.mean
            assert expected.low is not None
            assert float(row["low"]) == pytest.approx(expected.low, abs=1e-6)
    series = table(folder / "series.csv")
    assert {row["tick"] for row in series} == {str(t) for t in range(7)}


def test_any_run_can_be_repeated_alone(config_file: Path, tmp_path: Path) -> None:
    folder = sweep(config_file, tmp_path / "out", "--vary", "many=10,30")
    run = table(folder / "runs.csv")[6]
    options = [
        "--seed",
        run["seed"],
        "--set",
        f"many={run['$many']}",
        "--out",
        str(tmp_path / "one"),
    ]
    assert main(["run", str(folder / "config.json"), *options]) == 0
    [again] = (tmp_path / "one").iterdir()
    assert table(again / "series.csv")[-1]["start"] == run["start"]
    summary = json.loads((again / "summary.json").read_text())
    assert summary["reactions"]["bump"] == int(run["bump reactions"])


def test_results_do_not_depend_on_how_many_run_at_once(config_file: Path, tmp_path: Path) -> None:
    one = sweep(config_file, tmp_path / "one", "--jobs", "1", "--vary", "places=2:6:2")
    many = sweep(config_file, tmp_path / "many", "--jobs", "4", "--vary", "places=2:6:2")
    for name in ("runs.csv", "series.csv", "ends.csv"):
        assert (one / name).read_text() == (many / name).read_text()
    assert [r["places"] for r in table(one / "runs.csv")][::4] == ["2", "4", "6"]


def test_without_a_varying_setting(
    config_file: Path, tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    folder = sweep(config_file, tmp_path / "out")
    assert list(table(folder / "ends.csv")[0])[:3] == ["tick", "measurement", "runs"]
    summary = json.loads((folder / "sweep.json").read_text())
    assert (summary["vary"], summary["runs"], summary["first_seed"]) == (None, 4, 5)
    printed = capsys.readouterr().out
    assert "4 runs, " in printed
    assert "seeds 5 to 8" in printed
    assert "least" in printed
    assert "bump reactions" not in printed  # only what was asked for


def run_of(*counts: int | None, stopped: str = "finished") -> Run:
    rows = [{"tick": t, "A": n, "e reactions": 1} for t, n in enumerate(counts)]
    return Run(None, 0, stopped, rows, {"e": len(rows)}, {})


def test_averages_stop_where_the_first_run_stopped() -> None:
    """Otherwise the later ones would describe only runs that stayed small."""
    runs = [run_of(1, 2, 3, 4), run_of(3, 50, stopped="tick 2: too many")]
    found = [(a.tick, a.band.mean) for a in averages(runs) if a.measurement == "A"]
    assert found == [(0, 2), (1, 26)]
    at_end = {a.measurement: (a.tick, a.band.mean) for a in ends(runs)}
    assert at_end == {"A": (1, 26), "e reactions": (1, 2)}


def test_blanks_are_left_out_and_the_count_says_so() -> None:
    found = [
        a.band for a in averages([run_of(None, 4), run_of(None, None)]) if a.measurement == "A"
    ]
    assert [(b.runs, b.mean, b.low) for b in found] == [(1, 4, None)]


def test_runs_that_reach_a_limit_are_reported(
    tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    (tmp_path / "copy.spc").write_text("enzyme copy(): keep copy() emit copy()")
    settings = {
        "enzymes": "copy.spc", "seed": 1, "ticks": 100, "places": 1,
        "infuse": [{"copies": 5, "particles": ["copy()"]}], "limits": {"particles": 50},
    }  # fmt: skip
    path = tmp_path / "copy.json"
    path.write_text(json.dumps(settings))
    assert main(["sweep", str(path), "--runs", "3", "--out", str(tmp_path / "out")]) == 1
    assert "3 of 3 runs reached a limit" in capsys.readouterr().err
    runs = table(tmp_path / "out/copy-sweep-001/runs.csv")
    assert all("more than 50 particles" in run["stopped"] for run in runs)


def test_interrupting_keeps_the_runs_that_finished(
    config_file: Path, tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    original = Sweep.results

    def interrupted(self: Sweep, workers: int) -> Iterator[Run]:
        for i, run in enumerate(original(self, workers)):
            if i == 5:
                raise KeyboardInterrupt
            yield run

    monkeypatch.setattr(Sweep, "results", interrupted)
    options = ["--runs", "4", "--vary", "many=10,30", "--out", str(tmp_path / "out")]
    assert main(["sweep", str(config_file), *options]) == 130
    folder = tmp_path / "out/bump-sweep-001"
    assert len(table(folder / "runs.csv")) == 5
    assert {row["$many"] for row in table(folder / "ends.csv")} == {"10"}  # whole groups only
    assert json.loads((folder / "sweep.json").read_text())["stopped"] == "interrupted"


@pytest.mark.parametrize(
    ("options", "message"),
    [
        (["--vary", "lots=1,2"], "lots is not something that can be changed here"),
        (["--vary", "places=0,1"], "places: input should be greater than or equal to 1"),
        (["--vary", "many=5,-1"], "infuse[0].copies: cannot be negative"),
        (["--vary", "many=5,6", "--set", "many=7"], "many is in both --set and --vary"),
        (["--set", "lots=1"], "lots is not something that can be changed here"),
    ],
)
def test_mistakes_are_reported_before_anything_runs(
    config_file: Path, tmp_path: Path, capsys: pytest.CaptureFixture[str],
    options: list[str], message: str,
) -> None:  # fmt: skip
    out = tmp_path / "out"
    assert main(["sweep", str(config_file), "--out", str(out), *options]) == 2
    assert message in capsys.readouterr().err
    assert not out.exists()


@pytest.mark.parametrize(
    "options",
    [
        ["--vary", "many"], ["--vary", "many=1,x"], ["--vary", "many=5:1:1"], ["--vary", "=1,2"],
        ["--vary", "many=1:5:0"], ["--vary", "many=1,1"], ["--runs", "1"], ["--jobs", "0"],
        ["--set", "many=x"],
    ],
)  # fmt: skip
def test_badly_written_options(config_file: Path, options: list[str]) -> None:
    with pytest.raises(SystemExit) as exit_info:
        main(["sweep", str(config_file), *options])
    assert exit_info.value.code == 2


def test_a_name_with_two_meanings_is_refused() -> None:
    config = parse_config(json.dumps(BASE | {"constants": {"many": 1, "places": 2}}))
    with pytest.raises(ConfigError, match="both a setting and a constant"):
        with_setting(config, "places", 3)


def test_a_random_first_seed_is_saved() -> None:
    config = parse_config(json.dumps(BASE)).model_copy(update={"seed": None})
    made = Sweep(config, SOURCE, 2, Vary("many", (1, 2)))
    first = made.config.seed
    assert first is not None
    assert [job.seed for _, job in made.jobs] == [first + i for i in range(4)]
