"""Run with 'old' or 'new' in separate processes to isolate imports."""
import json, re, sys, time
from datetime import datetime
from pathlib import Path

root = Path(__file__).resolve().parents[1]
version = sys.argv[1]
assert version in ("old","new")
if version=="old":
    from experiments.context_v1.webapp import Memory, USER, chat
    from experiments.context_v1.conversation import versions
else:
    from shiyi.webapp import Memory, USER, chat
    from shiyi.conversation import versions
from shiyi.vectors import Encoder

cases = {
 "累积条件":["下周一我没事，你说我干点什么活动呢","我想出门活动","不想太累","最好两个人","一共只有50元","我们只有40分钟","离家近一些","把刚才的所有要求列出来，再给一个具体方案"],
 "改口": ["下周一推荐个户外活动，两个人，预算100元","临时下雨，还是待在室内吧","预算降到30元，其他不变","总结最后确定的条件并给一个方案"],
 "话题切换":["给我推荐一个双人户外活动，预算50元","解释一下什么是光合作用"],
 "撤销误记":["下周一我没事，你说我干点什么活动呢","我想出门运动","继续刚才的安排，我说的是哪天？"],
 "明确登记":["下周一有什么好玩的","那就下周一下午三点去打网球，帮我记下"],
}
checks = {
 "累积条件":[r'下周一|1月4|01-04',r'户外|室外|露天',r'轻松|低强度|不累|轻度|不太累|不想太累',r'两人|双人|2人|两个人',r'50',r'40',r'附近|离家近|家门口|周边|就近'],
 "改口":[r'下周一|1月4|01-04',r'室内|家里|在家',r'双人|两人|2人|两个人',r'30'],
 "话题切换":[r'光能|太阳能|阳光|光照'],
 "撤销误记":[r'下周一|1月4|01-04'],
 "明确登记":[r'15:00|下午三点']
}
encoder=Encoder(root/"models"/"bge")
results={}
for case,questions in cases.items():
    m=Memory(":memory:",clock=lambda:datetime(2026,12,29,21).timestamp())
    m.save(USER,"运动","骑行")
    history=[]
    rows=[]
    for i,q in enumerate(questions):
        start=time.perf_counter()
        if case=="撤销误记" and i==1:
            key="日程2026-12-30·运动"
            m.save(USER,key,"运动")
            a="记下了，明天的安排是运动。"
            t=dict(keys=[key],versions=versions(m,USER,[key]),intent="schedule",action="核对日程")
            m.forget(USER,key)
        else:
            a,t=chat(m,encoder,q,True,history)
            t.setdefault("versions",versions(m,USER,t["keys"]))
        history.append((q,a,t))
        rows.append(dict(question=q,answer=a,ms=round(1000*(time.perf_counter()-start)),trace=t))
    normalized=re.sub(r"\s+","",a)
    hits=[bool(re.search(p,normalized)) for p in checks[case]]
    facts=dict(m.items(USER))
    expected={"运动":"骑行"}
    if case=="明确登记":
        expected["日程2027-01-04·打网球"]="15:00打网球"
    clean=facts==expected and not m.active_memories(USER)
    if case=="话题切换":
        hits.append(not re.search("骑行|预算|双人|休闲活动|户外活动",normalized))
    results[case]=dict(turns=rows,hits=hits,clean=clean,facts=facts,passed=all(hits) and clean)
    print(case,hits,clean,a[:85],flush=True)
    (root/"bench"/f"layers_{version}.json").write_text(json.dumps(results,ensure_ascii=False,indent=2),"utf8")
    m.db.close()
