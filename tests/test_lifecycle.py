from datetime import datetime, timedelta
import tempfile
import sqlite3
from pathlib import Path
import unittest

from shiyi.agent import Memory
from experiments.experiment4 import replay
from shiyi.lifecycle import POLICIES


class LifecycleTests(unittest.TestCase):
    def setUp(self):
        self.now = datetime(2026, 12, 31, 17)
        self.mem = Memory(":memory:", clock=lambda: self.now.timestamp())
        self.addCleanup(self.mem.db.close)

    def test_midnight(self):
        self.mem.temporal_input("A", "我今天心情不好。")
        self.mem.temporal_input("A", "我明天下午有考试")
        self.mem.temporal_input("A", "我明天上午要面试")
        self.assertEqual(self.mem.temporal_query("A","我明天有什么安排？")[0][1],
                         "下午考试、上午面试")
        self.mem.touch("A", self.mem.items("A"))
        self.now = datetime(2027, 1, 1)
        self.assertFalse(self.mem.temporal_query("A", "我今天心情怎么样？"))
        self.assertEqual(len(self.mem.temporal_query("A","我今天有什么安排？")), 1)
        self.now += timedelta(days=1)
        self.assertEqual(self.mem.items("A"), [])
        self.assertEqual(self.mem.db.execute("SELECT COUNT(*) FROM life").fetchone()[0], 0)

    def test_negation(self):
        self.mem.save("A", "饮料", "咖啡")
        for text in ("我不喜欢喝茶了", "我不喜欢喝咖啡了吗？", "我明天不去考试",
                     "我明天陪朋友去面试", "我今天心情不好，不要记住"):
            self.mem.temporal_input("A",text)
        self.assertEqual(self.mem.items("A"), [("饮料","咖啡")])
        self.mem.temporal_input("A","我已经不喜欢喝咖啡了。")
        self.assertFalse(self.mem.items("A"))

    def test_access_and_restore(self):
        for user in ("A","B"):
            self.mem.save(user,"运动","篮球")
        self.mem.touch("A",self.mem.items("A"))
        self.now += timedelta(days=95)
        self.assertTrue(self.mem.items("A"))
        self.assertFalse(self.mem.recall("B","我的运动"))
        self.assertTrue(self.mem.restore("B","运动"))
        self.assertTrue(self.mem.items("B"))
        self.mem.save("A","运动","网球")
        self.assertEqual(self.mem.status("A")[0][3],0)

    def test_legacy(self):
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp)/"old.db"
            db = sqlite3.connect(path)
            db.execute("CREATE TABLE facts(user TEXT,topic TEXT,value TEXT,PRIMARY KEY(user,topic))")
            db.execute("INSERT INTO facts VALUES ('A','学校','南大')")
            db.commit()
            db.close()
            for _ in range(2):
                m = Memory(path)
                self.assertEqual(m.items("A"), [("学校","南大")])
                m.db.close()

    def test_replay(self):
        rows = [replay(p) for p in POLICIES]
        def labels(group):
            return [(r["case"],r["day"],r["expected"]) for r in group]
        self.assertTrue(all(labels(r) == labels(rows[0]) for r in rows))
