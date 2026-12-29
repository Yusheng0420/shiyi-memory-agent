import importlib.util
import unittest
from unittest.mock import Mock, patch
from shiyi.agent import Memory
from shiyi.conversation import MAX_TURNS, constraints, build_messages, respond, window, versions
from shiyi.retrieval import Retrieval


class DialogueTests(unittest.TestCase):
    def setUp(self):
        self.m = Memory(":memory:")
        self.addCleanup(self.m.db.close)
        self.m.save("demo","运动","羽毛球")
        self.previous = [("我喜欢打羽毛球","已记住",dict(keys=["运动"],
            versions=versions(self.m,"demo",["运动"])))]
        self.llm = Mock(return_value=("回复", 99))

    def test_two_sources(self):
        reply, meta, facts = respond(self.m,"demo","那只有15分钟呢",self.previous,
                                    Retrieval([],[],[]),self.llm)
        messages = self.llm.call_args.args[0]
        self.assertEqual([x["role"] for x in messages],["system","user","assistant","user"])
        self.assertIn("羽毛球", messages[-1]["content"])
        self.assertEqual(meta["context"],1)
        self.assertEqual(meta["inherited"],["运动"])
        self.assertEqual(facts,[("运动","羽毛球")])

    def test_replacement(self):
        self.m.save("demo","运动","游泳")
        recent, facts = window(self.m,"demo",self.previous,"那改成室内呢")
        self.assertFalse(recent)
        self.assertEqual(facts,[("运动","游泳")])
        self.m.forget("demo","运动")
        self.assertEqual(window(self.m,"demo",self.previous,"那改成室内呢"),([],[]))

    def test_cold(self):
        self.m.db.execute("UPDATE life SET last_used=0")
        self.assertEqual(window(self.m,"demo",self.previous,"继续"),([],[]))

    def test_topic_change(self):
        self.assertEqual(window(self.m,"demo",self.previous,"换个话题，介绍太阳系"),([],[]))
        self.assertEqual(window(self.m,"demo",[],"接着说"),([],[]))

    def test_bounded(self):
        recent, _ = window(self.m,"demo",[(str(i),"a",{}) for i in range(12)],"继续")
        self.assertEqual(len(recent), MAX_TURNS)
        messages, kept = build_messages([("长"*3000,"长"*3000,{}),("近","答",{})], [], "继续", len)
        self.assertEqual(len(kept),1)
        self.assertEqual(messages[1]["content"],"近")

    def test_conditions(self):
        past = [("室内30分钟，预算50元","建议花100元",{})]
        self.assertEqual(constraints(past,"改成15分钟"),{"时长":"15分钟","场地":"室内","预算":"50元"})
        self.assertEqual(constraints(past,"讲讲诗歌"),{})

    @unittest.skipUnless(all(importlib.util.find_spec(name) for name in ("numpy", "onnxruntime", "tokenizers")),
                         "requires vector dependencies")
    def test_chat_scope(self):
        try:
            from shiyi import webapp
        except ImportError:
            self.skipTest("requires vector dependencies")
        self.m.db.execute("CREATE TABLE web_turns(chat INTEGER,question TEXT,reply TEXT,trace TEXT,ts INTEGER)")
        def send(cid, q):
            return webapp.dispatch(self.m,None,dict(op="send",id=cid,value=q,auto=False))
        with patch.object(webapp,"online",return_value=True), patch.object(webapp,"complete",self.llm):
            first = send(0,"代号蓝桉")
            second = send(0,"代号夜莺")
            self.assertNotIn("蓝桉",str(self.llm.call_args))
            send(first["id"],"刚才的代号？")
            self.assertIn("蓝桉",str(self.llm.call_args))
            self.assertNotIn("夜莺",str(self.llm.call_args))
            self.assertNotEqual(first["id"],second["id"])
