"use strict";
const $=(s,r=document)=>r.querySelector(s),page=document.body.dataset.page;
const LANG={zh:"中文",en:"英文",ja:"日文",ko:"韓文",ru:"俄文",uk:"烏克蘭文",ar:"阿拉伯文",fr:"法文",es:"西班牙文",de:"德文",pt:"葡萄牙文"};
const KIND={official:"政府機關",intl:"國際組織",public:"公共媒體",media:"媒體",state:"國營媒體",search:"新聞搜尋"};
const SEC={conflict:"全球衝突",indopac:"台海與印太",impact:"民生衝擊"};
const esc=s=>String(s??"").replace(/[&<>"']/g,c=>({"&":"&amp;","<":"&lt;",">":"&gt;",'"':"&quot;","'":"&#39;"}[c]));
const url=u=>/^https?:\/\//.test(u||"")?esc(u):"#";
const get=async f=>{const r=await fetch(f,{cache:"no-cache"});if(!r.ok)throw Error(f);return r.json()};
const opt=f=>get(f).catch(()=>null);
const when=d=>{const h=(Date.now()-new Date(d))/36e5;return h<1?"剛剛":h<24?`${Math.floor(h)} 小時前`:`${Math.floor(h/24)} 天前`};
const day=d=>new Date(d).toLocaleString("zh-TW",{timeZone:"Asia/Taipei",month:"numeric",day:"numeric",hour:"2-digit",minute:"2-digit",hour12:false});
const ymd=d=>new Date(d).toLocaleDateString("zh-TW",{timeZone:"Asia/Taipei"});
let L,D,TW,ST,MAP,SUM={},tags,sel="";

function itemHTML(i){
  const fresh=Date.parse(D.updated)-Date.parse(i.seen)<36e5&&Date.now()-Date.parse(i.date)<1728e5;
  return `<li class="it"><a href="${url(i.url)}" target="_blank" rel="noopener noreferrer" lang="${i.lang}" dir="${i.lang==="ar"?"rtl":"ltr"}">${esc(i.title)}</a>${SUM[i.id]?.[0]?`<p class="sum" lang="en"><small lang="zh-Hant">${SUM[i.id][1]?"AI 英文摘要":"AI 英譯標題"}</small>${esc(SUM[i.id][0])}</p>`:""}
  <div class="meta">${fresh?'<span class="new">新</span>':""}<span class="k">${esc(i.name)}</span><span>${KIND[i.kind]}${i.state?`（${esc(L.countries[i.state])}）`:""}</span><span>${LANG[i.lang]||esc(i.lang)}</span><time datetime="${esc(i.date)}">${when(i.date)}</time>${i.countries.map(c=>`<span>${esc(L.countries[c]||c)}</span>`).join("")}${i.tags.map(t=>`<span class="t">${esc(tags[t]||t)}</span>`).join("")}${i.also?`<span>另有 ${i.also.length} 家刊登</span>`:""}<button class="sh" data-u="${url(i.url)}" data-t="${esc(i.title)}" aria-label="分享這則新聞">分享</button></div></li>`}

function stamp(){
  if(!D){$("#stamp").textContent="尚無資料，第一次自動更新完成後就會顯示。";return}
  const s=(ST?.sources||[]).filter(x=>x.radar.includes(page)),ok=s.filter(x=>x.ok).length;
  const old=Date.now()-Date.parse(D.updated)>864e5;
  $("#stamp").innerHTML=`${day(D.updated)} 更新，${s.length} 個來源中 ${ok} 個成功。<a href="#sources">查看來源狀態</a>${old?'<br><span class="bad">資料已超過 24 小時沒有更新，請留意時效。</span>':""}`}

const VIEW={"全球":[0,0,960,470],"亞太":[640,95,300,235],"中東歐洲":[430,35,240,188],"非洲":[400,150,260,204],"美洲":[90,40,360,400]};
let counts={},levels={};
// 國名：字在螢幕上固定約 11px，依重要性一個個放，會重疊的就不放；放大地區後會出現更多
const SHORTN={CD:"剛果民主",CG:"剛果",AE:"阿聯",CF:"中非",SA:"沙烏地",BA:"波赫",DO:"多明尼加",PG:"巴紐",GQ:"赤道幾內亞",MK:"北馬其頓",TT:"千里達"};
function mapLabels(b){
  const px=($("#map").clientWidth||390)/b[2],fs=(innerWidth<600?11:12)/px,mx=Math.max(1,...Object.values(counts)),box=[],out=[];
  const score=c=>(c===sel?1e6:0)+(c==="TW"?1e5:0)+(page==="war"?(counts[c]||0):(levels[c]||0)*20+(counts[c]||0));
  const free=(x,y,w)=>x>b[0]&&x+w<b[0]+b[2]&&y>b[1]&&y+fs*1.15<b[1]+b[3]&&!box.some(r=>x<r[0]+r[2]&&x+w>r[0]&&y<r[1]+r[3]&&y+fs*1.15>r[1]);
  const all=Object.keys(MAP.pts).filter(c=>score(c)>0||(b[2]<900&&MAP.shapes.some(s=>s.c===c))).sort((a,c)=>score(c)-score(a));
  const cap=innerWidth<600&&b[2]>900?20:99,dots=page==="war"?Object.keys(counts).filter(c=>MAP.pts[c]).map(c=>[c,...MAP.pts[c],radius(counts[c],mx,b)*.8]).filter(d=>d[3]>fs*.45):[];
  const clear=(c,x,y,w,h)=>!dots.some(d=>d[0]!==c&&x<d[1]+d[3]&&x+w>d[1]-d[3]&&y<d[2]+d[3]&&y+h>d[2]-d[3]);
  for(const c of all){
    if(out.length>=cap)break;
    const[x,y]=MAP.pts[c],n=SHORTN[c]||L.countries[c];if(!n)continue;
    const w=fs*(n.length+.3),h=fs*1.15,r=page==="war"&&counts[c]?radius(counts[c],mx,b):0;
    // 先放正中央（有圓點時放下方），不行再試上、右、左
    const tries=r?[[x-w/2,y+r],[x-w/2,y-r-h],[x+r,y-h/2],[x-r-w,y-h/2]]:[[x-w/2,y-h/2],[x-w/2,y+fs*.4],[x+fs*.5,y-h/2],[x-fs*.5-w,y-h/2]];
    const t=tries.find(([tx,ty])=>free(tx,ty,w)&&clear(c,tx,ty,w,h));if(!t)continue;
    box.push([t[0],t[1],w,h]);
    out.push(`<text class="mlab${c===sel?" on":""}" x="${(t[0]+w/2).toFixed(1)}" y="${(t[1]+fs*.95).toFixed(1)}" font-size="${fs.toFixed(2)}" stroke-width="${(fs*.26).toFixed(2)}">${esc(n)}</text>`)}
  return out.join("")}
const radius=(n,mx,b)=>{const k=b[2]/960,narrow=innerWidth<600&&k===1;return Math.max(3.5,Math.sqrt(n/mx)*26)*Math.sqrt(k)*(narrow?1.25:1)};
function drawMap(v="全球"){
  const b=VIEW[v],k=b[2]/960,narrow=innerWidth<600&&v==="全球"?1.7:1;
  const shapes=MAP.shapes.map(s=>`<path class="shape v${page==="epidemic"&&levels[s.c]||0}${s.c&&s.c===sel?" sel":""}" data-c="${s.c}" d="${s.d}"><title>${esc(L.countries[s.c]||"")}</title></path>`).join("");
  const mx=Math.max(1,...Object.values(counts));
  // 疫情地圖：小島國畫不出形狀，補一個點；戰情地圖：點面積代表報導數
  const have=new Set(MAP.shapes.map(s=>s.c));
  const dots=(page==="war"?Object.entries(counts).sort((a,b)=>b[1]-a[1]).map(([c,n])=>[c,radius(n,mx,b),""])
    :Object.entries(levels).filter(([c])=>!have.has(c)).map(([c,l])=>[c,3.2*k*narrow+1,"v"+l]))
    .filter(([c])=>MAP.pts[c]).map(([c,r,cl])=>`<circle class="${cl?"shape "+cl:"dot"}${c===sel?" sel":""}" data-c="${c}" cx="${MAP.pts[c][0]}" cy="${MAP.pts[c][1]}" r="${r.toFixed(1)}"><title>${esc(L.countries[c])}${counts[c]?"："+counts[c]+" 則":""}</title></circle>`).join("");
  $("#map").innerHTML=`<svg viewBox="${b.join(" ")}" role="img" aria-label="${page==="war"?"近 7 天各國衝突報導數量地圖":"疾管署旅遊疫情建議等級地圖"}，也可用下方選單選擇國家">${shapes}${dots}${mapLabels(b)}</svg>`;
  $("#map").dataset.v=v;
  $("#views").innerHTML=Object.keys(VIEW).map(n=>`<button class="chip" aria-pressed="${n===v}" data-v="${n}">${n}</button>`).join("")}

function pick(c,scroll){
  sel=c;$("#country").value=c;drawMap($("#map").dataset.v);
  const box=$("#dossier");if(!c){box.innerHTML=`<p class="empty">在地圖點一個國家，或從選單選擇。</p>`;return}
  let h="";
  if(page==="epidemic"){
    const g={};(TW?.advisories?.data||[]).filter(x=>x.country===c).forEach(x=>{const k=x.disease+x.level,o=g[k]??={...x,ds:[]};if(x.detail)o.ds.push(x.detail);if(x.date>o.date)o.date=x.date});
    const a=Object.values(g).sort((a,b)=>(!!a.global-!!b.global)||b.level-a.level);
    h+=!TW?.advisories?`<p class="empty">旅遊疫情等級暫時讀不到，請直接查詢疾管署。</p>`:a.length?a.map(x=>`<div class="adv"><span class="lv v${x.level}">第 ${x.level} 級</span><span>${esc(x.disease)}${x.global?"（全球）":x.ds.length?`（${esc(x.ds.join("、"))}）`:""}</span><small>${ymd(x.date)} 發布</small></div>`).join(""):`<p class="empty">目前沒有查到疾管署旅遊疫情建議。這不代表沒有風險。</p>`}
  const m=D.items.filter(i=>i.countries.includes(c));
  h+=m.length?`<ul>${m.slice(0,8).map(itemHTML).join("")}</ul>${m.length>8?`<button class="more" id="all">在下方列出全部 ${m.length} 則</button>`:""}`:`<p class="empty">目前沒有${esc(L.countries[c])}的相關消息。</p>`;
  box.innerHTML=h;const al=$("#all");if(al)al.onclick=()=>{if(!inRegion([c]))setRegion("全球");F.country=c;list(true);$("#news").scrollIntoView()};
  if(scroll)$("#lookup").scrollIntoView({behavior:matchMedia("(prefers-reduced-motion:reduce)").matches?"auto":"smooth"})}

// 地區按鈕同時決定地圖範圍、今日焦點和全部消息；空字串代表全球
const region=()=>{const v=$("#map").dataset.v;return v==="全球"?"":v},inRegion=cs=>!region()||cs.some(c=>MAP.reg[c]===region());
let focusN=5;
function focusList(){
  const by=Object.fromEntries(D.items.map(i=>[i.id,i]));
  const hit=D.focus.filter(f=>inRegion([f.country,...f.with||[]])),few=hit.slice(0,focusN);
  $("#focusbox h2").textContent=region()?`今日焦點：${region()}`:"今日焦點";
  $("#focus").innerHTML=few.length?few.map(f=>`<details class="f"><summary><b>${esc([f.country,...f.with||[]].map(c=>L.countries[c]).join("、"))}：${esc(tags[f.tag])}</b><span>${f.sources} 個來源、${f.count} 則、${f.langs.length} 種語言${f.official?`，含 ${f.official} 則官方`:""}${f.state?`，${f.state} 則國營媒體`:""}</span></summary><ul>${f.ids.map(x=>by[x]).filter(Boolean).map(itemHTML).join("")}</ul></details>`).join(""):`<p class="empty">${region()||""}近 3 天沒有兩個以上來源同時報導的主題。</p>`;
  if(hit.length>few.length){$("#focus").insertAdjacentHTML("beforeend",`<button class="more">再看 ${Math.min(10,hit.length-few.length)} 個焦點</button>`);$("#focus>.more").onclick=()=>{const o=[...document.querySelectorAll("#focus details")].map(d=>d.open);focusN+=10;focusList();document.querySelectorAll("#focus details").forEach((d,i)=>d.open=!!o[i])}}}

const F={q:"",tag:"",lang:"",kind:"",sec:"",country:"",n:25};
function list(reset){
  if(reset)F.n=25;
  const q=F.q.trim().toLowerCase();
  const hit=D.items.filter(i=>inRegion(i.countries)&&(!F.tag||i.tags.includes(F.tag))&&(!F.lang||i.lang===F.lang)&&(!F.country||i.countries.includes(F.country))
    &&(!F.kind||(F.kind==="state"?i.kind==="state":F.kind==="nostate"?i.kind!=="state":F.kind==="off"?["official","intl"].includes(i.kind):!["official","intl"].includes(i.kind)))
    &&(!F.sec||(page==="war"?i.sections.includes(F.sec):F.sec==="tw"?i.countries.includes("TW"):!i.countries.includes("TW")))
    &&(!q||(i.title+(SUM[i.id]?.[0]||"")+i.name+i.countries.map(c=>L.countries[c]).join()+i.tags.map(t=>tags[t]).join()+(i.state?"國營媒體"+L.countries[i.state]:"")).toLowerCase().includes(q)));
  $("#count").innerHTML=`${hit.length} 則${region()?`，地區：${region()} <button class="chip" id="clrr">看全球</button>`:""}${F.country?`，只看${esc(L.countries[F.country])} <button class="chip" id="clr">取消</button>`:""}`;
  const xr=$("#clrr");if(xr)xr.onclick=()=>setRegion("全球");
  const x=$("#clr");if(x)x.onclick=()=>{F.country="";list(true)};
  $("#list").innerHTML=hit.length?hit.slice(0,F.n).map(itemHTML).join(""):`<li class="empty">沒有符合的消息，請放寬篩選條件。</li>`;
  $("#more").hidden=hit.length<=F.n}
let mapW=innerWidth;addEventListener("resize",()=>{if(innerWidth!==mapW&&D&&MAP){mapW=innerWidth;drawMap($("#map").dataset.v)}});
function setRegion(v){drawMap(v);focusN=5;focusList();list(true)}
function filters(){
  const cnt=k=>{const o={};D.items.forEach(i=>[].concat(i[k]).forEach(v=>o[v]=(o[v]||0)+1));return Object.entries(o).sort((a,b)=>b[1]-a[1])};
  const o=(n,v,l)=>`<option value="${v}">${esc(l)}${n?`（${n}）`:""}</option>`;
  $("#ftag").innerHTML=o(0,"",page==="war"?"所有議題":"所有疾病")+cnt("tags").map(([t,n])=>o(n,t,tags[t])).join("");
  $("#flang").innerHTML=o(0,"","所有語言")+cnt("lang").map(([t,n])=>o(n,t,LANG[t])).join("");
  $("#fkind").innerHTML=o(0,"","官方與媒體")+o(0,"off","只看官方")+o(0,"med","只看媒體")+o(0,"state","只看國營媒體")+o(0,"nostate","排除國營媒體");
  for(const[k,id]of[["tag","ftag"],["lang","flang"],["kind","fkind"]]){const el=$("#"+id);el.value=F[k];if(el.selectedIndex<0){F[k]="";el.value=""}}
  for(const[k,id]of[["tag","ftag"],["lang","flang"],["kind","fkind"]])$("#"+id).onchange=e=>{F[k]=e.target.value;list(true)};
  let t;$("#fq").oninput=e=>{clearTimeout(t);t=setTimeout(()=>{F.q=e.target.value;list(true)},150)};
  const secs=page==="war"?{"":"全部",...SEC}:{"":"全部",tw:"台灣",intl:"國際"};
  const draw=()=>$("#secs").innerHTML=Object.entries(secs).map(([k,v])=>`<button class="chip" data-s="${k}" aria-pressed="${F.sec===k}">${v}</button>`).join("");
  draw();$("#secs").onclick=e=>{const b=e.target.closest("button");if(b){F.sec=b.dataset.s;draw();list(true)}};
  $("#more").onclick=()=>{F.n+=25;list()}}

function chart(id,title,desc,pack,series,unit,bars){
  const el=$("#"+id);
  if(!pack){el.innerHTML=`<h3>${title}</h3><p class="empty">這份資料目前讀不到，下次更新會再試。</p>`;return}
  const x=pack.data.weeks,W=340,H=150,l=34,b=20,n=x.length,tot=x.map((_,i)=>bars?series.reduce((a,s)=>a+s.v[i],0):series[0].v[i]);
  const raw=Math.max(...tot)||1,p=10**Math.floor(Math.log10(raw)),mx=[1,1.5,2,3,4,5,8,10].map(m=>m*p).find(m=>m>=raw);
  const X=i=>l+(W-l)*(i+.5)/n,Y=v=>H-b-(H-b-6)*v/mx,fmt=v=>v.toLocaleString("zh-TW",{maximumFractionDigits:2});
  const w=(W-l)/n,g=[0,mx/2,mx].map(v=>`<line class="grid" x1="${l}" x2="${W}" y1="${Y(v)}" y2="${Y(v)}"/><text x="${l-5}" y="${Y(v)+4}" text-anchor="end">${mx>=10000?fmt(v/10000)+"萬":fmt(v)}</text>`).join("");
  let m="";
  if(bars)x.forEach((_,i)=>{let a=0;series.forEach((s,j)=>{if(s.v[i]){const y=Y(a+s.v[i]),h=Y(a)-y;m+=`<rect x="${(X(i)-w/2+.7).toFixed(1)}" width="${(w-1.4).toFixed(1)}" y="${y.toFixed(1)}" height="${Math.max(.8,h-(j?1:0)).toFixed(1)}" fill="var(--s${j+1})"/>`}a+=s.v[i]})});
  else m=`<path class="ln" d="${series[0].v.map((v,i)=>(i?"L":"M")+X(i).toFixed(1)+" "+Y(v).toFixed(1)).join("")}"/>`;
  const lab=[0,Math.floor(n/2),n-1].map((i,k)=>`<text x="${k==2?W:X(i)}" y="${H-4}" text-anchor="${["start","middle","end"][k]}">${esc(x[i].replace(/^(\d{4})-(\d\d)$/,"$1 第$2週"))}</text>`).join("");
  const read=i=>`${x[i].replace(/^(\d{4})-(\d\d)$/,"$1 年第 $2 週")}　${series.map(s=>(s.n?s.n+" ":"")+fmt(s.v[i])+unit).join("，")}`;
  el.innerHTML=`<h3>${title}</h3><p>${desc}</p>${series.length>1?`<div class="key" style="font-size:13px;margin-top:6px">${series.map((s,j)=>`<span><i style="background:var(--s${j+1});border:0"></i>${s.n}</span>`).join("")}</div>`:""}
  <svg viewBox="0 0 ${W} ${H}" role="img" aria-label="${title}">${g}${m}${lab}<line class="cur" y1="6" y2="${H-b}" stroke="var(--ink)" stroke-width="1" visibility="hidden"/><rect x="${l}" y="0" width="${W-l}" height="${H-b}" fill="transparent"/></svg>
  <div class="tip">${read(n-1)}</div><details><summary>看數字表格</summary><div class="scroll"><table>${x.map((k,i)=>`<tr><td>${k}</td>${series.map(s=>`<td>${fmt(s.v[i])}</td>`).join("")}</tr>`).reverse().join("")}</table></div></details>`;
  const svg=$("svg",el),cur=$(".cur",el),mv=e=>{const r=svg.getBoundingClientRect(),i=Math.max(0,Math.min(n-1,Math.floor(((e.clientX-r.left)/r.width*W-l)/w)));cur.setAttribute("x1",X(i));cur.setAttribute("x2",X(i));cur.setAttribute("visibility","visible");$(".tip",el).textContent=read(i)};
  svg.onpointermove=mv;svg.onpointerdown=mv;svg.onpointerleave=()=>{cur.setAttribute("visibility","hidden");$(".tip",el).textContent=read(n-1)}}

function taiwan(){
  $(".charts").innerHTML='<div class="chart" id="c1"></div><div class="chart" id="c2"></div><div class="chart" id="c3"></div>';
  if(!TW?.dengue&&!TW?.ili&&!TW?.ev){$(".charts").innerHTML=`<p class="empty">自動更新目前連不上疾管署的統計主機，因此沒有圖表。請直接查看 <a href="https://nidss.cdc.gov.tw" target="_blank" rel="noopener noreferrer">傳染病統計資料查詢系統</a>。</p>`;return}
  const u=k=>TW?.[k]?`資料抓取於 ${ymd(TW[k].updated)}`:"";
  const d=TW?.dengue,cz=v=>v.map(([n,c])=>`${esc(n)} ${c} 例`).join("、");
  chart("c1","登革熱確定病例",`每週病例數，依發病日。最近幾週會因通報延遲而偏低。${u("dengue")}`,d,d&&[{n:"本土",v:d.data.local},{n:"境外移入",v:d.data.imported}],"例",true);
  if(d?.data.from.length||d?.data.areas.length)$("#c1").insertAdjacentHTML("beforeend",`<p>近 30 天${d.data.from.length?"境外感染地："+cz(d.data.from):""}${d.data.areas.length?`${d.data.from.length?"；":""}本土居住地：${cz(d.data.areas)}`:""}</p>`);
  chart("c2","類流感就診占比",`門急診與住院健保就診人次中，類流感占的比例。${u("ili")}`,TW?.ili,TW?.ili&&[{v:TW.ili.data.values}],"%");
  chart("c3","腸病毒急診就診",`全國每週急診就診人次。${u("ev")}`,TW?.ev,TW?.ev&&[{v:TW.ev.data.values}]," 人次")}

function sources(){
  const s=(ST?.sources||[]).filter(x=>x.radar.includes(page)).sort((a,b)=>a.ok-b.ok);
  const was=$("#srcs details")?.open,tb=v=>`<table><tr><th>來源</th><th>語言</th><th>本次結果</th></tr>${v.map(x=>`<tr><td><a href="${url(x.home)}" target="_blank" rel="noopener noreferrer">${esc(x.name)}</a></td><td>${LANG[x.lang]||""}</td><td>${x.ok?`讀到 ${x.read}，採用 ${x.kept}`:`<span class="bad">失敗：${esc(x.error)}</span>${x.last_ok?`<br>上次成功 ${day(x.last_ok)}`:""}`}</td></tr>`).join("")}</table>`,bad=s.filter(x=>!x.ok),ok=s.filter(x=>x.ok);
  $("#srcs").innerHTML=`${bad.length?tb(bad):""}<details class="f"${was?" open":""}><summary><b>成功的 ${ok.length} 個來源</b></summary>${tb(ok)}</details>`}

async function radar(){
  const n=await Promise.all([opt("data/labels.json"),opt(`data/${page}.json`),page==="epidemic"?opt("data/taiwan.json"):null,opt("data/status.json"),MAP||opt("assets/map.json"),opt("data/summaries.json")]);
  const again=!!D;if(again&&!(n[0]&&n[1]&&n[4]))return; // 重新整理失敗就保留畫面上的資料
  const open=again?[...document.querySelectorAll("#focus details[open] b")].map(b=>b.textContent):[],y=scrollY;
  [L,D,TW,ST,MAP]=n;SUM=n[5]?.v===5?n[5].items:SUM; // 版本不符的舊摘要不顯示
counts={};levels={};
  stamp();if(!D||!L||!MAP)return;
  tags=page==="war"?L.war:L.diseases;
  const since=Date.now()-6048e5;D.items.forEach(i=>{if(Date.parse(i.date)>since)i.countries.forEach(c=>counts[c]=(counts[c]||0)+1)});
  (TW?.advisories?.data||[]).forEach(a=>{if(!a.global)levels[a.country]=Math.max(levels[a.country]||0,a.level)});
  const has=new Set([...Object.keys(levels),...D.items.flatMap(i=>i.countries)]);
  $("#country").innerHTML=`<option value="">選擇國家或地區</option>`+Object.entries(L.countries).filter(([c])=>page==="epidemic"||has.has(c)).sort((a,b)=>(counts[b[0]]||0)-(counts[a[0]]||0)||a[1].localeCompare(b[1],"zh-Hant")).map(([c,n])=>`<option value="${c}">${esc(n)}${counts[c]?`（近 7 天 ${counts[c]} 則）`:""}</option>`).join("");
  $("#country").onchange=e=>pick(e.target.value);
  $("#views").onclick=e=>{const b=e.target.closest("button");if(b)setRegion(b.dataset.v)};
  $("#map").onclick=e=>{const c=e.target.dataset?.c;if(c)pick(c,true)};
  drawMap($("#map").dataset.v||"全球");pick(has.has(sel)||page==="epidemic"?sel:"");focusList();filters();list();sources();if(page==="epidemic")taiwan();
  if(again){document.querySelectorAll("#focus details").forEach(d=>d.open=open.includes($("b",d).textContent));scrollTo(0,y)}}

async function home(){
  const[l,e,w,s]=await Promise.all(["labels","epidemic","war","status"].map(f=>opt(`data/${f}.json`)));L=l;
  const fill=(id,d,t)=>{if(d&&l)$(id).innerHTML=d.focus.slice(0,4).map(f=>`<li>${esc([f.country,...f.with||[]].map(c=>l.countries[c]).join("、"))}：${esc(l[t][f.tag])}</li>`).join("")||"<li>近 3 天沒有多來源焦點</li>"};
  fill("#fe",e,"diseases");fill("#fw",w,"war");
  $("#stamp").textContent=e?`${day(e.updated)} 更新，${s?s.sources.length+" 個來源中 "+s.sources.filter(x=>x.ok).length+" 個成功":""}。每天自動更新。`:"尚無資料，第一次自動更新完成後就會顯示。"}

// 分享：優先開手機的分享選單（LINE、訊息…），沒有的話就複製網址
let toastT;
function toast(t){const e=$("#toast");e.textContent=t;e.classList.add("on");clearTimeout(toastT);toastT=setTimeout(()=>e.classList.remove("on"),2600)}
async function share(title,link){
  if(navigator.share){
    try{await navigator.share({title,url:link});return}
    catch(e){if(e.name==="AbortError")return} // 使用者自己取消
  }
  const msg=`${title}\n${link}`;
  try{await navigator.clipboard.writeText(msg);toast("已複製標題和網址，可以貼給別人了")}
  catch{
    const a=document.createElement("textarea");a.value=msg;a.style.cssText="position:fixed;opacity:0";document.body.append(a);a.select();
    const ok=document.execCommand("copy");a.remove();ok?toast("已複製標題和網址，可以貼給別人了"):prompt("請複製這個網址",link)}}
document.addEventListener("click",e=>{
  const b=e.target.closest(".sh");if(b){share(b.dataset.t,b.dataset.u);return}
  if(e.target.closest("#share"))share($('meta[property="og:title"]').content,$('meta[property="og:url"]').content)});

// 瀏覽人次（GoatCounter，和其他網站共用 cxrfile2 帳號）。總人次只加雷達的三頁，不含其他網站
const GC="https://cxrfile2.goatcounter.com",BASE="/radar/",PATHS={home:BASE,epidemic:BASE+"epidemic.html",war:BASE+"war.html"};
let viewsAt=0;
async function views(){
  if(Date.now()-viewsAt<18e5)return;viewsAt=Date.now();
  const n=(p,q="")=>fetch(`${GC}/counter/${encodeURIComponent(p)}.json${q}`).then(r=>r.status===404?{count:"0"}:r.ok?r.json():Promise.reject()).then(j=>+String(j.count).replace(/\D/g,"")||0);
  try{
    const d=new Date(Date.now()+288e5).toISOString().slice(0,10); // 台北的今天
    const[t,...a]=await Promise.all([n(PATHS[page],`?start=${d}`),...Object.values(PATHS).map(p=>n(p))]);
    const f=x=>x.toLocaleString("zh-TW");
    $("#visits").innerHTML=`<span>今日本頁 <b>${f(t)}</b> 人次</span><span>雷達總計 <b>${f(a.reduce((x,y)=>x+y,0))}</b> 人次</span>`;$("#visits").hidden=false;
  }catch{} // 讀不到就不顯示
}
function countVisit(){ // 首頁可能是 /radar/ 或 /radar/index.html，統一記成同一頁
  window.goatcounter={path:()=>PATHS[page]};
  const e=document.createElement("script");e.async=true;e.src="https://gc.zgo.at/count.js";e.dataset.goatcounter=GC+"/count";document.head.append(e)}

// 加到主畫面
let ask=null;const btn=$("#a2hs"),dlg=$("#howto");
const standalone=matchMedia("(display-mode:standalone)").matches||navigator.standalone;
if(btn){
  addEventListener("beforeinstallprompt",e=>{e.preventDefault();ask=e});
  addEventListener("appinstalled",()=>btn.hidden=true);
  const ios=/iPhone|iPad|iPod/.test(navigator.userAgent)||(navigator.platform==="MacIntel"&&navigator.maxTouchPoints>1);
  const ua=navigator.userAgent,android=/Android/.test(ua),inApp=/Line\/|FBAN|FBAV|Instagram|MicroMessenger/i.test(ua);
  if(standalone)btn.textContent="檢查更新";
  btn.onclick=async()=>{
    if(standalone){manual();return}
    if(ask){const a=ask;ask=null;a.prompt();return}
    const steps=inApp?["你正在 LINE 或其他 App 的內建瀏覽器裡，這裡不能加到主畫面",`點右上角或右下角的選單，選「用${ios?" Safari ":"預設瀏覽器"}開啟」`,"開啟後再按一次「加到主畫面」"]
      :ios?["點瀏覽器的「分享」按鈕（方框加向上箭頭）","往下滑，點「加入主畫面」","點右上角「加入」"]
      :android?["點瀏覽器右上角的選單（三個點）","選「加到主畫面」或「安裝應用程式」","點「安裝」或「新增」"]
      :["用 Chrome 或 Edge 開啟這個網頁","點網址列右側的安裝圖示，或從瀏覽器選單選「安裝」"];
    $("ol",dlg).innerHTML=steps.map(t=>`<li>${t}</li>`).join("");
    dlg.showModal()};
  $("button",dlg).onclick=()=>dlg.close()}
if("serviceWorker"in navigator)navigator.serviceWorker.register("sw.js",{updateViaCache:"none"}).catch(()=>{});
// 底部目錄：點了跳到該段，捲動時標出目前位置
const toc=$("#toc");
if(toc){
  const bs=[...toc.children],secs=bs.map(b=>document.getElementById(b.dataset.to));
  const mark=()=>{const end=innerHeight+scrollY>=document.documentElement.scrollHeight-4;let k=0;secs.forEach((e,i)=>{if(e.getBoundingClientRect().top<=100)k=i});if(end)k=bs.length-1;
    bs.forEach((b,i)=>i===k?b.setAttribute("aria-current","true"):b.removeAttribute("aria-current"))};
  toc.onclick=e=>{const b=e.target.closest("button");if(!b)return;
    if(b.dataset.to==="map")scrollTo(0,0);else document.getElementById(b.dataset.to).scrollIntoView();mark()};
  let raf=0;addEventListener("scroll",()=>{if(!raf)raf=requestAnimationFrame(()=>{raf=0;mark()})},{passive:true});mark()}

const show=()=>page==="home"?home():radar();

// 從背景切回來時自動檢查：有新資料就換上，網站改版就重新載入
let shown,last=Date.now(),busy=false;
const verOf=h=>h.match(/name="radar-version" content="([^"]+)"/)?.[1],mine=$('meta[name="radar-version"]')?.content;
// 直接向網站問目前版本，和正在執行的版本比較；網址加參數可避開手機暫存
const live=()=>fetch(`${location.pathname}?t=${Date.now()}`,{cache:"no-store"}).then(r=>r.ok?r.text():"").then(verOf).catch(()=>null);
const store={get:k=>{try{return sessionStorage.getItem(k)}catch{return null}},set:(k,v)=>{try{sessionStorage.setItem(k,v)}catch{}}};
async function upgrade(){
  const v=await live();
  if(!v||v===mine||store.get("tried")===v)return false; // 同一版只自動重載一次，避免無限重載
  store.set("tried",v);location.replace(`${location.pathname}?v=${v}`);return true}
if(/[?&][vt]=/.test(location.search))history.replaceState(null,"",location.pathname+location.hash);
const version=()=>Promise.all([opt("data/status.json"),opt("data/summaries.json")]).then(([a,b])=>a&&a.updated+(b?.updated||""));
async function check(){
  if(busy||document.hidden)return;busy=true;last=Date.now();
  try{
    document.querySelectorAll("time").forEach(t=>t.textContent=when(t.dateTime));
    if(await upgrade())return;
    views();
    const s=await version();
    if(s&&s!==shown){await show();shown=s}
    else if(D)stamp();
  }finally{busy=false}}
// 手動檢查：一定要說出結果，沒有新資料時也要講
async function manual(){
  const say=t=>$("#upmsg").textContent=t;
  btn.disabled=true;btn.textContent="檢查中…";say("");
  try{
    const[v,a]=await Promise.all([live(),fetch(`data/status.json?t=${Date.now()}`,{cache:"no-store"}).then(r=>r.ok?r.json():null).catch(()=>null)]);
    if(!navigator.onLine||!v||!a){say("連不上網站，請確認網路後再試。");return}
    if(v!==mine){say("發現新版，重新載入中…");location.replace(`${location.pathname}?v=${v}`);return}
    const before=(shown||"").slice(0,17),s=await version();
    if(s&&s!==shown){await show();shown=s;say(a.updated!==before?`已換上 ${day(a.updated)} 的新資料。`:"已補上新的英文摘要。")}
    else say(`已經是最新的了。網站上最新的資料是 ${day(a.updated)}，每天會自動更新幾次。`);
  }catch{say("檢查失敗，請稍後再試。")}
  finally{btn.disabled=false;btn.textContent="檢查更新"}}
// 剛切回來時手機網路可能還沒接上，所以幾秒後再確認一次
const resume=()=>{if(!document.hidden&&Date.now()-last>5000){check();setTimeout(check,6000)}};
document.addEventListener("visibilitychange",resume);
addEventListener("pageshow",e=>{if(e.persisted)resume()});
addEventListener("online",()=>check());
setInterval(()=>{if(Date.now()-last>9e5)check()},6e4); // 一直開著時每 15 分鐘檢查
Promise.all([version(),show()]).then(([s])=>{shown=s});
upgrade().then(r=>{if(!r){countVisit();views()}}); // 要重新載入新版時先不計，避免算兩次
