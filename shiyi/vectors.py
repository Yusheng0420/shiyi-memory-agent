"""Local BGE cosine search. Each user's vectors live beside the source facts."""
import numpy as np
import onnxruntime as ort
from tokenizers import Tokenizer

from shiyi import config
from shiyi.retrieval import DESCRIPTIONS, needs_profile, needs_memories, select_memories, dedupe_memories

MODEL = config.VECTOR_DIR
VERSION = "bge-zh-small-75c43b0-int8-v1"


class Encoder:
    def __init__(self, root=MODEL):
        self.tokenizer = Tokenizer.from_file(str(root / "tokenizer.json"))
        self.tokenizer.enable_truncation(max_length=512)
        self.tokenizer.enable_padding()
        options = ort.SessionOptions()
        options.intra_op_num_threads = 2
        self.session = ort.InferenceSession(str(root / "model.onnx"), options,
                                            providers=["CPUExecutionProvider"])

    def encode(self, texts):
        batch = self.tokenizer.encode_batch(texts)
        fields = {"input_ids": "ids", "attention_mask": "attention_mask",
                  "token_type_ids": "type_ids"}
        feed = {arg.name: np.array([getattr(x, fields[arg.name]) for x in batch], dtype=np.int64)
                for arg in self.session.get_inputs()}
        vectors = self.session.run(None, feed)[0][:, 0, :]
        return vectors / np.maximum(np.linalg.norm(vectors, axis=1, keepdims=True), 1e-12)


class VectorIndex:
    def __init__(self, memory, encoder):
        self.memory = memory
        self.encoder = encoder
        db = memory.db
        db.execute("""CREATE TABLE IF NOT EXISTS embeddings (
            user TEXT, topic TEXT, version TEXT, data BLOB, PRIMARY KEY(user, topic))""")
        for event, row in (("INSERT", "NEW"), ("DELETE", "OLD"), ("UPDATE", "OLD")):
            db.execute(f"""CREATE TRIGGER IF NOT EXISTS invalidate_{event}
                AFTER {event} ON facts BEGIN
                DELETE FROM embeddings WHERE user={row}.user AND topic={row}.topic;
                END""")
        db.execute("""CREATE TABLE IF NOT EXISTS memory_embeddings (
            user TEXT, memory_id INTEGER, version TEXT, data BLOB,
            PRIMARY KEY(user, memory_id))""")
        db.execute("""CREATE TRIGGER IF NOT EXISTS invalidate_memory_delete
            AFTER DELETE ON memories BEGIN
            DELETE FROM memory_embeddings WHERE user=OLD.user AND memory_id=OLD.id;
            END""")
        db.execute("""CREATE TRIGGER IF NOT EXISTS invalidate_memory_update
            AFTER UPDATE OF value ON memories BEGIN
            DELETE FROM memory_embeddings WHERE user=OLD.user AND memory_id=OLD.id;
            END""")

    def prepare(self, user):
        db = self.memory.db
        pending = db.execute("""SELECT f.topic, f.value FROM facts f
            LEFT JOIN embeddings e ON f.user=e.user AND f.topic=e.topic AND e.version=?
            WHERE f.user=? AND e.data IS NULL ORDER BY f.topic""", (VERSION, user)).fetchall()
        active = set(self.memory.items(user))
        pending = [pair for pair in pending if pair in active]
        for i in range(0, len(pending), 32):
            batch = pending[i:i+32]
            texts = [f"我的{key}（{DESCRIPTIONS.get(key, key)}）是{val}" for key, val in batch]
            vectors = self.encoder.encode(texts)
            with db:
                for (key, val), v in zip(batch, vectors):
                    db.execute("""INSERT OR REPLACE INTO embeddings
                        SELECT user, topic, ?, ? FROM facts WHERE user=? AND topic=? AND value=?""",
                               (VERSION, v.astype("<f4").tobytes(), user, key, val))

    def rank(self, user, question):
        self.prepare(user)
        rows = self.memory.db.execute("""SELECT e.topic, e.data FROM embeddings e
            JOIN facts f USING(user,topic) WHERE e.user=? AND e.version=? ORDER BY e.topic""",
                                      (user, VERSION)).fetchall()
        active = dict(self.memory.items(user))
        rows = [(key, data) for key, data in rows if key in active]
        if not rows:
            return []
        q = self.encoder.encode(["为这个句子生成表示以用于检索相关文章：" + question])[0]
        scores = [(key, float(np.frombuffer(data, dtype="<f4") @ q)) for key, data in rows]
        return sorted(scores, key=lambda x: -x[1])

    def _memory_text(self, r):
        verb = "不喜欢" if r["polarity"] == "负向" else "喜欢" if r["polarity"] == "正向" else "是"
        return f"{r['subject']}{verb}{r['value']}（{r['attribute']}）"

    def prepare_memories(self, user):
        db = self.memory.db
        active = self.memory.active_memories(user)
        pending = [r for r in active if not db.execute(
            "SELECT 1 FROM memory_embeddings WHERE user=? AND memory_id=? AND version=?",
            (user, r["id"], VERSION)).fetchone()]
        for i in range(0, len(pending), 32):
            batch = pending[i:i+32]
            vectors = self.encoder.encode([self._memory_text(r) for r in batch])
            with db:
                for r, v in zip(batch, vectors):
                    db.execute("INSERT OR REPLACE INTO memory_embeddings VALUES(?,?,?,?)",
                               (user, r["id"], VERSION, v.astype("<f4").tobytes()))

    def rank_memories(self, user, question):
        self.prepare_memories(user)
        active = {r["id"]: r for r in self.memory.active_memories(user)}
        rows = self.memory.db.execute(
            "SELECT memory_id, data FROM memory_embeddings WHERE user=? AND version=? ORDER BY memory_id",
            (user, VERSION)).fetchall()
        rows = [(mid, data) for mid, data in rows if mid in active]
        if not rows:
            return []
        q = self.encoder.encode(["为这个句子生成表示以用于检索相关文章：" + question])[0]
        scores = [(active[mid], float(np.frombuffer(data, dtype="<f4") @ q))
                  for mid, data in rows]
        return sorted(scores, key=lambda x: -x[1])

def select(ranking, cutoff=config.VECTOR_CUTOFF, gap=config.VECTOR_GAP):
    """Keep close neighbours, never force a hit for low scores."""
    if not ranking:
        return []
    return [key for key, score in ranking[:3] if score >= max(cutoff, ranking[0][1] - gap)]


def cascade(index, user, question, model, *, search=""):
    """Use the existing LLM route for ambiguous and multi-topic queries."""
    from shiyi.retrieval import Retrieval, retrieve, multi_topic
    memory = index.memory
    want_profile = needs_profile(question)
    entity_mems = memory.recall_memories(user, question)
    if not want_profile and not entity_mems and not search:
        return Retrieval([], [], [])
    lexical = memory.recall(user, question)
    result = None
    if want_profile and not multi_topic(question) and not lexical:
        scores = index.rank(user, question)
        keys = select(scores)
        if len(keys) == 1:
            current = dict(memory.items(user))
            if keys[0] in current:
                result = Retrieval([(keys[0], current[keys[0]])], [], [],
                                   vector_scores=scores[:3])
    if result is None:
        result = retrieve(memory, user, question, model)
    # 有推荐/关系意图，或已命中命名实体时，再做语义召回与融合。
    if search or needs_memories(question) or entity_mems:
        result.memories = dedupe_memories((result.memories or []) + entity_mems)
        mem_scores = index.rank_memories(user, search or question)
        if mem_scores:
            result.vector_scores = (result.vector_scores or []) + [
                (r["subject"] + ":" + r["value"], round(s, 3)) for r, s in mem_scores[:3]]
        picked = select_memories(mem_scores, config.VECTOR_CUTOFF, config.VECTOR_GAP)
        result.memories = dedupe_memories((result.memories or []) + picked)
    return result
