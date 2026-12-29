from shiyi.agent import Memory
import unittest
import uuid
from pathlib import Path


class TestMemory(unittest.TestCase):
    def setUp(self):
        self.path = Path(str(uuid.uuid4()) + ".sqlite3")
        self.store = Memory(self.path)
        self.store.save("A", "城市", "苏州")

    def tearDown(self):
        self.store.db.close()
        self.path.unlink()

    def restart(self):
        self.store.db.close()
        self.store = Memory(self.path)

    def test_restart(self):
        self.restart()
        self.assertEqual(self.store.recall("A", "我住在哪？"), [("城市", "苏州")])

    def test_update(self):
        self.store.save("A", "城市", "合肥")
        self.restart()
        self.assertEqual(self.store.items("A"), [("城市", "合肥")])

    def test_delete(self):
        self.assertEqual(self.store.forget("A", "城市"), 1)
        self.restart()
        self.assertEqual(self.store.items("A"), [])
        self.assertEqual(self.store.forget("A", "城市"), 0)

    def test_isolation(self):
        self.store.save("B", "城市", "南京")
        self.store.forget("A", "城市")
        self.assertEqual(self.store.items("B"), [("城市", "南京")])
        self.assertFalse(self.store.recall("A", "城市"))

    def test_missing(self):
        self.assertFalse(self.store.recall("A", "午饭吃什么？"))

    def test_limit(self):
        self.store.save("A", "专业", "数学")
        self.assertEqual(len(self.store.recall("A", "城市和专业", k=1)), 1)

    def test_empty(self):
        with self.assertRaises(ValueError):
            self.store.save("A", "", "X")

    def test_sqlite_settings(self):
        self.assertEqual(self.store.db.execute("PRAGMA journal_mode").fetchone()[0], "wal")
        self.assertEqual(self.store.db.execute("PRAGMA busy_timeout").fetchone()[0], 10000)
import json
from unittest.mock import Mock
from shiyi.agent import learn
from shiyi.extraction import extract, validate


class TestExtraction(unittest.TestCase):
    def test_private_or_unrelated_skips_inference(self):
        model = Mock()
        for text in ("我喜欢喝什么", "我朋友住在南京", "我不住在杭州了", "我打算搬到南京",
                     "我住在苏州，别保存", "我不住在杭州了，现在搬到北京了，不要记住"):
            with self.subTest(text=text):
                self.assertEqual(extract(text, model), {})
        model.assert_not_called()

    def test_untrusted_output(self):
        for bad in ("not JSON", "[]", '{"城市":1}', '{"城市":"北京"}', '{"未知":"苏州"}'):
            self.assertEqual(extract("我住在苏州", Mock(return_value=(bad, 0))), {})

    def test_grounding(self):
        self.assertEqual(validate("我是南京大学软件学院的大三学生",
                                  {"学校":"南京大学", "专业":"软件", "年级":"大三"}),
                         {"学校":"南京大学", "年级":"大三"})
        self.assertEqual(validate("我住在中山路123号", {"城市":"中山路123号"}), {})

    def test_nickname_fallback(self):
        # 模型对生僻名字可能返回空，明确的称呼意图应确定性提取。
        self.assertEqual(extract("以后叫我阿岚。", Mock(return_value=("{}", 0))),
                         {"昵称": "阿岚"})
        self.assertEqual(extract("请叫我小周", Mock(return_value=("{}", 0))),
                         {"昵称": "小周"})

    def test_correction_patterns(self):
        seen = {}
        def model(msgs, structured=False):
            seen["text"] = msgs[-1]["content"]
            return ('{"城市":"合肥"}', 0)
        self.assertEqual(extract("我不在苏州住了，搬去合肥了", model), {"城市": "合肥"})
        self.assertEqual(seen["text"], "我现在搬去合肥了")
        self.assertNotIn("苏州", seen["text"])
        # 只有否定、没有新城市时不应提取。
        self.assertEqual(extract("我不住在天津了。", Mock(return_value=("{}", 0))), {})

    def test_auto_update_and_failure(self):
        mem = Memory(":memory:")
        self.addCleanup(mem.db.close)
        mem.save("A", "城市", "杭州")
        mem.save("B", "城市", "南京")
        model = Mock(return_value=(json.dumps({"城市":"苏州"}), 0))
        learn(mem, "A", "我不住在杭州了，现在搬到苏州了。", model)
        self.assertNotIn("杭州", model.call_args.args[0][-1]["content"])
        self.assertEqual(mem.items("A"), [("城市", "苏州")])
        self.assertEqual(mem.items("B"), [("城市", "南京")])
        with self.assertRaises(OSError):
            learn(mem, "A", "我住在北京", Mock(side_effect=OSError()))
        self.assertEqual(mem.items("A"), [("城市", "苏州")])
from shiyi.retrieval import retrieve, fuse


class TestRouting(unittest.TestCase):
    def setUp(self):
        self.mem = Memory(":memory:")
        self.addCleanup(self.mem.db.close)
        self.mem.save("A", "运动", "乒乓球")
        self.mem.save("A", "学校", "复旦大学")
        self.mem.save("B", "城市", "北京")

    def test_skip(self):
        model = Mock()
        for question in ["我的室友喜欢什么运动？", "运动对健康的影响？"]:
            self.assertEqual(retrieve(self.mem, "A", question, model).facts, [])
        self.assertEqual(retrieve(self.mem, "A", "我喜欢什么运动？", model).facts,
                         [("运动", "乒乓球")])
        model.assert_not_called()

    def test_unknown_attributes(self):
        # 血型、星座、鞋码等未保存的属性不应触发检索，更不该误选已有字段。
        model = Mock()
        for question in ["我的血型是什么？", "我的星座是什么？", "我的鞋码是多少？"]:
            self.assertEqual(retrieve(self.mem, "A", question, model).facts, [])
        model.assert_not_called()

    def test_minimal_disclosure(self):
        model = Mock(return_value=('{"topics":["城市","运动","运动","未知"]}', 25))
        result = retrieve(self.mem, "A", "我周末可以玩什么？", model)
        self.assertEqual(result.facts, [("运动", "乒乓球")])
        for value in ["乒乓球", "复旦大学", "北京", "城市"]:
            self.assertNotIn(value, str(model.call_args))
        self.mem.forget("A", "运动")
        self.assertFalse(retrieve(self.mem, "A", "我周末可以玩什么？", model).facts)

    def test_fallback(self):
        for model in [Mock(side_effect=OSError()), Mock(return_value=("{}", 10))]:
            result = retrieve(self.mem, "A", "我的学校和专业？", model)
            self.assertTrue(result.fallback)
            self.assertEqual(result.facts, [("学校", "复旦大学")])

    def test_fusion(self):
        self.assertEqual(fuse(["甲","乙"], ["乙","丙"], 2), ["乙","甲"])
        self.assertEqual(fuse(["甲"], ["乙","乙"], 1), ["甲"])
        self.assertFalse(fuse(["甲"], [], 0))
import json
from unittest.mock import Mock
from shiyi.agent import Memory, learn_full
from shiyi.extraction import extract_memories


class TestMemories(unittest.TestCase):
    def test_third_party_preference(self):
        model = Mock(return_value=(json.dumps({"memories": [
            {"subject": "张三", "attribute": "运动偏好", "polarity": "正向", "value": "攀岩", "type": "preference"},
            {"subject": "张三", "attribute": "饮食偏好", "polarity": "负向", "value": "吃辣", "type": "preference"}]}), 0))
        got = extract_memories("张三喜欢攀岩，不喜欢吃辣", model)
        self.assertEqual([(m["subject"], m["attribute"], m["polarity"], m["value"])
                          for m in got],
                         [("张三", "运动偏好", "正向", "攀岩"),
                          ("张三", "饮食偏好", "负向", "吃辣")])

    def test_experience_with_another(self):
        model = Mock(return_value=(json.dumps({"memories": [
            {"subject": "我和张三", "attribute": "经历", "polarity": "", "value": "去爬山", "type": "experience"}]}), 0))
        got = extract_memories("我和张三去爬山了", model)
        self.assertEqual(got[0]["subject"], "我和张三")
        self.assertEqual(got[0]["value"], "去爬山")

    def test_plan_intent(self):
        model = Mock(return_value=(json.dumps({"memories": [
            {"subject": "我", "attribute": "计划", "polarity": "", "value": "去攀岩", "type": "plan"}]}), 0))
        got = extract_memories("我打算明天去攀岩", model)
        self.assertEqual(got, [{"subject": "我", "attribute": "计划", "polarity": None,
                                "value": "去攀岩", "type": "plan"}])

    def test_grounding_rejects_fabrication(self):
        model = Mock(return_value=(json.dumps({"memories": [
            {"subject": "张三", "attribute": "运动偏好", "polarity": "正向", "value": "篮球", "type": "preference"}]}), 0))
        self.assertEqual(extract_memories("张三喜欢攀岩", model), [])

    def test_sensitive_or_question_skips(self):
        model = Mock()
        for text in ("我喜欢喝什么", "我住在苏州，别保存", "我的密码是123456"):
            self.assertEqual(extract_memories(text, model), [])
        model.assert_not_called()

    def test_save_recall_and_soft_invalidate(self):
        mem = Memory(":memory:")
        self.addCleanup(mem.db.close)
        mem.save_memories("A", [{"subject": "张三", "attribute": "运动偏好",
                                 "polarity": "正向", "value": "攀岩", "type": "preference"}])
        hits = mem.recall_memories("A", "张三喜欢什么运动？")
        self.assertEqual([(h["subject"], h["value"]) for h in hits], [("张三", "攀岩")])
        # 改口后旧值软失效，仍保留历史。
        mem.save_memories("A", [{"subject": "张三", "attribute": "运动偏好",
                                 "polarity": "正向", "value": "游泳", "type": "preference"}])
        self.assertEqual([(a["subject"], a["value"]) for a in mem.active_memories("A")],
                         [("张三", "游泳")])
        self.assertEqual(mem.db.execute("SELECT COUNT(*) FROM memories WHERE user='A'").fetchone()[0], 2)

    def test_learn_full_writes_facts_and_memories(self):
        mem = Memory(":memory:")
        self.addCleanup(mem.db.close)
        model = Mock(return_value=(json.dumps({"memories": [
            {"subject": "张三", "attribute": "运动偏好", "polarity": "正向", "value": "攀岩", "type": "preference"}]}), 0))
        updates, memories = learn_full(mem, "A", "张三喜欢攀岩", model)
        self.assertEqual(updates, {})
        self.assertEqual([m["value"] for m in memories], ["攀岩"])
        self.assertEqual(mem.active_memories("A")[0]["value"], "攀岩")

    def test_type_half_life(self):
        from shiyi import config
        mem = Memory(":memory:", clock=lambda: 0.0)
        self.addCleanup(mem.db.close)
        mem.save_memories("A", [{"subject": "我", "attribute": "计划",
                                 "polarity": None, "value": "去攀岩", "type": "plan"}])
        self.assertAlmostEqual(mem.memories_status("A")[0]["score"], 1.0)
        self.assertEqual(len(mem.active_memories("A")), 1)
        # 计划半衰期 7 天，30 天后应休眠。
        mem.clock = lambda: 30 * 86400
        self.assertLess(mem.memories_status("A")[0]["score"], config.SLEEP_THRESHOLD)
        self.assertEqual(mem.active_memories("A"), [])
        # 恢复后重新激活。
        mem.restore_memory("A", mem.memories_status("A")[0]["id"])
        self.assertEqual(len(mem.active_memories("A")), 1)
