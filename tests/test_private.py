"""Passwords never get through to anything that is kept."""
import json
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parent.parent))
from fastpc.private import HIDDEN, clean, mask, secret

bad = 0


def check(name, ok, detail=""):
    global bad
    bad += not ok
    print("PASS" if ok else "FAIL", name, "" if ok else f"\n     {detail}")


for text, word in (("remember my password is hunter2", "hunter2"), ("my Facebook password is blue horse seven", "blue horse"),
                   ("the password for the router is admin1234", "admin1234"), ("password: qwerty", "qwerty"), ("log in with password hunter2 please", "hunter2"),
                   ("my pin is 4821", "4821"), ('set "Password" "letmein"', "letmein"), ("the wifi passcode is sunshine", "sunshine"),
                   ("use Tr0ub4dor&3 there", "Tr0ub4dor"), ("card number 4111 1111 1111 1111", "1111"), ("the api key is sk-abc123def456ghi789", "abc123"),
                   ("key sk-ant-REDACTED", "abcdefghij"), ('type "S3cret!pass"', "S3cret"), ("change the password to moonlight", "moonlight"),
                   ("my OTP is 559210", "559210"), ("PIN 4821", "4821"), ("the recovery phrase is apple river stone", "river"),
                   ("remember that the password of my email is john and mary", "john"), ("The verification code: 882211", "882211")):
    check(f"hidden: {text}", word not in mask(text) and HIDDEN in mask(text) and secret(text), mask(text))
for text in ("open YouTube and play a song", "change my password in the settings", "the password field is empty", "Aurora is due on 14 January 2027",
             "Rahim's number is 01711 223344", "the site is https://aurora.example.com/docs?page=2&x=1", 'click "Sign in"\nset "Search" "cats and dogs"',
             "D:\\Games\\Aurora_v2\\build-14.zip", "mail sam@example.com about it", "the meeting is at 10:30 in room B2", "pin the tab", "x=1+2",
             "drag 100,200 300,400", "use Windows11 and Python3.12", "press Ctrl+Alt+F4", "2026-12-25 16:34:35", "I forgot my password", "the token is in the settings page"):
    check(f"left alone: {text[:50]}", mask(text) == text, mask(text))
check("inside lists as well", "hunter2" not in json.dumps(clean({"a": ["my password is hunter2", 3], "b": {"c": "ok"}})))
print("ALL PASSED" if not bad else f"{bad} FAILED")
sys.exit(bool(bad))
