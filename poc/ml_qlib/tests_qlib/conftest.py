"""Isolated Qlib session: calendar-only provider and temporary recorder store."""
import sys
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

import tracking  # noqa: E402,F401  (disables MLflow telemetry before Qlib imports it)
from contract import make_panel  # noqa: E402


@pytest.fixture(scope="session")
def clean():
    return make_panel(adverse=False)


@pytest.fixture(scope="session")
def adverse():
    return make_panel(adverse=True)


@pytest.fixture
def qlib_session(tmp_path, monkeypatch, clean):
    """RollingGen and R read global state, so they need qlib.init(); the engine does not."""
    import qlib

    calendars = tmp_path / "provider" / "calendars"
    calendars.mkdir(parents=True)
    (calendars / "day.txt").write_text("\n".join(clean.sessions.strftime("%Y-%m-%d")) + "\n")
    monkeypatch.chdir(tmp_path)
    qlib.init(
        provider_uri=str(tmp_path / "provider"),
        kernels=1,
        expression_cache=None,
        dataset_cache=None,
        exp_manager={
            "class": "MLflowExpManager",
            "module_path": "qlib.workflow.expm",
            "kwargs": {"uri": f"sqlite:///{(tmp_path / 'qlib.db').as_posix()}", "default_exp_name": "poc"},
        },
    )
    return tmp_path
