from __future__ import annotations

import pytest

from soc.eval.cli import main


def test_cli_live_without_run_live_tests_env_exits_2(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    monkeypatch.delenv("RUN_LIVE_TESTS", raising=False)
    with pytest.raises(SystemExit) as exc:
        main(["--live"])
    assert exc.value.code == 2


def test_cli_help_returns_zero(capsys: pytest.CaptureFixture[str]) -> None:
    with pytest.raises(SystemExit) as exc:
        main(["--help"])
    assert exc.value.code == 0
    out = capsys.readouterr().out
    assert "Run the Secure Agent Operations Console eval harness" in out
