"""Retention policy for a local single-process assistant."""
import re
import time
from shiyi.schedule_check import FACT, parse, check, matches_slot
from datetime import datetime, timedelta
from shiyi import config

DAY = 86400
HALF_LIFE = {"运动": 45, "饮料": 30, "编程语言": 90, "年级": 180}
# 实体/关系记忆按类型衰减：计划与目标较短，偏好与经历中等，事实长期。
MEMORY_HALF_LIFE = {"plan": 7, "goal": 14, "social": 30, "experience": 45,
                    "preference": 45, "fact": 180}
POLICIES = ("keep", "fixed", "decay", "adaptive")


def _decay(key, half_life, age_days, uses, policy):
    if policy == "keep":
        return 1.0
    if policy == "fixed":
        return float(age_days < 30)
    if key not in half_life:
        return 1.0
    boost = 1 + min(uses, 4) / 4 if policy == "adaptive" else 1
    return 2 ** (-max(0, age_days) / (half_life[key] * boost))


def retention(topic, age_days, uses, policy):
    return _decay(topic, HALF_LIFE, age_days, uses, policy)


def memory_retention(mtype, age_days, uses, policy):
    return _decay(mtype, MEMORY_HALF_LIFE, age_days, uses, policy)


def dated_topic(now, offset):
    date = datetime.fromtimestamp(now).date() + timedelta(days=offset)
    return f"日程{date.isoformat()}", datetime.combine(date + timedelta(days=1),
                                                       datetime.min.time()).timestamp()


class Lifecycle:
    def setup(self, clock=time.time, policy="adaptive"):
        if policy not in POLICIES:
            raise ValueError(policy)
        self.clock, self.policy = clock, policy
        with self.db:
            self.db.execute("""CREATE TABLE IF NOT EXISTS life(
                user TEXT, topic TEXT, written REAL, last_used REAL, uses INTEGER,
                expires REAL, PRIMARY KEY(user,topic))""")
            self.db.execute("""CREATE TRIGGER IF NOT EXISTS remove_life AFTER DELETE ON facts
                BEGIN DELETE FROM life WHERE user=OLD.user AND topic=OLD.topic; END""")
            now = self.clock()
            self.db.execute("""INSERT OR IGNORE INTO life
                SELECT user, topic, ?, ?, 0, NULL FROM facts""", (now, now))

    def save(self, user, topic, value, *, expires=None):
        self.save_many(user, {topic: value}, expires=expires)

    def save_many(self, user, updates, *, expires=None):
        now = self.clock()
        with self.db:
            for topic, value in updates.items():
                if not all(x.strip() for x in (user, topic, value)):
                    raise ValueError("用户、主题和内容都不能为空")
                self.db.execute("INSERT OR REPLACE INTO facts VALUES(?,?,?)", (user, topic, value))
                self.db.execute("INSERT OR REPLACE INTO life VALUES(?,?,?,?,0,?)",
                                (user, topic, now, now, expires))

    def purge(self, user):
        if self.policy not in ("decay", "adaptive"):
            return 0
        with self.db:
            return self.db.execute("""DELETE FROM facts WHERE user=? AND topic IN
                (SELECT topic FROM life WHERE user=? AND expires<=?)""",
                                   (user, user, self.clock())).rowcount

    def status(self, user):
        self.purge(user)
        now = self.clock()
        rows = self.db.execute("""SELECT f.topic,f.value,l.written,l.last_used,l.uses,l.expires
            FROM facts f JOIN life l USING(user,topic) WHERE f.user=? ORDER BY f.rowid DESC""",
                               (user,)).fetchall()
        return [(key, val, retention(key, (now-(written if self.policy == "fixed" else last))/DAY, uses, self.policy), uses, expiry)
                for key, val, written, last, uses, expiry in rows]

    def items(self, user):
        return [(key, val) for key, val, score, _, _ in self.status(user)
                if score > config.SLEEP_THRESHOLD]

    def touch(self, user, facts):
        # Count only the same version of a fact still present after a successful reply.
        self.purge(user)
        with self.db:
            for key, value in set(facts):
                self.db.execute("""UPDATE life SET last_used=?,uses=uses+1
                    WHERE user=? AND topic=? AND EXISTS
                    (SELECT 1 FROM facts WHERE user=? AND topic=? AND value=?)""",
                                (self.clock(), user, key, user, key, value))

    def restore(self, user, topic):
        self.purge(user)
        with self.db:
            return self.db.execute("UPDATE life SET last_used=? WHERE user=? AND topic=?",
                                   (self.clock(), user, topic)).rowcount

    def temporal_input(self, user, text):
        text = text.strip().rstrip("。！")
        if re.search(r"不记|别记|不要|别存|别保存|保密|假设|如果|可能|请勿|密码|电话|身份证|\d{6,}", text):
            return None
        day, part, body = parse(text)
        match = FACT.fullmatch(body) if day and not re.search("[？?]",text) else None
        if match and not re.search(r"不|没|取消|推迟|朋友|同学|同事|室友|他|她|帮|陪|打算|也许|别|勿|假如|想", text):
            clock, event = match.groups()
            key, end = dated_topic(self.clock(), ("今天","明天","后天").index(day))
            entry = part + clock + event
            old = dict(self.items(user)).get(key, "")
            parts = old.split("、") if old else []
            if entry not in parts:
                parts.append(entry)
            self.save(user, key, "、".join(parts), expires=end)
            return f"已记下：{day}{entry}。当天结束后失效。"
        mood = re.fullmatch(r"我今天心情(很好|不错|不好|一般|很差|很糟|很开心)", text)
        if mood:
            self.save(user, "心情", mood[1], expires=dated_topic(self.clock(), 0)[1])
            return "已保存今天的心情，今天结束后失效"
        neg = re.fullmatch(r"我(?:已经|现在)?不(?:再)?喜欢(喝|打)?([一-龥A-Za-z]{1,16}?)了", text)
        if neg:
            keys = {"喝": ["饮料"], "打": ["运动"], None: ["饮料", "运动"]}[neg[1]]
            matches = [k for k,v,*_ in self.status(user) if k in keys and v == neg[2]]
            if len(matches) == 1:
                self.forget(user, matches[0])
                return "已撤销旧偏好：" + matches[0]
            return "未找到唯一匹配的旧偏好，未改动"
        return None

    def temporal_query(self, user, question):
        result = check(self,user,question)
        if result is not None:
            if not result.hit:
                return []
            day,part,_ = parse(question)
            value = dict(self.items(user)).get(result.key,"")
            return [(result.key, "、".join(e for e in value.split("、") if matches_slot(e,part) is not False))]
        return self.mood_query(user,question)

    def mood_query(self, user, question):
        if not re.fullmatch(r"(?:我|我的)?(今天|明天|后天)?(?:我|我的)?(?:的)?"
                            r"(?:心情怎么样|心情如何)[？?。]?", question):
            return None
        if "明天" in question or "后天" in question:
            return []
        return [(k,v) for k,v in self.items(user) if k == "心情"]
