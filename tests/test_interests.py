import unittest
from datetime import datetime
from shiyi.agent import Memory
from shiyi.interests import record,ranking


class InterestTests(unittest.TestCase):
    def setUp(self):
        self.now = datetime(2026,12,29,12).timestamp()
        self.m = Memory(":memory:",clock=lambda:self.now)
        self.addCleanup(self.m.db.close)
        self.m.save_memories("a",[dict(type="experience",subject="我",attribute="活动经历",value="网球")])

    def log(self,date,rating=0,kind="done"):
        record(self.m,"a","网球",dict(keys=[]),[dict(activity="网球",kind=kind,date=date,rating=rating)])
        return ranking(self.m,"a")[0]

    def test_days(self):
        r=self.log("2026-12-28")
        self.assertEqual(self.log("2026-12-28"),r)
        self.assertGreater(self.log("2026-12-29")["score"],r["score"])
        self.assertEqual(self.log("2026-12-29")["recent_days"],2)
        self.assertFalse(ranking(self.m,"b"))

    def test_decay(self):
        self.assertEqual(self.log("2026-12-29")["score"],22)
        self.now+=30*86400
        self.assertEqual(ranking(self.m,"a")[0]["score"],11)

    def test_opinion_and_forget(self):
        self.assertGreater(self.log("2026-12-28",1)["score"],22)
        self.assertEqual(self.log("2026-12-29",-2,"opinion")["score"],0)
        self.m.forget_memory("a",self.m.active_memories("a")[0]["id"])
        self.assertFalse(ranking(self.m,"a"))

    def test_plan(self):
        key="日程2026-12-30·打网球"
        self.m.save("a",key,"下午打网球")
        record(self.m,"a","打网球",dict(keys=[key],events=[dict(name="打网球",date="2026-12-30",saved=True)]),
               [dict(activity="网球",kind="plan",rating=0)])
        r=ranking(self.m,"a")[0]
        self.assertEqual((r["recent_days"],r["score"]),(0,12))
        self.m.forget("a",key)
        self.assertFalse(ranking(self.m,"a"))
