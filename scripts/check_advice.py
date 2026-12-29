from shiyi.webapp import *
from shiyi.vectors import Encoder
from datetime import datetime
m=Memory(':memory:',clock=lambda:datetime(2026,12,29,21).timestamp())
m.save(USER,'日程2026-12-30·攀岩','16:00攀岩')
enc=Encoder()
h=[]
for q in ['下周一我没事，你说我干点什么活动呢','我想出门运动','那就下周一下午三点去打网球，帮我记下']:
 a,t=chat(m,enc,q,True,h)
 print(t.get('intent'),t.get('advice'),a[:165],flush=True)
 if len(h)<2:
  assert t.get('advice',{}).get('date')=='2027-01-04'
  assert len(m.items(USER))==1 and not m.active_memories(USER)
 h.append((q,a,t))
print(m.items(USER))
assert dict(m.items(USER))['日程2027-01-04·打网球']=='15:00打网球'
assert not m.active_memories(USER)
m.db.close()
