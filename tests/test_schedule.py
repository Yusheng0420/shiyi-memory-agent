import unittest
from datetime import datetime, timedelta
from shiyi.agent import Memory
from shiyi.schedule_check import check


class CalendarTests(unittest.TestCase):
    def setUp(self):
        self.now = datetime(2026,12,31,10)
        self.mem = Memory(":memory:",clock=lambda:self.now.timestamp())
        self.addCleanup(self.mem.db.close)
        self.mem.temporal_input("A","我明天下午有考试。")

    def ask(self, text, prior=None):
        history = [("", "", {"pending":prior.pending})] if prior else []
        return check(self.mem,"A",text,history)

    def test_query(self):
        for question in ["我明天下午有事吗？","明天下午我有空吗","我明天下午有安排吗","明天有啥事"]:
            self.assertIn("考试",self.ask(question).text)
        self.assertNotIn("考试",self.ask("我明天上午有事吗").text)
        self.assertFalse(check(self.mem,"B","我明天下午有事吗").hit)
        self.assertFalse(self.ask("我今天下午有事吗").hit)
        self.assertIn("考试",self.mem.temporal_query("A","我明天下午有事吗")[0][1])

    def test_plan(self):
        before = self.mem.items("A")
        for text in ["我明天下午打算去攀岩","明天下午我想去攀岩","我明天下午准备去攀岩。"]:
            reply = self.ask(text)
            self.assertTrue(all(w in reply.text for w in ["考试","攀岩","几点","可能"]))
        self.assertFalse(self.ask("我明天上午打算去攀岩").hit)
        self.assertEqual(before,self.mem.items("A"))

    def test_times(self):
        first = self.ask("我明天下午打算去攀岩")
        for text in ["考试两点到四点，攀岩三点到五点","14:00-16:00，15:30-17:00"]:
            self.assertIn("有重叠",self.ask(text,first).text)
        second = self.ask("考试是下午两点到四点",first)
        self.assertIn("攀岩",second.text)
        self.assertIn("没有重叠",self.ask("四点到六点",second).text)
        self.assertIn("起止",self.ask("考试两点，攀岩三点",first).text)

    def test_exact_and_vague(self):
        self.mem.temporal_input("A","我后天下午2点到4点有数学考试")
        self.assertIn("没有重叠",self.ask("我后天下午4点到6点打算去攀岩").text)
        self.mem.temporal_input("A","我今天有面试")
        self.assertIn("时间未定",self.ask("我今天上午有安排吗").text)

    def test_day_change(self):
        self.mem.temporal_input("A","我明天上午有面试")
        self.assertNotIn("面试",self.ask("我明天下午有事吗").text)
        self.now += timedelta(days=1)
        self.assertIn("考试",self.ask("今天下午有事吗").text)
        self.assertNotIn("考试",self.ask("明天下午有事吗").text)
        self.now += timedelta(days=1)
        self.assertFalse(self.mem.items("A"))

    def test_browser_sessions(self):
        from shiyi.webapp import dispatch
        from unittest.mock import patch
        self.mem.db.execute("CREATE TABLE web_turns(chat INTEGER,question TEXT,reply TEXT,trace TEXT,ts INTEGER)")
        def send(text,cid=0):
            return dispatch(self.mem,None,dict(op="send",id=cid,value=text,auto=True))
        import json
        def plan(*events):
            return json.dumps(dict(intent="schedule" if events else "query", date="2027-01-01",
                                   part="下午",events=list(events))),10
        a,b = dict(name="考试"),dict(name="攀岩")
        results=[plan(a),plan(b),plan(dict(a,start="14:00",end="16:00"),
                                     dict(b,start="15:00",end="17:00")),plan(),("calendar",1)]
        with patch("shiyi.interests.classify",return_value=[]), patch("shiyi.webapp.online",return_value=True),patch("shiyi.webapp.complete",side_effect=results):
            first=send("我明天下午有考试。")
            second=send("我明天下午打算去攀岩")
            self.assertNotEqual(first["id"],second["id"])
            self.assertIn("考试",second["turns"][-1][1])
            third=send("考试两点到四点，攀岩三点到五点",second["id"])
            self.assertIn("有重叠",third["turns"][-1][1])
            self.assertIn("考试",send("我明天下午有事吗？")["turns"][-1][1])
            self.assertIn("15:00-17:00攀岩",str(self.mem.items("demo")))
