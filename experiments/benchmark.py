"""Paired component benchmark; no access to chat files or real user data."""
import json, random, re, time
from pathlib import Path
from datetime import datetime
from urllib.request import Request, urlopen
from shiyi import config
from shiyi.agent import Memory
from shiyi.vectors import Encoder,VectorIndex,select
from shiyi.working import resolve
from shiyi.planner import process

OUT = Path(__file__).resolve().parents[1]/"bench"
NOW=datetime(2026,12,29,12).timestamp()
MODES="ABCDE"
SYSTEM="根据提供的信息回答本人问题。只输出一个具体值，原样保留单位，不解释。缺少依据只输出未知。工作记忆比旧对话优先。"

def cases():
    topics=[
        ("城市","我现在定居在哪座城市？","泉州 洛阳 珠海 宁波".split(),"我住在{}。"),
        ("饮料","我平常偏爱哪种饮料？","桂花茶 青柠水 豆浆 红茶".split(),"我喜欢喝{}。"),
        ("运动","我喜欢什么运动？","壁球 桨板 滑雪 棒球".split(),"我喜欢的运动是{}。"),
        ("宠物","我养的宠物是什么？","鹦鹉 柯基 仓鼠 金鱼".split(),"我养的宠物是{}。"),
        ("专业","我读的专业是什么？","考古学 统计学 建筑学 法学".split(),"我的专业是{}。")]
    for i in range(20):
        key,q,vs,t=topics[i%5]
        value=vs[i//5]
        data={k:vals[(i//5+j)%4] for j,(k,_,vals,_) in enumerate(topics) if k!=key}
        base=dict(key=key,value=value,q=q,noise=data,statement=t.format(value))
        for task in ("profile","revision","expired","recent","constraint"):
            r=dict(base,id=f"{task}-{i:02}",task=task,expected=value,history=[])
            if task=="revision":
                r["old"]=vs[(i//5+1)%4]
            if task=="expired":
                r.update(key="日程",value=f"讲座{i+10}号",q="我今天有哪项日程？",expected="未知")
            if task=="recent":
                r.update(key="",q="刚才说的集合代号是什么？",expected=f"松果{i+31}",
                         history=[f"本次集合代号是松果{i+31}。","我还要带水。"])
            if task=="constraint":
                field,unit,pre,ask=[
                    ("预算","元","我们下次活动预算总共","活动的预算上限是多少？"),
                    ("时长","分钟","这次活动只能安排","活动的时长限制是多少？"),
                    ("人数","人","这次出去一共","这次参加的一共有多少人？"),
                    ("距离","公里","这趟步行距离最多","这次步行距离上限是多少？")][i%4]
                x=str(2+i//4 if i%4>=2 else 25+i*3)+unit
                r.update(key="",q=ask,expected=x,field=field,history=[pre+x+"，帮忙推荐个活动。",
                    "出发地在地铁口。","不要安排购物。","附近最好有树荫。","有地方坐更好。"])
            yield r

class Meter:
    def __init__(self):
        self.tokens=0
    def __call__(self,messages,structured=False,*,max_tokens=32):
        data=dict(model=config.MODEL_ALIAS,messages=messages,temperature=0,seed=42,max_tokens=max_tokens,
                  chat_template_kwargs=dict(enable_thinking=False))
        if structured:
            data["response_format"]=dict(type="json_object")
        req=Request(config.LLM_URL+"/v1/chat/completions",json.dumps(data).encode(),{"Content-Type":"application/json"})
        with urlopen(req,timeout=90) as response:
            out=json.load(response)
        self.tokens+=out["usage"]["total_tokens"]
        return out["choices"][0]["message"]["content"].strip(),out["usage"]["prompt_tokens"]

def trial(c,mode,encoder):
    model=Meter()
    mem=Memory(":memory:",clock=lambda:NOW,policy="adaptive" if mode in "DE" else "keep")
    try:
        mem.save_many("demo",c["noise"])
        key=c["key"]
        if key and c["task"]!="recent":
            if "old" in c:
                mem.save("demo",key,c["old"])
            mem.save("demo",key,c["value"],expires=NOW-1 if c["task"]=="expired" else None)
        start=time.perf_counter()
        info={}
        if mode!="A" and c["history"]:
            info["最近两轮"]=c["history"][-2:]
        if mode in "CDE":
            ranked=VectorIndex(mem,encoder).rank("demo",c["q"])
            facts=dict(mem.items("demo"))
            info["长期记忆"]={k:facts[k] for k in select(ranked)}
        if mode=="E" and c["task"]=="constraint":
            state,_,_=resolve(mem,[],c["history"][0],model,"advice")
            info["工作记忆"]=state
        reply,_=model([dict(role="system",content=SYSTEM),
                       dict(role="user",content=json.dumps(info,ensure_ascii=False)+"\n"+c["q"])])
        ms=round((time.perf_counter()-start)*1000)
        answer=re.sub(r"\s+","",reply).strip("。！.!")
        return dict(id=c["id"],mode=mode,context=info,answer=reply,correct=answer==c["expected"],
                    tokens=model.tokens,ms=ms)
    finally:
        mem.db.close()

def extraction(c):
    mem=Memory(":memory:",clock=lambda:NOW)
    model=Meter()
    try:
        meta={"keys":[]}
        process(mem,"demo",c["statement"],True,[],model,meta)
        found=dict(mem.items("demo"))
        records=[{k:r[k] for k in ("subject","attribute","value","type","polarity")} for r in mem.active_memories("demo")]
        strict=found=={c["key"]:c["value"]}
        retained=strict or any(r["subject"]=="我" and r["value"]==c["value"] and r["polarity"]!="负向" for r in records)
        return dict(id=c["id"],found=found,records=records,correct=strict,retained=retained,tokens=model.tokens)
    finally:
        mem.db.close()

def run():
    OUT.mkdir(exist_ok=True)
    data=list(cases())
    (OUT/"cases.json").write_text(json.dumps(data,ensure_ascii=False,indent=2),"utf8")
    encoder=Encoder()
    rng=random.Random(24125)
    rng.shuffle(data)
    Meter()([dict(role="user",content="回答好")])
    with (OUT/"runs.jsonl").open("w",encoding="utf8") as f:
        for i,c in enumerate(data):
            for mode in rng.sample(MODES,5):
                print(json.dumps(trial(c,mode,encoder),ensure_ascii=False),file=f,flush=True)
            if i%10==9:
                print(i+1,flush=True)
    with (OUT/"extraction.jsonl").open("w",encoding="utf8") as f:
        for c in data:
            if c["task"]=="profile":
                print(json.dumps(extraction(c),ensure_ascii=False),file=f,flush=True)

if __name__=="__main__":
    run()
