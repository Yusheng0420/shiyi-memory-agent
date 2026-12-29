import json
from pathlib import Path
from shiyi.agent import Memory, answer

# Synthetic sessions. A None value represents an explicit deletion.
topics = [
    ("昵称","小白","小周","应该怎么称呼我？"),
    ("城市","苏州","合肥","我住在哪个城市？"),
    ("饮料","牛奶","柠檬茶","我喜欢喝什么？"),
    ("专业","数学","物理","我的专业是什么？"),
    ("宠物","仓鼠","鹦鹉","我养什么宠物？"),
    ("运动","游泳","网球","我喜欢哪种运动？"),
]
noise = [("座位","B17"),("车次","G201"),("书名","围城"),("颜色","蓝色")]


def cases():
    for key, old, new, question in topics:
        for kind, ops, expected in [
            ("跨轮", [(key, old)] + noise, old),
            ("更正", [(key, old)] + noise + [(key, new)], new),
            ("遗忘", [(key, old), (key, None)] + noise, "不知道")]:
            yield kind, ops, question, expected


def evaluate():
    rows = []
    for kind, ops, question, expected in cases():
        mem = Memory(":memory:")
        history = []
        for key, val in ops:
            if val is None:
                mem.forget("A", key)
            else:
                mem.save("A", key, val)
            history.append((key, val or "已删除"))
        contexts = {"none": [], "recent": history[-3:], "full": history,
                    "memory": mem.recall("A", question)[::-1]}
        mem.db.close()
        for mode, records in contexts.items():
            reply, tokens = answer(records, question)
            correct = reply.strip("。！. ") == expected
            rows.append(dict(mode=mode, task=kind, question=question, expected=expected,
                             records=records, reply=reply, correct=correct, tokens=tokens))
    Path("bench/results.json").write_text(json.dumps(rows, ensure_ascii=False, indent=2), encoding="utf8")
    for mode in contexts:
        group = [r for r in rows if r["mode"] == mode]
        print(mode, sum(r["correct"] for r in group), len(group),
              round(sum(r["tokens"] for r in group)/len(group), 1))


if __name__ == "__main__":
    evaluate()
