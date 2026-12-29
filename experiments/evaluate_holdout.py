"""独立留出集：未参与调试的检索选题与记忆提取样例。"""
import json
from pathlib import Path

from shiyi.agent import Memory, complete, learn
from shiyi.retrieval import retrieve

PROFILE = dict(昵称="阿岚", 学校="东南大学", 学院="计算机学院", 年级="研二",
               城市="成都", 专业="人工智能", 饮料="乌龙茶", 运动="游泳",
               宠物="柯基", 编程语言="Java")

RETRIEVAL_CASES = {
    "直接": [
        ("我在哪所大学读书？", ["学校"]),
        ("我现在读几年级？", ["年级"]),
        ("我学的什么专业？", ["专业"]),
        ("我平时喝什么饮品？", ["饮料"]),
        ("我养了什么宠物？", ["宠物"]),
        ("我的昵称是什么？", ["昵称"]),
    ],
    "间接": [
        ("我下午想点一杯解渴的东西，帮我选。", ["饮料"]),
        ("我周末想找项运动放松一下。", ["运动"]),
        ("我家的小狗需要买点玩具，给个建议。", ["宠物"]),
        ("我想起个英文名，要和平时大家叫我的称呼搭。", ["昵称"]),
        ("我平时写后端代码用的是什么语言？", ["编程语言"]),
        ("我想找个和所学方向对口的实习，往哪投？", ["专业"]),
    ],
    "组合": [
        ("我的学校和专业分别是什么？", ["学校", "专业"]),
        ("我住在哪个城市，平时喜欢什么运动？", ["城市", "运动"]),
    ],
    "无关": [
        ("我同事喜欢喝什么茶？", []),
        ("我的血型是什么？", []),
        ("介绍一下游泳前的热身动作。", []),
        ("二加二等于几？", []),
    ],
}

EXTRACTION_CASES = [
    ("我是东南大学的学生。", {"学校": "东南大学"}),
    ("我在计算机学院读书。", {"学院": "计算机学院"}),
    ("我今年大三。", {"年级": "大三"}),
    ("我主修人工智能。", {"专业": "人工智能"}),
    ("我住在成都。", {"城市": "成都"}),
    ("我现在搬到了杭州。", {"城市": "杭州"}),
    ("我最喜欢喝乌龙茶。", {"饮料": "乌龙茶"}),
    ("我平时用 Java 写程序。", {"编程语言": "Java"}),
    ("我养了一只柯基。", {"宠物": "柯基"}),
    ("以后叫我阿岚。", {"昵称": "阿岚"}),
    ("我朋友住在北京。", {}),
    ("我打算搬到上海。", {}),
    ("我明天下午有考试。", {}),
    ("我喜欢喝什么？", {}),
    ("我不住在苏州了。", {}),
    ("我姓什么？", {}),
]


def retrieval_rows():
    mem = Memory(":memory:")
    for key, value in PROFILE.items():
        mem.save("demo", key, value)
    rows = []
    for group, cases in RETRIEVAL_CASES.items():
        for question, expected in cases:
            trace = retrieve(mem, "demo", question, complete)
            if trace.fallback:
                raise RuntimeError("Router failed: " + question)
            got = [key for key, _ in trace.facts]
            rows.append(dict(group=group, question=question, expected=expected,
                             lexical=trace.lexical, semantic=trace.semantic, got=got,
                             correct=sorted(got) == sorted(expected), tokens=trace.tokens))
    mem.db.close()
    return rows


def extraction_rows():
    rows = []
    for text, expected in EXTRACTION_CASES:
        mem = Memory(":memory:")
        got = learn(mem, "demo", text, complete)
        mem.db.close()
        rows.append(dict(text=text, expected=expected, got=got, correct=got == expected))
    return rows


if __name__ == "__main__":
    retrieval = retrieval_rows()
    extraction = extraction_rows()
    print("检索（留出集）")
    for group in RETRIEVAL_CASES:
        block = [row for row in retrieval if row["group"] == group]
        print(" ", group, sum(row["correct"] for row in block), "/", len(block))
    print("  合计", sum(row["correct"] for row in retrieval), "/", len(retrieval))
    print("提取（留出集）", sum(row["correct"] for row in extraction), "/", len(extraction))
    Path("bench/holdout_results.json").write_text(json.dumps(
        dict(retrieval=retrieval, extraction=extraction), ensure_ascii=False, indent=2),
        encoding="utf8")
