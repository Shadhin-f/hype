"""Files, folders and settings pages by command: quicker and surer than clicking through a window.

There is no command line behind this. Each command does one plain thing, only in the user's own folders, never overwrites
anything, and removes things only into the Recycle Bin, after a yes.
"""
import ctypes
import os
import re
import shutil
import uuid
import zipfile
from ctypes import wintypes
from pathlib import Path

from . import safety
from .launch import Refused

KNOWN = {"desktop": "B4BFCC3A-DB2C-424C-B029-7FE99A87C641", "documents": "FDD39AD0-238F-46AF-ADB4-6C85480369C7",
         "downloads": "374DE290-123F-4565-9164-39C4925E467B", "pictures": "33E28130-4E1E-4676-835A-98395C3BC3BB",
         "music": "4BD8D571-6D19-48D3-BE97-422220080E43", "videos": "18989B1D-99B5-455B-841C-AB7C74E4DDFC"}
# Opened with their program. Nothing here can run as a program itself.
DOCUMENTS = set("""txt md rtf csv tsv log json xml yaml yml pdf doc docx docm odt xls xlsx xlsm ods ppt pptx pptm odp one png jpg jpeg gif bmp
webp svg ico tif tiff heic psd ai fig sketch blend mp3 wav flac ogg m4a aac wma mp4 mkv mov avi webm wmv m4v srt html htm zip 7z rar epub mobi
aup3 prproj aep flp als drp kra xcf clip pdn unity rbxl rbxlx obj fbx glb gltf stl ttf otf""".split())
TEXTS = set("txt md csv tsv log json xml yaml yml html htm srt rtf ini cfg py js ts tsx jsx css c h cpp cs java rs go lua gd toml".split())
PRIVATE = re.compile(r"passw|secret|credential|id_rsa|id_ed25519|\.(?:env|pem|key|pfx|p12|kdbx?|ppk|wallet|ovpn|rdp)$|^\.env|recovery.?(?:code|key|phrase)|seed.?phrase", re.I)
SYSTEM = {"windows", "program files", "program files (x86)", "programdata", "appdata", "$recycle.bin", "system volume information", "recovery",
          "boot", "windowsapps", "perflogs", "start menu"}


def known(name):
    """A folder such as Desktop, wherever this PC keeps it (OneDrive, another drive)."""
    guid = (ctypes.c_byte * 16).from_buffer_copy(uuid.UUID(KNOWN[name]).bytes_le)
    out = wintypes.LPWSTR()
    if ctypes.windll.shell32.SHGetKnownFolderPath(ctypes.byref(guid), 0, None, ctypes.byref(out)):
        return Path.home() / name.capitalize()
    try:
        return Path(out.value)
    finally:
        ctypes.windll.ole32.CoTaskMemFree(out)


def path(text, must_exist=True):
    """"Downloads\\x.png", "~\\x" or a full path, as a path in the user's own folders. Anything else is Refused."""
    raw = os.path.expandvars(str(text).strip().strip('"')).replace("/", "\\")
    first, _, rest = raw.partition("\\")
    if first.lower().removeprefix("my ") in KNOWN:
        p = known(first.lower().removeprefix("my ")) / rest
    elif re.match(r"[a-zA-Z]:(\\|$)", raw):
        p = Path(raw if len(raw) > 2 else raw + "\\")
    elif raw.startswith("\\\\"):
        raise Refused("network places are off limits by command")
    else:
        p = Path.home() / raw.removeprefix("~").lstrip("\\")
    p = Path(os.path.realpath(p))  # where links and .. really lead
    if str(p).startswith("\\\\"):
        raise Refused("network places are off limits by command")
    home = Path(os.path.realpath(Path.home()))
    inside = p == home or home in p.parents
    parts = [x.lower() for x in (p.relative_to(home).parts if inside else p.parts[1:])]
    if not inside and p.drive.lower() == os.environ.get("SystemDrive", "C:").lower() and parts and \
            not any(p == k or k in p.parents for k in map(known, KNOWN)):
        raise Refused(f"{p} is outside the user's own folders")
    if any(x in SYSTEM or (x.startswith(".") and len(x) > 1) for x in parts):
        raise Refused(f"{p} is a system or settings folder: off limits")
    if must_exist and not p.exists():
        raise FileNotFoundError(f"{p} does not exist")
    return p


def _free(p):
    if p.exists():
        raise FileExistsError(f"{p} is there already, and nothing is overwritten")
    if not p.parent.is_dir():
        raise FileNotFoundError(f"the folder {p.parent} does not exist")
    return p


def _changes(p):
    """Something that is changed or moved away must not be a whole drive or one of Windows' own folders."""
    if p == Path(p.anchor) or p == Path.home() or p in map(known, KNOWN):
        raise Refused(f"{p} itself stays as it is")
    return p


def can_open(text):
    """The path if this names a folder or a document that can be opened, else None. Raises Refused for programs."""
    if not re.match(r"[a-zA-Z]:|~|%\w+%", text) and text.split("\\")[0].split("/")[0].lower().removeprefix("my ") not in KNOWN:
        return None
    p = path(text)
    if p.is_file() and p.suffix.lower().lstrip(".") not in DOCUMENTS:
        raise Refused(f"{p.name} is not a document: programs and scripts are not started from a file")
    return p


def settings_page(text):
    """"settings:display" as Windows' own address, or None."""
    m = re.fullmatch(r"(?:ms-)?settings:\s*([a-z][a-z-]{0,60})?", text.strip(), re.I)
    return f"ms-settings:{(m[1] or '').lower()}" if m else None


def read_text(p, limit=20000):
    """The words in a text file or Word document."""
    if PRIVATE.search(p.name):
        raise Refused(f"{p.name} may hold passwords: it is not read")
    if p.stat().st_size > 20_000_000:
        raise ValueError(f"{p.name} is too big to read")
    if p.suffix.lower() == ".docx":
        import html
        with zipfile.ZipFile(p) as z:
            x = z.read("word/document.xml").decode("utf-8", "replace")
        x = re.sub(r"</w:p>|<w:br[^>]*>", "\n", x)
        return html.unescape(re.sub(r"<[^>]+>", "", x))[:limit]
    if p.suffix.lower().lstrip(".") not in TEXTS:
        raise ValueError(f"{p.name} cannot be read as text: open it instead")
    data = p.read_bytes()[:limit * 4]
    text = data.decode("utf-16" if data[:2] in (b"\xff\xfe", b"\xfe\xff") else "utf-8-sig", "replace")
    if p.suffix.lower() in (".html", ".htm"):
        from .side import page_text
        text = page_text(text)
    return text[:limit]


def size(n):
    for unit in ("B", "KB", "MB", "GB"):
        if n < 1024 or unit == "GB":
            return f"{n:.0f} {unit}" if unit in ("B", "KB") else f"{n:.1f} {unit}"
        n /= 1024


def listing(p, most=60):
    items = sorted((x for x in os.scandir(p) if not x.name.startswith((".", "$", "~$")) and x.name.lower() != "desktop.ini"),
                   key=lambda e: -e.stat(follow_symlinks=False).st_mtime)
    rows = [x.name + "\\" if x.is_dir() else f"{x.name} ({size(x.stat(follow_symlinks=False).st_size)})" for x in items[:most]]
    return f"{p}, newest first: " + ("; ".join(rows) or "empty") + (f"; and {len(items) - most} more" if len(items) > most else "")


def find(want, top, most=20, looked=60000):
    """Names that contain all the words, newest first. Stops looking after a while on huge drives."""
    words, hits, n = want.lower().split(), [], 0
    for folder, dirs, files in os.walk(top):
        dirs[:] = [d for d in dirs if d.lower() not in SYSTEM and not d.startswith((".", "$")) and d not in ("node_modules", "Library", "target")]
        for name in dirs + files:
            n += 1
            if all(w in name.lower() for w in words):
                hits.append(os.path.join(folder, name))
        if n > looked or len(hits) >= 200:
            break
    when = lambda p: os.path.getmtime(p) if os.path.exists(p) else 0
    hits = sorted(hits, key=when, reverse=True)
    return (f"{len(hits)} found: " + "; ".join(hits[:most])) if hits else f'nothing named "{want}" in {top}' + (" (not all of it was searched)" if n > looked else "")


def command(a):
    """One file command: its words. Returns what to tell."""
    op, a = a[0].lower(), a[1:]
    if op == "list":
        p = path(a[0] if a else "Desktop")
        if not p.is_dir():
            raise ValueError(f"{p} is not a folder")
        return listing(p)
    if op == "find":
        return find(a[0], path(a[1]) if len(a) > 1 else Path.home())
    if op in ("folder", "mkdir"):
        p = path(a[0], False)
        p.mkdir(parents=True, exist_ok=True)
        return f"folder {p}"
    if op == "write":
        p = path(a[0], False)
        if p.suffix.lower().lstrip(".") not in {"txt", "md", "csv", "json", "html", "srt"}:
            raise ValueError("write makes txt, md, csv, json, html or srt files")
        _free(p).write_text(a[1], encoding="utf-8")
        return f"wrote {p} ({len(a[1])} characters)"
    if op in ("copy", "move"):
        src, to = path(a[0]), path(a[1], False)
        to = _free(to / src.name if to.is_dir() else to)
        if PRIVATE.search(src.name):
            raise Refused(f"{src.name} may hold passwords: left alone")
        if op == "move":
            shutil.move(str(_changes(src)), str(to))
        elif src.is_dir():
            if to == src or src in to.parents:
                raise ValueError("a folder cannot be copied into itself")
            shutil.copytree(src, to)
        else:
            shutil.copy2(src, to)
        return f"{'moved' if op == 'move' else 'copied'} {src.name} to {to}"
    if op == "rename":
        src = _changes(path(a[0]))
        if re.search(r'[\\/:*?"<>|]', a[1]):
            raise ValueError("rename needs a plain new name")
        if src.is_file() and Path(a[1]).suffix.lower() != src.suffix.lower():
            a[1] += src.suffix  # the kind of file stays what it is
        src.rename(_free(src.with_name(a[1])))
        return f"renamed {src.name} to {a[1]}"
    if op == "zip":
        src = path(a[0])
        to = _free(path(a[1], False) if len(a) > 1 else src.with_name(src.stem + ".zip"))
        with zipfile.ZipFile(to, "x", zipfile.ZIP_DEFLATED) as z:
            for f in [src] if src.is_file() else [x for x in src.rglob("*") if x.is_file() and x != to]:
                z.write(f, f.relative_to(src.parent))
        return f"zipped into {to}"
    if op == "unzip":
        src = path(a[0])
        to = _free(path(a[1], False) if len(a) > 1 else src.with_suffix(""))
        with zipfile.ZipFile(src) as z:
            if sum(i.file_size for i in z.infolist()) > 5_000_000_000:
                raise ValueError("that is too big when unpacked")
            z.extractall(to)
        return f"unzipped into {to}"
    if op == "recycle":
        src = _changes(path(a[0]))
        safety.ask(f"Move to the Recycle Bin: {src}", 0)
        from win32com.shell import shell, shellcon
        failed, cancelled = shell.SHFileOperation((0, shellcon.FO_DELETE, str(src), None, shellcon.FOF_ALLOWUNDO | shellcon.FOF_NOCONFIRMATION
                                                   | shellcon.FOF_SILENT | shellcon.FOF_NOERRORUI, None, None))
        if failed or cancelled:
            raise OSError(f"{src.name} could not be moved to the Recycle Bin")
        return f"{src.name} is in the Recycle Bin"
    raise ValueError(f'unknown command "pc {op}"')
