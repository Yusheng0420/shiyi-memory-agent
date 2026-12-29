"""消融实验：区分“更新记忆”与“检索给模型”两种机制。"""
import json
from pathlib import Path

from shiyi.agent import Memory, answer

TOPICS = [
    ("昵称", "小白", "小周", "应该怎么称呼我？"),
    ("城市", "苏州", "合肥", "我住在哪个城市？"),
    ("饮料", "牛奶", "柠檬茶", "我喜欢喝什么？"),
    ("专业", "数学", "物理", "我的专业是什么？"),
    ("宠物", "仓鼠", "鹦鹉", "我养什么宠物？"),
    ("运动", "游泳", "网球", "我喜欢哪种运动？"),
]
NOISE = [("座位", "B17"), ("车次", "G201"), ("书名", "围城"), ("颜色", "蓝色")]
MODES = ("stale", "full_log", "updated_only", "retrieved")


def run():
    rows = []
    for key, old, new, question in TOPICS:
        mem = Memory(":memory:")
        for topic, value in NOISE:
            mem.save("A", topic, value)
        mem.save("A", key, old)
        mem.save("A", key, new)
        contexts = {
            "stale": [(key, old)] + NOISE,
            "full_log": [(key, old)] + NOISE + [(key, new)],
            "updated_only": [],
            "retrieved": mem.recall("A", question)[::-1],
        }
        for mode in MODES:
            records = contexts[mode]
            reply, tokens = answer(records, question)
            rows.append(dict(topic=key, mode=mode, question=question, expected=new,
                             records=records, reply=reply, tokens=tokens,
                             correct=reply.strip("。！. ") == new))
        mem.db.close()
    for mode in MODES:
        block = [row for row in rows if row["mode"] == mode]
        print(mode, sum(row["correct"] for row in block), "/", len(block))
    Path("bench/ablation_results.json").write_text(json.dumps(rows, ensure_ascii=False, indent=2),
                                             encoding="utf8")


if __name__ == "__main__":
    run()
