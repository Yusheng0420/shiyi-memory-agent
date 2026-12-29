"""Small post-debug wording check. Never read the real user database."""
import json
from shiyi.webapp import chat, USER
from experiments.benchmark import NOW, Memory, Encoder, OUT

QUESTIONS=[
    ("箱子上的识别码是青铜鹿","箱子上写了啥来着？","青铜鹿"),
    ("书友会的暗号是远山","进书友会要对哪个暗号？","远山"),
    ("我们把小车命名为白帆","小车取了个什么名？","白帆"),
    ("碰面地点定在文津桥","碰头位置你还有印象吗？","文津桥"),
    ("我负责的展位编号叫南风","说下我那展位的编号。","南风"),
    ("这次旅行的名字是穿云","我们给这趟旅行起的名字是什么？","穿云"),
    ("", "上次告诉过你，我在哪儿常住来着？","宜昌"),
    ("", "平常我更乐意喝哪一款？","酸梅汤"),
    ("", "你还记得我大学里读什么方向么？","园艺"),
    ("", "给我说说家里养的是哪种小动物。","龙猫"),
    ("", "有空的时候我最中意哪项体育活动？","击剑"),
    ("", "如果替我叫一杯平时爱喝的，你会点什么？","酸梅汤")]

if __name__=="__main__":
    enc=Encoder()
    with (OUT/"unseen.jsonl").open("w",encoding="utf8") as f:
        for note,q,target in QUESTIONS:
            m=Memory(":memory:",clock=lambda:NOW)
            try:
                m.save_many(USER,{"城市":"宜昌","饮料":"酸梅汤","专业":"园艺","宠物":"龙猫","运动":"击剑"})
                hist=[(note,"收到。",{}),("我先去接个电话。","好的。",{})] if note else []
                answer,t=chat(m,enc,q,True,hist)
                print(json.dumps(dict(note=note,q=q,target=target,answer=answer,hit=target in answer,
                                      intent=t.get("intent")),ensure_ascii=False),file=f,flush=True)
            finally:
                m.db.close()
