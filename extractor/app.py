"""Starts the app. `--selftest` checks the packaged app has everything it needs, then exits."""

import os
import sys
from pathlib import Path


def selftest() -> int:
    """Never raises: a windowed exe would show an error box and hang. The result goes to
    selftest.txt beside the exe."""
    import subprocess
    import tempfile
    import traceback
    try:
        os.environ["EXTRACTOR_HOME"] = tempfile.mkdtemp(prefix="extractor-selftest-")
        os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
        import datetime as dt

        import yt_dlp
        import yt_dlp_ejs  # noqa: F401 - what yt-dlp hands to deno
        from PySide6.QtWidgets import QApplication

        from . import engine, paths
        from .namematch import match
        from .ui import theme
        from .ui.main_window import MainWindow
        flags = subprocess.CREATE_NO_WINDOW if sys.platform == "win32" else 0
        if getattr(sys, "frozen", False):
            said = subprocess.run([str(paths.deno()), "--version"], capture_output=True, text=True,  # noqa: S603
                                  timeout=60, creationflags=flags).stdout
            assert said.startswith("deno"), "deno didn't start"
        with engine._ydl() as y:
            assert y.get_info_extractor("Youtube"), "no YouTube reader"
        assert match("Brando Parachich", ["Brando Peričić", "Louie Sutherland"]).fighter == "Brando Peričić"
        v = engine.Video("x", "A vs B", "Channel", dt.date(2026, 12, 25), 60, False, "automatic", [(0.0, "hello there")])
        page = engine.write_page([v], [], {}, v.day, v.day, {}, "Sum it up", {"x": "- hello [0]"}, False)
        app = QApplication(sys.argv)
        theme.apply(app)
        win = MainWindow()
        win.resize(1536, 793)
        win.show()
        win.open_page(page)
        app.processEvents()
        assert "hello" in win.results.reader.toPlainText(), "the page didn't show"
        assert paths.resource("icon.png").exists() and paths.resource("fonts/Inter-Regular.otf").exists(), "files missing"
        result, code = f"SELFTEST OK (yt-dlp {yt_dlp.version.__version__})", 0
    except Exception:  # noqa: BLE001
        result, code = "SELFTEST FAILED\n" + traceback.format_exc(), 1
    if sys.stdout:
        print(result)
    beside = Path(sys.executable if getattr(sys, "frozen", False) else __file__).resolve().parent
    try:
        (beside / "selftest.txt").write_text(result + "\n", encoding="utf-8")
    except OSError:
        pass
    return code


def main() -> int:
    if "--selftest" in sys.argv:
        return selftest()
    from PySide6.QtGui import QIcon
    from PySide6.QtWidgets import QApplication

    from . import APP_NAME
    from .paths import resource
    from .ui import theme
    from .ui.main_window import MainWindow
    if sys.platform == "win32":                  # so the taskbar shows this app's own icon
        import ctypes
        ctypes.windll.shell32.SetCurrentProcessExplicitAppUserModelID("MikesModdingWorkshop.YouTubeDataExtractor")
    app = QApplication(sys.argv)
    app.setApplicationName(APP_NAME)
    app.setWindowIcon(QIcon(str(resource("icon.png"))))
    theme.apply(app)
    win = MainWindow()
    win.begin()
    return app.exec()
