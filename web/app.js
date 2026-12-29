const $=id=>document.getElementById(id), body=document.body, dialog=$('dialog')
const paths={
rail:'M4 4H20V20H4Z M10 4V20',panel:'M4 4H20V20H4Z M14 4V20',plus:'M5 12H19M12 5V19',
search:'M17 10A7 7 0 1 1 3 10A7 7 0 1 1 17 10M15 15L21 21',
layers:'M2 7L12 2L22 7L12 12Z M2 12L12 17L22 12 M2 17L12 22L22 17',
pulse:'M2 12H7L10 4L14 20L17 12H22',up:'M12 20V4M5 11L12 4L19 11',
x:'M5 5L19 19M19 5L5 19',settings:'M9 4L10 2H14L15 4L18 5H20L22 9L20 11V13L22 15L20 19H18L15 20L14 22H10L9 20L6 19H4L2 15L4 13V11L2 9L4 5H6Z M15.5 12A3.5 3.5 0 1 1 8.5 12A3.5 3.5 0 1 1 15.5 12',
chat:'M21 13Q21 18 16 18H10L5 21V18Q3 18 3 14V8Q3 4 8 4H16Q21 4 21 8Z',
heart:'M12 21L4 13C-3 4 8 0 12 7C16 0 27 4 20 13Z',
calendar:'M4 5H20V21H4ZM8 3V7M16 3V7M4 10H20M9 15L11 17L15 13',
spark:'M10 3Q11 11 19 12Q11 13 10 21Q9 13 1 12Q9 11 10 3M19 2V8M16 5H22',
trash:'M3 6H21M6 6L7 21H17L18 6M9 6V3H15V6M10 10V17M14 10V17',
right:'M9 5L16 12L9 19', clock:'M21 12A9 9 0 1 1 3 12A9 9 0 1 1 21 12M12 7V12L16 14'}
function icon(k){return '<svg aria-hidden="true" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.75" stroke-linecap="round" stroke-linejoin="round"><path d="'+paths[k]+'"/></svg>'}
document.querySelectorAll('[data-i]').forEach(el=>el.innerHTML=icon(el.dataset.i))
const logo=document.querySelector('.brand svg').outerHTML
const art='<svg viewBox="0 0 100 90" aria-hidden="true"><ellipse fill="#eaf1fc" cx="50" cy="77" rx="39" ry="5"/><g transform="rotate(-13 50 50)"><rect x="19" y="12" width="54" height="60" rx="7" fill="#dbe9ff" stroke="#a0bfef"/></g><g transform="rotate(8 51 49)"><rect x="29" y="17" width="51" height="58" rx="7" fill="#fff" stroke="#8baee9" stroke-width="1.5"/><path fill="#5484e8" d="M59 17h11v20l-5-4-6 4Z"/><path d="M39 45h29m-29 8h29m-29 8h18" stroke="#bdd3f6" stroke-width="3" stroke-linecap="round"/></g><path d="M17 39q0 9 9 9-9 0-9 9 0-9-9-9 9 0 9-9M83 5q0 7 7 7-7 0-7 7 0-7-7-7 7 0 7-7" fill="#628fea"/></svg>'
const esc=x=>String(x).replaceAll('&','&amp;').replaceAll('<','&lt;').replaceAll('>','&gt;').replaceAll('"','&quot;')
const prompts=['我最喜欢喝柠檬茶。','我明天下午有考试。','我喜欢喝什么？']
let state={id:0,chats:[],turns:[],memory:[],memories:[]}, auto=true,busy=false,tab='memory',sleep=false,turn=-1,saveAction,timer
const sleepLine=()=>state.threshold??.25
const msg=$('message')
function toast(s){$('notice').hidden=false;$('notice').textContent=s;clearTimeout(timer);timer=setTimeout(()=>$('notice').hidden=true,3200)}
function input(){msg.rows=Math.min(5, Math.max(2, Math.ceil(msg.value.length/38), msg.value.split('\n').length));$('send').disabled=busy||!msg.value.trim()}
function drawer(action){
 const narrow=matchMedia(action==='left'?'(max-width:750px)':'(max-width:1080px)').matches
 const cl=(narrow?'open':'hide')+action[0]
 if(narrow)body.classList.remove(action==='left'?'openr':'openl')
 body.classList.toggle(cl)
}
function closeDrawer(){body.classList.remove('openr','openl')}
function historyList(){
 const list=state.chats.filter(c=>c[1].toLowerCase().includes($('search').value.trim().toLowerCase()))
 $('history').innerHTML=list.map(([id,q])=>'<div class="row '+(id===state.id?'selected':'')+'"><button data-do="load" data-n="'+id+'">'+icon('chat')+'<span>'+esc(q)+'</span></button><button data-do="delete" data-n="'+id+'" title="删除对话">'+icon('trash')+'</button></div>').join('')||'<p>'+(state.chats.length?'没有匹配的对话':'暂时还没有对话')+'</p>'
}
function show(){
 historyList()
 $('title').textContent=state.turns[0]?.[0]||'新对话'
 $('health').textContent=state.online?'本地模型在线':'模型离线'
 $('health').classList.toggle('on',state.online)
 $('stream').innerHTML=state.turns.map(([q,a,t],i)=>'<article class="turn"><div class="user">'+esc(q)+'</div><div class="reply">'+logo+'<div>'+esc(a)+'</div></div><button class="evidence" data-do="evidence" data-n="'+i+'">'+icon('layers')+esc(t.action)+(t.context?' · 参考 '+t.context+' 轮':'')+(t.keys.length?' · '+t.keys.length+' 项':'')+icon('right')+'</button></article>').join('')||
 '<section id="welcome"><img src="/boat.svg" alt=""><h1>今天，想聊点什么？</h1><p>告诉我你的喜好和安排，下次聊天时我还记得。</p><div class="chips">'+['记住我的喜好','记录明日安排','回忆我的偏好'].map((x,i)=>'<button data-do="example" data-n="'+i+'">'+icon(['heart','calendar','spark'][i])+x+'</button>').join('')+'</div></section>'
 inspect()
 $('stream').scrollTop=$('stream').scrollHeight
}
function empty(title,desc,more=''){return '<div class="empty">'+art+'<strong>'+title+'</strong>'+desc+more+'</div>'}
function inspect(){
 document.querySelectorAll('.tab').forEach(el=>el.classList.toggle('active',el.dataset.do===tab))
 let html=''
 if(tab==='memory'){
 const rows=state.memory, mems=state.memories||[]
 html='<div class="row between"><div class="row">'+['活跃','休眠'].map((s,i)=>'<button class="filter '+(+sleep===i?'active':'')+'" data-do="filter" data-n="'+i+'">'+s+' '+(rows.filter(r=>+(r[2]<=sleepLine())===i).length+mems.filter(m=>+(m.score<=sleepLine())===i).length)+'</button>').join('')+'</div><button title="添加记忆" data-do="add">'+icon('plus')+'</button></div>'
 html+=rows.map(([k,v,s,c],i)=>(s<=sleepLine())!==sleep?'':'<button class="mem" data-do="edit" data-n="'+i+'"><span class="row between caption2">'+esc(k)+icon('right')+'</span><b>'+esc(v)+'</b><progress max="1" value="'+s+'"></progress><small>保留分 '+s.toFixed(3)+'　引用 '+c+' 次</small></button>').join('')+mems.map((m,i)=>{if((m.score<=sleepLine())!==sleep)return '';const p=m.polarity==='负向'?'不喜欢':m.polarity==='正向'?'喜欢':'';return '<button class="mem" data-do="memedit" data-n="'+i+'"><span class="row between caption2">'+esc(m.subject+' · '+m.attribute)+icon('right')+'</span><b>'+esc(p+m.value)+'</b><progress max="1" value="'+m.score+'"></progress><small>保留分 '+m.score.toFixed(3)+'　引用 '+(m.uses||0)+' 次 · '+esc(m.type)+'</small></button>'}).join('')|| (sleep?empty('暂无休眠记忆','长期没有用到的偏好会移到这里。'):empty('还没有活跃记忆','聊天时告诉我一件关于你的事，<br>或手动添加一条记忆。','<button class="outline" data-do="add">'+icon('plus')+'添加记忆</button>'))
 }else{
 const item=state.turns[turn]
 if(!item)html=empty('还没有检索记录','发送消息后，在这里查看助手<br>如何选取和更新记忆。')
 else{
 const [q,,t]=item
 const section=(h,v)=>'<div class="trace"><b>'+h+'</b><p>'+esc(v)+'</p></div>'
 html=section('第 '+(turn+1)+' 轮 · '+t.action,q)
 if(t.context!==undefined){
 html+=section('会话上下文', '参考前 '+t.context+' 轮 · 本次回答输入 '+t.prompt_tokens+' token')
 if(t.context){
 const offsets=t.context_offsets||Array.from({length:t.context},(_,i)=>t.context-i)
 html+=section('短期记忆 · 参考的对话',offsets.filter(n=>state.turns[turn-n]).map(n=>'第 '+(turn-n+1)+' 轮  '+state.turns[turn-n][0].slice(0,36)).join('\n'))
 }
 if(t.interests?.length)html+=section('兴趣排序 · 0–100 分',t.interests.map(r=>r.activity+' '+r.score+' 分 · 计划 '+r.plans+' 次 · 近30天参与 '+r.recent_days+' 天 · 最近评价 '+(r.rating||'暂无')).join('；'))
 if(t.reflections?.length)html+=section('兴趣推测 · 未确认',t.reflections.map(r=>'可能喜欢'+r.topic+'，依据为'+r.sources.join('、')).join('。'))
 if(t.intent)html+=section('模型识别',({recall:'回忆与问答',advice:'活动建议',schedule:'安排或调整日程',query:'查询日程',chat:'普通对话',remember:'记录事实'})[t.intent]+(t.search?' · 关联主题 '+t.search:''))
 if(t.events?.length)html+=section('提取的活动',t.events.map(e=>[e.date,e.time,e.name,e.saved?'已保存':'仅预览'].join(' ')).join('、'))
 if(t.working?.goal){
 const w=t.working
 html+=section('工作记忆 · '+(t.mode==='new'?'新任务':'继续当前任务'),[w.goal,w.date,...Object.entries(w.slots||{}).map(([k,v])=>k+' '+v)].filter(Boolean).join(' · '))
 }
 if(t.working_error)html+=section('工作记忆','本轮没有成功提取新条件')
 if(!t.working?.goal&&t.limits&&Object.keys(t.limits).length)html+=section('沿用的条件',Object.values(t.limits).join('、'))
 if(t.inherited?.length)html+=section('从上一轮沿用', t.inherited.join('、'))
 }
 if(t.action==='检索记忆'){
 html+=section('关键词匹配',t.lexical.join('、')||'无匹配')
 html+='<div class="trace"><b>向量相似度</b>'+(t.scores.length?t.scores.map(([k,s])=>'<p class="row between">'+esc(k)+'<strong>'+s.toFixed(3)+'</strong></p><progress max="1" value="'+Math.max(0,s)+'"></progress>').join(''):'<p>本轮没有向量候选</p>')+'</div>'
 html+=section('千问选择主题',t.fallback?'调用失败，已回退':t.tokens?(t.semantic.join('、')||'无命中')+' · '+t.tokens+' 输入 token':'未调用')+(t.memories&&t.memories.length?section('实体记忆',t.memories.map(m=>{const p=m.polarity==='负向'?'不喜欢':m.polarity==='正向'?'喜欢':'';return esc(m.subject+' '+p+m.value)}).join('；')):'')
 }
 html+=section(t.action==='检索记忆'?'长期记忆 · 参考字段':'涉及字段',t.keys.join('、')||'无')+'<p class="caption2">本轮总耗时 '+t.ms+' ms</p>'
 }}
 $('inspect').innerHTML=html
}
async function request(op,data={}){
 if(busy)return
 busy=true;input()
 if(op==='send'){
 $('stream').querySelector('#welcome')?.remove()
 $('stream').insertAdjacentHTML('beforeend','<article class="turn"><div class="user">'+esc(data.value)+'</div><div class="reply">'+logo+'正在处理…</div></article>')
 $('stream').scrollTop=$('stream').scrollHeight;msg.readOnly=true
 }
 try{
 const res=await fetch('/api',{method:'POST',headers:{'Content-Type':'application/json'},body:JSON.stringify({op,id:state.id,...data})})
 const next=await res.json();if(!res.ok)throw Error(next.error)
 state=next;turn=state.turns.length-1
 if(['send','state','delete'].includes(op)){msg.value='';closeDrawer()}
 if(['save','restore','forget','memforget','memrestore'].includes(op)){sleep=false;toast({save:'记忆已保存',restore:'已恢复',forget:'记忆已删除',memforget:'记忆已删除',memrestore:'已恢复'}[op])}
 dialog.close()
 }catch(err){if(dialog.open)dialog.close();toast(err.message||'连接失败，请重试')}
 finally{busy=false;msg.readOnly=false;show();input();if(op==='send')msg.focus()}
}
function modal(title,fields,label,fn,extra=''){
 $('heading').textContent=title;$('fields').innerHTML=fields
 $('actions').innerHTML=extra+'<button type="button" data-do="close">取消</button><button class="primary">'+label+'</button>'
 saveAction=fn;if(!dialog.open)dialog.showModal()
}
$('modal').onsubmit=e=>{e.preventDefault();if(!busy)saveAction()}
$('search').oninput=historyList
$('composer').onsubmit=e=>{e.preventDefault();if(msg.value.trim())request('send',{value:msg.value.trim(),auto})}
msg.oninput=input
msg.onkeydown=e=>{if(e.key==='Enter'&&!e.shiftKey&&!e.isComposing&&e.keyCode!==229){e.preventDefault();$('composer').requestSubmit()}}
$('shade').onclick=closeDrawer
document.onkeydown=e=>{
 if(e.key==='Escape'&&!dialog.open)closeDrawer()
 if((e.ctrlKey||e.metaKey)&&e.key.toLowerCase()==='k'&&!dialog.open){e.preventDefault();closeDrawer();body.classList.remove('hidel');if(innerWidth<=750)body.classList.add('openl');$('search').focus()}
}
document.onclick=e=>{
 const b=e.target.closest('button[data-do]');if(!b)return
 const a=b.dataset.do,n=Number(b.dataset.n)
 if(a==='close')return dialog.close()
 if(a==='left'||a==='right')return drawer(a)
 if(busy)return
 if(a==='new'||a==='load'){tab='memory';sleep=false;$('search').value='';request('state',{id:n||0});return}
 if(a==='auto'){auto=!auto;b.setAttribute('aria-pressed',auto);toast(auto?'自动记忆已开启':'暂停自动写入，仍会读取记忆并保存聊天记录')}
 if(a==='example'){msg.value=prompts[n];input();msg.focus()}
 if(a==='trace'||a==='memory'){tab=a;turn=state.turns.length-1;inspect()}
 if(a==='filter'){sleep=!!n;inspect()}
 if(a==='evidence'){turn=n;tab='trace';body.classList.remove('hider');if(innerWidth<=1080)body.classList.add('openr');inspect()}
 if(a==='delete')modal('删除这段对话？','聊天记录将从本机删除。已提取的长期记忆仍然保留。','删除',()=>request('delete',{id:n}))
 if(a==='settings')modal('本地设置','<p>Qwen3.5 4B · CUDA · BGE 中文向量检索</p><p>对话和记忆以明文独立保存在本机。回答时最多参考当前会话最近 12 轮，并结合当前任务条件与命中的长期记忆。新对话不带入旧聊天。关闭自动记忆仍会保存对话。</p><label><input id="toggle" type="checkbox" '+(auto?'checked':'')+'> 自动记忆</label>','完成',()=>{auto=$('toggle').checked;$('auto').setAttribute('aria-pressed',auto);dialog.close()})
 if(a==='add'||a==='edit'){
 const [k,v,s,c,until]=state.memory[n]||['','',1,0,null]
 modal(k?'管理记忆':'添加记忆','<label>主题<input id="key" required maxlength="32" placeholder="例如，运动" value="'+esc(k)+'" '+(k?'readonly':'')+'></label><label>内容<input id="value" required maxlength="200" placeholder="例如，羽毛球" value="'+esc(v)+'"></label>'+(k?'<small>保留分 '+s.toFixed(3)+' · 引用 '+c+' 次 · '+(until?'到期 '+new Date(until*1000).toLocaleString():'无固定期限')+'</small>':'已有相同主题时会更新原值。'),'保存',()=>request('save',{key:$('key').value,value:$('value').value}),k?'<button type="button" class="danger" data-do="forget" data-n="'+n+'">忘记</button>'+(s<=sleepLine()?'<button type="button" data-do="restore" data-n="'+n+'">恢复</button>':''):'')
 }
 if(a==='restore')request('restore',{key:state.memory[n][0]})
 if(a==='forget')modal('忘记这条记忆？','将删除此项和对应向量。原聊天记录仍会保留。','确认忘记',()=>request('forget',{key:state.memory[n][0]}))
 if(a==='memedit'){const m=state.memories[n];if(!m)return;const p=m.polarity==='负向'?'不喜欢':m.polarity==='正向'?'喜欢':'';modal('实体记忆','<p>'+esc(m.subject+' · '+m.attribute+' · '+m.type)+'</p><p><b>'+esc(p+m.value)+'</b></p><small>保留分 '+m.score.toFixed(3)+' · 引用 '+(m.uses||0)+' 次</small>','完成',()=>dialog.close(),'<button type="button" class="danger" data-do="memforget" data-n="'+n+'">忘记</button>'+(m.score<=sleepLine()?'<button type="button" data-do="memrestore" data-n="'+n+'">恢复</button>':''))}
 if(a==='memforget')modal('忘记这条记忆？','将删除这条实体记忆。','确认忘记',()=>request('memforget',{mid:state.memories[n].id}))
 if(a==='memrestore')request('memrestore',{mid:state.memories[n].id})
}
request('state')
