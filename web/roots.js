const steps=['Welcome','What are you building?','Brands','Brains','Connections','Workforce','Approvals and safety','Build my team','Done']
const tabs=['Home','Team','Brands','Connections','Approvals','Jobs','Settings']
const wizard=location.pathname==='/setup'
let cfg,p,step,tab,noticeTimer,saving=Promise.resolve(),revision=0
function notify(t){
  $('#notice').textContent=t
  clearTimeout(noticeTimer)
  noticeTimer=setTimeout(()=>$('#notice').textContent='',4500)
}
window.onunhandledrejection=e=>notify(e.reason.message)
async function api(path,data){
  const r=await fetch('/api/'+path,data?{method:'POST',headers:{'X-RootCore':'1','Content-Type':'application/json'},body:JSON.stringify(data),keepalive:JSON.stringify(data).length<16000}:{})
  const value=await r.json()
  if(!r.ok)throw Error(value.error||'Gateway unavailable')
  return value
}
function change(key,v){
  const parts=key.split('.'),last=parts.pop()
  parts.reduce((a,k)=>a[k],p)[last]=v
  if(key==='schedule'&&v==='18–20 h'){
    p.from='01:00'
    p.until='06:00'
    render()
  }
  save()
}
function save(){
  const data={profile:structuredClone(p),step}
  const id=++revision
  if($('#saved'))$('#saved').textContent='Saving…'
  saving=saving.catch(()=>{}).then(()=>api('save',data))
  saving.then(()=>{if($('#saved')&&revision===id)$('#saved').textContent='Saved'},()=>notify('Save failed. Check the gateway.'))
  return saving
}
function val(k){return k.split('.').reduce((a,b)=>a[b],p)}
function field(k,title,type='text',attr=''){
  return `<label>${esc(title)}<input type="${type}" maxlength="120" value="${esc(val(k)??'')}" ${attr} oninput="change('${k}',this.value)"></label>`
}
function choice(k,title,disabled=false){
  return `<label><input type="checkbox" ${val(k)?'checked':''} ${disabled?'disabled':''} onchange="change('${k}',this.checked)"> ${esc(title)}</label>`
}
function multi(k,values){
  return '<div class="choices">'+Object.entries(values).map(([v,title])=>`<label><input type="checkbox" ${val(k).includes(v)?'checked':''} onchange="toggle('${k}','${v}',this.checked)"> ${esc(title)}</label>`).join('')+'</div>'
}
function toggle(k,v,on){
  const next=on?[...val(k),v]:val(k).filter(x=>x!==v)
  if(k==='enabled'){
    p.enabled=next
    brains()
    save()
  }else change(k,next)
}
function select(k,title,values){
  return `<label>${title}<select onchange="change('${k}',this.value)">${values.map(x=>`<option value="${esc(x)}" ${val(k)===x?'selected':''}>${esc(x||'Local discovery')}</option>`).join('')}</select></label>`
}
function brandCount(n){
  n=Math.min(50,Math.max(0,Math.floor(+n||0)))
  while(p.brands.length<n)p.brands.push({name:'',colour:'#e2b75a',platforms:[],posts:1,auto:0})
  p.brands.length=n
  save()
  render()
}
function brandFields(){
  return `<label>How many brands?<input type="number" min="0" max="50" value="${p.brands.length}" onchange="brandCount(this.value)"></label>`+
    p.brands.map((v,i)=>{
      const k='brands.'+i+'.'
      return '<article><h3>Brand '+(i+1)+'</h3><div class="grid">'+field(k+'name','Name')+field(k+'niche','Niche')+
        field(k+'colour','Colour','color')+field(k+'tone','Tone of voice')+field(k+'posts','Posts per day','number','min="0" max="100"')+
        field(k+'lead','Lead name (optional)')+'</div>Platforms'+multi(k+'platforms',Object.fromEntries(cfg.platforms.map(x=>[x,x])))+'</article>'
    }).join('')
}
function credentials(x,i,cloud=false){
  const saved=cfg.saved[x.name]||[]
  return `<details id="cred${i}"><summary>${esc(x.name)} <small>${saved.length?'•••• stored':''}</small></summary>
  ${x.fields.map(k=>`<label>${esc(k)}<input type="password" autocomplete="new-password" placeholder="${saved.includes(k)?'••••••••':'Enter value'}"></label>`).join('')}
  <div class="actions"><button onclick="storeFields(${i})">Save</button><button class="secondary" onclick="storeFields(${i},true)">Forget</button>
  ${cloud?'':`<button onclick="testConnection(${i})">Test</button><a target="_blank" rel="noopener" href="${x.docs}">Docs ↗</a>
  ${!wizard&&x.read?`<button onclick="queueRead(${i})">Request read</button>`:''}`}</div>
  <span role="status"></span></details>`
}
function entry(i){return i<100?cfg.catalog[i]:{name:cfg.cloud[i-100],fields:['Key']}}
async function storeFields(i,clear=false){
  const x=entry(i),el=$('#cred'+i)
  const values=Object.fromEntries([...el.querySelectorAll('input')].map((v,j)=>[x.fields[j],v.value]))
  cfg.saved=(await api('credentials',{name:x.name,values,clear})).saved
  el.outerHTML=credentials(x,i,i>=100)
  $('#cred'+i).open=true
  if(i>=100){
    toggle('enabled',x.name,!!cfg.saved[x.name])
  }
  $('#cred'+i+' span').textContent=cfg.saved[x.name]?'Saved locally':'No values stored'
}
async function testConnection(i){
  await storeFields(i)
  const el=$('#cred'+i+' span')
  el.textContent='Testing…'
  try{
    const r=await api('test',{name:entry(i).name})
    el.className='ok'
    el.textContent='✓ '+r.message
  }catch(e){el.textContent=e.message}
}
function connections(){
  return '<p>All fields are masked. Tests use authenticated reads where supported. Other tests only check provider reachability and required fields. Webhooks and MCP commands never run here.</p>'+cfg.catalog.map((x,i)=>credentials(x,i)).join('')
}
function brains(){
  const options=[...cfg.local,'ChatGPT',...cfg.cloud.filter(x=>cfg.saved[x])]
  p.enabled=[...new Set(p.enabled.filter(x=>options.includes(x)))]
  for(const k of ['main','backup'])if(!p.enabled.includes(p[k]))p[k]=''
  $('#brains').innerHTML=multi('enabled',Object.fromEntries(options.map(x=>[x,x+(cfg.found?.[x]?' · '+cfg.found[x]:'')])))+
    '<div class="grid">'+select('main','Main brain',['',...p.enabled])+select('backup','Backup brain',['',...p.enabled])+'</div>'
}
async function detect(){
  cfg.found=await api('detect',{})
  if(step!==3)return
  if(!p.scanned && !p.main && !p.backup){
    p.enabled.push(...Object.keys(cfg.found),...cfg.cloud.filter(x=>cfg.saved[x]))
    p.main=p.main||Object.keys(cfg.found)[0]||''
    p.backup=p.backup||Object.keys(cfg.found).find(x=>x!==p.main)||''
    p.scanned=true
  }
  brains()
  $('#scan').textContent=Object.keys(cfg.found).length+' detected'
  save()
}
function chart(team,parent=''){
  return team.filter(x=>x.parent===parent).map((x,i)=>`<div class="branch"><div class="node" style="--c:${x.colour};animation-delay:${i*65}ms"><b>${esc(x.name)}</b> · ${esc(x.role)} ${esc(x.brand)}<span>${esc(x.word||x.words.loading)}</span></div>${chart(team,x.id)}</div>`).join('')
}
async function render(){
  const w=$('#wizard')
  w.hidden=false
  w.innerHTML=`<div class="actions muted">ROOTS &nbsp; / &nbsp; ${step+1} of 9 <span id="saved" style="margin-left:auto"></span></div>
    <progress value="${step+1}" max="9"></progress><h1>${steps[step]}</h1><div id="fields"></div>
    <div class="actions">${step>0&&step<8?'<button class="secondary" onclick="go(-1)">Back</button>':''}
    ${step<8?`<button style="margin-left:auto" onclick="go(1)">${step===7?'Build my team':'Next →'}</button>`:''}</div>`
  const f=$('#fields')
  switch(step){
    case 0:f.innerHTML='<p>I’m Titan, your CEO root. Tell me what you’re building and I’ll put your team together.</p>'+field('company','Company name')+field('owner','What should I call you?');break
    case 1:f.innerHTML=multi('types',cfg.types)+'<label>Your goal<textarea rows="5" maxlength="2000" oninput="change(\'goal\',this.value)">'+esc(p.goal||'')+'</textarea></label>';break
    case 2:f.innerHTML=brandFields();break
    case 3:
      f.innerHTML=`<p>${cfg.ram?cfg.ram+' GB RAM':'RAM unknown'} · Try ${cfg.ram>=32?'a 14B':cfg.ram>=16?'a 7B':'a 1–3B'} quantised local model first.</p>
      <span id="scan">Checking local servers and Codex…</span><div id="brains"></div>
      <p>Fallback uses enabled local servers. Selected cloud brains can receive your profile, prompts and history and may incur charges, including scheduled work.</p>`+
      cfg.cloud.map((x,i)=>credentials(entry(100+i),100+i,true)).join('')
      brains();detect();break
    case 4:f.innerHTML=connections();break
    case 5:f.innerHTML=select('schedule','Background workers',cfg.schedules)+'<div class="grid">'+field('from','Quiet from','time')+field('until','Until','time')+'</div><p>Equal times disable quiet hours. The longest schedule runs hourly. Set 4–6 quiet hours for 18–20 active hours.</p>'+field('heavy','Maximum simultaneous heavy jobs','number','min="1" max="1" readonly')+choice('silent','Silent mode · always on, no worker windows',true);break
    case 6:f.innerHTML='<p>Require my OK for</p>'+choice('posting','Posting')+choice('spending','Spending',true)+choice('emailing','Emailing')+choice('deleting','Deleting',true)+p.brands.map((x,i)=>field('brands.'+i+'.auto',x.name+' auto-approve %','number','min="0" max="30"')).join('')+choice('evolution','RootGrowth · plant new seeds each season')+'<p>Auto-approval applies only to internal brand drafts. This release keeps external work in review and never publishes or spends.</p>';break
    case 7:{
      const preview=await api('preview',{profile:p})
      f.innerHTML='<p>'+preview.team.length+' teammates · '+esc(p.schedule)+' schedule · '+esc(p.main||'Local discovery')+'</p>'+
        (p.schedule!=='none'?'<p class="warn">Scheduled work starts at the next active moment and may incur model charges.</p>':'')+chart(preview.team)
      break
    }
    case 8:f.innerHTML=`<h2>${esc(p.company)}</h2><p>${p.brands.length} brands · ${cfg.count} teammates including four roots · ${esc(p.schedule)} schedule</p><div class="actions"><a href="/"><button>Talk to Titan</button></a></div>`;break
  }
}
async function go(dir){
  if(dir>0){
    if(step===0&&!p.company?.trim())return notify('Enter your company name.')
    if(step===1&&!p.types.length)return notify('Choose at least one business type.')
    if(step===2&&p.brands.some(x=>!x.name.trim()))return notify('Name each brand.')
    if(![...document.querySelectorAll('#fields input')].every(x=>x.reportValidity()))return
  }
  if($('#wizard').dataset.moving)return
  $('#wizard').dataset.moving='1'
  try{
  await saving
  if(step===3&&dir>0&&((p.main&&p.main===p.backup)||(!p.main&&p.backup)))return notify('Choose a main brain and a different backup.')
  if(step===7&&dir>0)cfg.count=(await api('build',{profile:p})).team.length
  step+=dir
  if(step<8)save()
  render()
  scrollTo(0,0)
  }finally{delete $('#wizard').dataset.moving}
}

async function queueRead(i){
  await api('draft',{action:'read',detail:entry(i).name})
  show('Approvals')
}
async function decide(id,approve){
  await api('decision',{id,approve})
  refresh()
}
async function draft(){
  await api('draft',{action:$('#action').value,detail:$('#detail').value})
  $('#detail').value=''
  refresh()
}
async function refresh(){
  const current=tab
  if(current==='Team'){
    const state=await api('status')
    if(tab===current)$('#list').innerHTML=chart(state.team)
  }
  if(current==='Approvals'||current==='Jobs'){
    const rows=await api(current.toLowerCase())
    if(tab===current)$('#list').innerHTML=rows.map(x=>`<article><small>#${x.id} · ${x.created} · ${esc(x.status)}</small>
      <h3>${esc(x.action||x.root+' · '+x.kind)} ${esc(x.model||'')}</h3><div class="result">${esc(x.detail||x.input)}\n${esc(x.result||'')}</div>
      ${x.status==='pending'?`<div class="actions"><button onclick="decide(${x.id},true)">Approve${x.action==='read'?' read':''}</button><button class="secondary" onclick="decide(${x.id},false)">Reject</button></div>`:''}</article>`).join('')||'<p>Nothing here yet.</p>'
  }
}
function show(name){
  tab=name
  $('nav').hidden=false
  $('nav').innerHTML=tabs.map(x=>`<button class="${name===x?'active':''}" onclick="show('${x}')">${x}</button>`).join('')
  $('#home').hidden=name!=='Home'
  const other=$('#other')
  other.hidden=name==='Home'
  const profile=st.profile
  let body=''
  if(name==='Brands')body='<div class="grid">'+profile.brands.map(x=>`<article style="border-top:3px solid ${x.colour}"><h2>${esc(x.name)}</h2>${esc(x.niche)} · ${esc(x.tone)}<p>${esc(x.platforms.join(', '))}</p>${x.posts} posts/day · ${x.auto}% auto-approve</article>`).join('')+'</div><a href="/setup?step=2">Edit brands</a>'
  if(name==='Connections')body=connections()
  if(name==='Settings')body='<p>Revisit any step. Build the team again to apply profile changes.</p>'+steps.slice(0,8).map((x,i)=>`<article><a href="/setup?step=${i}">${i+1}. ${x}</a></article>`).join('')
  if(name==='Approvals')body=`<p>Approved reads contact the provider. Other approvals record your decision only.</p>
    <select id="action">${['draft','posting','spending','emailing','deleting'].map(x=>'<option>'+x+'</option>').join('')}</select>
    <textarea id="detail" placeholder="Describe the proposed action"></textarea><button onclick="draft()">Queue for review</button>`
  if(name==='Jobs')body=`<button onclick="api('check',{}).then(refresh)">Run silent test</button> · ${esc(profile.schedule)} schedule · quiet ${profile.from}–${profile.until}`
  other.innerHTML='<h1>'+name+'</h1>'+body+'<div id="list"></div>'
  refresh()
}
async function start(){
  cfg=await api('setup')
  p={types:[],brands:[],enabled:[],schedule:'none',from:'22:00',until:'06:00',heavy:1,silent:true,posting:true,spending:true,emailing:true,deleting:true,...cfg.profile}
  if(wizard){
    step=Number(new URLSearchParams(location.search).get('step')??cfg.step)
    if(!Number.isInteger(step)||step<0||step>7)step=0
    if(location.search)await save()
    history.replaceState(null,'','/setup')
    render()
  }else{
    await tick()
    show('Home')
    setInterval(()=>{tick();refresh()},1800)
  }
}
start()

