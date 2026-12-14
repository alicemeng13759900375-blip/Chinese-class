# -*- coding: utf-8 -*-
import sys
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import scoring
samples = [
    ("discussion", 1, "我代表妈妈方，我认为她最担心女儿的安全，希望女儿能说出理由。", 20),
    ("discussion", 2, "我理解你的想法，但是虽然这是分歧，我们再考虑一下理由。", 25),
    ("discussion", 3, "如果既能保证安全，又能让她锻炼，能不能商量一个双方都接受的方案。", 30),
    ("homework", 0, "这次讨论中我代表妈妈立场，我们协商后的结果是。结合我自己国家家庭的不同，举个例子说明原因。", 140),
]
for kind, rnd, text, dur in samples:
    r = scoring.score_voice(kind, rnd, text, dur)
    print(kind, "round", rnd, r["grade"], r["total"], r["scores"], "hits", r["hits"])
