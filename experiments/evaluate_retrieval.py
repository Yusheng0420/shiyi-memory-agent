import json
from pathlib import Path
from shiyi.agent import Memory, complete, answer
from shiyi.retrieval import retrieve

PROFILE = dict(昵称="小周", 学校="南京大学", 学院="软件学院", 城市="合肥", 年级="大三",
               运动="羽毛球", 宠物="橘猫", 饮料="柠檬茶", 专业="软件工程", 编程语言="Python")
CASES = {
    "直接": [
        ("我在哪所大学读书？", ["学校"]), ("我现在大几？", ["年级"]),
        ("我的专业是什么？", ["专业"]), ("我喜欢哪种运动？", ["运动"]),
        ("我养什么宠物？", ["宠物"]), ("我的昵称是什么？", ["昵称"])],
    "间接": [
        ("周末有什么适合我的活动？", ["运动"]), ("帮我挑一杯下午茶。", ["饮料"]),
        ("我平常拿什么写脚本？", ["编程语言"]), ("我平时在哪儿生活？", ["城市"]),
        ("我读的是什么学科？", ["专业"]), ("我家养的是哪种小动物？", ["宠物"]),
        ("我现在本科第几年？", ["年级"]), ("给我起个和我常用称谓一致的署名。", ["昵称"])],
    "组合": [
        ("请写出我的学校和专业。", ["学校", "专业"]),
        ("我在什么城市生活，空闲时做什么体育活动？", ["城市", "运动"]),
        ("我的学院和年级是什么？", ["学院", "年级"]),
        ("请说出我的体育爱好和爱喝的东西。", ["运动", "饮料"])],
    "补充": [
        ("我习惯用哪门语言做项目？", ["编程语言"]),
        ("我平常会去做哪项体育项目？", ["运动"]),
        ("我家的小动物是什么？", ["宠物"]),
        ("我来自哪所高校？", ["学校"]),
        ("请给我选个解渴的东西。", ["饮料"]),
        ("我室友在哪个城市上班？", []),
        ("我的星座是什么？", []),
        ("介绍一下常见的编程语言。", [])],
    "无关": [
        ("我银行卡余额是多少？", []), ("我的生日是哪天？", []),
        ("我同事爱喝哪种饮料？", []), ("我朋友养的宠物是什么？", []),
        ("运动为什么有益健康？", []), ("二加二等于几？", [])],
}


def run(gated=True):
    db = Memory(":memory:")
    for topic, value in PROFILE.items():
        db.save("demo", topic, value)
    rows = []
    for group, examples in CASES.items():
        if group == "补充" and not gated:
            continue
        for question, expected in examples:
            trace = retrieve(db, "demo", question, complete, gated=gated)
            if trace.fallback:
                raise RuntimeError("Router failed: " + question)
            rows.append(dict(group=group, question=question, expected=expected,
                             lexical=[t for t, _ in db.recall("demo", question)], routed=trace.semantic,
                             hybrid=[key for key, _ in trace.facts], tokens=trace.tokens))
    example = "周末有什么适合我的活动？"
    facts = retrieve(db, "demo", example, complete, gated=gated).facts
    reply, _ = answer(facts[::-1], example)
    print("example", facts, reply)
    if gated:
        Path("bench/advice_example.json").write_text(json.dumps(dict(
            question=example, facts=facts, reply=reply), ensure_ascii=False, indent=2), encoding="utf8")
    db.db.close()
    for mode in ("lexical", "hybrid"):
        print(mode, {g: sum(set(r[mode]) == set(r["expected"]) for r in rows
                            if r["group"] == g) for g in CASES if gated or g != "补充"})
    print("routing tokens", sum(r["tokens"] for r in rows))
    Path("bench/retrieval_results.json" if gated else "bench/retrieval_ungated.json").write_text(json.dumps(rows, ensure_ascii=False, indent=2),
                                             encoding="utf8")


if __name__ == "__main__":
    run(False)
    run()
