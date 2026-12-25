PAGE = """<!doctype html><html lang="en"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1">
<title>EvalTrack</title><style>
body{font-family:system-ui,sans-serif;max-width:840px;margin:22px auto;padding:0 14px;background:#f7f6f2;color:#1f2421}
h1{margin:0 0 2px;font-size:22px}h2{font-size:15px;margin:0 0 8px}
small{color:#6b7370}.card{background:#fff;border-radius:12px;padding:14px;margin:12px 0;box-shadow:0 1px 4px #0001}
input,select,textarea{padding:7px;border:1px solid #d5d8d2;border-radius:7px;background:#fff;color:#1f2421;box-sizing:border-box;font:inherit}
button{padding:8px 13px;border:0;border-radius:7px;background:#2f6f5e;color:#fff;cursor:pointer;margin:6px 6px 0 0}
button.alt{background:#dde3df;color:#1f2421}
table{width:100%;border-collapse:collapse;font-size:14px}td,th{padding:5px 6px;border-bottom:1px solid #eceee9;text-align:left}
th{color:#6b7370;font-weight:500}
.kpis{display:flex;gap:10px;flex-wrap:wrap}.kpi{background:#f2f5f2;border-radius:9px;padding:9px 12px;min-width:120px}
.kpi b{display:block;font-size:19px}.kpi span{color:#6b7370;font-size:12px}
#msg{color:#a3240f;min-height:1.2em;margin-top:6px}
.pass{color:#1f7a4d;font-weight:600}.fail{color:#a3240f;font-weight:600}
label{display:block;font-size:14px;color:#47504d}
input{width:100%;max-width:100%;min-width:0}
input,button{min-height:44px}button:disabled{opacity:.6}
.card{overflow-wrap:anywhere}.kpi{min-width:0}th{color:#47504d}
@media(max-width:460px){#ct{table-layout:fixed}#ct td,#ct th{padding:5px 2px}}
</style></head><body>
<h1>EvalTrack</h1><small>Score AI responses on a weighted rubric, measure rater agreement, generate prompt variations. Synthetic demo, AI-assisted project.</small>

<div class="card"><h2>Rubric scoring</h2>
<table id="ct"><thead><tr><th>Criterion</th><th>Weight</th><th>Score (1-5)</th></tr></thead><tbody></tbody></table>
<div style="margin-top:8px"><label for="thr">Pass threshold</label><input id="thr" type="number" value="3.5" step="0.1" min="1" max="5" style="width:110px"></div>
<button id="score">Score response</button></div>

<div class="card"><h2>Rater agreement</h2>
<div style="display:flex;gap:8px;flex-wrap:wrap">
<div style="flex:1;min-width:200px"><label for="ra">Rater A (1-5, comma separated)</label><input id="ra" value="5,4,3,4,5,2"></div>
<div style="flex:1;min-width:200px"><label for="rb">Rater B</label><input id="rb" value="5,4,3,3,5,2"></div>
</div><button id="agree">Compare raters</button></div>

<div class="card"><h2>Prompt variations</h2>
<div style="display:flex;gap:8px;flex-wrap:wrap"><div style="flex:2;min-width:220px"><label for="pr">Prompt</label><input id="pr" value="Summarise the refund policy"></div>
<div style="flex:1;min-width:80px"><label for="pn">How many</label><input id="pn" type="number" value="4" min="1" max="8"></div></div>
<button id="vary">Generate</button></div>

<div class="card" id="out" role="status" style="display:none"><h2>Result</h2><div class="kpis" id="kpis"></div><div id="detail" style="margin-top:10px"></div></div>
<div id="msg" role="alert"></div>
<script>
const crit=[["relevance",2],["clarity",1],["accuracy",1]];
const esc=s=>String(s).replace(/[&<>"]/g,c=>({'&':'&amp;','<':'&lt;','>':'&gt;','"':'&quot;'}[c]));
const msg=t=>document.getElementById('msg').textContent=t||'';
function draw(){document.querySelector('#ct tbody').innerHTML=crit.map((c,i)=>
'<tr><td>'+esc(c[0])+'</td><td><input data-i="'+i+'" data-k="w" aria-label="'+c[0]+' weight" type="number" step="any" min="0"  value="'+c[1]+'" style="width:80px"></td>'+
'<td><input data-i="'+i+'" data-k="s" aria-label="'+c[0]+' score" type="number" min="1" max="5" value="4" style="width:80px"></td></tr>').join('')}
draw();
document.querySelector('#ct').oninput=e=>{const i=+e.target.dataset.i,k=e.target.dataset.k;if(Number.isInteger(i)&&k==='w')crit[i][1]=+e.target.value};
const api=async(u,b)=>{const r=await fetch(u,{method:'POST',headers:{'Content-Type':'application/json'},body:JSON.stringify(b)});
const j=await r.json();if(!r.ok)throw new Error(j.error);return j};
const field=id=>document.getElementById(id).value;
function action(id,handler){
  const button=document.getElementById(id);
  button.onclick=async()=>{
    if(button.disabled)return;
    const controls=document.querySelectorAll('button:enabled');
    controls.forEach(el=>el.disabled=true);
    msg();
    try{await handler()}
    catch(e){msg(e.message);button.disabled=false;button.focus()}
    finally{controls.forEach(el=>el.disabled=false)}
  }
}
const kpi=(k,v)=>'<div class="kpi"><b>'+v+'</b><span>'+k+'</span></div>';
function show(kpis,detail){document.getElementById('out').style.display='';
document.getElementById('kpis').innerHTML=kpis;document.getElementById('detail').innerHTML=detail||''}
action('score',async()=>{
document.getElementById('out').style.display='none';
const ratings={};document.querySelectorAll('#ct tbody input[data-k=s]').forEach((el,i)=>ratings[crit[i][0]]=+el.value);
const d=await api('/api/score',{criteria:crit.map(c=>({name:c[0],weight:c[1]})),ratings:ratings,threshold:+field('thr')});
show(kpi('Weighted score',d.weighted_score.toFixed(4))+kpi('Verdict',d.passes?'Pass':'Below threshold')+kpi('Weakest',d.weakest_criterion),
'<table><tr><th>Criterion</th><th>Weight</th><th>Score</th></tr>'+d.per_criterion.map(c=>'<tr><td>'+esc(c.name)+'</td><td>'+c.weight+'</td><td>'+c.score+'</td></tr>').join('')+'</table><button id="download" class="alt">Download scores CSV</button>');
action('download',async()=>{
  const rows=d.per_criterion.map(c=>({response_id:'current',criterion:c.name,score:c.score,note:'Weight '+c.weight}));
  const result=await fetch('/api/export.csv',{method:'POST',headers:{'Content-Type':'application/json'},body:JSON.stringify({rows})});
  if(!result.ok)throw new Error('Download failed. Try again.');
  const link=document.createElement('a');
  link.href=URL.createObjectURL(await result.blob());
  link.download='evaltrack.csv';
  link.click();
  setTimeout(()=>URL.revokeObjectURL(link.href),30000);
});
});
action('agree',async()=>{
document.getElementById('out').style.display='none';
const a=field('ra').split(',').map(x=>+x.trim()),b=field('rb').split(',').map(x=>+x.trim());
const d=await api('/api/agreement',{rater_a:a,rater_b:b});
const formatKappa=value=>value==null?'Undefined':value.toFixed(3);
show(kpi("Cohen's kappa",formatKappa(d.cohens_kappa))+kpi('Linear kappa',formatKappa(d.linear_weighted_kappa))+kpi('Quadratic kappa',formatKappa(d.quadratic_weighted_kappa))+kpi('Agreement',(d.percent_agreement*100).toFixed(1)+'%')+kpi('Expected',(d.expected_agreement*100).toFixed(1)+'%'),
'<small>'+d.n+' paired ratings. '+esc(d.note||'Weighted kappa gives partial credit for nearby ratings.')+'</small>'+
(d.disagreements.length?'<h2>Review mismatches</h2><table><tr><th>Row</th><th>Rater A</th><th>Rater B</th><th>Gap</th></tr>'+
d.disagreements.map(r=>'<tr><td>'+r.row+'</td><td>'+r.a+'</td><td>'+r.b+'</td><td>'+r.gap+'</td></tr>').join('')+'</table>':'<p>Every pair agrees.</p>'))});
action('vary',async()=>{
document.getElementById('out').style.display='none';
const d=await api('/api/variations',{prompt:field('pr'),n:+field('pn'),seed:7});
show(kpi('Cases',d.count),'<table><tr><th>Kind</th><th>Text</th></tr>'+d.cases.map(c=>'<tr><td>'+c.kind+'</td><td>'+esc(c.text)+'</td></tr>').join('')+'</table>')});
</script></body></html>"""
