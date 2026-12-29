import json
import unittest
from datetime import datetime
from unittest.mock import Mock
from shiyi.agent import Memory
from shiyi.conversation import window,versions,respond
from shiyi.retrieval import Retrieval
from shiyi.working import resolve
from shiyi.planner import process


def answer(**kwargs):
    return json.dumps(kwargs,ensure_ascii=False),20


class LayerTests(unittest.TestCase):
    def setUp(self):
        self.m=Memory(":memory:",clock=lambda:datetime(2026,12,29).timestamp())
        self.addCleanup(self.m.db.close)
        self.base=dict(kind="advice",goal="活动",date="2027-01-04",slots={"人数":"两人","预算":"80元"})
        self.history=[("下周一两人80元","可骑行",dict(working=self.base,mode="new"))]

    def test_stale_turn(self):
        self.m.save("demo","误记","运动")
        self.history.append(("出门","运动",dict(versions=versions(self.m,"demo",["误记"]))))
        self.m.forget("demo","误记")
        self.assertEqual(window(self.m,"demo",self.history,"继续",semantic=True)[0],self.history[:1])

    def test_patch(self):
        model=Mock(return_value=answer(mode="continue",kind="advice",set={"预算":"30元","距离":"十公里"},
                                      remove={"人数":"不限人数"}))
        result,_,_=resolve(self.m,self.history,"最多30元",model,"chat")
        self.assertEqual(result["slots"],{"人数":"两人","预算":"30元"})
        self.assertEqual(self.base["slots"]["预算"],"80元")
        self.assertEqual(result["date"],"2027-01-04")

    def test_cancel(self):
        model=Mock(return_value=answer(mode="continue",kind="advice",remove={"预算":"预算不限"}))
        result,_,_=resolve(self.m,self.history,"现在预算不限",model,"chat")
        self.assertEqual(result["slots"],{"人数":"两人"})

    def test_change_topic(self):
        model=Mock(side_effect=[answer(intent="advice"),answer(mode="new",kind="general",goal="解释潮汐"),
                                answer(intent="chat")])
        report={"keys":[]}
        process(self.m,"demo","解释潮汐",True,self.history,model,report)
        self.assertEqual(report["working"]["slots"],{})
        self.assertNotIn("advice",report)
        self.assertNotIn("80元",str(model.call_args))

    def test_state_outlives_history(self):
        history=[("补充","收到",{"working":self.base})]*15
        recent,_=window(self.m,"demo",history,"再短些",semantic=True)
        self.assertEqual(len(recent),12)
        model=Mock(return_value=answer(mode="continue",kind="advice",set={"时长":"20分钟"}))
        state,_,_=resolve(self.m,recent,"20分钟",model,"advice")
        self.assertEqual(state["slots"]["预算"],"80元")
        self.assertEqual(state["slots"]["时长"],"20分钟")

    def test_separate_sessions(self):
        model=Mock(return_value=answer(mode="continue",kind="general",goal="闲聊"))
        state,_,_=resolve(self.m,[],"你好",model,"chat")
        self.assertEqual(state["slots"],{})
        self.assertFalse(state["date"])


    def test_summary_uses_confirmed_values(self):
        state=dict(goal="选活动",kind="advice",slots={},date="2027-01-04")
        mock=Mock(side_effect=[("不限",3),("有效条件：单人。\n推荐去公园散步。",9)])
        a,trace,_=respond(self.m,"demo","哪里好玩",[],Retrieval([],[],[]),mock,
                          advice=state,session=dict(working=state),reflection=False)
        self.assertNotIn("单人",a)
        self.assertIn("2027-01-04",a)

    def test_history_offsets(self):
        self.m.save("demo","误记","运动")
        self.history.append(("去运动","已记录",dict(keys=["误记"],versions=versions(self.m,"demo",["误记"]))))
        self.m.forget("demo","误记")
        model=Mock(return_value=("记得",10))
        _,trace,_=respond(self.m,"demo","继续",self.history,Retrieval([],[],[]),model,
                         session=dict(working=self.base),reflection=False)
        self.assertEqual(trace["context_offsets"],[2])
        self.assertNotIn("已记录",str(model.call_args))
