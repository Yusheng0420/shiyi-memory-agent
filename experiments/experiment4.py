"""Experiment 4. Replay independent profiles on a simulated local calendar."""
import json
from datetime import datetime, timedelta
from pathlib import Path

from shiyi.agent import Memory
from shiyi.lifecycle import POLICIES

START = datetime(2026, 3, 6, 12)

# Each scenario defines ground truth independently of the retention score.
# A fact can change off-screen without the user announcing it to the assistant.
SCENARIOS = [
    # group, initial input, subsequent uses (days), probe days, first invalid day
    ("稳定资料", "学校=南京大学", [], [1, 31, 90, 180, 365], None),
    ("稳定资料", "专业=软件工程", [], [3, 40, 80, 200], None),
    ("临时状态", "我今天心情不好", [], [0, 1, 2, 7, 35], 1),
    ("临时状态", "我明天下午有考试", [1], [0, 1, 2, 10, 35], 2),
    ("临时状态", "我后天上午要面试", [1, 2], [1, 2, 3, 6, 32], 3),
    ("少用偏好", "运动=跑步", [], [15, 50, 80, 100, 150], 75),
    ("少用偏好", "饮料=拿铁", [], [5, 40, 65, 90, 160], 80),
    ("常用且保持", "运动=羽毛球", [3, 7, 12, 20], [30, 80, 120, 165, 210], None),
    ("常用且保持", "饮料=红茶", [2, 8, 10, 15], [20, 60, 85, 105, 150], None),
    ("常用后改变", "饮料=咖啡", [1, 4, 9, 14], [20, 55, 80, 105, 160], 50),
    ("常用后改变", "运动=篮球", [5, 10, 15, 20], [30, 60, 90, 135, 175], 85),
]


def replay(policy):
    now = [START]
    db = Memory(":memory:", clock=lambda: now[0].timestamp(), policy=policy)
    rows = []
    for i, (group, text, uses, probes, invalid) in enumerate(SCENARIOS):
        user = str(i)
        now[0] = START
        if "=" in text:
            db.save(user, *text.split("="))
        else:
            if not db.temporal_input(user, text):
                raise ValueError(text)
        key, value = db.items(user)[0]
        for day in sorted(set(uses + probes)):
            now[0] = START + timedelta(days=day)
            if day in uses:
                db.touch(user, db.items(user))
            if day in probes:
                # Inspection does not count as a user's access.
                expected = invalid is None or day < invalid
                active = dict(db.items(user)).get(key) == value
                rows.append(dict(group=group, case=i, day=day, expected=expected, active=active))
    db.db.close()
    return rows


def summary(rows):
    stale = sum(r["active"] and not r["expected"] for r in rows)
    missed = sum(not r["active"] and r["expected"] for r in rows)
    return dict(n=len(rows), correct=len(rows)-stale-missed, stale=stale, missed=missed)


def chart(results):
    labels = ["永久保留", "固定 30 天", "按类型衰减", "类型与频率加权"]
    out = ['<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 760 318" width="760" height="318">',
           '<rect width="760" height="318" rx="10" fill="#f7f9fb"/>',
           '<g font-family="Microsoft YaHei, sans-serif" fill="#192f40" font-size="15">',
           '<text x="24" y="35" font-size="19" font-weight="bold">实验四　54 次检查中的两类错误</text>',
           '<text x="477" y="35" fill="#ad451c">■ 过时仍保留</text>',
           '<text x="616" y="35" fill="#14667a">■ 有效却休眠</text>']
    for i, (label, result) in enumerate(zip(labels, results.values())):
        y = 69 + 55*i
        out.append(f'<text x="24" y="{y+17}">{label}</text>')
        x = 155
        for key, color in [("stale","#ad451c"),("missed","#14667a")]:
            n = result["summary"][key]
            if n:
                out.append(f'<rect x="{x}" y="{y}" width="{18*n}" height="25" fill="{color}"/>')
                out.append(f'<text x="{x+9*n}" y="{y+18}" text-anchor="middle" fill="white">{n}</text>')
                x += n*18
        out.append(f'<text x="{x+10}" y="{y+17}">共 {54-result["summary"]["correct"]} 次</text>')
    out.append('<text x="24" y="296" fill="#546478">合成时间线 · 每次检查只读取状态，不增加使用次数。条形越短，错误越少。</text></g></svg>')
    Path("bench/experiment4.svg").write_text("\n".join(out), encoding="utf8")


def run():
    results = {}
    for policy in POLICIES:
        rows = replay(policy)
        groups = {g: summary([r for r in rows if r["group"] == g])
                  for g in dict.fromkeys(r["group"] for r in rows)}
        results[policy] = dict(summary=summary(rows), groups=groups, rows=rows)
        print(policy, summary(rows), [v["correct"] for v in groups.values()])
    chart(results)
    print("active labels", sum(r["expected"] for r in rows))
    Path("bench/experiment4_results.json").write_text(json.dumps(results, ensure_ascii=False, indent=2),
                                                 encoding="utf8")


if __name__ == "__main__":
    run()
