import unittest
from unittest.mock import Mock
from shiyi.agent import Memory
from shiyi.reflection import reflect,evidence,consolidate
from shiyi.conversation import window


class ReflectionTests(unittest.TestCase):
    def setUp(self):
        self.now = 100000
        self.m = Memory(":memory:",clock=lambda:self.now)
        self.addCleanup(self.m.db.close)
        self.m.save_memories("a",[dict(subject="我",attribute="经历",type="experience",value=v)
                                  for v in ("徒步","爬山","攀岩")])
        self.answer = ('{"patterns":[{"topic":"户外运动","ids":[1,2,3]}]}',10)
        self.select = ('{"index":1}',3)
        self.model = Mock(side_effect=[self.answer,self.select,self.select])

    def test_cache_and_scope(self):
        hints,_ = reflect(self.m,"a","推荐",self.model)
        self.assertEqual(set(hints[0]["sources"]),{"爬山","徒步","攀岩"})
        self.assertEqual(hints,reflect(self.m,"a","再推荐",self.model)[0])
        self.assertEqual(self.model.call_count,3)
        self.assertFalse(reflect(self.m,"b","推荐",self.model)[0])

    def test_revocation(self):
        _,rev = reflect(self.m,"a","推荐",self.model)
        self.m.forget_memory("a",self.m.active_memories("a")[0]["id"])
        self.assertFalse(self.m.db.execute("SELECT * FROM reflections").fetchall())
        self.assertFalse(reflect(self.m,"a","推荐",self.model)[0])
        self.assertFalse(window(self.m,"a",[("q","a",dict(reflection_rev=rev))],"继续")[0])

    def test_sleep_and_no_write(self):
        reflect(self.m,"a","推荐",self.model,False)
        self.assertFalse(self.m.db.execute("SELECT * FROM reflections").fetchall())
        self.now += 100*86400
        self.assertFalse(reflect(self.m,"a","推荐",self.model)[0])

    def test_duplicate_and_negative(self):
        self.m.save("a","运动","爬山")
        self.assertEqual(len(evidence(self.m,"a")),3)
        self.m.save_memories("a",[dict(subject="我",attribute="兴趣",type="preference",value="爬山",polarity="负向")])
        self.assertFalse(reflect(self.m,"a","推荐",self.model)[0])
        self.model.assert_not_called()

    def test_hallucinated_ids(self):
        rows=evidence(self.m,"a")
        for ids in ("1,1,2","1,2,9","0,1,2"):
            raw = self.answer[0].replace("1,2,3",ids)
            self.assertFalse(consolidate(rows,Mock(return_value=(raw,1))))
