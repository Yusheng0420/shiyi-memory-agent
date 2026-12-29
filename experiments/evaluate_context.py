"""Replay one synthetic two-source example against the local Qwen server."""
import json
from pathlib import Path
from shiyi.agent import Memory, complete
from shiyi.conversation import respond
from shiyi.retrieval import Retrieval

history = [("我们给这次聚会起的代号是蓝桉，地点是南湖。", "好的，聚会代号是蓝桉。", {})]
question = "请写出刚才的聚会代号和我最喜欢的饮料，两项都要写。"


def run():
    mem = Memory(":memory:")
    mem.save("demo","饮料","柠檬茶")
    results = []
    for recent, profile in [(False,False), (True,False), (False,True), (True,True)]:
        facts = mem.recall("demo",question) if profile else []
        answer, trace, _ = respond(mem,"demo",question,history if recent else [],
                                   Retrieval(facts,[],[]),complete)
        results.append(dict(history=recent, profile=profile, answer=answer,
                            input_tokens=trace["prompt_tokens"]))
        print(results[-1],flush=True)
    mem.db.close()
    Path("bench/context_results.json").write_text(json.dumps(dict(
        history=history,question=question,memory={"饮料":"柠檬茶"},results=results),
        ensure_ascii=False, indent=2),encoding="utf8")


if __name__=="__main__":
    run()
