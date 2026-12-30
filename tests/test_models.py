"""Which models are chosen, and when the fast service is asked for. Reads made-up lists; needs no login and starts nothing."""
import json
import sys
import tempfile
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parent.parent))
from fastpc import models

bad = 0


def check(name, ok, info=""):
    global bad
    bad += not ok
    print("PASS" if ok else "FAIL", name, "" if ok else info)


tmp = Path(tempfile.mkdtemp())
models.FILE, models.CODEX = tmp / "models.json", tmp
fast = lambda more: [dict(id="priority", name="Fast", description="2x speed" + (", increased usage" if more else ""))]
listed = [("big", "Our most capable and intuitive model.", fast(True)), ("eyes", "Efficient model that excels at visual understanding and computer use.", fast(False)),
          ("tiny", "Fast and affordable model for easier tasks.", fast(False)), ("plain", "Legacy model.", None)]
(tmp / "models_cache.json").write_text(json.dumps(dict(models=[dict(slug=s, display_name=s.title(), description=d, visibility="list", priority=i, service_tiers=t)
                                                               for i, (s, d, t) in enumerate(listed)])), encoding="utf-8")
gpt, both = dict(claude=False, chatgpt=True), dict(claude=True, chatgpt=True)
check("ChatGPT alone: the quick one plans, the strongest looks twice", models.usual(gpt) == dict(plan="gpt:eyes", hands="gpt:eyes", check="gpt:big", small="gpt:tiny"), models.usual(gpt))
check("Claude comes first when both are there", models.usual(both)["plan"] == "opus")
check("fast where it is free", models.tier("gpt:eyes") == "priority")
check("not where it uses more of the plan", models.tier("gpt:big") is None and models.costs_more("gpt:big"))
models.set_hurry(True)
check("unless the user wants it", models.tier("gpt:big") == "priority")
check("none where there is none", models.tier("gpt:plain") is None and models.tier("opus") is None and models.tier("gpt:unknown") is None)
models.choose(plan="gpt:gone")
models._probably = lambda: gpt
check("a model that is gone is replaced", models.chosen()["plan"] == "gpt:eyes", models.chosen())
c = json.loads(models.command("gpt:eyes", "low", "x")[-1])
check("the bridge is told", c["tier"] == "priority" and c["model"] == "eyes", c)
(tmp / "models_cache.json").write_text("{broken", encoding="utf-8")
check("a broken list is no trouble", models.gpt_models() == [] and models.tier("gpt:eyes") is None and models.usual(gpt)["plan"] == "opus")
print("ALL PASSED" if not bad else f"{bad} FAILED")
sys.exit(bool(bad))
