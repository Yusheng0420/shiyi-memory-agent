"""Live-model smoke test. No access to the user's database."""
from shiyi.agent import Memory
from shiyi.vectors import Encoder
from shiyi import webapp

def exercise():
    mem = Memory(":memory:")
    encoder = Encoder()
    mem.db.execute("CREATE TABLE web_turns(chat INTEGER,question TEXT,reply TEXT,trace TEXT,ts INTEGER)")
    def send(text,cid=0):
        result = webapp.dispatch(mem,encoder,dict(op="send",id=cid,value=text,auto=True))
        _,answer,trace,_ = result["turns"][-1]
        print(text,answer,trace.get("intent"),trace["ms"],flush=True)
        return answer,result["id"]
    try:
        send("我明天下午有考试。")
        a,cid = send("我明天下午去爬山")
        b,_ = send("考试是2-4点，爬山是5-6点",cid)
        c,dinner = send("我明天下午五点钟出门吃饭")
        d,_ = send("那改成六点半吃饭吧",dinner)
        e,_ = send("我明天下午有事吗")
        send("小林喜欢陶艺，不喜欢咖啡。")
        f,_ = send("给小林送什么生日礼物好？")
        assert all(x in a for x in ("考试","爬山","几点"))
        assert all(x in b for x in ("14:00","16:00","17:00","18:00","没有重叠"))
        assert "爬山" in c and "吃饭" in c and "有重叠" in c
        assert "18:30" in d
        assert "考试" in e and "爬山" in e and "吃饭" not in e
        assert "陶" in f
    finally:
        mem.db.close()

if __name__=="__main__":
    exercise()
