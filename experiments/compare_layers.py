"""Render local paired transcripts and pre-defined checks without a model judge."""
import json
from pathlib import Path
from html import escape
from statistics import mean

base=Path(__file__).resolve().parents[1]/"bench"
old,new=[json.loads((base/f"layers_{name}.json").read_text("utf8")) for name in ("old","new")]
assert old.keys()==new.keys() and len(new)==5
html=["""<!doctype html><html lang="zh"><meta charset="utf-8"><meta name="viewport" content="width=device-width">
<title>拾忆 · 多轮对话对照实验</title>
<style>
body{margin:36px auto;padding:0 20px;max-width:1080px;font:16px/1.65 system-ui;background:#f5f7fb;color:#182941}
article,details{padding:18px 24px;background:white;border:1px solid #dae1ea;border-radius:14px;margin:14px 0}
summary{cursor:pointer;font-weight:650}section{display:grid;grid-template-columns:1fr 1fr;gap:20px}
pre{white-space:pre-wrap;overflow-wrap:anywhere;font:inherit}small,b{color:#176557}
h2{font-size:19px}div{min-width:0}p{margin:8px 0;color:#455b74}
@media(max-width:650px){section{display:block}body{padding:0 10px}}
</style><h1>拾忆 · 多轮对话对照实验</h1>
<p>Qwen3.5-4B · 固定日期 2026-12-29 · 两组均预置骑行偏好 · 每个场景独立建库</p>
<p>通过条件为最终回复命中预设文本检查项（忽略空格），且长期事实与预期一致、未新增其他活动记忆。撤销误记场景的第二轮由脚本注入并撤销，不计入耗时。耗时包含模型调用，未扣除本地排队时间。</p><section>"""]
for title,group in (("旧版",old),("三层记忆",new)):
    passed=sum(x["passed"] for x in group.values())
    hits=sum(sum(x["hits"]) for x in group.values())
    total=sum(len(x["hits"]) for x in group.values())
    avg=mean(r["ms"] for k,v in group.items() for i,r in enumerate(v["turns"]) if (k,i)!=("撤销误记",1))
    print(title,passed,hits,total,round(avg))
    html.append(f"<article><b>{title}</b><h2>{passed}/5 场景通过</h2>文本检查 {hits}/{total} · 平均每轮 {avg/1000:.2f} 秒</article>")
html.append("</section>")
for case in old:
    left,right=old[case],new[case]
    flags=" → ".join("通过" if r["passed"] else "未通过" for r in (left,right))
    html.append(f"<details><summary>{case}　{flags}</summary>")
    for i,(a,b) in enumerate(zip(left["turns"],right["turns"],strict=True),1):
        assert a["question"]==b["question"]
        html.append(f"<h2>{i} · {escape(a['question'])}</h2><section>")
        for title,r in (("旧版",a),("三层记忆",b)):
            t=r["trace"]
            w=t.get("working",{})
            info=" · ".join(str(x) for x in [w.get("goal"),w.get("date"),*w.get("slots",{}).values()] if x)
            html.append(f"<div><b>{title}</b>　{escape(t.get('intent',''))}　{r['ms']} ms<p>{escape(info)}</p><pre>{escape(r['answer'])}</pre></div>")
        html.append("</section>")
    html.append("</details>")
(base/"layers_comparison.html").write_text("".join(html)+"</html>","utf8")
