from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
SCRIPTS = ROOT / "scripts"


def test_desktop_app_has_guard_scripts():
    start = (SCRIPTS / "start.sh").read_text(encoding="utf-8")
    stop = (SCRIPTS / "stop.sh").read_text(encoding="utf-8")
    daemon = (SCRIPTS / "daemon.sh").read_text(encoding="utf-8")
    watch = (SCRIPTS / "watch.sh").read_text(encoding="utf-8")
    assert "daemon.sh" in start
    assert "launchctl" in daemon
    assert "KeepAlive" in daemon
    assert "com.expe.desktopticker" in daemon
    assert "watch.sh" in daemon
    assert "Electron" in watch
    assert "PORT" in watch
    assert "bootout" in stop
    assert "Application Support/DesktopTicker" in daemon
    assert "Library/Logs/DesktopTicker" in daemon
    assert "8768" in daemon
    assert "8768" in watch
    assert "run.sh" in daemon
    assert "stop_backend" in daemon
    assert "backend.pid" in daemon
    assert "uvicorn backend.main:app" in daemon
    plist = daemon.split("write_plist()", 1)[-1]
    assert "Application Support/DesktopTicker" in daemon
    assert "${RUN_SH}" in plist
    assert "${ROOT}/scripts/watch.sh" not in plist
