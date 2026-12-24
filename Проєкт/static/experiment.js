// Only saved synthetic cases are loaded here. History never enters the score.
let cohort = 'control', activeSample = 1, requestNumber=0
const modeOrder=['rules','simple','llm','hybrid']
const cohorts=()=>({
 control:t('Контрольна вибірка','Holdout'),
 development:t('Розробка','Development'),
 documents:t('PDF та скан','PDF and scan')
})
const cohortInfo=()=>({
 control:t('Нові синтетичні профілі. Алгоритми зафіксовано до тестування.','New synthetic profiles. Methods were fixed before testing.'),
 development:t('Шаблони цих текстів використовувалися під час розробки правил.','These templates were used when developing the rules.'),
 documents:t('Два PDF та один PNG. Відомі приклади для перевірки верстки й OCR.','Two PDFs and a PNG. Known cases for checking layout and OCR.')
})
const scoredKeys=['name','role','location','email','skills']
function diff(a,b){return a.filter(v=>!b.some(w=>w.toLowerCase()===v.toLowerCase()))}
function pairs(row,k){
 const gold=row.gold[k],found=row.fields[k].map(v=>v.value)
 return {gold,found,miss:diff(gold,found),extra:diff(found,gold)}
}
function fieldF1(rows,k){
 let tp=0,fp=0,fn=0
 for(const r of rows){
  const {gold,miss,extra}=pairs(r,k)
  tp+=gold.length-miss.length;fp+=extra.length;fn+=miss.length
 }
 return 2*tp+fp+fn?((200*tp)/(2*tp+fp+fn)).toFixed(1)+'%':'—'
}
function changeSet(k){cohort=k;activeSample=1;experiment()}
async function experiment(){
 const seq=++requestNumber
 const sections=Object.keys(cohorts()).map(k=>`<button class="${k===cohort?'on':''}" onclick="changeSet('${k}')">${cohorts()[k]}</button>`).join('')
 main.innerHTML=`<div class="row"><h1>${t('Порівняння методів','Method comparison')}</h1><div class="switch cohorts">${sections}</div></div><div id="data"></div>`
 let m
 try{m=await api('/static/'+cohort+'.json')}
 catch{
  if($('#data')&&seq===requestNumber)$('#data').innerHTML=`<p>${t('Результати ще не збережено. Запустіть evaluate.py.','No saved results. Run evaluate.py.')}</p>`
  return
 }
 if(seq!==requestNumber||page!==2||!$('#data'))return
 const byMode=modeOrder.map(k=>m.rows.filter(r=>r.mode===k))
 const failures=m.rows.filter(r=>r.warnings.length).length
 const cases=m.rows.filter(r=>r.fp+r.fn)
 const fieldNames=[0,1,4,2,6].map(i=>labels()[i])
 const num=n=>Number(n).toFixed(3)
 const label=k=>esc(method(k))
 $('#data').innerHTML=`<p>${cohortInfo()[cohort]} · N = ${m.count} · ${esc(m.model)}</p>
 <div class="stats">${m.summary.map(r=>`<section><h2>${icon(r[0])} ${label(r[0])}</h2><strong>${(r[6]*100).toFixed(1)}% <small>micro-F1</small></strong><progress max="1" value="${r[6]}"></progress></section>`).join('')}</div>
 <section class="single"><div class="row"><h2>${t('Зведені результати','Results')}</h2><a download href="/static/${cohort}.json">JSON ↓</a></div>
 <table><thead><tr><th>${t('Метод','Method')}</th><th>TP</th><th>FP</th><th>FN</th><th>Precision</th><th>Recall</th><th>F1</th><th>${t('Середнє, с','Mean, s')}</th></tr></thead>
 <tbody>${m.summary.map(r=>`<tr><td>${label(r[0])}</td>${r.slice(1).map((v,i)=>`<td>${i<3?v:i===6&&v===0?'&lt;0.001':num(v)}</td>`).join('')}</tr>`).join('')}</tbody></table>
 <p>${t('Точний збіг пари «поле, значення» без урахування регістру. Час без читання файлів та OCR. Збої враховано як порожні відповіді.','Exact case-insensitive field and value match. Time excludes file reading and OCR. Failures count as empty responses.')} · ${t('Збоїв','Failures')} ${failures}</p>
 <p>${t('Оцінено лише п’ять полів. Результат не можна переносити на всі резюме.','Only five fields are scored. Results cannot be generalized to all resumes.')}</p>
 <details open><summary>${t('F1 за полями','F1 by field')}</summary>
 <table><tr><th>${t('Поле','Field')}</th>${modeOrder.map(k=>`<th>${label(k)}</th>`).join('')}</tr>
 ${scoredKeys.map((k,i)=>`<tr><td>${fieldNames[i]}</td>${byMode.map(group=>`<td>${fieldF1(group,k)}</td>`).join('')}</tr>`).join('')}</table></details></section>
 <section class="single"><h2>${t('Порівняти одне резюме','Compare one resume')}</h2>
 <select id="samplePick">${byMode[0].map(r=>`<option value="${r.sample}">${r.sample} · ${esc(r.gold.name[0])}</option>`).join('')}</select>
 <div id="sampleTable"></div>
 <details id="errors"><summary>${t('Розбір помилок','Error analysis')} · ${cases.length}</summary>
 ${cases.length?`<select id="case">${cases.map((r,i)=>`<option value="${i}">${label(r.mode)} · ${esc(r.gold.name[0])} ${r.warnings.length?'⚠':''} · FP ${r.fp} / FN ${r.fn}</option>`).join('')}</select><div id="diff"></div>`:t('Помилок у п’яти полях немає.','No errors in the five fields.')}</details></section>`
 const show=()=>{
  const sample=m.rows.filter(r=>r.sample===activeSample)
  const cell=vs=>vs.map(esc).join(', ')||'—'
  $('#sampleTable').innerHTML=`<pre>${esc(sample[0].text)}</pre><table><tr><th>${t('Поле','Field')}</th><th>${t('Еталон','Reference')}</th>${modeOrder.map(k=>`<th>${label(k)}</th>`).join('')}</tr>
  ${scoredKeys.map((k,i)=>`<tr><td>${fieldNames[i]}</td><td>${cell(sample[0].gold[k])}</td>${modeOrder.map(mode=>{
   const {miss,extra,found}=pairs(sample.find(r=>r.mode===mode),k)
   return `<td class="${miss.length+extra.length?'mismatch':''}">${miss.length+extra.length?'⚠ ':''}${cell(found)}</td>`
  }).join('')}</tr>`).join('')}</table>`
 }
 $('#samplePick').value=activeSample
 $('#samplePick').onchange=e=>{activeSample=Number(e.target.value);show()}
 show()
 if(!cases.length)return
 const showCase=()=>{
  const r=cases[Number($('#case').value)]
  $('#diff').innerHTML=`${r.warnings.length?t('Збій моделі. Враховано як порожню відповідь.','Model failure. Scored as an empty response.'):''}<pre>${esc(r.text)}</pre><table><tr><th>${t('Поле','Field')}</th><th>${t('Пропущено','Missing')} (FN)</th><th>${t('Зайве','Extra')} (FP)</th></tr>${scoredKeys.map((k,i)=>{
   const {miss,extra}=pairs(r,k)
   return `<tr><td>${fieldNames[i]}</td><td>${miss.map(esc).join(', ')||'—'}</td><td>${extra.map(esc).join(', ')||'—'}</td></tr>`
  }).join('')}</table>`
 }
 $('#case').onchange=showCase
 showCase()
}

