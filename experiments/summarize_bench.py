"""Offline verification and aggregation. No model or third-party library needed."""
import json
from pathlib import Path
from statistics import mean

root=Path(__file__).resolve().parents[1]/"bench"
cases={x["id"]:x for x in json.loads((root/"cases.json").read_text("utf8"))}

def rows(name):
    return [json.loads(s) for s in (root/(name+".jsonl")).read_text("utf8").splitlines()]

def avg(a,key):
    return round(mean(x[key] for x in a),1)

runs=rows("runs")
assert len(cases)==100 and len(runs)==500
assert len({(r["id"],r["mode"]) for r in runs})==500
groups={}
for mode in "ABCDE":
    block=[x for x in runs if x["mode"]==mode]
    assert set(x["id"] for x in block)==set(cases)
    hits={k:sum(x["correct"] for x in block if cases[x["id"]]["task"]==k)
          for k in ("profile","revision","expired","recent","constraint")}
    positives=[x for x in block if cases[x["id"]]["task"] in ("profile","revision")]
    groups[mode]=dict(hits=hits,correct=sum(hits.values()),ms=avg(block,"ms"),tokens=avg(block,"tokens"),
        recalled=sum(cases[x["id"]]["key"] in x["context"].get("长期记忆",{}) for x in positives))
chat=rows("chat")
assert len(chat)==100 and set(x["id"] for x in chat)==set(cases)
ex=rows("extraction")
assert len(ex)==20 and len(set(x["id"] for x in ex))==20
rec=rows("recommend")
assert len(rec)==40 and len({(x["sport"],x["query"],x["known"]) for x in rec})==40
result=dict(groups=groups,strict=sum(x["correct"] for x in ex),retained=sum(x["retained"] for x in ex),
    backend=dict(correct=sum(x["correct"] for x in chat),writes=sum(not x["clean"] for x in chat),
        by_task={k:sum(x["correct"] for x in chat if cases[x["id"]]["task"]==k) for k in hits},
        expired_leak=sum(cases[x["id"]]["value"] in x["answer"] for x in chat if x["id"].startswith("expired")),
        ms=avg(chat,"ms"),tokens=avg(chat,"tokens")),
    recommendations={str(k):sum(x["hit"] for x in rec if x["known"]==k) for k in (False,True)})
initial=rows("chat_initial")
unseen=rows("unseen")
assert len(initial)==100 and len(unseen)==12
result["initial"]=sum(x["correct"] for x in initial)
result["unseen"]=dict(context=sum(x["hit"] for x in unseen if x["note"]),
                        profile=sum(x["hit"] for x in unseen if not x["note"]))
text=json.dumps(result,ensure_ascii=False,indent=2)
(root/"summary.json").write_text(text+"\n","utf8")
print(text)
