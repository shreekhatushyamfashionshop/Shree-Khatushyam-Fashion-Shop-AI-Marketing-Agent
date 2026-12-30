
const $=id=>document.getElementById(id);
const categories=["Mens Wear","Kids Wear","Girls Wear","Sarees"];
let apiBase=localStorage.getItem("skf_api")||"",token=localStorage.getItem("skf_token")||"",lastPreview=null;

function show(v){
document.querySelectorAll('.view').forEach(x=>x.classList.toggle('hidden',x.id!==v));
document.querySelectorAll('.tab').forEach(x=>x.classList.toggle('active',x.dataset.view===v));
if(v==='customers')loadCustomers();
if(v==='history')loadHistory();
}

document.querySelectorAll('.tab').forEach(b=>b.onclick=()=>show(b.dataset.view));
document.querySelectorAll('[data-goto]').forEach(b=>b.onclick=()=>show(b.dataset.goto));

function setStatus(t){$('setupStatus').textContent=t}

async function request(path,opts={}){
if(!apiBase)throw Error('पहले Settings में Backend API URL सेट करें।');
const headers=opts.headers||{};
if(token)headers.Authorization='Bearer '+token;
opts.headers=headers;
const r=await fetch(apiBase.replace(/\/$/,'')+path,opts);
let d={};
try{d=await r.json()}catch{}
if(!r.ok)throw Error(d.error||('HTTP '+r.status));
return d;
}

$('saveSettings').onclick=async()=>{
apiBase=$('apiBase').value.trim().replace(/\/$/,'');
const password=$('adminPassword').value;
if(!apiBase||!password){
setStatus('Backend URL और password दोनों भरें।');
return;
}
try{
const r=await fetch(apiBase+'/api/login',{
method:'POST',
headers:{'Content-Type':'application/json'},
body:JSON.stringify({password})
});
const d=await r.json();
if(!r.ok)throw Error(d.error||'Login failed');
token=d.token;
localStorage.setItem('skf_api',apiBase);
localStorage.setItem('skf_token',token);
setStatus('Backend connected successfully.');
await refreshStats();
}catch(e){
setStatus('Connect नहीं हुआ: '+e.message);
}
};

$('apiBase').value=apiBase;

$('logout').onclick=()=>{
token='';
localStorage.removeItem('skf_token');
setStatus('Logged out.');
};

$('customerForm').onsubmit=async e=>{
e.preventDefault();
try{
const d=await request('/api/customers',{
method:'POST',
headers:{'Content-Type':'application/json'},
body:JSON.stringify({
name:$('customerName').value.trim(),
phone:$('customerPhone').value.trim(),
category:$('customerCategory').value
})
});
alert(d.message||'ग्राहक सेव हो गया।');
e.target.reset();
await loadCustomers();
await refreshStats();
}catch(err){
alert(err.message);
}
};

async function loadCustomers(){
try{
const d=await request('/api/customers');
$('customerList').innerHTML=d.customers.map(c=>`<article class="item"><b>${esc(c.name)}</b><p>${esc(c.phone_masked)} · ${esc(c.category)}</p><span class="tag">${esc(c.consent_status)}</span></article>`).join('')||'<p class="muted">अभी कोई ग्राहक नहीं है।</p>';
}catch(e){
$('customerList').innerHTML='<p class="muted">'+esc(e.message)+'</p>';
}
}

$('exportCustomers').onclick=async()=>{
try{
const d=await request('/api/customers/export');
const blob=new Blob([d.csv],{type:'text/csv;charset=utf-8'});
download(blob,'skf-customers.csv');
}catch(e){
alert(e.message);
}
};

$('contentType').onchange=()=>{
$('mediaLabel').classList.toggle('hidden',$('contentType').value==='text');
$('campaignMedia').required=$('contentType').value!=='text';
};

$('previewCampaign').onclick=async()=>{
try{
const d=await request('/api/campaigns/preview',{
method:'POST',
headers:{'Content-Type':'application/json'},
body:JSON.stringify({category:$('campaignCategory').value})
});
lastPreview=d;
$('previewResult').classList.remove('hidden');
$('previewResult').textContent=`${d.category}: ${d.eligible_count} opted-in customers eligible. Pending consent/opt-out customers शामिल नहीं हैं.`;
$('approveCampaign').checked=false;
}catch(e){
alert(e.message);
}
};

$('campaignForm').onsubmit=async e=>{
e.preventDefault();
if(!$('approveCampaign').checked){
alert('कृपया campaign approval checkbox चुनें।');
return;
}
if(!lastPreview||lastPreview.category!==$('campaignCategory').value){
alert('पहले Eligible customers देखें।');
return;
}
const type=$('contentType').value;
const fd=new FormData();
fd.append('category',$('campaignCategory').value);
fd.append('content_type',type);
fd.append('message',$('campaignMessage').value.trim());
if(type!=='text'){
const f=$('campaignMedia').files[0];
if(!f){
alert('Poster या video चुनें।');
return;
}
fd.append('media',f);
}
try{
const d=await request('/api/campaigns/send',{method:'POST',body:fd});
alert(d.message||'Campaign queue हो गया।');
lastPreview=null;
$('previewResult').classList.add('hidden');
$('approveCampaign').checked=false;
show('history');
}catch(err){
alert(err.message);
}
};

async function loadHistory(){
try{
const d=await request('/api/campaigns');
$('historyList').innerHTML=d.campaigns.map(c=>`<article class="item"><b>${esc(c.category)} · ${esc(c.content_type)}</b><p>${esc(c.message||'')}</p><p>कुल: ${c.total} · Sent: ${c.sent} · Failed: ${c.failed} · Pending: ${c.pending}</p><span class="tag">${esc(c.status)}</span><p class="muted small">${esc(c.created_at)}</p></article>`).join('')||'<p class="muted">अभी कोई campaign नहीं है।</p>';
}catch(e){
$('historyList').innerHTML='<p class="muted">'+esc(e.message)+'</p>';
}
}

$('refreshHistory').onclick=loadHistory;

async function refreshStats(){
try{
const d=await request('/api/stats');
$('totalCustomers').textContent=d.total_customers;
$('optedInCustomers').textContent=d.opted_in_customers;
$('campaignCount').textContent=d.campaign_count;
}catch{}
}

function esc(s=''){
return String(s).replace(/[&<>"']/g,c=>({'&':'&amp;','<':'&lt;','>':'&gt;','"':'&quot;',"'":'&#39;'}[c]));
}

function download(blob,name){
const a=document.createElement('a');
a.href=URL.createObjectURL(blob);
a.download=name;
a.click();
URL.revokeObjectURL(a.href);
}

$('connection').textContent=navigator.onLine?'कनेक्शन':'ऑफलाइन';
window.addEventListener('online',()=>$('connection').textContent='कनेक्शन');
window.addEventListener('offline',()=>$('connection').textContent='ऑफलाइन');

if('serviceWorker'in navigator){
window.addEventListener('load',()=>navigator.serviceWorker.register('./sw.js').catch(()=>{}));
}

if(token){
refreshStats();
}
