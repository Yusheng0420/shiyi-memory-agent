import json
from pathlib import Path
from time import perf_counter
from shiyi.agent import complete, Memory
from experiments.evaluate_retrieval import PROFILE, CASES
from shiyi.retrieval import retrieve, needs_profile
from shiyi.vectors import Encoder, VectorIndex, select, cascade

# Additional examples written after the original 32; no threshold tuning on these.
EXTRA = [
    ("我读书的高校叫什么名字？", ["学校"]),
    ("我念本科哪个院系？", ["学院"]),
    ("我的家在哪里定居？", ["城市"]),
    ("给我选一种适合带去球场的器材。", ["运动"]),
    ("我可以给家里的小家伙买哪种猫粮？", ["宠物"]),
    ("我写程序一般用的是什么？", ["编程语言"]),
    ("我通常点哪种茶？", ["饮料"]),
    ("我就读的院系和所学的学科？", ["学院","专业"]),
    ("我上周买了什么书？", []),
    ("我的鞋码是多少？", []),
    ("我室友在大学学什么？", []),
    ("介绍羽毛球的发球规则。", []),
]


def run():
    mem = Memory(":memory:")
    for key, value in PROFILE.items():
        mem.save("demo", key, value)
    index = VectorIndex(mem, Encoder())
    index.prepare("demo")
    index.rank("demo", "预热")
    complete([{"role":"user", "content":"你好"}])
    rows = []
    for group, cases in {**CASES, "新增": EXTRA}.items():
        for q, gold in cases:
            row = dict(group=group, question=q, expected=gold)
            rows.append(row)
            t = perf_counter()
            row["lexical"] = [key for key, _ in mem.recall("demo", q)]
            row["lexical_ms"] = (perf_counter()-t)*1000
            t = perf_counter()
            ranking = index.rank("demo", q)
            row["vector"] = select(ranking)
            row["vector_ms"] = (perf_counter()-t)*1000
            row["scores"] = ranking[:3]
            row["gated_vector"] = row["vector"] if needs_profile(q) else []
            for mode in ("classic","cascade"):
                t = perf_counter()
                trace = (retrieve(mem,"demo",q,complete) if mode=="classic"
                         else cascade(index,"demo",q,complete))
                row[mode+"_ms"] = (perf_counter()-t)*1000
                if trace.fallback:
                    raise RuntimeError(q)
                row[mode] = [key for key,_ in trace.facts]
                row[mode+"_tokens"] = trace.tokens
    mem.db.close()
    Path("bench/vector_results.json").write_text(json.dumps(rows, ensure_ascii=False, indent=2),
                                           encoding="utf8")
    for block in [rows[:32],rows[32:]]:
        for mode in ["lexical","vector","gated_vector","classic","cascade"]:
            hits = sum(set(r[mode])==set(r["expected"]) for r in block)
            print(mode, hits, len(block), "avg ms",
                  round(sum(r[mode+"_ms"] for r in block)/len(block),2) if mode!="gated_vector" else "-",
                  "tokens",sum(r.get(mode+"_tokens",0) for r in block),
                  "calls",sum(r.get(mode+"_tokens",0)>0 for r in block))


if __name__ == "__main__":
    run()
