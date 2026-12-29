"""Paired local inference on identical retrieved contexts, no user data."""
import json
import re
from pathlib import Path
from time import perf_counter
from statistics import mean
from shiyi.agent import Memory, complete
from shiyi.conversation import respond
from shiyi.vectors import Encoder, VectorIndex, cascade
from shiyi import config

cases = [
 ("爬山 攀岩 徒步","周末只有半天，给我推荐一件适合我的事。","户外|登山|山地|徒步|爬山|攀岩"),
 ("水彩 素描 油画","我想报个兴趣班，你建议选什么方向？","绘画|画画|画班|美术|水彩|素描|油画"),
 ("吉他 钢琴 小提琴","结合我的经历，我适合参加哪一类社团？","音乐|乐器|乐团|乐队|吉他|钢琴|小提琴"),
 ("面包 曲奇 蛋糕","我想给自己添一件实用的工具，推荐什么？","烘焙|烤箱|打蛋器|烘烤|蛋糕|曲奇|面包"),
 ("羽毛球 网球 乒乓球","给我推荐一个适合长期坚持的爱好。","球类|网球|羽毛球|乒乓球|壁球"),
 ("观星 拍摄星轨 观察月食","你觉得哪个主题的展览可能吸引我？","天文|星空|宇宙|星轨|观星|月食"),
 ("爬山 攀岩 徒步","我今天只想宅在家里，不想做户外活动，推荐什么？",""),
 ("爬山 攀岩 徒步","给同事推荐一项活动，他平时没说过喜欢什么。",""),
 ("爬山 攀岩 徒步","中国的首都是哪里？",""),
 ("爬山 攀岩","你觉得我适合什么活动？",""),
 ("爬山 爬山 爬山","我可能喜欢哪类运动？",""),
 ("爬山 编程 陶艺","推荐一项适合我的活动。",""),
]

def run():
    encoder = Encoder()
    data = []
    for i,(values,q,pattern) in enumerate(cases):
        mem = Memory(":memory:")
        try:
            mem.save_memories("demo",[dict(subject="我",attribute="经历",value=v,type="experience")
                                      for v in values.split()])
            trace = cascade(VectorIndex(mem,encoder),"demo",q,complete)
            row = dict(values=values,question=q,pattern=pattern)
            for on in (bool(i%2),not bool(i%2)):
                start = perf_counter()
                ans,meta,_ = respond(mem,"demo",q,[],trace,complete,reflection=on)
                assert not meta["reflection_error"]
                row["on" if on else "off"] = dict(answer=ans,ms=round((perf_counter()-start)*1000),
                    hints=meta["reflections"],hit=bool(re.search(pattern,ans)) if pattern else None)
            data.append(row)
            print(i,row["off"]["hit"],row["on"]["hit"],row["on"]["hints"],flush=True)
        finally:
            mem.db.close()
    summary = {k:dict(hits=sum(bool(r[k]["hit"]) for r in data),mean_ms=round(mean(r[k]["ms"] for r in data)),
                      negative_injections=sum(bool(r[k]["hints"]) for r in data if not r["pattern"])) for k in ("off","on")}
    print(summary)
    (Path("bench")/"reflection_results.json").write_text(json.dumps(
        dict(model=config.MODEL_ALIAS,summary=summary,cases=data),ensure_ascii=False,indent=2),"utf8")

if __name__=="__main__":
    run()
