# -*- coding: utf-8 -*-
"""生成 edge-tts 试听样本：母/女/旁白/三位 NPC 各一条。流式收集 + 重试 + 大小校验。"""
import asyncio, re, json
from pathlib import Path
import edge_tts

APP = Path(r"E:\AI-Chinese-Teaching\app")
PREVIEW = APP / "audio" / "edge" / "_preview"
PREVIEW.mkdir(parents=True, exist_ok=True)

VOICE_MAP = {
    "mother":   ("zh-CN-XiaoxiaoNeural", "-5%"),
    "daughter": ("zh-CN-XiaoyiNeural",   "+0%"),
    "narrator": ("zh-CN-YunyangNeural", "-5%"),
    "chen":     ("zh-CN-XiaoxiaoNeural", "+0%"),
    "tian":     ("zh-CN-XiaoyiNeural",   "+0%"),
    "park":     ("zh-CN-XiaoyiNeural",   "+0%"),
}

# 合成文本用的多音字纠正（字幕/数据仍保留原字）：“朴”作姓读 piáo
TEXT_FIX = {"朴智慧": "瓢智慧"}
def tts_text(text):
    for k, v in TEXT_FIX.items():
        text = text.replace(k, v)
    return text

def strip_export(text):
    m = re.search(r"=\s*(\{.*\})\s*;?\s*$", text, re.S)
    return json.loads(m.group(1) if m else text)

npc = strip_export((APP / "npc-lines.js").read_text(encoding="utf-8"))
fi  = strip_export((APP / "fixed-inquiry-data.js").read_text(encoding="utf-8"))

samples = [
    ("mother",   "mother-1",     fi["characters"]["mother"]["questions"][0]["answer"]),
    ("daughter", "daughter-1",  fi["characters"]["daughter"]["questions"][0]["answer"]),
    ("narrator", "fixed-before", fi["narrations"]["before"]["text"]),
    ("chen",     "intro0", npc["intro0"]["text"]),
    ("tian",     "intro1", npc["intro1"]["text"]),
    ("park",     "intro2", npc["intro2"]["text"]),
]

MIN_BYTES = 6000  # 低于此值视为截断

async def synth(text, voice, rate, out: Path):
    for attempt in range(3):
        try:
            chunks = []
            c = edge_tts.Communicate(text=tts_text(text), voice=voice, rate=rate)
            async for ch in c.stream():
                if ch["type"] == "audio":
                    chunks.append(ch["data"])
            data = b"".join(chunks)
            if len(data) < MIN_BYTES:
                raise RuntimeError(f"音频过小 {len(data)}B，疑似截断")
            out.write_bytes(data)
            return len(data)
        except Exception as e:
            if attempt == 2:
                raise
            print(f"  重试 {attempt+1}: {type(e).__name__}: {e}")
            await asyncio.sleep(2)

async def main():
    for old in PREVIEW.glob("*.mp3"):
        old.unlink()
    for role, sid, text in samples:
        voice, rate = VOICE_MAP[role]
        out = PREVIEW / f"{sid}.mp3"
        n = await asyncio.wait_for(synth(text, voice, rate, out), timeout=40)
        print(f"{sid:14s} [{role:9s}] {voice:28s} {n}B")

asyncio.run(main())
