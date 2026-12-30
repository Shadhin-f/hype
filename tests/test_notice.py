"""Pop-ups: what is noticed, read and kept private. With --real, a test dialog and a test notification are raised."""
import os
import sqlite3
import subprocess
import sys
import tempfile
import time
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parent.parent))
from PySide6.QtCore import QCoreApplication, QEventLoop, Qt
from pet import notice

bad = 0


def check(name, ok, detail=""):
    global bad
    bad += not ok
    print("PASS" if ok else "FAIL", name, "" if ok else detail)


toast = lambda *texts: ("<toast><visual><binding template='ToastGeneric'>" + "".join(f"<text>{t}</text>" for t in texts)
                        + "</binding></visual><actions><action content='Reply'/></actions></toast>").encode()
n = notice.read_toast("5319275A.WhatsAppDesktop_cv1g1gvanyjgm!App", toast("Leo", "coming at 8?"))
check("reads a notification", n == dict(kind="notification", app="5319275A.WhatsAppDesktop", title="Leo", text="coming at 8?", buttons=["Reply"]), n)
check("broken ones are left out", notice.read_toast("x", b"<toast><") is None)
of = lambda title, text, app="x": notice.private(dict(app=app, title=title, text=text))
check("codes and money stay private", of("Google", "Your verification code is 482913") and of("Steam", "code: 48213") and of("bKash", "You received Tk 500")
      and of("City Bank", "Card ending 1111 was used") and of("x", "Your OTP is 1234"))
check("ordinary ones do not", not of("Leo", "are you coming at 8?") and not of("Paint", "Do you want to save your work?"))

db = Path(tempfile.mkdtemp()) / "w.db"
c = sqlite3.connect(db)
c.executescript("create table NotificationHandler(RecordId integer, PrimaryId text); create table Notification(Id integer, HandlerId integer, Type text, Payload blob);"
                "insert into NotificationHandler values (1, 'App!x');")
put = lambda i, what, kind="toast": (c.execute("insert into Notification values (?, 1, ?, ?)", (i, kind, what)), c.commit())
put(1, toast("old"))
t = notice.Toasts(db)
check("old notifications are left alone", t.new() == [])
put(2, toast("A", "one")), put(3, b"3", "badge")
check("new ones are found once", [x["title"] for x in t.new()] == ["A"] and t.new() == [])

app = QCoreApplication([])
w, got = notice.Notice(), []
w.found.connect(got.append, Qt.DirectConnection)
one = dict(app="x", title="Leo", text="hello there", buttons=[])
check("the same one is not reported twice", w.report(one) and not w.report(one) and len(got) == 1)

if "--real" in sys.argv:
    got.clear()
    print("do not disturb is", "on" if notice.do_not_disturb() else "off")
    notice.do_not_disturb = lambda: False
    notice.safety.BLOCKED_APPS.discard("powershell.exe")  # this test only: it raises the dialog
    w.set_on(True)
    time.sleep(1.5)
    ps = lambda s: subprocess.Popen(["powershell", "-NoProfile", "-Command", s], creationflags=subprocess.CREATE_NO_WINDOW)
    t0 = time.monotonic()
    when = []
    w.found.connect(lambda n: when.append(time.monotonic() - t0), Qt.DirectConnection)
    ps("(New-Object -ComObject WScript.Shell).Popup('Test: the disk is almost full. Clean up now?', 6, 'Hype test', 4)")
    ps("[Windows.UI.Notifications.ToastNotificationManager, Windows.UI.Notifications, ContentType=WindowsRuntime] > $null;"
       "[Windows.Data.Xml.Dom.XmlDocument, Windows.Data.Xml.Dom.XmlDocument, ContentType=WindowsRuntime] > $null;"
       "$x = New-Object Windows.Data.Xml.Dom.XmlDocument; $x.LoadXml('<toast><visual><binding template=\"ToastGeneric\"><text>Hype test</text>"
       "<text>This is only a test " + str(int(time.time())) + "s</text></binding></visual><audio silent=\"true\"/></toast>');"
       "$t = New-Object Windows.UI.Notifications.ToastNotification $x; $t.ExpirationTime = [DateTimeOffset]::Now.AddSeconds(15);"
       "[Windows.UI.Notifications.ToastNotificationManager]::CreateToastNotifier('{1AC14E77-02E7-4E5D-B744-2EB1AE5198B7}\\WindowsPowerShell\\v1.0\\powershell.exe').Show($t)")
    while time.monotonic() - t0 < 9:
        app.processEvents(QEventLoop.AllEvents, 50)
        time.sleep(0.05)
    w.set_on(False)
    d = next((x for x in got if x["kind"] == "dialog"), None)
    check("a dialog is noticed and read", d and d["title"] == "Hype test" and "disk is almost full" in d["text"] and {"Yes", "No"} <= set(d["buttons"]), got)
    check("a Windows notification, too", any(x["kind"] == "notification" and "only a test" in x["text"] for x in got), got)
    print("noticed after", [f"{x:.1f}s" for x in when], "(including the start of the test program)")
print("ALL PASSED" if not bad else f"{bad} FAILED")
sys.stdout.flush()
os._exit(0)
