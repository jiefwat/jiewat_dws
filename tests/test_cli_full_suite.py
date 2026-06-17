import pytest

from dingmemo.cli import main


def test_cli_help_exposes_full_suite(capsys):
    with pytest.raises(SystemExit) as exc:
        main(["--help"])

    assert exc.value.code == 0
    assert "full-suite" in capsys.readouterr().out
