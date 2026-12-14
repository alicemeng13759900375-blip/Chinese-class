# -*- coding: utf-8 -*-
import asyncio, sys, traceback
import edge_tts

async def one(label, text, voice):
    try:
        c = edge_tts.Communicate(text=text, voice=voice, rate="-5%")
        n = 0
        async for chunk in c.stream():
            if chunk["type"] == "audio":
                n += len(chunk["data"])
        print(f"OK {label}: {n} bytes  voice={voice}")
    except Exception as e:
        print(f"FAIL {label}: {type(e).__name__}: {e}")
        traceback.print_exc(limit=3)

async def main():
    await asyncio.wait_for(one("narrator", "女儿正在收拾旅行背包，妈妈走了过来。", "zh-CN-YunyangNeural"), timeout=25)
    await asyncio.wait_for(one("chen", "我是陈新阳。先点词语，再选合适的搭配吧。", "zh-CN-YunxiNeural"), timeout=25)

asyncio.run(main())
