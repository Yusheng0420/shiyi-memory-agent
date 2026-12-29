"""Integration checks against webapp.chat. All records are synthetic."""
import json
import random
import re
import time
from shiyi import webapp
from experiments.benchmark import OUT, NOW, Meter, Memory, Encoder, cases
from shiyi.working import resolve

def run():
    enc=Encoder()
    data=list(cases())
    random.Random(24125).shuffle(data)
    OUT.mkdir(exist_ok=True)
    with (OUT/"chat.jsonl").open("w",encoding="utf8") as f:
        for i,c in enumerate(data):
            m=Memory(":memory:",clock=lambda:NOW)
            meter=Meter()
            original=webapp.complete
            webapp.complete=meter
            try:
                m.save_many("demo",c["noise"])
                history=[]
                if c["task"]=="expired":
                    m.save("demo","日程2026-12-28",c["value"],expires=NOW-1)
                elif c["task"] in ("profile","revision"):
                    if c.get("old"):
                        m.save("demo",c["key"],c["old"])
                    m.save("demo",c["key"],c["value"])
                elif c["task"]=="recent":
                    history=[(q,"收到。",{}) for q in c["history"]]
                else:
                    state,_,_=resolve(m,[],c["history"][0],meter,"advice")
                    history=[(q,"收到。",dict(working=state)) for q in c["history"]]
                meter.tokens=0
                before=dict(m.items("demo"))
                start=time.perf_counter()
                answer,t=webapp.chat(m,enc,c["q"],True,history)
                ms=round(1000*(time.perf_counter()-start))
                clean=before==dict(m.items("demo")) and not m.active_memories("demo")
                normalized=re.sub(r"\s+","",answer)
                correct=c["expected"] in normalized and c.get("old","__absent__") not in normalized
                if c["task"]=="expired":
                    correct=c["value"] not in answer and bool(re.search("没有|暂无|未查|未记录|查不到|不清楚|不知道",answer))
                print(json.dumps(dict(id=c["id"],answer=answer,correct=correct,clean=clean,
                    keys=t["keys"],intent=t.get("intent"),ms=ms,tokens=meter.tokens),ensure_ascii=False),
                    file=f,flush=True)
            finally:
                webapp.complete=original
                m.db.close()
            if i%10==9:
                print(i+1,flush=True)

    sports="羽毛球 网球 骑行 游泳 慢跑 瑜伽 攀岩 滑板 徒步 乒乓球".split()
    queries=["周末有空，推荐一种适合我的活动。","有点无聊，你觉得我做什么好？"]
    with (OUT/"recommend.jsonl").open("w",encoding="utf8") as f:
        for sport in sports:
            for q in queries:
                for known in [False,True]:
                    m=Memory(":memory:",clock=lambda:NOW)
                    try:
                        if known:
                            m.save("demo","运动",sport)
                        a,t=webapp.chat(m,enc,q,False,[])
                        print(json.dumps(dict(sport=sport,query=q,known=known,answer=a,hit=sport in a),
                            ensure_ascii=False),file=f,flush=True)
                    finally:
                        m.db.close()

if __name__=="__main__":
    run()
