const tabs=['Home','Team','Units','Skills','Growth','Memory','Connections','Approvals','Jobs','Settings']
const wizard=location.pathname==='/setup'
let cfg,p,step,tab,rows=[],saving=Promise.resolve(),noticeTimer,permissions
function notify(t){
  $('#notice').textContent=t
  clearTimeout(noticeTimer)
  noticeTimer=setTimeout(()=>$('#notice').textContent='',4500)
}
window.onunhandledrejection=e=>notify(e.reason.message)
async function api(path,data){
  const r=await fetch('/api/'+path,data?{method:'POST',headers:{'X-RootCore':'1','Content-Type':'application/json'},body:JSON.stringify(data)}:{})
  const value=await r.json()
  if(!r.ok)throw Error(value.error||'Gateway unavailable')
  return value
}
function save(){
  const payload={profile:structuredClone(p),step}
  saving=saving.catch(()=>{}).then(()=>api('save',payload))
  if($('#saved'))$('#saved').textContent='Saving…'
  saving.then(()=>{if($('#saved'))$('#saved').textContent='Saved'},()=>notify('Could not save progress'))
  return saving
}
function setValue(i,value){
  const r=rows[i],k=r.key
  if(k==='count'){
    const count=Math.max(0,Math.floor(+value))
    if(!Number.isSafeInteger(count)||count>10000)return notify('Check the number of units.')
    while(p.units.length<count)p.units.push({type:cfg.questions.shapes[p.shape][0],platforms:[],posts:0,auto:0,colour:'#e2b75a'})
    p.units.length=count
    save();render();return
  }
  if(k==='shape'){
    const [unitType,sector]=cfg.questions.shapes[value]
    p.types=[sector]
    for(const u of p.units)if(!u.name)u.type=unitType
  }
  if(k==='schedule'&&value==='18–20 h'){p.from='01:00';p.until='06:00'}
  const path=k.split('.'),last=path.pop()
  let obj=p
  for(const part of path)obj=obj[part]??=(part==='quiet'?['00:00','00:00']:{})
  obj[last]=value;r.value=value
  if(['main','backup'].includes(k)&&value&&!p.enabled.includes(value))p.enabled.push(value)
  save()
  if(['main','backup','schedule'].includes(k))render()
}
function multi(i){
  setValue(i,[...document.querySelectorAll('#field'+i+' input:checked')].map(x=>x.value))
}
function field(r,i){
  const label=esc(r.title),v=esc(r.value),k=r.kind
  const values=Array.isArray(r.options)?r.options.map(x=>[x,x]):Object.entries(r.options)
  if(k==='multi')return `<h3>${label}</h3><div id="field${i}" class="choices">${values.map(([a,b])=>`<label><input type="checkbox" value="${esc(a)}" onchange="multi(${i})" ${r.value.includes(a)?'checked':''}> ${esc(b)}</label>`).join('')}</div>`
  if(k==='select')return `<label>${label}<select onchange="setValue(${i},this.value)">${values.map(([a,b])=>`<option value="${esc(a)}" ${a===r.value?'selected':''}>${esc(b||'Automatic local')}</option>`).join('')}</select></label>`
  if(k==='fixed')return '<p>'+label+' · '+v+' (locked)</p>'
  if(k==='check')return `<label><input type="checkbox" ${r.value?'checked':''} onchange="setValue(${i},this.checked)"> ${label}</label>`
  if(k==='long')return `<label>${label}<textarea maxlength="2000" oninput="setValue(${i},this.value)">${v}</textarea></label>`
  if(['secret','channel','connector'].includes(k)){
    const saved=cfg.saved[r.key]||[],x=cfg.catalog.find(x=>x.name===r.key)
    return `<details id="secret${i}"><summary>${label} ${saved.length?' · •••• stored':''}</summary>
    ${r.options.map(a=>`<label>${esc(a)}${a==='Owners'?' · allowed sender IDs, comma separated':''}<input type="password" autocomplete="new-password" placeholder="${saved.includes(a)?'••••••••':'Enter value'}"></label>`).join('')}
    <div class="actions">${r.options.length?`<button onclick="storeFields(${i})">Save</button><button class="secondary" onclick="storeFields(${i},true)">Forget</button>`:''}
    ${k==='secret'?'':`<button onclick="testConnection(${i})">${k==='channel'?'Test · send hello':'Test'}</button>`}
    ${x?`<a href="${esc(x.docs)}" target="_blank" rel="noopener">Docs ↗</a>`:''}
    ${!wizard&&x?.read?`<button onclick="queueRead(${i})">Request read</button>`:''}</div><span></span></details>`
  }
  return `<label>${label}<input type="${['percent','count'].includes(k)?'number':k}" value="${v}" min="${k==='time'?'00:00':'0'}" ${k==='percent'?'max="30"':''} maxlength="120" ${k==='count'?'onchange':'oninput'}="setValue(${i},this.value)"></label>`
}
async function storeFields(i,clear=false){
  const r=rows[i],el=$('#secret'+i)
  const values=Object.fromEntries([...el.querySelectorAll('input')].map((x,j)=>[r.options[j],x.value]))
  cfg.saved=(await api('credentials',{name:r.key,clear,values})).saved
  el.outerHTML=field(r,i)
  $('#secret'+i).open=true
  if(r.kind==='secret')await render()
  notify(clear?'Removed':'Saved locally')
}
async function testConnection(i){
  const r=rows[i]
  if(r.kind==='channel'&&r.options.length&&!confirm('Approve sending one hello to the configured destination?'))return
  if(r.options.length)await storeFields(i)
  const result=r.kind==='channel'?await api('hello',{channel:r.key.slice(8),approve:true}):await api('test',{name:r.key})
  const el=$('#secret'+i+' span')
  el.className='ok';el.textContent='✓ '+result.message
}
function chart(team,parent=''){
  return team.filter(x=>x.parent===parent).map((x,i)=>`<div class="branch"><div class="node" style="--c:${x.colour};animation-delay:${i*65}ms"><b>${esc(x.name)}</b> · ${esc(x.role)} ${esc(x.unit)}<span>${esc(x.word||x.words.loading)}</span></div>${chart(team,x.id)}</div>`).join('')
}
async function render(){
  const w=$('#wizard'),q=cfg.questions
  w.hidden=false
  rows=await api('fields',{profile:p,step})
  for(const r of rows)if(!r.key.includes('.')&&!['secret','connector','count'].includes(r.kind))p[r.key]??=r.value
  const hints=['I’m Titan. Let’s build your team.','Choose all that apply.','Each unit gets a lead.',
    (cfg.ram||'Unknown')+' GB RAM · Try a '+(cfg.ram>=16?'7B':'1–3B')+' local model. Cloud calls may cost money. Set daily limits in Settings before paid calls.',
    'Enabling a channel authorises polling and replies to allowed owners. Use private conversations only. The web dashboard stays available locally.',
    'Tests use read-only requests or provider reachability checks.','Equal times disable quiet hours. Silent workers always run without windows.',
    'External actions always require approval. Unit percentages apply to internal drafts and tested skills.','Review the team before activating schedules.','Every season it grows a new ring.']
  w.innerHTML=`<div class="actions muted">TRUNK / ${step+1} of 10 <span id="saved"></span></div><progress value="${step+1}" max="10"></progress><h1>${esc(q.steps[step])}</h1><p>${esc(hints[step])}</p><div id="fields"></div><div class="actions">${step&&step<9?'<button class="secondary" onclick="go(-1)">Back</button>':''}${step<9?`<button style="margin-left:auto" onclick="go(1)">${step===8?'Build my team':'Next →'}</button>`:''}</div>`
  const f=$('#fields')
  if(step===3&&!cfg.detected){
    w.querySelectorAll('button').forEach(x=>x.disabled=true)
    f.textContent='Detecting local brains…'
    cfg.detected=await api('detect',{})
    if(step!==3)return
    w.querySelectorAll('button').forEach(x=>x.disabled=false)
    if(!p.scanned){
      p.enabled=Object.keys(cfg.detected)
      p.main=p.enabled[0]||'';p.backup=p.enabled[1]||'';p.scanned=true
      save();return render()
    }
  }
  f.innerHTML=(step===3?'<p>'+esc(JSON.stringify(cfg.detected))+'</p>':'')+rows.map(field).join('')
  if(step===8)f.innerHTML=chart((await api('preview',{profile:p})).team)
  if(step===9)f.innerHTML=`<h2>${esc(p.company)}</h2><p>${p.units.length} units · ${cfg.count} teammates · ${esc(p.schedule)}</p><div class="actions"><a href="/">Talk to Titan →</a></div>`
}
async function go(dir){
  if($('#wizard').dataset.busy)return
  if(dir>0){
    if(step===0&&!p.company?.trim())return notify('Enter your company name')
    if(step===2&&p.units.some(x=>!x.name?.trim()))return notify('Name every unit')
    if(![...document.querySelectorAll('#fields input')].every(x=>x.reportValidity()))return
    if(step===3&&p.backup&&(!p.main||p.backup===p.main))return notify('Choose a distinct backup')
  }
  $('#wizard').dataset.busy=1
  try{
    await saving
    if(step===8&&dir>0)cfg.count=(await api('build',{profile:p})).team.length
    step+=dir
    if(step===2&&p.shape==='Solo creator'){
      p.units=[{name:p.company,type:'channel'}]
      step+=dir
    }
    if(step<9)await save()
    await render();scrollTo(0,0)
  }finally{delete $('#wizard').dataset.busy}
}

async function rate(job,rating){await api('rate',{job,rating});notify('Feedback added to Growth')}
async function queueRead(i){await api('draft',{action:'read',detail:rows[i].key});show('Approvals')}
async function decide(id,approve){await api('decision',{id,approve});await tick();refresh()}
async function draft(){await api('draft',{action:$('#action').value,detail:$('#detail').value});$('#detail').value='';refresh()}
const opened=new Set()
let orgSignature='',shownWorkers=[]
function teamPanel(){
  const count=st.team.filter(x=>x.kind==='worker').length
  return `<div class="actions"><input type="search" aria-label="Search team" id="findTeam" placeholder="Name, role, skill or department" oninput="drawTeam()">
    <select id="groupTeam" aria-label="Group team" onchange="drawTeam()" style="width:auto"><option value="root">By root</option><option value="department">By department</option><option value="state">By status</option></select>
    <button class="secondary" onclick="expandTeam(true)">Expand all</button><button class="secondary" onclick="expandTeam(false)">Collapse all</button></div>
    ${count?'<div class="actions"><span id="totals"></span><button onclick="switchTeam(true)">Enable shown</button><button class="secondary" onclick="switchTeam(false)">Pause shown</button></div><p>Schedules start on the next eligible tick. Dormant workers still answer @Name requests.</p>':''}`
}
function expandTeam(open){
  document.querySelectorAll('#list details').forEach(el=>{el.open=open;rememberGroup(el)})
}
function rememberGroup(el){
  if(el.open)opened.add(el.dataset.key);else opened.delete(el.dataset.key)
}
async function switchTeam(enabled,id){
  const workers=id?[id]:shownWorkers
  if(!workers.length)return
  if(enabled&&!confirm('Enable recurring jobs for '+workers.length+' workers? Configured brains may incur costs.'))return
  await api('workers',{workers,enabled})
  await tick()
  drawTeam()
}
function drawTeam(){
  if(tab!=='Team'||!$('#findTeam'))return
  const mode=$('#groupTeam').value,q=$('#findTeam').value.trim().toLowerCase()
  const team=st.team,index=new Map(team.map(x=>[x.id,x]))
  const status=x=>!['idle','done'].includes(x.state)?x.state:x.state==='done'?'done':x.enabled===false?'dormant':'ready'
  const matches=x=>[x.name,x.role,x.unit,x.root,index.get(x.parent)?.name,...(x.skills||[])].join(' ').toLowerCase().includes(q)
  const people=team.filter(matches)
  shownWorkers=people.filter(x=>x.kind==='worker').map(x=>x.id)
  const departments=team.filter(x=>x.kind==='department')
  if($('#totals'))$('#totals').textContent=departments.length+' departments · '+shownWorkers.length+(shownWorkers.length===1?' worker':' workers')+' shown · '+team.filter(x=>x.enabled).length+' scheduled'
  const sig=JSON.stringify([mode,q,team.map(x=>[x.id,x.name,x.role,x.word,x.enabled,x.state,x.unit])])
  if(sig===orgSignature)return
  orgSignature=sig
  const dot=x=>`<i class="signal ${status(x)}" title="${status(x)}"></i>`
  function item(x){
    return `<div class="person" style="--c:${x.colour}"><div>${dot(x)}<b>${esc(x.name)}</b><br><small>${esc(x.role)} · ${esc(x.word)}</small></div>
      ${x.kind==='worker'?`<button class="secondary" onclick="switchTeam(${!x.enabled},'${x.id}')">${x.enabled?'Pause':'Enable'}</button>`:''}</div>`
  }
  function branch(x,children){
    const key=mode+'-'+x.id
    const active=children.filter(r=>!['idle','done'].includes(r.state)).length
    return `<details data-key="${key}" ontoggle="rememberGroup(this)" ${opened.has(key)||q?'open':''}>
      <summary>${dot(x)}${esc(x.name)} <small>${children.length} people${active?' · '+active+' active':''}</small></summary>
      ${item(x)}${children.map(item).join('')}</details>`
  }
  function group(key,children){
    if(!children.length)return ''
    const tag=mode+'-members-'+key
    return `<details data-key="${tag}" ontoggle="rememberGroup(this)" ${opened.has(tag)||q?'open':''}><summary>Members · ${children.length}</summary>${children.map(item).join('')}</details>`
  }
  const groups=new Map()
  for(const x of people){
    const k=mode==='state'?status(x):mode==='root'?x.root:x.kind==='worker'?x.parent:x.kind==='department'?x.id:'leadership'
    if(!groups.has(k))groups.set(k,[])
    groups.get(k).push(x)
  }
  const html=[...groups].map(([key,rows])=>{
    const root=mode==='root'?index.get(key):null
    const title=root?root.name:key[0].toUpperCase()+key.slice(1)
    const color=root?.colour||index.get(key)?.colour||'#e2b75a'
    const portrait=root?`<img class="portrait" src="/assets/roots/${key}.jpg" alt="">`:''
    const children=rows.filter(x=>x!==root)
    const entries=mode==='root'?team.filter(x=>x.kind==='department'&&x.root===key&&(rows.includes(x)||rows.some(y=>y.parent===x.id))):[]
    const heading=root?dot(root)+esc(title)+' · '+root.role:esc(title)
    return `<section class="org" style="--c:${color}"><header>${portrait}<div><b>${heading}</b><br><small>${entries.length?entries.length+' departments · ':''}${rows.length} people</small></div></header>
      ${entries.map(x=>branch(x,children.filter(y=>y.parent===x.id))).join('')}
      ${entries.length?children.filter(x=>!x.kind).map(item).join(''):group(key,children)}</section>`
  }).join('')
  $('#list').innerHTML=`<div class="orgGrid">${html||'<p>No matches.</p>'}</div>`
}

async function refresh(){
  const current=tab
  if(current==='Home'||current==='Team'||current==='Jobs'){
    const events=await api('trace')
    $('#timeline').innerHTML=events.slice(0,8).map(x=>`<div><small>#${x.job} · ${esc(x.agent)} / ${esc(x.phase)}</small><br>${esc(x.detail)}</div>`).join('')
    if(current==='Team'&&tab===current){
      if(st.profile.full)drawTeam()
      else $('#list').innerHTML=chart(st.team)
    }
    if(current==='Jobs'&&tab===current)$('#logbook').innerHTML=events.map(x=>'<p>#'+x.job+' · '+esc(x.agent+' '+x.phase+' · '+x.detail)+'</p>').join('')
  }
  if(current==='Approvals'||current==='Jobs'){
    const items=await api(current.toLowerCase())
    if(tab===current)$('#list').innerHTML=items.map(x=>`<article><small>#${x.id} · ${x.created} · ${esc(x.status)}</small>
      <h3>${esc(x.action||x.root+' · '+x.kind)} ${esc(x.model||'')}</h3><div class="result">${esc(x.detail||x.input)}\n${esc(x.result||'')}</div>
      ${x.status==='pending'?`<div class="actions"><button onclick="decide(${x.id},true)">Approve</button><button class="secondary" onclick="decide(${x.id},false)">Reject</button></div>`:''}</article>`).join('')||'<p>Nothing waiting.</p>'
  }
}
async function keep(name){await api('promote',{name});show('Skills')}
async function note(id,agent){
  await api('memory',{id,agent:agent||$('#agent').value,text:$('#memo'+id).value})
  show('Memory')
}
async function fix(key,name){
  if(key==='restore'&&!confirm('Restore this local backup? A safety copy will be made.'))return
  await api(key,{name});location.reload()
}
async function grant(i){
  const el=$('#grant'+i),a=permissions.agents[i]
  a.tools=[...el.querySelectorAll('input:checked')].map(x=>x.value)
  for(const k of ['tokens','spend','rate'])a[k]=el.querySelector('.'+k).value
  await api('grant',a);notify('Permissions saved')
}
async function show(name){
  tab=name
  $('nav').hidden=false
  $('nav').innerHTML=tabs.map(x=>`<button class="${name===x?'active':''}" onclick="show('${x}')">${x}</button>`).join('')
  $('#home').hidden=name!=='Home'
  const other=$('#other')
  other.hidden=name==='Home'
  const profile=st.profile
  let body=''
  if(name==='Team'&&profile.full){orgSignature='';body=teamPanel()}
  if(name==='Units')body='<div class="grid">'+profile.units.map(x=>`<article style="border-top:3px solid ${x.colour}"><small>${esc(x.type)}</small><h2>${esc(x.name)}</h2>${esc(x.niche)} · ${esc(x.tone)}<p>${esc(x.platforms.join(', '))}</p>${x.posts} posts/day · ${x.auto}% auto-approve</article>`).join('')+'</div><a href="/setup?step=2">Edit units</a>'
  if(name==='Connections'){rows=await api('fields',{profile,step:5});body=rows.map(field).join('')}
  if(name==='Skills'){
    const r=await api('skills')
    body='<p>'+r.week+' Growth Rings kept this week</p>'+['proposed','installed'].map(k=>'<h2>'+k+'</h2>'+r[k].map(x=>`<article><h3>${esc(x.name)}</h3>${esc(x.description)}<p class="result">${esc(x.steps)}</p>${k==='proposed'&&/^ring-[a-f0-9]{12}$/.test(x.name)?`<button onclick="keep('${x.name}')">Keep skill</button>`:''}</article>`).join('')).join('')
  }
  if(name==='Growth'){
    const r=await api('growth')
    const artwork=['seed-to-forest','growth-cycle-animated','growth-rings','root-system'].map(k=>
      '<a href="/assets/growth/'+k+'.svg"><img loading="lazy" alt="'+k.replaceAll('-',' ')+'" src="/assets/growth/'+k+'.svg"></a>').join('')
    body='<h2>RootGrowth</h2><p>Every season it grows a new ring. Illustrations show examples and roadmap stages.</p><div class="art">'+artwork+'</div><a href="/assets/growth/growth-cycle.svg">Static season cycle</a><div class="grid">'+r.recipes.map(x=>`<article><small>Season ${x.season} · #${x.id} · ${x.pruned?'Pruned':x.seed?'Seed':'Branch'}</small><h3>${esc(x.agent)} · fitness ${x.fitness}</h3>Grafted from ${esc(x.parents||'original')} · ${x.uses} jobs<p>${esc(x.genes)}</p></article>`).join('')+'</div><h2>Growth Rings</h2>'+r.rings.map(x=>`<article>#${x.job} · ${esc(x.agent)} · rating ${x.rating}<p>${esc(x.reflection)}</p></article>`).join('')
  }
  if(name==='Memory'){
    const items=await api('memory')
    body='<select id="agent">'+['shared',...st.team.map(x=>x.id)].map(x=>'<option>'+esc(x)+'</option>').join('')+'</select><textarea id="memo0"></textarea><button onclick="note(0)">Add note</button>'+items.map(x=>`<article>${esc(x.agent)} · ${x.day}<textarea id="memo${x.id}">${esc(x.text)}</textarea><button onclick="note(${x.id},'${x.agent}')">Save changes</button></article>`).join('')
  }
  if(name==='Settings'){
    const d=await api('doctor')
    permissions=await api('permissions')
    body='<h2>Doctor</h2><div class="grid">'+Object.entries(d).filter(([k])=>k!=='backups').map(([k,v])=>'<article>'+esc(k)+' · '+esc(typeof v==='object'?JSON.stringify(v):v)+'</article>').join('')+'</div><div class="actions"><button onclick="fix(\'repair\')">Wake scheduler</button><button onclick="fix(\'detect\')">Rescan brains</button><button onclick="fix(\'backup\')">Back up data</button></div>'+
      d.backups.map(x=>/^\d{8}-\d{6}-\d{6}$/.test(x)?`<button onclick="fix('restore','${x}')">Restore ${x}</button>`:'').join('')+
      '<h2>Permissions and daily limits</h2><p>Estimated tokens and cost in your own currency. Set a positive cost per 1,000 tokens and daily spend before paid use.</p>'+permissions.agents.map((a,i)=>`<details id="grant${i}"><summary>${esc(a.agent)}</summary><p>${esc(JSON.stringify(permissions.usage.find(u=>u.agent===a.agent)||{}))}</p><div class="choices">${Object.entries(permissions.registry).map(([k,l])=>`<label><input type="checkbox" value="${k}" ${a.tools.includes(k)?'checked':''}>${l} · ${k}</label>`).join('')}</div>${['tokens','spend','rate'].map(k=>`<label>${k}<input class="${k}" type="number" min="0" value="${a[k]}"></label>`).join('')}<button onclick="grant(${i})">Save permissions</button></details>`).join('')+
      '<h2>Setup</h2>'+(profile.simple?'<a href="/setup?step=0">Build my company · turn off the small team option</a>':'')+cfg.questions.steps.slice(0,9).map((x,i)=>`<article><a href="/setup?step=${i}">${i+1}. ${esc(x)}</a></article>`).join('')
  }
  if(name==='Approvals')body='<p>Approved tool requests run immediately. Other drafts record decisions.</p><select id="action">'+['draft','posting','spending','emailing','deleting'].map(x=>'<option>'+x+'</option>').join('')+'</select><textarea id="detail"></textarea><button onclick="draft()">Queue for review</button>'
  if(name==='Jobs')body=`<button onclick="api('check',{}).then(refresh)">Run silent test</button><details><summary>Activity</summary><div id="logbook"></div></details><details><summary>Tool audit</summary>${(await api('audit')).map(x=>'<p>'+esc(x.ts+' '+x.what)+'</p>').join('')}</details>`
  if(tab!==name)return
  other.innerHTML='<h1>'+name+'</h1>'+body+'<div id="list"></div>'
  refresh()
}
async function welcome(){
  const w=$('#wizard')
  w.hidden=false
  w.innerHTML=`<small>PLANT A SEED &nbsp; / &nbsp; 01</small>
    <h1>What shall we grow?</h1>
    <p>I'm Titan. Start with me today and add teammates as you need them.</p>
    <div class="actions"><button id="solo" aria-pressed="true">Start simple · Recommended</button>
    <button class="secondary" id="full">Build my company →</button>
    <button class="secondary" id="company">Full company</button></div>
    <small>Full company starts offline with 24 departments and 120 dormant workers.</small>
    <p>Company setup includes units, leads, channels and schedules. You can switch later in Settings.</p>
    <form id="seed" style="display:block">
    <label>Your name (optional)<input id="owner" maxlength="120" autocomplete="given-name"></label>
    <label>What do you want help with?<textarea id="goal" rows="3" maxlength="2000" required placeholder="Plan my first weekend market"></textarea></label>
    <label>Brain<select id="brain" disabled><option>Checking this device…</option></select></label>
    <p>Local models come first. ChatGPT sends prompts to Codex. Offline uses a planning template.</p>
    <button id="begin" disabled>Talk to Titan →</button></form>`
  $('#solo').onclick=()=>$('#goal').focus()
  $('#full').onclick=()=>render()
  $('#company').onclick=async()=>{
    w.querySelectorAll('button').forEach(b=>b.disabled=true)
    try{await api('grow',{full:true});location.assign('/#team')}
    finally{w.querySelectorAll('button').forEach(b=>b.disabled=false)}
  }
  $('#seed').onsubmit=async e=>{
    e.preventDefault()
    if(!$('#goal').value.trim())return notify('Add a goal to start')
    $('#begin').disabled=$('#full').disabled=true
    try{
      await api('simple',{owner:$('#owner').value,goal:$('#goal').value,main:$('#brain').value})
      location.assign('/')
    }finally{if($('#begin'))$('#begin').disabled=$('#full').disabled=false}
  }
  const found=await api('detect',{}).catch(()=>({}))
  if(!$('#brain'))return
  $('#brain').replaceChildren(...Object.entries(found).map(([k,v])=>new Option(k+' · '+v,k)),new Option('Offline planning template',''))
  $('#brain').disabled=$('#begin').disabled=false
}
async function start(){
  cfg=await api('setup')
  p={shape:'Company',units:[],enabled:[],channels:{web:{enabled:true}},...cfg.profile}
  if(wizard){
    step=Number(new URLSearchParams(location.search).get('step')??cfg.step)
    if(!Number.isInteger(step)||step<0||step>8)step=0
    if(step===2&&p.shape==='Solo creator')step=3
    history.replaceState(null,'','/setup')
    if(cfg.fresh)await welcome();else await render()
  }else{
    await tick()
    const initial=location.hash==='#team'?'Team':location.hash==='#growth'?'Growth':'Home'
    show(initial);if(initial==='Home')$('#q').focus()
    setInterval(async()=>{await tick();refresh()},2000)
  }
  if('serviceWorker' in navigator)navigator.serviceWorker.register('/sw.js')
}
start()

