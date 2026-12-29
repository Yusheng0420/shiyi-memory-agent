import json
import unittest
from datetime import datetime
from shiyi.agent import Memory
from shiyi.planner import process


class SemanticCalendarTests(unittest.TestCase):
    def setUp(self):
        self.now = datetime(2026,12,29,12)
        self.mem = Memory(":memory:",clock=lambda:self.now.timestamp())
        self.addCleanup(self.mem.db.close)

    def ask(self,text,events,auto=True,day="2026-12-30"):
        plan = dict(intent="schedule" if events else "query",date=day,part="下午",events=events)
        return process(self.mem,"A",text,auto,[],lambda *a,**k:(json.dumps(plan),12) if k.get("structured") else ("calendar",1),dict(keys=[]))

    def test_preview_and_expiry(self):
        self.ask("做木工",[dict(name="木工")],False)
        self.assertFalse(self.mem.items("A"))
        self.ask("做木工",[dict(name="木工")])
        self.assertFalse(self.mem.items("B"))
        self.now = datetime(2026,12,31)
        self.assertFalse(self.mem.items("A"))

    def test_multievent_and_point(self):
        self.ask("14:00-16:00看展，16:00-18:00排练",[dict(name="看展",start="14:00",end="16:00"),
                            dict(name="排练",start="16:00",end="18:00")])
        a = self.ask("16点去取件",[dict(name="取件",start="16:00")])
        self.assertRegex(a,"(排练和取件|取件和排练)时间有重叠")
        self.assertNotIn("看展和取件",a)
        self.assertEqual(len(self.mem.items("A")),3)

    def test_old_records(self):
        self.mem.save("A","日程2026-12-30","上午面试、下午考试")
        self.ask("14:00-15:00考试",[dict(name="考试",start="14:00",end="15:00")])
        self.assertEqual(dict(self.mem.items("A"))["日程2026-12-30"],"上午面试")
        self.assertIn("14:00",self.ask("明天下午有事吗",[]))

    def test_invalid_batch(self):
        with self.assertRaises(ValueError):
            self.ask("排练和24:00看展",[dict(name="排练"),dict(name="看展",start="24:00")])
        self.assertFalse(self.mem.items("A"))

    def test_no_invented_clock(self):
        self.ask("明天下午打网球",[dict(name="网球",start="14:00")])
        self.assertEqual(self.mem.items("A")[0][1],"下午网球")

    def test_sensitive(self):
        self.ask("保密，明天排练",[dict(name="排练")])
        self.assertFalse(self.mem.items("A"))
