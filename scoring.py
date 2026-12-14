"""规则型口语初评（面向二语学习者的宽松版）。

仅基于学生核对后的文字与录音时长做启发式评分，不调用大模型、不做发音评测。
四个维度：完成度、内容要点、结构衔接、流利度（语速粗评）。

设计原则：
1. 学生是汉语学习者，先看“敢不敢说、说没说清”，不按母语者标准扣分。
2. 内容维度只做“意思有没有说到”的粗查，同义说法都算命中，权重也调低。
3. 反馈先肯定，再给一条最容易做到的具体改法，句子短、带例子。
4. 结果标注为 AI 初评，仅供教师复核参考，不作为正式成绩。
"""

# 每个要点是一组同义说法，说出任意一种就算命中（避免只认原词）。
POINT_BANK = {
    ("observer", 0): [
        ["三个家庭", "这三个家庭", "三张画面", "三个场景", "这些家庭", "观察"],
        ["不同", "不一样", "差异", "区别", "对比", "相比"],
        ["我的国家", "我们国家", "自己国家", "我熟悉", "在我的国家", "我们那儿", "我家"],
        ["规矩", "习惯", "做法", "家人", "家庭", "父母", "长辈"],
        ["比如", "例如", "有一次", "举个例子", "具体", "拿"],
        ["因为", "所以", "原因", "理由", "因此"],
    ],
    ("discussion", 1): [
        ["代表", "立场", "我是", "我代表", "妈妈方", "女儿方"],
        ["认为", "觉得", "想法", "看法"],
        ["担心", "怕", "不放心", "不高兴", "生气"],
        ["因为", "理由", "原因", "由于", "所以"],
        ["希望", "想", "想要", "愿意", "期待"],
    ],
    ("discussion", 2): [
        ["理解", "明白", "知道", "听懂"],
        ["但是", "不过", "可是", "虽然", "然而"],
        ["同意", "接受", "可以", "没问题", "赞成"],
        ["考虑", "想一想", "再想想", "商量"],
        ["因为", "理由", "原因", "所以"],
    ],
    ("discussion", 3): [
        ["建议", "不如", "要不", "提个", "可以这样"],
        ["如果", "要是", "只要", "假如"],
        ["一起", "双方", "都", "我们"],
        ["这样", "好处", "既能", "又能", "办法", "方案"],
        ["因为", "理由", "原因", "所以"],
    ],
    ("homework", 0): [
        ["讨论", "协商", "商量", "谈话"],
        ["立场", "代表", "认为", "觉得"],
        ["了解", "理解", "明白", "知道"],
        ["结果", "最后", "达成", "没有一致"],
        ["不同", "差异", "不一样"],
        ["因为", "原因", "理由", "所以"],
        ["例子", "比如", "例如", "有一次"],
    ],
}

# 常见衔接 / 逻辑连接词（含口语常用说法）。
CONNECTORS = [
    "因为", "所以", "但是", "可是", "不过", "虽然", "而且", "还有", "然后",
    "如果", "要是", "只要", "就", "首先", "其次", "最后", "另外", "其实",
    "一方面", "另一方面", "因此", "于是", "既能", "又能", "我觉得", "我知道",
]

# 时长（秒）与字数门槛：只作为“说够没有”的参考，不严扣。
LIMITS = {
    "observer": {"min_sec": 8, "ideal_min": 25, "ideal_max": 80, "max_sec": 180, "min_chars": 25},
    "discussion": {"min_sec": 10, "ideal_min": 15, "ideal_max": 90, "max_sec": 120, "min_chars": 15},
    "homework": {"min_sec": 50, "ideal_min": 110, "ideal_max": 200, "max_sec": 600, "min_chars": 60},
}


def _clean(text):
    return "".join(ch for ch in (text or "") if not ch.isspace())


def _grade(total):
    if total >= 85:
        return "优秀"
    if total >= 75:
        return "良好"
    if total >= 65:
        return "合格"
    if total >= 52:
        return "继续练习"
    return "刚开始"


def _cap_grade(total, fluency):
    """流利度明显出问题时，等级不往上抬，避免“分数优秀但说得不顺”。"""
    grade = _grade(total)
    if fluency < 55 and grade in ("优秀", "良好"):
        return "合格"
    if fluency < 70 and grade == "优秀":
        return "良好"
    return grade


# 口语填充词：说多了会让人觉得不流利（正常少量使用不扣分）。
FILLERS = ["嗯", "呃", "额", "啊", "哎", "那个", "这个", "就是说", "怎么说", "反正", "然后就是", "你知道"]

# 支架三步的关键标记，用来判断“哪一句还没说”。
STANCE_WORDS = ["我是", "我代表", "立场", "我认为", "我觉得", "妈妈方", "女儿方"]
RESPOND_WORDS = ["我理解", "我明白", "我知道", "但是", "不过", "可是", "虽然"]
SUGGEST_WORDS = ["建议", "不如", "要不", "可以", "如果", "只要"]


def _filler_stats(text):
    """返回 (填充词占字数, {词: 次数}, 填充词出现次数)。"""
    counts = {}
    filler_chars = 0
    for w in FILLERS:
        n = text.count(w)
        if n:
            counts[w] = n
            filler_chars += n * len(w)
    return filler_chars, counts, sum(counts.values())


def _repetition(text):
    """检测明显重复（同一短语说好几遍 / 单字结巴 / 转写原地打转）。

    返回 (被重复覆盖的字数占比, 最长重复次数)。
    """
    n_len = len(text)
    if n_len < 10:
        return 0.0, 0
    covered = set()
    max_count = 0
    for size in (2, 3, 4, 5, 6):
        grams = {}
        for i in range(n_len - size + 1):
            g = text[i:i + size]
            grams[g] = grams.get(g, 0) + 1
        repeated = {g: c for g, c in grams.items() if c >= 3}
        if not repeated:
            continue
        max_count = max(max_count, max(repeated.values()))
        for g in repeated:
            start = 0
            while True:
                j = text.find(g, start)
                if j < 0:
                    break
                covered.update(range(j, j + size))
                start = j + 1
    # 单字/短词结巴，例如“我我我”“那个那个那个”
    for i in range(n_len - 2):
        unit = text[i:i + 1]
        if text[i:i + 3] == unit * 3:
            covered.update(range(i, i + 3))
    return len(covered) / n_len, max_count


def _missing_move(text):
    """按支架三步判断缺哪一句，返回提示用的句名或空串。"""
    if not any(w in text for w in STANCE_WORDS):
        return "立场"
    if not any(w in text for w in RESPOND_WORDS):
        return "回应"
    if not any(w in text for w in SUGGEST_WORDS):
        return "建议"
    return ""


def score_voice(kind, round_no, transcript, duration):
    """返回初评结果 dict。kind: discussion / homework。"""
    text = _clean(transcript)
    chars = len(text)
    duration = max(float(duration or 0), 0.0)
    limits = LIMITS.get(kind, LIMITS["discussion"])
    groups = POINT_BANK.get((kind, round_no if kind == "discussion" else 0), [])

    # 1) 完成度：时长 + 字数（偏短只轻微扣分）
    if limits["ideal_min"] <= duration <= limits["ideal_max"]:
        dur_score = 100
    elif duration < limits["min_sec"] or duration > limits["max_sec"]:
        dur_score = 78          # 太短或过长：提示，不重罚
    else:
        dur_score = 88
    char_ratio = min(chars / limits["min_chars"], 1.0) if limits["min_chars"] else 1.0
    char_score = round(45 + 55 * char_ratio)
    completion = round(0.5 * dur_score + 0.5 * char_score)

    # 2) 内容要点：同义组命中比例，按宽松曲线换算
    hit_groups = [g for g in groups if any(w in text for w in g)]
    point_total = len(groups)
    ratio = len(hit_groups) / point_total if point_total else 0.0
    content = round(50 + 45 * ratio)
    if chars < limits["min_chars"] * 0.6:
        content -= 5            # 太短时内容自然说不全，只轻扣
    content = max(40, min(100, content))

    # 3) 结构衔接：连接词数量（0 个也给基本分）
    n_conn = len([c for c in CONNECTORS if c in text])
    coherence = 65 if n_conn == 0 else 80 if n_conn == 1 else 92 if n_conn == 2 else 100

    # 4) 流利度：语速 + 填充词 + 重复 + 用字重复度
    rate = chars / duration if duration >= 1 else 0
    if duration < 1:
        fluency = 78
    elif 1.2 <= rate <= 6.0:
        fluency = 100
    elif 0.8 <= rate < 1.2 or 6.0 < rate <= 7.0:
        fluency = 85
    else:
        fluency = 72

    filler_chars, filler_counts, filler_times = _filler_stats(text)
    filler_ratio = filler_chars / chars if chars else 0.0
    if filler_ratio >= 0.20 or filler_times >= 8:
        fluency -= 32
    elif filler_ratio >= 0.12 or filler_times >= 5:
        fluency -= 22
    elif filler_ratio >= 0.06 and filler_times >= 3:
        fluency -= 10

    repeat_ratio, repeat_max = _repetition(text)
    if repeat_ratio >= 0.6:
        fluency -= 55
    elif repeat_ratio >= 0.4:
        fluency -= 38
    elif repeat_ratio >= 0.25:
        fluency -= 22
    elif repeat_ratio >= 0.12:
        fluency -= 10

    # 用字太单一（同一两个字反复转圈，转写也可能出错）
    ttr = len(set(text)) / chars if chars else 1.0
    if chars >= 15 and ttr < 0.35:
        fluency -= 8

    fluency = max(35, min(100, fluency))

    # 内容只占 22%（关键词法判断“内容好不好”本身不精确）；流利度升到 28%，因为重复和语气词最能反映“说得顺不顺”。
    total = round(0.30 * completion + 0.22 * content + 0.20 * coherence + 0.28 * fluency)
    if kind == "observer" and completion < 70:
        total = min(total, 74)

    # 先肯定：二语学习者最需要的是“我做到了什么”。
    if repeat_ratio >= 0.3:
        praise = "敢开口、坚持说下去，这很不容易；先把重复的部分减掉就更好。"
    elif filler_ratio >= 0.15:
        praise = "意思已经说出来了，只是中间停顿词多；内容不用换，说顺一点就行。"
    elif chars >= limits["min_chars"] * 2:
        praise = "内容说得挺充实，愿意多讲，这是很好的表达习惯。"
    elif len(hit_groups) >= 2:
        praise = "关键意思说出来了，也联系到了自己熟悉的家庭。" if kind == "observer" else "关键意思说出来了，同伴能听懂你的立场。"
    elif n_conn >= 1:
        praise = "用上了连接词，句子连得起来，听起来更顺。"
    elif chars > 0:
        praise = "敢开口、把话说完了，这就是进步。"
    else:
        praise = "这次先试着说一句，下一句再接上就好。"

    # 怎么改：围绕“支架三步”给最容易做到的一条，不用“加例子”这类写作建议。
    severe = repeat_ratio >= 0.3 or filler_ratio >= 0.15
    comments = []
    if repeat_ratio >= 0.3:
        comments.append("同一句或同一个词说了好几遍：只说一遍就够，把时间留给下一句。若是转写重复，请先按你说的改好文字。")
    elif repeat_ratio >= 0.15:
        comments.append("有几处重复了，说一次就可以，中间停一下再往下说。")
    if filler_ratio >= 0.15 or filler_times >= 5:
        comments.append(f"「{max(filler_counts, key=filler_counts.get)}」这类口头语有点多：先想好一句，再整句说出来。")
    elif filler_ratio >= 0.08 and filler_times >= 3:
        comments.append("中间的口头语可以少一点，句号的地方停一下，不用「嗯……那个……」。")

    if not severe and len(comments) < 2:
        missing = _missing_move(text) if kind == "discussion" else ""
        if missing:
            tips = {
                "立场": "支架第一句还没说：开头先讲「我是妈妈方／女儿方，我认为……」。",
                "回应": "第二句还没接上：先说「我理解你，但是……」，回应对方一句。",
                "建议": "第三句还没说：最后加一句「我建议……／不如……」，给出办法。",
            }
            comments.append(tips[missing])
        elif chars < limits["min_chars"]:
            if kind == "observer":
                comments.append(f"再补一句：现在 {chars} 个字，可以举一个你熟悉的家庭里的具体例子，说到 {limits['min_chars']} 个字左右。")
            else:
                comments.append(f"再补一句：现在 {chars} 个字，照着支架的句式换成你的内容，说到 {limits['min_chars']} 个字左右。")
        elif duration >= 1 and rate > 6.0:
            comments.append("说得有点急，句号的地方停一拍，再说下一句。")
        elif duration >= 1 and rate < 0.8 and chars > 0:
            comments.append("一句说完再想下一句，不要一字一字往外挤。")
    elif not severe and chars < limits["min_chars"]:
        if kind == "observer":
            comments.append(f"再补一句：现在 {chars} 个字，可以举一个你熟悉的家庭里的具体例子，说到 {limits['min_chars']} 个字左右。")
        else:
            comments.append(f"再补一句：现在 {chars} 个字，照着支架的句式换成你的内容，说到 {limits['min_chars']} 个字左右。")
    if not comments:
        if kind == "observer":
            comments.append("已经说清楚了。下次可以比一比两个家庭，再说清楚「为什么不一样」。")
        else:
            comments.append("支架上的句子说得完整，可以再照着支架说一遍，说得更顺。")
    comments = comments[:2]

    return {
        "total": total,
        "grade": _cap_grade(total, fluency),
        "scores": {
            "completion": completion,
            "content": content,
            "coherence": coherence,
            "fluency": fluency,
        },
        "hits": {
            "points": len(hit_groups),
            "point_total": point_total,
            "connectors": n_conn,
            "fillers": filler_times,
            "repeat_ratio": round(repeat_ratio, 2),
        },
        "praise": praise,
        "comments": comments,
        "kind": kind,
    }
