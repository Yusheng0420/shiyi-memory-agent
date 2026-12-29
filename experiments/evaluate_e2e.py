"""端到端评测：自然语言写入、更新、遗忘、检索与回答。"""
import json
from pathlib import Path

from shiyi.agent import Memory, complete, learn
from shiyi.conversation import respond
from shiyi.vectors import Encoder, VectorIndex, cascade

USER = "e2e"
UNKNOWN = ("不知道", "没有", "未记录", "不清楚", "没提到")

SCENARIOS = [
    ("自我介绍", [
        ("say", "我是南京大学软件学院的大三学生。",
         {"expected": {"学校": "南京大学", "学院": "软件学院", "年级": "大三"}}),
        ("ask", "我在哪所大学读书？", {"expect": "南京大学"}),
        ("ask", "我现在大几？", {"expect": "大三"}),
    ]),
    ("更正与反复更正", [
        ("say", "我住在苏州。", {"expected": {"城市": "苏州"}}),
        ("ask", "我住在哪个城市？", {"expect": "苏州"}),
        ("say", "我不住在苏州了，现在搬到合肥了。", {"expected": {"城市": "合肥"}}),
        ("ask", "我住在哪个城市？", {"expect": "合肥", "forbid": ["苏州"]}),
        ("say", "我现在搬到成都了。", {"expected": {"城市": "成都"}}),
        ("ask", "我住在哪个城市？", {"expect": "成都", "forbid": ["苏州", "合肥"]}),
    ]),
    ("偏好推荐", [
        ("say", "我喜欢打羽毛球。", {"expected": {"运动": "羽毛球"}}),
        ("ask", "周末有什么适合我的活动？", {"expect": "羽毛球"}),
    ]),
    ("遗忘", [
        ("say", "我养了一只橘猫。", {"expected": {"宠物": "橘猫"}}),
        ("ask", "我养什么宠物？", {"expect": "橘猫"}),
        ("forget", "宠物", None),
        ("ask", "我养什么宠物？", {"unknown": True, "forbid": ["橘猫"]}),
    ]),
]


def run():
    encoder = Encoder()
    rows = []
    for name, steps in SCENARIOS:
        mem = Memory(":memory:")
        index = VectorIndex(mem, encoder)
        history = []
        for step in steps:
            kind = step[0]
            if kind == "say":
                text, rule = step[1], step[2]
                got = learn(mem, USER, text, complete)
                rows.append(dict(scenario=name, kind=kind, text=text,
                                 expected=rule["expected"], got=got,
                                 correct=got == rule["expected"]))
            elif kind == "forget":
                mem.forget(USER, step[1])
                rows.append(dict(scenario=name, kind=kind, text=step[1], expected=None, got=None,
                                 correct=True))
            else:
                question, rule = step[1], step[2]
                trace = cascade(index, USER, question, complete)
                reply, meta, facts = respond(mem, USER, question, history, trace, complete)
                history.append((question, reply, meta))
                forbid = rule.get("forbid", [])
                if rule.get("unknown"):
                    correct = (not any(x in reply for x in forbid)
                               and any(x in reply for x in UNKNOWN))
                else:
                    correct = rule["expect"] in reply and not any(x in reply for x in forbid)
                rows.append(dict(scenario=name, kind=kind, question=question,
                                 expected=rule.get("expect") or "不知道", reply=reply,
                                 facts=facts, tokens=meta["prompt_tokens"], correct=correct))
        mem.db.close()
        name_rows = [row for row in rows if row["scenario"] == name]
        print(name, sum(row["correct"] for row in name_rows), "/", len(name_rows))
    print("合计", sum(row["correct"] for row in rows), "/", len(rows))
    Path("bench/e2e_results.json").write_text(json.dumps(rows, ensure_ascii=False, indent=2),
                                        encoding="utf8")


if __name__ == "__main__":
    run()
