import csv
import json
import os
import subprocess
import sys
from collections import Counter
from pathlib import Path
from typing import cast

import pytest

from spc.cli import main
from spc.config import ConfigError, parse_config
from spc.engine import Compartment
from spc.fast import FastCompartment
from spc.runner import Simulation, load, new_folder, run_to_folder
from spc.storage import ExactCounts, Storage

ROOT = Path(__file__).parent.parent
SOURCE = "enzyme bump(step): consume A(n) emit A(n + step)"
BASE = {
    "enzymes": "bump.spc",
    "seed": 5,
    "ticks": 10,
    "places": 3,
    "constants": {"many": 30},
    "infuse": [{"copies": "$many", "particles": ["A(0)", "bump($many)"]}],
    "observe": [{"name": "start", "count": "A(0)"}],
}


def simulation(**changes: object) -> Simulation:
    return Simulation(parse_config(json.dumps(BASE | changes)), SOURCE)


def counts(made: Simulation) -> list[dict[str, int]]:
    """Every row, for runs whose measurements are never blank."""
    return [{k: v for k, v in row.items() if v is not None} for row in made.rows()]


def read_series(folder: Path) -> list[dict[str, int]]:
    with (folder / "series.csv").open() as file:
        return [{k: int(v) for k, v in row.items()} for row in csv.DictReader(file)]


@pytest.fixture
def config_file(tmp_path: Path) -> Path:
    (tmp_path / "bump.spc").write_text(SOURCE)
    path = tmp_path / "bump.json"
    path.write_text(json.dumps(BASE))
    return path


def test_rows() -> None:
    rows = counts(simulation())
    assert [r["tick"] for r in rows] == list(range(11))
    assert rows[0] == {"tick": 0, "start": 30, "particles": 60, "bump reactions": 0}
    assert all(r["particles"] == 60 for r in rows)
    assert rows[-1]["start"] < 30


def test_observing_less_often_still_counts_every_reaction() -> None:
    every = counts(simulation())
    some = counts(simulation(observe_every=4))
    assert [r["tick"] for r in some] == [0, 4, 8, 10]
    assert sum(r["bump reactions"] for r in some) == sum(r["bump reactions"] for r in every)
    assert some[-1]["start"] == every[-1]["start"]


def test_minimum() -> None:
    changes = {
        "infuse": [
            {"copies": 1, "particles": ["A(7)", "A(-2)", "A(x())", "B(3, A(9))", "bump(1)"]}
        ],
        "ticks": 3,
        "observe": [
            {"name": "A", "minimum": "A(n)"},
            {"name": "inside B", "minimum": "B(_, A(n))"},
            {"name": "none", "minimum": "C(n, ...)"},
        ],
    }
    rows = list(simulation(**changes).rows())
    assert [rows[0][name] for name in ("A", "inside B", "none")] == [-2, 9, None]
    assert [row["none"] for row in rows] == [None] * 4


def test_sum() -> None:
    changes = {
        "infuse": [{"copies": 3, "particles": ["A(7)", "A(-2)", "A(x())", "bump(1)"]}],
        "observe": [{"name": "A", "sum": "A(n)"}, {"name": "none", "sum": "C(n)"}],
    }
    rows = counts(simulation(**changes))
    assert rows[0]["A"] == 15
    assert rows[-1]["A"] == 15 + sum(row["bump reactions"] for row in rows)
    assert all(row["none"] == 0 for row in rows)


def test_a_blank_minimum_in_the_results(tmp_path: Path, capsys: pytest.CaptureFixture[str]) -> None:
    (tmp_path / "bump.spc").write_text(SOURCE)
    path = tmp_path / "bump.json"
    path.write_text(json.dumps(BASE | {"observe": [{"name": "least", "minimum": "C(n)"}]}))
    assert main(["run", str(path), "--out", str(tmp_path / "out")]) == 0
    folder = tmp_path / "out/bump-001"
    assert capsys.readouterr().out.split("least")[1].split()[:2] == ["-", "-"]
    assert "0,,60,0" in (folder / "series.csv").read_text().splitlines()
    observed = json.loads((folder / "summary.json").read_text())["observed"]
    assert observed == {"least": {"first": None, "last": None}}
    saved = json.loads((folder / "config.json").read_text())
    assert saved["observe"] == [{"name": "least", "minimum": "C(n)"}]


def test_seeds() -> None:
    assert list(simulation().rows()) == list(simulation().rows())
    assert list(simulation().rows()) != list(simulation(seed=6).rows())
    chosen = simulation(seed=None)
    assert list(chosen.rows()) == list(simulation(seed=chosen.config.seed).rows())


def test_the_reference_uses_only_the_storage_interface(tmp_path: Path) -> None:
    allowed = {name for base in Storage.__mro__ for name in vars(base) if not name.startswith("_")}

    class Strict:
        """Hides everything about the real storage except the interface."""

        def __init__(self) -> None:
            self._inner = ExactCounts()

        def __getattr__(self, name: str) -> object:
            assert name in allowed, f"{name} is not part of the interface"
            return getattr(self._inner, name)

    def strict() -> Storage:
        return cast(Storage, Strict())

    path = ROOT / "programs/fibonacci.json"
    config = parse_config(path.read_text()).model_copy(update={"ticks": 50, "engine": "reference"})
    source = path.with_suffix(".spc").read_text()
    summary = run_to_folder(Simulation(config, source, strict), tmp_path)
    assert summary["stopped"] == "finished"


@pytest.mark.parametrize("path", sorted((ROOT / "programs").glob("*.json")), ids=lambda p: p.stem)
def test_shipped_configurations_run(path: Path) -> None:
    config = parse_config(path.read_text()).model_copy(update={"ticks": 20})
    assert list(load(path, config).rows())[-1]["tick"] == 20


def test_the_guide_example_runs() -> None:
    text = (ROOT / "docs/configuration.md").read_text().split("```json\n")[1].split("```")[0]
    source = (ROOT / "programs/nand_chain.spc").read_text()
    assert counts(Simulation(parse_config(text), source))[-1]["stage 1"] > 0


# --- results folders


def test_run_command_saves_everything(
    config_file: Path, tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    out = tmp_path / "out"
    assert main(["run", str(config_file), "--out", str(out)]) == 0
    folder = out / "bump-001"
    printed = capsys.readouterr().out
    assert str(folder) in printed
    assert "start" in printed
    rows = read_series(folder)
    summary = json.loads((folder / "summary.json").read_text())
    assert summary["stopped"] == "finished"
    assert summary["ticks"] == 10
    assert summary["reactions"] == {"bump": sum(r["bump reactions"] for r in rows)}
    assert summary["observed"] == {"start": {"first": 30, "last": rows[-1]["start"]}}


def test_a_saved_run_can_be_repeated(config_file: Path, tmp_path: Path) -> None:
    out = tmp_path / "out"
    main(["run", str(config_file), "--seed", "77", "--ticks", "15", "--out", str(out)])
    main(["run", str(out / "bump-001/config.json"), "--out", str(out)])
    first, second = read_series(out / "bump-001"), read_series(out / "bump-001-001")
    assert first == second
    assert first[-1]["tick"] == 15


def test_results_do_not_depend_on_the_process(tmp_path: Path) -> None:
    texts = set()
    for hash_seed in ("1", "2"):
        out = tmp_path / hash_seed
        subprocess.run(
            [
                sys.executable,
                "-m",
                "spc",
                "run",
                str(ROOT / "programs/fibonacci.json"),
                "--ticks",
                "100",
                "--out",
                str(out),
            ],
            env=os.environ | {"PYTHONHASHSEED": hash_seed},
            check=True,
            capture_output=True,
        )
        texts.add((out / "fibonacci-001/series.csv").read_text())
    assert len(texts) == 1


def test_folders_are_never_reused(tmp_path: Path) -> None:
    names = [new_folder(tmp_path / "runs", "x").name for _ in range(3)]
    assert names == ["x-001", "x-002", "x-003"]


def test_a_runaway_run_stops_and_keeps_its_results(
    tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    (tmp_path / "copy.spc").write_text("enzyme copy(): keep copy() emit copy()")
    settings = {
        "enzymes": "copy.spc", "ticks": 1000, "places": 1,
        "infuse": [{"copies": 5, "particles": ["copy()"]}], "limits": {"particles": 50},
    }  # fmt: skip
    path = tmp_path / "copy.json"
    path.write_text(json.dumps(settings))
    assert main(["run", str(path), "--out", str(tmp_path / "out")]) == 1
    assert "more than 50 particles" in capsys.readouterr().err
    folder = tmp_path / "out/copy-001"
    summary = json.loads((folder / "summary.json").read_text())
    assert "more than 50 particles" in summary["stopped"]
    assert read_series(folder)[-1]["tick"] == summary["ticks"] < 1000


def test_searches_cut_short_are_reported(
    tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    (tmp_path / "add.spc").write_text("enzyme add(): consume n(x) n(y) n(x + y + 1)")
    settings = {
        "enzymes": "add.spc", "ticks": 3, "places": 1,
        "infuse": [{"copies": 1, "particles": ["add()", *(f"n({2 * i})" for i in range(20))]}],
    }  # fmt: skip
    path = tmp_path / "add.json"
    for limits, expected in (({}, {}), ({"tries": 50}, {"add": 3})):
        path.write_text(json.dumps(settings | {"limits": limits}))
        out = tmp_path / f"out{len(expected)}"
        assert main(["run", str(path), "--out", str(out)]) == 0
        summary = json.loads((out / "add-001/summary.json").read_text())
        assert summary["searches_cut_short"] == expected
        assert ("gave up looking after 50 tries" in capsys.readouterr().err) == bool(expected)


@pytest.mark.parametrize(
    ("name", "engine"), [("fast", FastCompartment), ("reference", Compartment)]
)
def test_interrupting_keeps_results(
    name: str,
    engine: type[Compartment | FastCompartment],
    config_file: Path,
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    original = engine.advance
    calls = []

    def advance(self: Compartment | FastCompartment) -> Counter[str]:
        calls.append(1)
        if len(calls) == 4:
            raise KeyboardInterrupt
        return original(self)  # type: ignore[arg-type]

    monkeypatch.setattr(engine, "advance", advance)
    out = str(tmp_path / "out")
    assert main(["run", str(config_file), "--engine", name, "--out", out]) == 130
    folder = tmp_path / "out/bump-001"
    assert [r["tick"] for r in read_series(folder)] == [0, 1, 2, 3]
    assert json.loads((folder / "summary.json").read_text())["stopped"] == "interrupted"


# --- mistakes


@pytest.mark.parametrize(
    ("changes", "message"),
    [
        ({"ticks": "5"}, "ticks: input should be a valid integer"),
        ({"ticks": None}, "ticks: "),
        ({"places": 0}, "places: "),
        ({"window": 100}, "window: is not a known setting"),
        ({"sead": 1}, "sead: is not a known setting"),
        ({"constants": {"a b": 1}}, "constants.a b: names use letters"),
        ({"constants": {"many": 1.5}}, "constants.many: "),
        ({"constants": {}}, "infuse[0].copies: no value was given for $many"),
        ({"constants": {"many": -1}}, "infuse[0].copies: cannot be negative"),
        ({"infuse": []}, "infuse: "),
        ({"infuse": [{"copies": 1}]}, "infuse[0].particles: is required"),
        ({"infuse": [{"copies": True, "particles": ["A(1)"]}]}, "infuse[0].copies: should be"),
        ({"infuse": [{"copies": "many", "particles": ["A(1)"]}]}, "infuse[0].copies: should be"),
        (
            {"infuse": [{"copies": 1, "particles": ["A(1)", "A("]}]},
            "infuse[0].particles[1]: line 1",
        ),
        ({"infuse": [{"copies": 1, "particles": ["bump()"]}]}, "enzyme bump has 1 parameters"),
        ({"limits": {"particles": 9}}, "infuse[0].particles[0]: there would be more than 9"),
        ({"observe": [{"name": "x", "count": "A"}]}, "observe[0].count: line 1"),
        ({"observe": [{"name": "x"}]}, "observe[0]: needs one of 'count', 'minimum' or 'sum'"),
        (
            {"observe": [{"name": "x", "count": "A(_)", "minimum": "A(n)"}]},
            "observe[0]: needs one of 'count', 'minimum' or 'sum'",
        ),
        ({"observe": [{"name": "x", "minimum": "A(_)"}]}, "observe[0].minimum: give a name"),
        ({"observe": [{"name": "x", "minimum": "A(m, n)"}]}, "observe[0].minimum: give a name"),
        ({"observe": [{"name": "x", "minimum": "A"}]}, "observe[0].minimum: line 1"),
        ({"observe": [{"name": "x", "sum": "A(_)"}]}, "observe[0].sum: give a name"),
        ({"observe": [{"name": "tick", "count": "A(_)"}]}, "'tick' is the name of a built-in"),
        ({"observe": [{"name": "x", "count": "A(_)"}] * 2}, "two 'observe' entries are named 'x'"),
    ],
)
def test_configuration_mistakes_name_the_setting(changes: dict[str, object], message: str) -> None:
    with pytest.raises(ConfigError) as error:
        simulation(**changes)
    assert message in str(error.value)


@pytest.mark.parametrize(
    ("text", "message"),
    [
        ("[1,", "not valid JSON: line 1, column 4"),
        ("[1]", "should hold one JSON object"),
        ('{"ticks": 1, "ticks": 2}', "'ticks' appears twice"),
        ("{}", "enzymes: is required"),
    ],
)
def test_unusable_files(text: str, message: str) -> None:
    with pytest.raises(ConfigError) as error:
        parse_config(text)
    assert message in str(error.value)


def test_mistakes_are_reported_without_a_traceback(
    config_file: Path, tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    out = ["--out", str(tmp_path / "out")]
    assert main(["run", str(tmp_path / "missing.json"), *out]) == 2
    assert "cannot read" in capsys.readouterr().err
    (tmp_path / "bump.spc").write_text("enzyme bump(): consumes A(1)")
    assert main(["run", str(config_file), *out]) == 2
    assert "bump.spc: line 1" in capsys.readouterr().err
    assert not (tmp_path / "out").exists()


def test_conserving_mass(tmp_path: Path) -> None:
    source = "enzyme pair(): consume A(n) emit B(n) B(n)"
    changes: dict[str, object] = {
        "infuse": [{"copies": 20, "particles": ["A(1)", "pair()", "spare()"]}],
        "observe": [{"name": "spare", "count": "spare()"}],
        "ticks": 200,
        "places": 1,
    }
    free = Simulation(parse_config(json.dumps(BASE | changes)), source)
    (tmp_path / "free").mkdir()
    assert run_to_folder(free, tmp_path / "free")["mass"] is None

    changes |= {"conserve_mass": True, "masses": {"B": 2}}
    kept = Simulation(parse_config(json.dumps(BASE | changes)), source)
    (tmp_path / "kept").mkdir()
    summary = run_to_folder(kept, tmp_path / "kept")
    # A(1) weighs 2 and two B(1) weigh 6, so 20 spares are enough for 5 reactions.
    assert summary["reactions"] == {"pair": 5}
    assert summary["observed"]["spare"] == {"first": 20, "last": 0}
    mass = 20 * (2 + 9 + 1)
    assert summary["mass"] == {"first": mass, "last": mass}


@pytest.mark.parametrize(
    ("changes", "message"),
    [
        ({"masses": {"A": 2}}, "no effect unless 'conserve_mass' is true"),
        ({"conserve_mass": True, "masses": {"A": 0}}, "masses.A: "),
        ({"conserve_mass": True, "masses": {"bump": 3}}, "the mass of bump is fixed"),
        ({"conserve_mass": True, "masses": {"Z": 3}}, "no particle in this run is labelled Z"),
    ],
)
def test_mistakes_about_mass(changes: dict[str, object], message: str) -> None:
    with pytest.raises(ConfigError, match=message):
        simulation(**changes)


def test_conserving_energy(tmp_path: Path) -> None:
    source = "enzyme work(): consume energy(1) emit energy(0)"
    changes: dict[str, object] = {
        "constants": {"sun": 4},
        "infuse": [
            {"copies": 10, "particles": ["energy(1)"]},
            {"copies": 3, "particles": ["work()"]},
        ],
        "observe": [],
        "places": 1,
    }
    free = Simulation(parse_config(json.dumps(BASE | changes)), source)
    (tmp_path / "free").mkdir()
    assert run_to_folder(free, tmp_path / "free")["energy"] is None

    changes |= {"conserve_energy": True, "light": "$sun"}
    kept = Simulation(parse_config(json.dumps(BASE | changes)), source)
    (tmp_path / "kept").mkdir()
    summary = run_to_folder(kept, tmp_path / "kept")
    # Three are spent in each of 10 ticks, and light rewinds them all in the next.
    assert summary["reactions"] == {"work": 30}  # light is not a reaction
    assert summary["energy"] == {"first": 10, "last": 7, "light": 27, "heat": 30}


@pytest.mark.parametrize(
    ("changes", "message"),
    [
        ({"light": 5}, "no effect unless 'conserve_energy' is true"),
        ({"conserve_energy": True, "light": -1}, "light: should be a whole number"),
        ({"conserve_energy": True, "light": "$sun"}, "light: no value was given for $sun"),
        (
            {"conserve_energy": True, "infuse": [{"copies": 1, "particles": ["energy(-1)"]}]},
            "infuse[0].particles[0]: energy(-1) should hold one integer",
        ),
    ],
)
def test_mistakes_about_energy(changes: dict[str, object], message: str) -> None:
    with pytest.raises(ConfigError) as error:
        simulation(**changes)
    assert message in str(error.value)


def test_an_enzyme_cannot_be_called_energy() -> None:
    changes = {"conserve_energy": True, "infuse": [{"copies": 1, "particles": ["A(1)"]}]}
    config = parse_config(json.dumps(BASE | changes))
    with pytest.raises(ConfigError, match="energy is a spring"):
        Simulation(config, "enzyme energy(): consume A(_)")
