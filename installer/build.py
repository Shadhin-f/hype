"""Builds Hype-Setup.exe: Hype with its own Python, so that nothing else has to be installed first.

    python installer/build.py [--packages FOLDER] [--nsis PATH/TO/makensis.exe]

Run it with a 64-bit Python 3.10 from python.org; that Python is the one that gets packed. --packages takes a site-packages
folder that already holds what requirements.txt asks for; without it, pip downloads them. Needs NSIS 3 (https://nsis.sourceforge.io).
"""
import argparse
import compileall
import re
import shutil
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
STAGE, DIST = ROOT / "build" / "Hype", ROOT / "dist"
VERSION = (ROOT / "installer" / "VERSION").read_text().strip()

# parts of Python and the packages that Hype never loads
NO_LIB = {"site-packages", "test", "idlelib", "tkinter", "turtledemo", "ensurepip", "lib2to3", "venv", "__pycache__"}
NO_PACKAGE = re.compile(r"(pip|setuptools|pkg_resources|_distutils_hack|distutils-precedence\.pth|sympy|isympy|mpmath|pythonwin|PyWin32\.chm|"
                        r"av$|av\.libs|av-|sounddevice|_sounddevice|cffi|_cffi|pycparser)", re.I)
QT = re.compile(r"(__init__\.py|_config\.py|_git_pyside_version\.py|py\.typed|(Qt6?)(Core|Gui|Widgets|Svg)\.(dll|pyd)|pyside6\.abi3\.dll|(msvcp|vcruntime|concrt)140.*\.dll)", re.I)
QT_PLUGINS = {"platforms", "styles", "imageformats", "iconengines"}


def python(to):
    base = Path(sys.base_prefix)
    to.mkdir(parents=True)
    for f in base.iterdir():
        if f.is_file() and (f.suffix == ".dll" or f.name in ("python.exe", "pythonw.exe", "LICENSE.txt")):
            shutil.copy2(f, to)
    shutil.copytree(base / "Lib", to / "Lib", ignore=lambda d, names: [n for n in names if n == "__pycache__" or (Path(d) == base / "Lib" and n in NO_LIB)])
    shutil.copytree(base / "DLLs", to / "DLLs", ignore=shutil.ignore_patterns("tcl*", "tk*", "_tkinter*", "_test*", "_ctypes_test*", "*.ico", "*.cat"))
    site = to / "Lib" / "site.py"  # packages of another Python in the user's folders stay out
    text = site.read_text(encoding="utf-8")
    assert text.count("\nENABLE_USER_SITE = None\n") == 1
    site.write_text(text.replace("\nENABLE_USER_SITE = None\n", "\nENABLE_USER_SITE = False\n"), encoding="utf-8")
    # Only what is packed here counts, whatever other Python there is on the PC. ".." is Hype itself.
    (to / f"python{sys.version_info[0]}{sys.version_info[1]}._pth").write_text("Lib\nDLLs\nLib\\site-packages\n..\nimport site\n")


def packages(to, ready):
    if ready:
        shutil.copytree(ready, to, ignore=lambda d, names: [n for n in names if n == "__pycache__" or (Path(d) == Path(ready) and NO_PACKAGE.match(n))])
    else:
        subprocess.run([sys.executable, "-m", "pip", "install", "-q", "--no-compile", "--target", str(to), "-r", str(ROOT / "requirements.txt")], check=True)
        for f in list(to.iterdir()):
            if NO_PACKAGE.match(f.name):
                shutil.rmtree(f) if f.is_dir() else f.unlink()
    # faster-whisper imports PyAV to read sound files. Hype hands it the sound itself, so its video encoders stay out.
    (to / "av.py").write_text('"""Left out of this package: Hype never reads sound files."""\n')
    qt = to / "PySide6"
    for f in list(qt.iterdir()):
        if f.is_file() and not QT.fullmatch(f.name):
            f.unlink()
        elif f.is_dir() and f.name not in ("plugins", "support"):
            shutil.rmtree(f)
    for f in list((qt / "plugins").iterdir()):
        if f.name not in QT_PLUGINS:
            shutil.rmtree(f)


def main():
    a = argparse.ArgumentParser()
    a.add_argument("--packages")
    a.add_argument("--nsis", default=shutil.which("makensis") or r"C:\Program Files (x86)\NSIS\makensis.exe")
    a = a.parse_args()
    if STAGE.exists():
        shutil.rmtree(STAGE)
    runtime = STAGE / "runtime"
    python(runtime)
    site = runtime / "Lib" / "site-packages"
    packages(site, a.packages)
    for f in (site / "PySide6").glob("*140*.dll"):  # a fresh Windows does not have them
        shutil.copy2(f, runtime)  # also over Python's own, which are older; they have to fit together
    for name in ("fastpc", "pet"):
        shutil.copytree(ROOT / name, STAGE / name, ignore=shutil.ignore_patterns("__pycache__"))
    for name in ("config.json", "LICENSE", "THIRD-PARTY.md", "installer/hype.ico"):
        shutil.copy2(ROOT / name, STAGE)
    compileall.compile_dir(str(STAGE), quiet=2, stripdir=str(STAGE), prependdir="Hype", workers=0)
    size = sum(f.stat().st_size for f in STAGE.rglob("*") if f.is_file())
    print(f"packed folder: {size / 1e6:.0f} MB")
    DIST.mkdir(exist_ok=True)
    subprocess.run([a.nsis, "/V2", f"/DVERSION={VERSION}", f"/DSIZE={size // 1024}", str(ROOT / "installer" / "hype.nsi")], check=True)
    out = DIST / "Hype-Setup.exe"
    print(f"{out}: {out.stat().st_size / 1e6:.0f} MB")


if __name__ == "__main__":
    main()
