# -*- coding: utf-8 -*-
"""
edge-tts 批量合成中文教学语音。
- 输入：app/npc-lines.js、app/fixed-inquiry-data.js、app/story-data.js
- 输出：app/audio/edge/npc/<id>.mp3、app/audio/edge/fixed-inquiry/<id>.mp3
- 旧 WAV 保留原位，不删除。
用法：
  python scripts/generate-edge-audio.py --dry-run   # 只列清单，不写文件
  python scripts/generate-edge-audio.py --apply      # 合成并更新映射
"""
import argparse, asyncio, json, re, sys
from pathlib import Path
import edge_tts

APP = Path(r"E:\AI-Chinese-Teaching\app")
AUDIO = APP / "audio" / "edge"

# 角色 -> (edge 音色, 语速, 音调)
VOICE_MAP = {
    "mother":   ("zh-CN-XiaoxiaoNeural", "-5%", "-18Hz"),
    "daughter": ("zh-CN-XiaoyiNeural",   "+0%", "+0Hz"),
    "narrator": ("zh-CN-YunyangNeural", "-5%", "+0Hz"),
    "chen":     ("zh-CN-XiaoxiaoNeural", "+0%", "+0Hz"),
    "tian":     ("zh-CN-XiaoyiNeural",   "+0%", "+0Hz"),
    "park":     ("zh-CN-XiaoyiNeural",   "+0%", "+0Hz"),
}

# 合成文本多音字纠正（字幕/数据保留原字）：“朴”作姓读 piáo
TEXT_FIX = {"朴智慧": "瓢智慧"}
# 仅 NPC：副词“还”读 hái，谐音“孩”诱导；固定剧情口语“还”保持原词
NPC_FIX = {"还": "孩"}
# 按台词 id 定制合成文本（停顿/重读处理），字幕仍用数据原字
TTS_OVERRIDE = {
    "s0-wrong": "先找句子的开头，再想想，孩，放在哪里。",
}
def tts_text(text: str, group: str = "", lid: str = "") -> str:
    if lid in TTS_OVERRIDE:
        text = TTS_OVERRIDE[lid]
    for k, v in TEXT_FIX.items():
        text = text.replace(k, v)
    if group == "npc":
        for k, v in NPC_FIX.items():
            text = text.replace(k, v)
    return text

MIN_BYTES = 6000

def load_js(name: str):
    txt = (APP / name).read_text(encoding="utf-8")
    m = re.search(r"=\s*(\{.*\})\s*;?\s*$", txt, re.S)
    return json.loads(m.group(1) if m else txt)

def build_tasks():
    tasks = []  # (group, id, role, text, old_src)
    npc = load_js("npc-lines.js")
    for lid, v in npc.items():
        tasks.append(("npc", lid, v["npc"], v["text"], v.get("src")))

    fi = load_js("fixed-inquiry-data.js")
    for k, v in fi["narrations"].items():
        tasks.append(("fixed-inquiry", v["id"], v["role"], v["text"], v["audio"]))
    for role, ch in fi["characters"].items():
        for q in ch["questions"]:
            tasks.append(("fixed-inquiry", q["id"], role, q["answer"], q["audio"]))
    return tasks

async def synth_one(text, voice, rate, out: Path, group: str = "", lid: str = "", pitch: str = "+0Hz"):
    for attempt in range(3):
        try:
            chunks = []
            c = edge_tts.Communicate(text=tts_text(text, group, lid), voice=voice, rate=rate, pitch=pitch)
            async for ch in c.stream():
                if ch["type"] == "audio":
                    chunks.append(ch["data"])
            data = b"".join(chunks)
            if len(data) < MIN_BYTES:
                raise RuntimeError(f"音频过小 {len(data)}B")
            out.write_bytes(data)
            return len(data)
        except Exception as e:
            if attempt == 2:
                raise
            print(f"  重试 {attempt+1}: {type(e).__name__}: {e}")
            await asyncio.sleep(2)

def new_src(group, lid):
    return f"/app/audio/edge/{group}/{lid}.mp3"

def update_mappings(tasks):
    """把 js/json 里的旧 WAV 路径替换为新 MP3 路径；旧文件保留。"""
    import shutil, datetime
    repl = {old: new_src(group, lid) for group, lid, role, text, old in tasks if old}
    targets = ["npc-lines.js", "fixed-inquiry-data.js", "story-data.js",
               "fixed-inquiry.json", "story.json"]
    stamp = datetime.datetime.now().strftime("%Y%m%d-%H%M%S")
    for name in targets:
        p = APP / name
        if p.exists():
            shutil.copy2(p, p.with_suffix(p.suffix + f".{stamp}.bak"))
    for name in targets:
        p = APP / name
        if not p.exists():
            continue
        txt = p.read_text(encoding="utf-8")
        orig = txt
        for old, new in repl.items():
            if old and old in txt:
                txt = txt.replace(old, new)
        if txt != orig:
            p.write_text(txt, encoding="utf-8")
            print(f"  映射已更新: {name}")

async def main_apply(tasks):
    AUDIO.mkdir(parents=True, exist_ok=True)
    (AUDIO / "npc").mkdir(exist_ok=True)
    (AUDIO / "fixed-inquiry").mkdir(exist_ok=True)
    for group, lid, role, text, old in tasks:
        voice, rate, pitch = VOICE_MAP[role]
        out = AUDIO / group / f"{lid}.mp3"
        n = await asyncio.wait_for(synth_one(text, voice, rate, out, group, lid, pitch), timeout=40)
        print(f"{group:14s} {lid:18s} [{role:9s}] {voice:26s} {pitch:7s} {n}B")
    update_mappings(tasks)

def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--dry-run", action="store_true")
    ap.add_argument("--apply", action="store_true")
    ap.add_argument("--role", default="", help="只合成指定角色，如 mother")
    args = ap.parse_args()

    tasks = build_tasks()
    if args.role:
        tasks = [t for t in tasks if t[2] == args.role]
    by_role = {}
    for _, _, role, _, _ in tasks:
        by_role[role] = by_role.get(role, 0) + 1
    print(f"待合成 {len(tasks)} 条；角色分布：{by_role}")
    for group, lid, role, text, old in tasks:
        voice, rate, pitch = VOICE_MAP[role]
        print(f"  [{group}] {lid:18s} {role:9s} {voice:26s} {rate:4s} pitch={pitch:7s} | {text[:28]}")

    if args.dry_run:
        print("\n(dry-run 未写入任何文件)")
        return
    if not args.apply:
        print("\n加 --apply 才会合成并更新映射。")
        return
    asyncio.run(main_apply(tasks))

if __name__ == "__main__":
    main()
