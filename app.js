const $=id=>document.getElementById(id);
const KEY="skf-agent-v1";
let db=load(), posterReady=false;
function load(){try{return JSON.parse(localStorage.getItem(KEY))||{customers:[],offers:[],feedback:[]}}catch{return{customers:[],offers:[],feedback:[]}}}
function save(){localStorage.setItem(KEY,JSON.stringify(db));render()}
function esc(s=""){return String(s).replace(/[&<>"']/g,c=>({"&":"&amp;","<":"&lt;",">":"&gt;",'"':"&quot;","'":"&#39;"}[c]))}
function show(view){document.querySelectorAll(".view").forEach(v=>v.classList.toggle("hidden",v.id!==view));document.querySelectorAll(".tab").forEach(b=>b.classList.toggle("active",b.dataset.view===view));}
document.querySelectorAll(".tab").forEach(b=>b.addEventListener("click",()=>show(b.dataset.view)));
document.querySelectorAll("[data-goto]").forEach(b=>b.addEventListener("click",()=>show(b.dataset.goto)));
$("customerForm").addEventListener("submit",e=>{e.preventDefault();const name=$("customerName").value.trim(),phone=$("customerPhone").value.trim();if(!name)return;if(phone&&!/^[0-9+() -]{8,16}$/.test(phone)){alert("मोबाइल नंबर जाँचें।");return}db.customers.unshift({id:crypto.randomUUID(),name,phone,category:$("customerCategory").value,consent:$("customerConsent").checked,created:new Date().toISOString()});e.target.reset();save()});
$("offerForm").addEventListener("submit",e=>{e.preventDefault();db.offers.unshift({id:crypto.randomUUID(),name:$("offerName").value.trim(),category:$("offerCategory").value,details:$("offerDetails").value.trim(),expiry:$("offerExpiry").value});e.target.reset();save()});
$("feedbackForm").addEventListener("submit",e=>{e.preventDefault();db.feedback.unshift({id:crypto.randomUUID(),name:$("feedbackName").value.trim(),text:$("feedbackText").value.trim(),rating:$("feedbackRating").value,date:new Date().toLocaleDateString("hi-IN")});e.target.reset();save()});
function remove(type,id){if(confirm("क्या आप इसे हटाना चाहते हैं?")){db[type]=db[type].filter(x=>x.id!==id);save()}}
function render(){
 $("customerCount").textContent=db.customers.length;$("offerCount").textContent=db.offers.length;$("feedbackCount").textContent=db.feedback.length;
 $("customerList").innerHTML=db.customers.map(c=>`<article class="item"><b>${esc(c.name)}</b><p>${esc(c.phone||"नंबर नहीं दिया")} · ${esc(c.category)}</p><span class="tag">${c.consent?"WhatsApp सहमति दर्ज":"मार्केटिंग सहमति नहीं"}</span><div class="item-actions"><button class="outline" onclick="remove('customers','${c.id}')">हटाएं</button></div></article>`).join("")||'<p class="muted">अभी कोई ग्राहक नहीं है।</p>';
 $("offerList").innerHTML=db.offers.map(o=>`<article class="item"><b>${esc(o.name)}</b><span class="tag">${esc(o.category)}</span><p>${esc(o.details)}${o.expiry?" · अंतिम तारीख: "+esc(o.expiry):""}</p><div class="item-actions"><button class="outline" onclick="useOffer('${o.id}')">पोस्टर बनाएं</button><button class="outline" onclick="remove('offers','${o.id}')">हटाएं</button></div></article>`).join("")||'<p class="muted">अभी कोई ऑफर नहीं है।</p>';
 $("feedbackList").innerHTML=db.feedback.map(f=>`<article class="item"><b>${esc(f.name)} · ${"★".repeat(Number(f.rating))}</b><p>${esc(f.text)}</p><span class="muted small">${esc(f.date)}</span><div class="item-actions"><button class="outline" onclick="remove('feedback','${f.id}')">हटाएं</button></div></article>`).join("")||'<p class="muted">अभी कोई फीडबैक नहीं है।</p>';
 $("posterOffer").innerHTML=db.offers.map(o=>`<option value="${o.id}">${esc(o.name)} — ${esc(o.category)}</option>`).join("")||'<option value="">पहले ऑफर बनाएं</option>';
}
window.remove=remove;window.useOffer=id=>{show("poster");$("posterOffer").value=id;makePoster()};
$("exportCustomers").addEventListener("click",()=>{const rows=[["Name","Phone","Category","Marketing consent"],...db.customers.map(c=>[c.name,c.phone,c.category,c.consent?"Yes":"No"])];const csv=rows.map(r=>r.map(x=>'"'+String(x??"").replace(/"/g,'""')+'"').join(",")).join("\n");download(new Blob(["\ufeff"+csv],{type:"text/csv;charset=utf-8"}),"skf-customers-backup.csv")});
function download(blob,name){const a=document.createElement("a");a.href=URL.createObjectURL(blob);a.download=name;a.click();URL.revokeObjectURL(a.href)}
function makePoster(){
 const offer=db.offers.find(o=>o.id===$("posterOffer").value);if(!offer){alert("पहले एक ऑफर बनाएं।");return}
 const c=$("posterCanvas"),x=c.getContext("2d"),W=c.width,H=c.height;
 const grad=x.createLinearGradient(0,0,W,H);grad.addColorStop(0,"#751024");grad.addColorStop(1,"#c73551");x.fillStyle=grad;x.fillRect(0,0,W,H);
 x.strokeStyle="#f6d99c";x.lineWidth=10;x.strokeRect(28,28,W-56,H-56);x.lineWidth=2;x.strokeRect(48,48,W-96,H-96);
 x.textAlign="center";x.fillStyle="#ffe7b4";x.font="bold 46px sans-serif";x.fillText("श्री खाटूश्याम फैशन शॉप",W/2,135);
 x.fillStyle="#fff";x.font="bold 35px sans-serif";x.fillText("राजपुर",W/2,190);
 x.fillStyle="#ffe7b4";x.font="bold 66px sans-serif";x.fillText("सिर्फ आपके लिए ❤️",W/2,330);
 x.fillStyle="#fff";x.font="bold 48px sans-serif";x.fillText(offer.category==="All Customers"?"खास ऑफर":offer.category+" का खास ऑफर",W/2,425);
 x.fillStyle="#fff8ee";roundRect(x,100,490,W-200,340,28);x.fill();
 x.fillStyle="#8f1428";x.font="bold 43px sans-serif";wrapText(x,offer.details,W/2,605,W-280,65);
 if(offer.expiry){x.font="28px sans-serif";x.fillText("ऑफर की अंतिम तारीख: "+new Date(offer.expiry+"T00:00:00").toLocaleDateString("hi-IN"),W/2,790)}
 x.fillStyle="#ffe7b4";x.font="bold 34px sans-serif";x.fillText($("posterCustomer").value.trim()?$("posterCustomer").value.trim()+" जी, यह खास आपके लिए!":"आपकी खरीदारी, हमारी खुशी!",W/2,930);
 x.fillStyle="#fff";x.font="30px sans-serif";x.fillText("कॉल करें और ऑर्डर करें",W/2,1040);
 x.font="bold 48px sans-serif";x.fillText($("shopPhone").value.trim(),W/2,1105);
 x.font="27px sans-serif";wrapText(x,"पता: "+$("shopAddress").value.trim(),W/2,1170,W-150,40);
 x.fillStyle="#ffe7b4";x.font="bold 25px sans-serif";wrapText(x,$("shopSlogan").value.trim(),W/2,1260,W-140,36);
 posterReady=true;$("downloadPoster").disabled=false;
}
function roundRect(ctx,x,y,w,h,r){ctx.beginPath();ctx.roundRect(x,y,w,h,r)}
function wrapText(ctx,text,cx,y,maxWidth,lineHeight){let words=String(text).split(/\s+/),line="",lines=[];for(const word of words){const test=line?line+" "+word:word;if(ctx.measureText(test).width>maxWidth&&line){lines.push(line);line=word}else line=test}if(line)lines.push(line);lines.slice(0,4).forEach((l,i)=>ctx.fillText(l,cx,y+i*lineHeight))}
$("makePoster").addEventListener("click",makePoster);
$("downloadPoster").addEventListener("click",()=>{if(posterReady)$("posterCanvas").toBlob(b=>download(b,"SKF-personal-offer.png"))});
$("connection").textContent=navigator.onLine?"ऑफलाइन-रेडी":"ऑफलाइन मोड";
window.addEventListener("online",()=> $("connection").textContent="ऑफलाइन-रेडी");window.addEventListener("offline",()=> $("connection").textContent="ऑफलाइन मोड");
render();
if("serviceWorker" in navigator)window.addEventListener("load",()=>navigator.serviceWorker.register("./sw.js").catch(()=>{}));