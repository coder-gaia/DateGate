import pytest

from dategate.cli import main


def test_help_lists_the_cli_name(capsys: pytest.CaptureFixture[str]) -> None:
    with pytest.raises(SystemExit) as exc_info:
        main(["--help"])

    assert exc_info.value.code == 0
    assert "usage: dategate" in capsys.readouterr().out
