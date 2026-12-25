# PyInstaller recipe for the exe.
import shutil

deno = shutil.which("deno")
if not deno:
    raise SystemExit("deno isn't installed: python -m pip install -r requirements.txt")
QT_NOT_USED = ["Qt3DAnimation", "Qt3DCore", "Qt3DExtras", "Qt3DInput", "Qt3DLogic", "Qt3DRender", "QtBluetooth",
               "QtCharts", "QtDataVisualization", "QtDesigner", "QtGraphs", "QtHelp", "QtHttpServer", "QtLocation",
               "QtMultimedia", "QtMultimediaWidgets", "QtNfc", "QtPdf", "QtPdfWidgets", "QtPositioning", "QtQml",
               "QtQuick", "QtQuick3D", "QtQuickWidgets", "QtRemoteObjects", "QtScxml", "QtSensors", "QtSerialPort",
               "QtSpatialAudio", "QtSql", "QtStateMachine", "QtTest", "QtTextToSpeech", "QtUiTools", "QtWebChannel",
               "QtWebEngineCore", "QtWebEngineQuick", "QtWebEngineWidgets", "QtWebSockets"]
a = Analysis(
    ["run.py"],
    binaries=[(deno, "deno")],
    datas=[("assets/icon.png", "assets"), ("assets/check.svg", "assets"), ("assets/down.svg", "assets"), ("assets/fonts", "assets/fonts")],
    hiddenimports=["yt_dlp_ejs", "PySide6.QtSvg"],
    excludes=["tkinter", "pytest", "PIL", "numpy"] + [f"PySide6.{m}" for m in QT_NOT_USED],
)
pyz = PYZ(a.pure)
exe = EXE(pyz, a.scripts, [], exclude_binaries=True, name="YouTube Data Extractor", icon="assets/icon.ico", console=False)
coll = COLLECT(exe, a.binaries, a.datas, name="YouTube Data Extractor")
