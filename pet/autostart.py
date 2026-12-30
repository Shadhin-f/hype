"""Starts Hype when the user signs in to Windows, by a shortcut in their Startup folder."""
import os
import sys
from pathlib import Path

ROOT = Path(__file__).parent.parent
FOLDER = Path(os.environ["APPDATA"]) / r"Microsoft\Windows\Start Menu\Programs\Startup"


def shortcut():
    return FOLDER / "Hype.lnk"


def enabled():
    return shortcut().exists()


def enable():
    """Also puts it right after the project folder was moved."""
    import win32com.client
    s = win32com.client.Dispatch("WScript.Shell").CreateShortcut(str(shortcut()))
    s.TargetPath = str(Path(sys.executable).with_name("pythonw.exe"))
    s.Arguments, s.WorkingDirectory = "-X utf8 -m pet.keeper", str(ROOT)
    s.Description = "Hype, the desktop dragon"
    s.Save()


def disable():
    shortcut().unlink(missing_ok=True)


def ours():
    """Does the shortcut start this copy of Hype, and not another one?"""
    import win32com.client
    if not enabled():
        return False
    s = win32com.client.Dispatch("WScript.Shell").CreateShortcut(str(shortcut()))
    return os.path.normcase(s.WorkingDirectory) == os.path.normcase(str(ROOT))


if __name__ == "__main__" and "--remove" in sys.argv and ours():  # the uninstaller asks for this
    disable()
