import pytest

from spc import __version__
from spc.cli import main


@pytest.mark.parametrize(
    ("flag", "expected"), [("--help", "usage: spc"), ("--version", __version__)]
)
def test_flag_prints_and_exits_cleanly(flag, expected, capsys):
    with pytest.raises(SystemExit) as exit_info:
        main([flag])
    assert exit_info.value.code == 0
    assert expected in capsys.readouterr().out


def test_no_arguments_prints_help(capsys):
    assert main([]) == 0
    assert "usage: spc" in capsys.readouterr().out


def test_unknown_argument_is_an_error():
    with pytest.raises(SystemExit) as exit_info:
        main(["--nonsense"])
    assert exit_info.value.code == 2
