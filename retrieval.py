"""Query routing and rank fusion for a small, per-user SQLite profile."""
import json
import re
from dataclasses import dataclass

# Manual fields outside the schema are only reachable by lexical matching.
DESCRIPTIONS = {
    "学校": "就读的大学", "学院": "校内院系", "专业": "所学学科",
    "年级": "在读阶段", "城市": "常住地", "昵称": "称呼",
    "运动": "体育爱好、健身或休闲活动", "饮料": "喝的东西",
    "宠物": "饲养的动物", "编程语言": "写程序常用的语言",
}
PROMPT = """你负责选取回答问题必需的个人资料字段。只输出 {"topics":[]}，数组按相关程度排列，最多3个。
只选给定的字段名。用户问一般知识、别人的资料或字段不足时返回空数组，不猜答案。
例如：我该给家里的小动物买什么粮？选宠物。请介绍动物分类，选空数组。
给我推荐一项业余爱好，选运动。问我学的学科，选专业。"""


@dataclass
class Retrieval:
    facts: list
    lexical: list
    semantic: list
    tokens: int = 0
    fallback: bool = False
    vector_scores: list | None = None
    memories: list | None = None


def fuse(lexical, semantic, k):
    # Explicit mentions get a small preference. A single route cannot vote twice.
    votes = {}
    for weight, topics in [(1.2, lexical), (1.0, semantic)]:
        for rank, name in enumerate(dict.fromkeys(topics), start=1):
            votes[name] = votes.get(name, 0) + weight / (2 + rank)
    return sorted(votes, key=votes.get, reverse=True)[:max(0, k)]


def needs_profile(question):
    if re.search(r"我(?:的)?(?:朋友|同学|同事|同桌|家人|室友|老师|对象|爸|妈|哥|姐|弟|妹)|他|她|别人", question):
        return False
    if re.search(r"余额|银行卡|身份证|密码|生日|薪水|工资|手机号|电话号码|证件|邮箱|"
                 r"血型|星座|鞋码|属相|生肖|身高|体重", question):
        return False
    return "我" in question or bool(re.search(r"^(?:请)?(?:推荐|适合|平时|喜欢|常用|读的|在哪所|大几|住在哪|叫什么|学什么)", question))


def needs_memories(question):
    """涉及他人、关系、经历、计划或推荐/回忆意图时，可能需要实体记忆。"""
    if re.search(r"朋友|同学|同事|室友|邻居|家人|对象|老师|老板|领导|爸|妈|哥|姐|弟|妹|"
                 r"他|她|别人|我们|他俩|送|请客|礼物|约会|一起|上次|之前|曾经|去过|"
                 r"去哪|玩什么|吃什么|喜欢|爱好|攀岩|爬山", question):
        return True
    if re.search(r"推荐|建议|适合|空闲|不知道做什么|有什么(?:好)?(?:做|玩|活动)|安排|周末", question):
        return True
    return False


def select_memories(ranking, cutoff, gap):
    if not ranking:
        return []
    top = ranking[0][1]
    return [r for r, score in ranking[:3] if score >= max(cutoff, top - gap)]


def dedupe_memories(records):
    seen, out = set(), []
    for r in records:
        if r["id"] not in seen:
            seen.add(r["id"])
            out.append(r)
    return out


def multi_topic(question):
    return re.search(r"[，,、；;]|以及|还有|同时|和|与|并且|分别", question)


def retrieve(memory, user, question, model, k=3, *, gated=True):
    want_profile = not gated or needs_profile(question)
    # recall_memories 自身按实体/意图门控，无需在此再拦。
    mems = memory.recall_memories(user, question, k)
    if gated and not want_profile:
        return Retrieval([], [], [], memories=mems)
    k = max(0, min(k, 3))
    lexical = [name for name, _ in memory.recall(user, question, k)]
    allowed = {t: DESCRIPTIONS[t] for t, _ in memory.items(user) if t in DESCRIPTIONS}
    semantic, tokens, fallback = [], 0, False
    # Preserve unambiguous lexical hits. More than one clause may add a new topic.
    multiple = multi_topic(question)
    route = (not lexical or multiple) if gated else "我" in question
    if k and allowed and route:
        try:
            raw, tokens = model([
                {"role": "system", "content": PROMPT},
                {"role": "user", "content": json.dumps(
                    {"可用字段": allowed, "问题": question}, ensure_ascii=False)}
            ], structured={"type": "object", "properties": {
                "topics": {"type": "array", "items": {"type": "string", "enum": list(allowed)},
                           "maxItems": k}}, "required": ["topics"], "additionalProperties": False})
            obj = json.loads(raw)
            if not isinstance(obj, dict) or not isinstance(obj.get("topics"), list):
                raise ValueError("expected a topics array")
            for topic in obj["topics"]:
                if isinstance(topic, str) and topic in allowed and topic not in semantic:
                    semantic.append(topic)
                if len(semantic) == k:
                    break
        except (OSError, ValueError, TypeError, KeyError, IndexError):
            fallback = True
    order = fuse(lexical, semantic, k)
    current = dict(memory.items(user))
    facts = [(key, current[key]) for key in order if key in current]
    return Retrieval(facts, lexical, semantic, tokens, fallback, memories=mems)
