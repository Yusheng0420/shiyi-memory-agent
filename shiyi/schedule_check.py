"""Calendar-first lookup and tentative plan checks. No model or writes here."""
import re
from dataclasses import dataclass

SLOTS = {"早上":(5,12),"上午":(5,12),"中午":(11,14),"下午":(12,18),
         "傍晚":(17,20),"晚上":(18,24),"凌晨":(0,5)}
PART = "|".join(SLOTS)
DAYS = ("今天","明天","后天")
CLOCK = r"(?:[01]?\d|2[0-3]|二十[一二三]?|十[一二]?|[一二两三四五六七八九])(?:[:：][0-5]\d|点(?:半|[0-5]?\d分?)?)"
RANGE = rf"(?:{PART})?{CLOCK}(?:到|至|[-~—～])(?:{PART})?{CLOCK}"
HEAD = re.compile(rf"^(?:请问|帮我查一下|帮我看看|提醒我一下)?(?:我(?:的)?)?(今天|明天|后天|今晚|明早|明晚)?(?:我(?:的)?)?({PART})?(?:我)?(.*)$")
ASK = re.compile(r"(?:还|都|到底|是不是)?(?:有(?:没有)?(?:什么|哪些|啥)?(?:事情|事儿|事|安排|活动|日程|任务|计划|空闲|空|时间|考试|面试|会议|课)|"
                 r"忙不忙|忙|空不空|空闲|空着|要做什么|要干什么|要干嘛|要忙什么|要考什么|"
                 r"(?:的)?(?:日程|安排|计划)(?:是什么|有哪些|是啥|如何)?|什么安排)(?:吗|么|呢|啊|呀|吧|嘛)?")
PLAN = re.compile(rf"((?:{RANGE}|{CLOCK})?)(?:打算|准备|计划|想要|想|考虑|能不能|可以|要|决定|安排|约了|拟|去)(?:去)?(.{{1,36}})")
FACT = re.compile(rf"((?:{RANGE}|{CLOCK})?)(?:有|要|去)?(?:一场|一个|个|场)?([一-龥a-zA-Z0-9]{{0,16}}(?:考试|开会|答辩|面试|上课|交作业))")


def parse(text):
    clean = re.sub(r"\s+", "", text).strip("。！？?!，,")
    day, part, body = HEAD.fullmatch(clean).groups()
    if day in ("今晚","明晚","明早"):
        part = "早上" if day == "明早" else "晚上"
        day = "今天" if day == "今晚" else "明天"
    return day, part or "", body.lstrip("，,")


def minutes(raw, slot):
    pref = re.match(PART, raw)
    if pref:
        slot = pref[0]
        raw = raw[len(slot):]
    hour, minute = re.split("[点:：]", raw)
    if hour.isdigit():
        h = int(hour)
    else:
        nums = "零一二三四五六七八九"
        hour = hour.replace("两","二")
        if "十" in hour:
            a,b = hour.split("十")
            h = (nums.index(a) if a else 1)*10 + (nums.index(b) if b else 0)
        else:
            h = nums.index(hour)
    if slot in ("下午","晚上","傍晚","中午") and 0 < h < 12 and not (slot=="中午" and h>=10):
        h += 12
    if slot=="凌晨" and h==12:
        h=0
    return h*60 + (30 if minute=="半" else int(minute.rstrip("分") or 0))


def span(text, slot=""):
    match = re.search(RANGE, text)
    if not match:
        return None
    a,b = re.split("到|至|[-~—～]", match[0])
    pref = re.match(PART, a)
    slot = pref[0] if pref else slot
    start,end = minutes(a,slot),minutes(b,slot)
    if not slot and start < 12*60 and "点" in a:
        return None
    return (start,end) if start < end else None


def matches_slot(entry, part):
    if not part:
        return True
    known = re.match(PART,entry)
    lo,hi = SLOTS[part]
    interval = span(entry)
    if interval:
        return interval[0] < hi*60 and interval[1] > lo*60
    if known:
        a,b = SLOTS[known[0]]
        return a < hi and b > lo
    point = re.match(CLOCK,entry)
    if point and (":" in point[0] or "：" in point[0] or minutes(point[0],"")>=720):
        return lo*60 <= minutes(point[0],"") < hi*60
    return None


@dataclass
class CalendarReply:
    text: str
    key: str
    action: str
    hit: bool
    pending: dict | None = None


def compare(a,b):
    if a[0] < b[1] and b[0] < a[1]:
        return "两个时间段有重叠。要不要把新计划换个时间？"
    return "这两个时间段没有重叠，记得留出路上的时间。"


def check(mem,user,text,history=()):
    from shiyi.lifecycle import dated_topic
    day, part, body = parse(text)
    explicit_day = bool(day)
    if FACT.fullmatch(body) and not re.search(r"[？?]",text) and not PLAN.fullmatch(body):
        return None
    now = mem.clock()
    previous = history[-1][2].get("pending") if history else None
    if previous and (not day or dated_topic(now,DAYS.index(day))[0]==previous["key"]) and not re.search("取消|如果|可能|朋友|同学|室友|不是|别人",text):
        key = previous["key"]
        stored = dict(mem.items(user)).get(key,"")
        if previous["entry"] in stored.split("、"):
            old,new = previous["old"],previous["new"]
            a,b = previous.get("a"),previous.get("b")
            ranges = list(re.finditer(RANGE,text))
            changed = False
            for piece in re.split("[，,。；;]",text):
                value = span(piece,previous["part"])
                if not value:
                    continue
                if old in piece and new not in piece:
                    a,changed = value,True
                elif new in piece and old not in piece:
                    b,changed = value,True
            if not changed and old not in text and new not in text:
                if len(ranges)==2:
                    a,b = (span(m[0],previous["part"]) for m in ranges)
                    changed = True
                elif len(ranges)==1 and bool(a)!=bool(b):
                    value = span(text,previous["part"])
                    a,b,changed = a or value,b or value,True
            if changed and a and b:
                return CalendarReply(compare(a,b)+" 我没有改动日程。",key,"核对时间",True)
            if changed or (re.search(CLOCK,text) and (old in text or new in text)):
                missing = new if a else old if b else f"{old}和{new}各自"
                return CalendarReply(f"还需要确认{missing}的起止时间，才能判断是否冲突。",key,
                                     "核对时间",True,dict(previous,a=a,b=b))
    if not day and not part and not ASK.fullmatch(body):
        return None
    day = day or "今天"
    key,_ = dated_topic(now,DAYS.index(day))
    events = [e for e in dict(mem.items(user)).get(key,"").split("、") if e]
    same = [e for e in events if matches_slot(e,part) is True]
    vague = [e for e in events if matches_slot(e,part) is None]
    when = day+part
    if ASK.fullmatch(body) or (re.search("[？?]",text) and FACT.fullmatch(body)):
        if part and same and not vague and all(e.startswith(part) for e in same):
            names = "、".join(e[len(part):] for e in same)
            prefix = "有，" if re.fullmatch("有事吗|有安排吗|有事情吗",body) else ""
            msg = prefix + "你" + when + "有" + names + "。"
            if len(same)==1 and not re.search(CLOCK,names):
                msg += "还没记录具体几点。"
            return CalendarReply(msg,key,"查询日程",True)
        phrases = []
        if same:
            phrases.append(day+"的安排是"+"、".join(same)+"。")
        else:
            phrases.append(when+"没有查到明确的安排。")
        if vague:
            phrases.append(day+"还有时间未定的安排："+"、".join(vague)+"。")
        return CalendarReply("".join(phrases),key,"查询日程",bool(same or vague))
    if re.search("^(?:我的?)?(同学|同事|朋友|室友)|帮他|帮她|取消|不想|不要|密码|不打算",body):
        return None
    if FACT.fullmatch(body) and body.startswith(("要","去")):
        return None
    plan = PLAN.fullmatch(body)
    if not plan or (not part and not explicit_day):
        return None
    clock, activity = plan.groups()
    activity = re.sub("(?:可以吗|行吗|吗|怎么样|合适吗)$","",activity)
    if not activity or re.search("做什么|干什么|干嘛|查|知道|问一下|什么|如何|推荐|建议",activity):
        return None
    if part and any(entry == part+activity for entry in same):
        return CalendarReply(f"已经记下了，你{when}有{activity}。",key,"查询日程",True)
    candidates = same + vague
    if not candidates:
        return CalendarReply(when+"没查到其他安排。"+activity+"还没有加入日程。",key,"核对日程",False)
    notes = []
    for entry in candidates:
        prefix = re.match(PART,entry)
        notes.append(prefix[0]+"有"+entry[prefix.end():] if prefix else "有"+entry)
    reminder = "你"+day+"、".join(notes)+"。"
    if len(candidates)==1:
        old = candidates[0]
        topic = re.sub(rf"(?:{RANGE}|{CLOCK}|{PART})","",old).strip("有去要") or old
        new = re.sub(rf"(?:{RANGE}|{CLOCK})","",activity).strip("去") or activity
        a,b = span(old,part),span(clock+activity,part)
        if a and b:
            return CalendarReply(reminder+compare(a,b)+" 我没有改动日程。",key,"核对时间",True)
        pending = dict(key=key, entry=old, part=part, old=topic, new=new, a=a, b=b)
        ask = f"{topic}和{new}分别是几点开始、几点结束？"
        if a or b:
            ask = f"{new if a else topic}是几点开始、几点结束？"
    else:
        pending = None
        ask = "这些安排和新计划分别是几点开始、几点结束？"
    return CalendarReply(reminder+"时间可能会冲突。"+ask,key,"核对日程",True,pending)
