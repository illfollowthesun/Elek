import os
from pathlib import Path

import pytest

# No real photographs and no system temp folders are used by the suite.
os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")


@pytest.fixture(scope="session", autouse=True)
def close_qt():
    """Shut Qt down like the app does. Left to interpreter exit, it sometimes aborted after every test had passed."""
    yield
    import gc

    from PySide6.QtCore import QCoreApplication, QEvent
    app = QCoreApplication.instance()
    if app is None:
        return
    for widget in getattr(app, "topLevelWidgets", list)():
        widget.close()
        widget.deleteLater()
    app.processEvents()
    app.sendPostedEvents(None, QEvent.Type.DeferredDelete)
    gc.collect()
    app.shutdown()


@pytest.fixture(autouse=True)
def isolated_preferences(tmp_path, monkeypatch):
    # A user who has already chosen the arrow keys (Fast culling). First-launch tests point
    # ELEK_STATE_DIR at an empty folder instead.
    state = tmp_path / "preferences"
    state.mkdir()
    (state / "elek_settings.jsonl").write_text('{"v": 1, "type": "arrow_keys", "mode": "fast"}\n', "utf-8")
    monkeypatch.setenv("ELEK_STATE_DIR", str(state))


@pytest.fixture
def shoot(tmp_path: Path) -> Path:
    folder = tmp_path / "Çekim 2026"
    folder.mkdir()
    return folder


@pytest.fixture
def make_pair():
    def make(folder: Path, stem="IMG_1234", raw=True):
        (folder / f"{stem}.JPG").write_bytes(b"dummy jpeg " + stem.encode())
        if raw:
            (folder / f"{stem}.CR3").write_bytes(b"dummy raw " + stem.encode())
    return make
