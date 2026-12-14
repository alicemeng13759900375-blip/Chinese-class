# -*- coding: utf-8 -*-
import re, json, io, sys
from pathlib import Path
app = Path(r"E:\AI-Chinese-Teaching\app")

def strip_js_export(text):
    # "export const x = {...};" -> json string
    m = re.search(r"=\s*(\{.*\})\s*;?\s*$", text, re.S)
    return m.group(1) if m else text

def load_js(name):
    txt = (app / name).read_text(encoding="utf-8")
    return json.loads(strip_js_export(txt))

# 1) NPC
npc = load_js("npc-lines.js")
print("=== NPC npc-lines.js:", len(npc), "条 ===")
npc_voices = {}
for k, v in npc.items():
    npc_voices.setdefault(v["npc"], []).append(k)
for npc_id, keys in npc_voices.items():
    print(f"  {npc_id}: {len(keys)} 条")

# 2) fixed inquiry
fi = load_js("fixed-inquiry-data.js")
print("\n=== fixed-inquiry-data.js ===")
fi_audio = []
for role, ch in fi["characters"].items():
    for q in ch["questions"]:
        fi_audio.append((role, q["id"], q["audio"]))
for k, v in fi["narrations"].items():
    fi_audio.append(("narrator", v["id"], v["audio"]))
print("  音频条数:", len(fi_audio))
for r, i, a in fi_audio:
    print(f"  [{r}] {i} -> {a}")

# 3) story data
sd = load_js("story-data.js")
print("\n=== story-data.js ===")
story_audio = []
narr = sd.get("narrations")
if narr:
    for k, v in narr.items():
        story_audio.append(("narrator", v.get("id"), v.get("audio")))
for nid, node in sd["nodes"].items():
    for line in node.get("lines", []):
        if line.get("audio"):
            story_audio.append((line["speaker"], line["id"], line["audio"]))
print("  音频条数:", len(story_audio))
dirs = {}
for sp, i, a in story_audio:
    d = a.split("/audio/")[1].split("/")[0]
    dirs.setdefault(d, []).append((sp, i, a))
for d, items in dirs.items():
    print(f"  目录 {d}: {len(items)} 条")
for sp, i, a in story_audio:
    print(f"  [{sp}] {i} -> {a}")
