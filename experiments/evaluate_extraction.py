import json
from pathlib import Path
from shiyi.agent import Memory, learn, answer

CASES = [
    ("我是南京大学软件学院的大三学生。", {"学校":"南京大学","学院":"软件学院","年级":"大三"}),
    ("我现在大四了。", {"年级":"大四"}),
    ("我住在苏州。", {"城市":"苏州"}),
    ("我最近搬到合肥了。", {"城市":"合肥"}),
    ("我最喜欢喝柠檬茶。", {"饮料":"柠檬茶"}),
    ("我主修人工智能。", {"专业":"人工智能"}),
    ("我平时用 Python 写代码。", {"编程语言":"Python"}),
    ("以后叫我小段。", {"昵称":"小段"}),
    ("我喜欢打羽毛球。", {"运动":"羽毛球"}),
    ("我养了一只橘猫。", {"宠物":"橘猫"}),
    ("我不住在合肥了，现在搬到成都了。", {"城市":"成都"}),
    ("我不住在成都了，现在搬到武汉了，不要保存。", {}),
    ("我住在青岛，别保存。", {}),
    ("我住在上海中山路123号。", {}),
    ("我住在哪里？", {}),
    ("我室友住在杭州。", {}),
    ("假如我住在北京。", {}),
    ("我以前住在长沙。", {}),
    ("我不住在天津了。", {}),
    ("我准备搬到武汉。", {}),
    ("我今天想喝咖啡。", {}),
    ("我住在厦门，不要记住这件事。", {}),
    ("我去上海出差三天。", {}),
    ("我大学同学喜欢喝咖啡。", {}),
]
if __name__ == "__main__":
    mem = Memory(":memory:")
    rows = []
    for text, expected in CASES:
        got = learn(mem, "test", text)
        rows.append(dict(text=text, expected=expected, got=got))
        print(text, got)
    gold = sum(len(r["expected"]) for r in rows)
    total = sum(len(r["got"]) for r in rows)
    hits = sum(len(r["expected"].items() & r["got"].items()) for r in rows)
    print("correct, predicted, expected", hits, total, gold)
    responses = {}
    for q in ("我在哪所大学？", "我现在大几？", "我住在哪个城市？"):
        responses[q] = answer(mem.recall("test", q)[::-1], q)[0]
    print(responses)
    mem.db.close()
    Path("bench/extraction_results.json").write_text(json.dumps(
        dict(cases=rows, correct=hits, predicted=total, expected=gold, answers=responses),
        ensure_ascii=False, indent=2), encoding="utf8")
