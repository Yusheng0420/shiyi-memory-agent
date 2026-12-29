import unittest
from unittest.mock import Mock
from shiyi.agent import Memory
from pathlib import Path
import importlib.util

ready = (Path(__file__).resolve().parents[1] / "models/bge/model.onnx").exists() and all(
    importlib.util.find_spec(name) for name in ("numpy", "onnxruntime", "tokenizers"))


@unittest.skipUnless(ready, "Run setup_vectors.ps1 first")
class TestVectors(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        from shiyi.vectors import Encoder
        cls.encoder = Encoder()

    def setUp(self):
        from shiyi.vectors import VectorIndex
        self.mem = Memory(":memory:")
        self.addCleanup(self.mem.db.close)
        self.index = VectorIndex(self.mem, self.encoder)
        self.mem.save("A","运动","羽毛球")
        self.mem.save("B","运动","爬山")
        self.index.prepare("A")
        self.index.prepare("B")

    def cached(self, user):
        return self.mem.db.execute("SELECT data FROM embeddings WHERE user=?", (user,)).fetchone()

    def test_vectors(self):
        import numpy as np
        v = self.encoder.encode(["羽毛球", "我喜欢喝柠檬茶"])
        self.assertEqual(v.shape, (2,512))
        self.assertTrue(np.allclose(np.linalg.norm(v, axis=1), 1))

    def test_update_and_forget(self):
        old, other = self.cached("A"), self.cached("B")
        self.assertTrue(old and other)
        self.mem.save("A","运动","游泳")
        self.assertIsNone(self.cached("A"))
        self.index.prepare("A")
        self.assertTrue(self.cached("A"))
        self.assertNotEqual(old, self.cached("A"))
        self.mem.forget("A","运动")
        self.assertIsNone(self.cached("A"))
        self.assertEqual(self.index.rank("A","我爱做什么？"), [])
        self.assertEqual(other,self.cached("B"))

    def test_no_reencoding(self):
        self.index.encoder = Mock()
        self.index.prepare("A")
        self.index.encoder.encode.assert_not_called()

    def test_guard(self):
        from shiyi.vectors import cascade
        self.index.encoder = Mock()
        model = Mock()
        result = cascade(self.index, "A", "我朋友喜欢什么运动？", model)
        self.assertFalse(result.facts)
        model.assert_not_called()
        self.index.encoder.encode.assert_not_called()

    def test_auto_change(self):
        from shiyi.agent import learn
        learn(self.mem,"A","我喜欢打网球",Mock(return_value=('{"运动":"网球"}',1)))
        self.assertIsNone(self.cached("A"))
        self.assertEqual(self.mem.items("A"), [("运动","网球")])

    def test_sleep_and_expiry(self):
        from shiyi.lifecycle import DAY
        now = self.mem.clock()
        self.mem.clock = lambda: now + 100*DAY
        self.assertTrue(self.cached("A"))
        self.assertEqual(self.index.rank("A", "我爱做什么？"), [])
        self.mem.restore("A", "运动")
        self.assertEqual(self.index.rank("A","我爱做什么？")[0][0],"运动")
        self.mem.save("C","心情","很好",expires=self.mem.clock()+60)
        self.index.prepare("C")
        self.assertTrue(self.cached("C"))
        self.mem.clock = lambda: now + 100*DAY + 60
        self.assertEqual(self.index.rank("C","我今天心情如何？"), [])
        self.assertIsNone(self.cached("C"))
