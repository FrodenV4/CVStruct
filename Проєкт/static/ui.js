const $=s=>document.querySelector(s), main=$('main')
let en=localStorage.lang==='en', historyRows=[], page=0, current=null, files=[], pasted='', typing=false, mode='hybrid', busy=false, edit=false
const t=(uk,english)=>en?english:uk
const esc=s=>String(s).replaceAll('&','&amp;').replaceAll('<','&lt;').replaceAll('>','&gt;').replaceAll('"','&quot;')
const method=k=>({rules:t('Правила','Rules'),simple:t('Простий запит','Plain prompt'),llm:t('LLM зі схемою','LLM + schema'),hybrid:t('Гібридний','Hybrid'),manual:t('Вручну','Manual')})[k]
const labels=()=>t(['Ім’я та прізвище','Посада','Електронна пошта','Телефон','Місто','Посилання','Навички','Мови','Досвід роботи','Освіта','Сертифікати','Проєкти'],['Full name','Position','Email','Phone','City','Links','Skills','Languages','Experience','Education','Certificates','Projects'])
const originals=new Map()
const icons={
 moon:'M21 13a9 9 0 0 1-10-10 9 9 0 1 0 10 10Z',
 sun:'M12 2v2m0 16v2M2 12h2m16 0h2M5 5l1 1m12 12 1 1M5 19l1-1M18 6l1-1M17 12a5 5 0 1 1-10 0 5 5 0 1 1 10 0',
 hybrid:'m12 3 10 5-10 5L2 8zM2 12l10 5 10-5M2 16l10 5 10-5',
 simple:'M3 4h18v12H9l-6 5zM7 9h10m-10 3h6',
 llm:'M8 3v3m8-3v3M8 18v3m8-3v3M3 8h3m-3 8h3M18 8h3m-3 8h3M6 6h12v12H6zM10 10h4v4h-4z',
 rules:'M8 5H4v14h4M16 5h4v14h-4M9 12h.1m3 0h.1m3 0h.1',
 upload:'M12 16V3m-5 5 5-5 5 5M3 15v4q0 2 2 2h14q2 0 2-2v-4',
 run:'M5 12h14m-6-6 6 6-6 6',
 lock:'M5 10h14v11H5zM8 10V7a4 4 0 1 1 8 0v3m-4 4v3',
 file:'M5 3h9l5 5v13H5zM14 3v6h5M9 13h6m-6 4h4',
 history:'M3 11a9 9 0 1 1 2 7M3 5v6h6m3-4v5l4 2',
 experiment:'M5 20v-6m7 6V4m7 16V9'
}
const icon=k=>`<svg class="ico" viewBox="0 0 24 24" aria-hidden="true"><path d="${icons[k]}"/></svg>`
function theme(value){
 document.documentElement.dataset.theme=value
 $('#theme').innerHTML=icon(value==='dark'?'sun':'moon')
 $('#theme').title=value==='dark'?t('Світла тема','Light theme'):t('Темна тема','Dark theme')
}
$('#theme').onclick=()=>theme(localStorage.cvTheme=document.documentElement.dataset.theme==='dark'?'light':'dark')
theme(localStorage.cvTheme||(matchMedia('(prefers-color-scheme:dark)').matches?'dark':'light'))
async function api(url,method='GET',body,job=''){
 const r=await fetch(url,{method,body,headers:{'X-CV':'local','X-Job':job,...(typeof body==='string'?{'Content-Type':'application/json'}:{})}})
 if(!r.ok)throw Error(r.status===413?'12 MB':(await r.json().catch(()=>({}))).error||r.status)
 return r.json()
}
function note(msg){$('#notice').textContent=msg}
function go(n,id){
 if(busy)return
 if(edit&&!confirm(t('Скасувати незбережені зміни?','Discard unsaved changes?')))return
 current=historyRows.find(x=>x.id===id)
 page=n;edit=false;$('#lang').disabled=false;render();window.scrollTo(0,0)
}
async function render(){
 theme(document.documentElement.dataset.theme)
 document.documentElement.lang=en?'en':'uk'
 $('#lang').textContent=en?'UA':'EN'
 $('#nav').innerHTML=[t('Аналіз','Analyze'),t('Історія','History'),t('Експеримент','Experiment')].map((v,i)=>`<button class="${page===i?'on':''}" onclick="go(${i})">${icon(['file','history','experiment'][i])}${v}</button>`).join('')
 api('/status').then(s=>{$('#status').className=s.ready?'':'off';$('#status').textContent='● '+(s.ready?s.model:t('LLM недоступна','LLM offline'))})
 if(current)return result()
 if(page===2)return experiment()
 if(page===1){
 main.innerHTML=`<h1>${t('Історія аналізів','Analysis history')}</h1><p>${t('Результати збережені на цьому комп’ютері.','Results are saved on this computer.')}</p><section class="single"><input type="search" placeholder="${t('Пошук за ім’ям, навичками або файлом','Find a name, skill or file')}" oninput="filterRows(this.value)"><div id="list"></div></section>`
 return filterRows('')
 }
 main.innerHTML=`<div class="row opening"><div><h1>${t('Аналіз резюме','Resume analysis')}</h1>
 <p>${t('Завантажте резюме та перевірте знайдені дані за текстом документа.','Upload a resume and check the extracted fields against the source.')}</p></div>
 <div class="demo"><button onclick="sample()">${icon('file')}${t('Спробувати приклад','Try a sample')}</button></div></div>
 <div class="grid"><section class="upload"><div class="row"><h2><em>01</em>${t('Джерело даних','Source')}</h2><div class="switch">
 ${[t('Файл','File'),t('Текст','Text')].map((x,i)=>`<button class="${typing===!!i?'on':''}" onclick="typing=!!${i};render()">${x}</button>`).join('')}</div></div>
 ${typing?`<textarea id="paste" placeholder="${t('Вставте текст резюме…','Paste resume text…')}" oninput="pasted=this.value;$('#counter').textContent=pasted.length">${esc(pasted)}</textarea><small><span id="counter">${pasted.length}</span> / 30 000</small>`:
 `<input hidden id="file" type="file" multiple accept=".pdf,.docx,.txt,.png,.jpg,.jpeg" onchange="chooseFiles(this.files)">
 <div class="drop" onclick="$('#file').click()"><img src="/static/scan.svg" alt="">
 <h2>${files.length?esc(files.map(f=>f.name).join(', ')):t('Перетягніть резюме сюди','Drop resumes here')}</h2>
 <small>PDF, DOCX, TXT, PNG, JPG · ${t('до 11 МБ на файл','up to 11 MB per file')}</small>
 <button>${icon('upload')}${files.length?t('Змінити вибір','Change files'):t('Вибрати файли','Choose files')}</button></div>`}
 <small class="privacy">${icon('lock')}${t('Текст і результати зберігаються на цьому комп’ютері.','Text and results stay on this computer.')}</small></section>
 <section class="methods"><h2><em>02</em>${t('Метод аналізу','Analysis method')}</h2>
 <div class="options">${['hybrid','llm','simple','rules'].map((m,i)=>`<button data-mode="${m}" aria-pressed="${mode===m}" onclick="mode='${m}';render()">${icon(m)}<span>${method(m)}<small>${[t('Мовна модель і правила','Language model and rules'),t('Qwen та обов’язкова структура JSON','Qwen with enforced JSON Schema'),t('Qwen без примусової схеми','Qwen with no enforced schema'),t('Заголовки та регулярні вирази','Headings and regular expressions')][i]}</small></span><i></i></button>`).join('')}</div>
 <button class="primary wide" id="run" onclick="analyze()">${t('Проаналізувати','Analyze')}${icon('run')}</button></section></div>
 <section class="recent"><div class="row"><h2>${icon('history')}${t('Останні аналізи','Recent analyses')}</h2><button class="flat" onclick="go(1)">${t('Уся історія','View history')} ${icon('run')}</button></div>
 ${historyRows.length?entries(historyRows.slice(0,3)):`<p>${t('Після першого аналізу тут з’явиться запис.','Your first analysis will appear here.')}</p>`}</section>`
 if(!typing){
 let d=$('.drop')
 d.ondragover=e=>{e.preventDefault();d.classList.add('over')}
 d.ondragleave=()=>d.classList.remove('over')
 d.ondrop=e=>{e.preventDefault();files=[...e.dataTransfer.files];render()}
 }
}
async function sample(){
 pasted=await (await fetch('/static/'+(en?'Alex':'Olena')+'.txt')).text()
 typing=true;render()
}
function entries(rows){
 return rows.map(x=>`<button class="entry" onclick="go(${page},${x.id})"><span class="icon">${esc(x.file.split('.').pop().toUpperCase().slice(0,4))}</span><span>${esc(x.fields.name[0]?.value||x.file)}<br><small>${x.date} · ${method(x.mode)}</small></span> → </button>`).join('')||`<div class="empty"><span class="icon">≡</span><h2>${t('Записів немає','No records')}</h2>${t('Тут з’являться результати аналізу.','Your results will appear here.')}</div>`
}
function filterRows(q){$('#list').innerHTML=entries(historyRows.filter(x=>(x.file+Object.values(x.fields).flat().map(v=>v.value+' '+(v.raw||'')).join(' ')).toLowerCase().includes(q.toLowerCase())))}
async function analyze(){
 if(busy)return
 let queue=typing?[null]:files
 if(!queue.length||(typing&&!pasted.trim()))return alert(t('Додайте резюме','Add a resume'))
 busy=true;main.inert=true;$('#lang').disabled=true
 const errors=[],ok=[]
 for(let f of queue){
 note(t('Аналізую… ','Analyzing… ')+(errors.length+ok.length+1)+' / '+queue.length)
 try{
 let data=new FormData()
 if(f?.size>11*1024*1024)throw Error('11 MB')
 if(f)data.append('file',f);else data.append('text',pasted)
 data.append('mode',mode)
 const job=crypto.randomUUID()
 const poll=setInterval(async()=>{
   try{const state=await api('/progress/'+job)
   if(state.total&&busy)note(`${t('Резюме','Resume')} ${errors.length+ok.length+1}/${queue.length}  ·  ${t('Фрагмент','Chunk')} ${state.index}/${state.total}`)
   }catch{}
 },850)
 let item
 try{item=await api('/parse','POST',data,job)}finally{clearInterval(poll)}
 if(f&&['application/pdf','image/png','image/jpeg'].includes(f.type)){
   originals.set(item.id,{url:URL.createObjectURL(f),type:f.type})
 }
 historyRows.unshift(item);ok.push(item)
 }catch(e){const msg=e.message==='invalid_model_json'
   ?t('Модель повернула некоректний JSON. Виберіть «LLM зі схемою» і повторіть аналіз.','The model returned invalid JSON. Select LLM + schema and retry.')
   :e.message
 errors.push((f?.name||'CV')+' — '+msg)}
 }
 note('');busy=false;main.inert=false;$('#lang').disabled=false
 if(errors.length)alert(t('Не вдалося обробити','Could not process')+'\n'+errors.join('\n'))
 if(ok.length){files=[];pasted='';typing=false;ok.length===1?go(0,ok[0].id):go(1)}
}
function timeline(x){
 const tl=x.timeline
 if(!tl?.jobs.length)return ''
 return `<details open><summary>${t('Кар’єрний шлях','Work timeline')} · ${tl.jobs.length}</summary>
 ${tl.jobs.map(j=>`<div class="job"><small>${esc(j.period)} ${j.invalid?' ⚠':''}</small><strong>${esc([j.role,j.company].filter(Boolean).join(' · '))}</strong>${j.details.map(d=>`<p>${esc(d)}</p>`).join('')}</div>`).join('')}
 ${tl.months?`<small>${t('Місяців без повторів лише за точними датами','Unique months from month-specific dates only')} · ${tl.months}</small>`:''}</details>`
}
function review(x){
 const keys=['missing_name','missing_role','missing_phone','missing_email','email','phone','period']
 const messages=t(['Немає імені','Немає посади','Немає телефону','Немає пошти','Формат пошти','Формат телефону','Зворотний період'],['Missing name','Missing role','Missing phone','Missing email','Email format','Phone format','Reversed dates'])
 return x.review?.length?`<div class="warn">${t('Перевірте','Review')} · ${x.review.map(k=>messages[keys.indexOf(k)]).join(' · ')}</div>`:''
}
function original(x){
 const f=originals.get(x.id)
 if(!f)return ''
 return `<button class="flat" id="view" onclick="preview()">${t('Оригінал','Original')}</button>`
}
function preview(){
 const f=originals.get(current.id),src=$('.src')
 if(!f)return
 const opening=!src.hidden
 src.hidden=opening
 $('#view').textContent=opening?t('До тексту','Show text'):t('Оригінал','Original')
 $('#preview').innerHTML=opening?(f.type==='application/pdf'?`<iframe title="PDF" src="${f.url}"></iframe>`:`<img src="${f.url}" alt="CV">`):''
}
function retry(){
 pasted=current.lines.join('\n')
 typing=true;files=[];mode=current.mode;go(0)
}
function result(){
 const x=current
 $('#lang').disabled=edit
 main.innerHTML=`<div class="row"><button class="flat" onclick="go(${page})">← ${t('Назад','Back')}</button>
 <div class="actions"><button onclick="retry()">${t("Повторити аналіз","Reanalyze")}</button><button onclick="download(false)">JSON ↓</button><button onclick="download(true)">CSV ↓</button><a href="/cv/${x.id}?format=xlsx">Excel ↓</a><button class="danger" onclick="removeRow()">${t('Видалити','Delete')}</button></div></div>
 <h1 style="margin-top:20px;overflow-wrap:anywhere">${esc(x.fields.name[0]?.value||x.file)}</h1><p>${esc(x.file)} · ${x.date} · ${method(x.mode)} · ${x.seconds} s · OCR ${x.ocr} ${x.chunks?` · LLM ${x.chunks-x.failed.length}/${x.chunks}`:''}</p>
 ${review(x)}
 ${x.warnings.map(w=>`<div class="warn">${w==='partial'?t('Збій LLM у фрагментах','LLM failed on chunks')+' '+x.failed.join(', '):w==='limit'?t('Архівний неповний аналіз','Legacy partial analysis'):t('Збій LLM. Застосовано лише правила.','LLM failed. Only rules were applied.')}</div>`).join('')}
 <div class="grid equal"><section class="source"><div class="row"><h2>${t('Джерело','Source')}</h2>${original(x)}</div><div id="preview"></div><div class="src">${x.lines.map((s,i)=>`<div class="line" id="l${i}"><small>${i+1}</small>${esc(s)}</div>`).join('')}</div></section>
 <section><div class="row"><h2>${t('Структуровані дані','Structured data')}</h2><button onclick="toggleEdit()">${edit?t('Зберегти','Save'):t('Редагувати','Edit')}</button></div>
 <p>${edit?t('Одне значення на рядок.','One value per line.'):t('Натисніть значення, щоб побачити рядок джерела. Перевірте категорію вручну.','Select a value to see its source line. Check the category manually.')}</p>
 <p id="origin" class="pill">${Object.values(x.fields).filter(v=>v.length).length} / 12 ${t('полів заповнено','fields populated')}</p>
 ${edit?'':timeline(x)}
 ${Object.entries(x.fields).map(([k,vs],i)=>`<div class="field"><small>${labels()[i]}</small>${edit?`<textarea id="f${k}" rows="${Math.max(1,vs.length)}">${esc(vs.map(v=>v.value).join('\n'))}</textarea>`:vs.map(v=>`<button class="chip ${v.source}" data-evidence="${esc(v.raw||v.value)}" title="${method(v.source)}${v.raw?' · '+esc(v.raw):''}" onclick="highlight(this,${v.line},'${v.source}')">${esc(v.value)} ${v.line===null?'✎':'· '+(v.line+1)}</button>`).join('')||'—'}</div>`).join('')}</section></div>`
}
function highlight(button,i,s){
 if($('.src').hidden)preview()
 const old=$('.hit')
 if(old)old.innerHTML=`<small>${Number(old.id.slice(1))+1}</small>${esc(current.lines[Number(old.id.slice(1))])}`
 $('.hit')?.classList.remove('hit')
 $('#origin').textContent=method(s)+(i===null?'':' · #'+(i+1))
 if(i!==null){let l=$('#l'+i);l.classList.add('hit')
 const line=current.lines[i],value=button.dataset.evidence
 if(value!==button.textContent.split(' · ').slice(0,-1).join(' · ')){
  $('#origin').textContent+=' · '+t('Оригінал','Original')+' “'+value+'”'
 }
 const pos=line.toLowerCase().indexOf(value.toLowerCase())
 if(pos>=0)l.innerHTML=`<small>${i+1}</small><span>${esc(line.slice(0,pos))}<mark>${esc(line.slice(pos,pos+value.length))}</mark>${esc(line.slice(pos+value.length))}</span>`
 l.scrollIntoView({block:'center',behavior:'smooth'})}
}
async function toggleEdit(){
 if(edit){
 const body=Object.fromEntries(Object.keys(current.fields).map(k=>[k,$('#f'+k).value]))
 try{Object.assign(current,await api('/cv/'+current.id,'PUT',JSON.stringify(body)))}
 catch(e){alert(t('Зміни не збережено','Changes were not saved')+' · '+e.message);return}
 }
 edit=!edit;result()
}
async function removeRow(){
 if(!confirm(t('Видалити текст і результат з історії?','Delete text and result from history?')))return
 await api('/cv/'+current.id,'DELETE');if(originals.has(current.id)){URL.revokeObjectURL(originals.get(current.id).url);originals.delete(current.id)}
 historyRows=historyRows.filter(x=>x!==current);edit=false;go(1)
}
function download(csv){
 let data=JSON.stringify(current,null,2)
 if(csv){
 const quote=s=>'"'+String(s).replace(/^([=+@\-\t\r])/,"'$1").replaceAll('"','""')+'"'
 data='\uFEFFfield,value,method,line,original\r\n'+Object.entries(current.fields).flatMap(([k,vs])=>vs.map(v=>[k,v.value,v.source,v.line===null?'':v.line+1,v.raw||v.value].map(quote).join(','))).join('\r\n')
 }
 let a=document.createElement('a');a.href=URL.createObjectURL(new Blob([data]));a.download='CV-'+current.id+(csv?'.csv':'.json');a.click();setTimeout(()=>URL.revokeObjectURL(a.href),5000)
}
$('#lang').onclick=()=>{en=!en;localStorage.lang=en?'en':'uk';render()}
api('/history').then(rows=>{historyRows=rows;render()}).catch(e=>note(e.message))


function chooseFiles(list){files=[...list];render()}
