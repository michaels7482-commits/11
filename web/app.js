const OFFICIAL = [
  {id:'natal',name:'נט״ל',phone:'*3362',note:'קו סיוע לטראומה על רקע מלחמה וטרור — 24/7'},
  {id:'one_soul',name:'נפש אחת — אגף השיקום',phone:'*8944',note:'קו תמיכה 24/7 של אגף השיקום'},
  {id:'eran',name:'ער״ן',phone:'1201',note:'עזרה ראשונה נפשית — 24/7'},
  {id:'halumbulance',name:'הלומבולנס',phone:'02-6466466',whatsapp:'97226466466',note:'קו עמיתים ותמיכה קהילתי — יש לאמת מול הארגון לפני הפצה רחבה'}
];

const DEFAULTS = {
  version:2,
  contacts:[],
  officialEnabled:{natal:true,one_soul:true,eran:true,halumbulance:true},
  redFirst:'',
  messages:{
    green:'משהו מתחיל לעלות. אני רוצה קשר. לא צריך לפתור או לתחקר — רק להיות איתי. אם אפשר, צור/י איתי קשר.',
    yellow:'קשה לי עכשיו. אני צריך/ה קשר בהקדם. ייתכן שיהיה לי קשה להסביר או לדבר. בבקשה צור/י איתי קשר כשאת/ה רואה את ההודעה.',
    red:'צריך עזרה עכשיו. אני צריך/ה שמישהו יהיה איתי עכשיו. ייתכן שיהיה לי קשה לדבר או להסביר. בבקשה צור/י איתי קשר עכשיו.'
  }
};

let state = structuredClone(DEFAULTS);
const dlg = document.getElementById('dialog');
const body = document.getElementById('dialogBody');

const esc = s => String(s ?? '').replace(/[&<>'"]/g, c => ({'&':'&amp;','<':'&lt;','>':'&gt;',"'":'&#39;','"':'&quot;'}[c]));
const id = () => (crypto.randomUUID ? crypto.randomUUID() : `${Date.now()}-${Math.random()}`);
const digits = s => String(s||'').replace(/\D/g,'');
const normalizeComparable = p => {let d=digits(p); if(d.startsWith('972')) d='0'+d.slice(3); return d;};
const normalizeWA = p => {let d=digits(p); if(d.startsWith('00')) d=d.slice(2); if(d.startsWith('0')&&d.length>=9)d='972'+d.slice(1); return d;};
const mask = p => {const d=digits(p); return d.length<=4?d:`•••${d.slice(-4)}`;};

function mergeState(v){
  const base=structuredClone(DEFAULTS);
  if(!v||typeof v!=='object') return base;
  base.contacts=Array.isArray(v.contacts)?v.contacts.slice(0,8).map(c=>({
    id:c.id||id(),name:String(c.name||'איש קשר').trim(),phone:String(c.phone||'').trim(),role:String(c.role||'אדם קרוב').trim(),
    green:c.green!==false,yellow:c.yellow!==false,red:c.red!==false
  })).filter(c=>digits(c.phone).length>=7):[];
  base.officialEnabled={...base.officialEnabled,...(v.officialEnabled||{})};
  base.redFirst=String(v.redFirst||'');
  base.messages={...base.messages,...(v.messages||{})};
  return base;
}

const secureStore = (()=>{
  const DB='lo-mehakim-secure', STORE='keys', KEY='config-key', DATA='lo-mehakim-config-v2';
  function openDB(){return new Promise((res,rej)=>{const r=indexedDB.open(DB,1);r.onupgradeneeded=()=>r.result.createObjectStore(STORE);r.onsuccess=()=>res(r.result);r.onerror=()=>rej(r.error);});}
  async function getKey(){
    const db=await openDB();
    let key=await new Promise((res,rej)=>{const tx=db.transaction(STORE,'readonly');const r=tx.objectStore(STORE).get(KEY);r.onsuccess=()=>res(r.result);r.onerror=()=>rej(r.error);});
    if(!key){
      key=await crypto.subtle.generateKey({name:'AES-GCM',length:256},false,['encrypt','decrypt']);
      await new Promise((res,rej)=>{const tx=db.transaction(STORE,'readwrite');tx.objectStore(STORE).put(key,KEY);tx.oncomplete=()=>res();tx.onerror=()=>rej(tx.error);});
    }
    db.close(); return key;
  }
  const b64=a=>btoa(String.fromCharCode(...new Uint8Array(a)));
  const unb64=s=>Uint8Array.from(atob(s),c=>c.charCodeAt(0));
  return {
    async save(obj){
      if(!crypto?.subtle){localStorage.setItem(DATA,JSON.stringify({plain:obj}));return;}
      const key=await getKey(); const iv=crypto.getRandomValues(new Uint8Array(12));
      const plain=new TextEncoder().encode(JSON.stringify(obj));
      const ct=await crypto.subtle.encrypt({name:'AES-GCM',iv},key,plain);
      localStorage.setItem(DATA,JSON.stringify({iv:b64(iv),ct:b64(ct)}));
    },
    async load(){
      const raw=localStorage.getItem(DATA); if(!raw)return null;
      try{
        const rec=JSON.parse(raw); if(rec.plain)return rec.plain;
        const key=await getKey(); const plain=await crypto.subtle.decrypt({name:'AES-GCM',iv:unb64(rec.iv)},key,unb64(rec.ct));
        return JSON.parse(new TextDecoder().decode(plain));
      }catch(e){return null;}
    },
    clear(){localStorage.removeItem(DATA);}
  };
})();

async function save(){await secureStore.save(state); updateButtonLabels();}
function closeDialog(){if(dlg.open)dlg.close();}
function openDialog(html, after){body.innerHTML=html; dlg.showModal(); body.querySelectorAll('[data-close]').forEach(x=>x.onclick=closeDialog); if(after)after();}

function updateButtonLabels(){
  document.getElementById('peopleBtn').textContent=`👥 האנשים שלי (${state.contacts.length}/8)`;
  const rf=redFirstLabel(); document.getElementById('redFirstBtn').textContent=`🔴 מה יופיע ראשון באדום${rf?` — ${rf}`:''}`;
}
function enabledOfficial(){return OFFICIAL.filter(s=>state.officialEnabled[s.id]);}
function eligible(level){return state.contacts.filter(c=>c[level]);}
function primary(){return state.contacts[0]||null;}
function redFirstLabel(){
  if(state.redFirst.startsWith('contact:')){const c=state.contacts.find(x=>x.id===state.redFirst.slice(8));if(c)return c.name;}
  if(state.redFirst.startsWith('official:')){const s=OFFICIAL.find(x=>x.id===state.redFirst.slice(9));if(s&&state.officialEnabled[s.id])return s.name;}
  return primary()?.name||enabledOfficial()[0]?.name||'';
}

function coordinationMessage(){return 'אני מגדיר/ה אותך במעגל התמיכה שלי באפליקציה „לא מחכים לקצה”. אם תקבל/י ממני הודעה עם 🟢, 🟡 או 🔴, הדבר העיקרי שאני מבקש/ת הוא ליצור איתי קשר ולהיות איתי לפי מה שסיכמנו מראש. לא חייבים לפתור או לחקור — קודם להיות בקשר.';}

function wa(phone,msg){const p=normalizeWA(phone); if(!p)return; location.href=`https://wa.me/${p}?text=${encodeURIComponent(msg)}`;}
function sms(phone,msg){location.href=`sms:${encodeURIComponent(phone)}?body=${encodeURIComponent(msg)}`;}
function call(phone){location.href=`tel:${encodeURIComponent(phone)}`;}

function levelMeta(level){return {
  green:{symbol:'🟢',title:'משהו מתחיל לעלות',color:'green'},
  yellow:{symbol:'🟡',title:'קשה לי עכשיו',color:'yellow'},
  red:{symbol:'🔴',title:'צריך עזרה עכשיו',color:'red'}
}[level];}

function handleLevel(level){if(level==='red')return redFlow(); const list=eligible(level); if(!list.length)return noContact(level); const c=list[0]; const m=levelMeta(level); openDialog(`
  <button class="close-x" data-close aria-label="סגירה">×</button><h2>${m.symbol} ${m.title}</h2>
  <p>אפשר להגיע קודם לאדם שבחרת, או לבחור חלופה.</p>
  <div class="actions"><button class="primary big-first" id="first">${esc(c.name)} — בקשת קשר</button><button class="secondary" id="other">אדם אחר מהמעגל שלי</button><button class="secondary" id="off">קו סיוע רשמי</button><button class="text-btn" data-close>חזרה</button></div>`,()=>{
    body.querySelector('#first').onclick=()=>sendOptions(c,level); body.querySelector('#other').onclick=()=>choosePerson(level); body.querySelector('#off').onclick=chooseOfficial;
  });}

function noContact(level){openDialog(`<button class="close-x" data-close aria-label="סגירה">×</button><h2>אין כרגע אדם שמוגדר לרמה הזו</h2><p>אפשר להוסיף אדם או לפנות לקו סיוע שהפעלת.</p><div class="actions"><button class="primary" id="off">קו סיוע</button><button class="secondary" id="people">האנשים שלי</button><button class="text-btn" data-close>חזרה</button></div>`,()=>{body.querySelector('#off').onclick=chooseOfficial;body.querySelector('#people').onclick=peopleManager;});}

function redFlow(){const label=redFirstLabel()||'בחר יעד'; openDialog(`
  <button class="close-x" data-close aria-label="סגירה">×</button><h2>🔴 צריך עזרה עכשיו</h2><p>מוצגת קודם האפשרות שבחרת בזמן רגוע. אפשר תמיד לבחור חלופה.</p>
  <div class="actions"><button class="danger big-first" id="first">${esc(label)}</button><button class="secondary" id="people">אדם מהמעגל שלי</button><button class="secondary" id="off">קו סיוע רשמי</button><button class="secondary" id="em">שירותי חירום</button><button class="text-btn" data-close>חזרה</button></div>`,()=>{
    body.querySelector('#first').onclick=openRedFirst; body.querySelector('#people').onclick=()=>choosePerson('red'); body.querySelector('#off').onclick=chooseOfficial; body.querySelector('#em').onclick=emergency;
  });}

function openRedFirst(){
  if(state.redFirst.startsWith('contact:')){const c=state.contacts.find(x=>x.id===state.redFirst.slice(8));if(c)return sendOptions(c,'red');}
  if(state.redFirst.startsWith('official:')){const s=OFFICIAL.find(x=>x.id===state.redFirst.slice(9));if(s&&state.officialEnabled[s.id])return officialOptions(s);}
  if(primary())return sendOptions(primary(),'red'); if(enabledOfficial()[0])return officialOptions(enabledOfficial()[0]); peopleManager();
}

function choosePerson(level){const list=eligible(level); if(!list.length)return noContact(level); openDialog(`<button class="close-x" data-close aria-label="סגירה">×</button><h2>למי לפנות?</h2><div class="stack">${list.map((c,i)=>`<button class="secondary person" data-id="${esc(c.id)}">${i===0?'★ ':''}${esc(c.name)} · ${esc(c.role)} · ${mask(c.phone)}</button>`).join('')}</div><div class="actions"><button class="text-btn" id="manage">ניהול המעגל</button><button class="text-btn" data-close>חזרה</button></div>`,()=>{body.querySelectorAll('.person').forEach(b=>b.onclick=()=>sendOptions(state.contacts.find(c=>c.id===b.dataset.id),level));body.querySelector('#manage').onclick=peopleManager;});}

function sendOptions(c,level){const m=levelMeta(level);const msg=`${m.symbol} ${m.title}\n${state.messages[level]}`;openDialog(`<button class="close-x" data-close aria-label="סגירה">×</button><h2>${m.symbol} ${m.title}</h2><p><b>עבור:</b> ${esc(c.name)} · ${esc(c.role)}</p><div class="row">${esc(msg).replace(/\n/g,'<br>')}</div><div class="actions"><button class="primary" id="wa">WhatsApp — הודעה מוכנה</button><button class="secondary" id="sms">SMS — הודעה מוכנה</button><button class="secondary" id="call">חייג ל־${esc(c.name)}</button><button class="text-btn" data-close>ביטול</button></div>`,()=>{body.querySelector('#wa').onclick=()=>wa(c.phone,msg);body.querySelector('#sms').onclick=()=>sms(c.phone,msg);body.querySelector('#call').onclick=()=>call(c.phone);});}

function peopleManager(){openDialog(`<button class="close-x" data-close aria-label="סגירה">×</button><h2>האנשים שלי</h2><p>רק אנשים שאתה מוסיף נמצאים כאן. הראשון הוא איש הקשר הראשי.</p><div class="stack">${state.contacts.length?state.contacts.map((c,i)=>`<button class="secondary edit-person" data-id="${esc(c.id)}">${i===0?'★ ':''}${esc(c.name)} · ${esc(c.role)} · ${levels(c)}</button>`).join(''):'<div class="empty">עדיין לא הוספת אנשים.</div>'}</div><div class="actions"><button class="primary" id="add" ${state.contacts.length>=8?'disabled':''}>＋ הוסף אדם</button><button class="secondary" id="clear" ${!state.contacts.length?'disabled':''}>נקה את המעגל הפרטי</button><button class="text-btn" data-close>סיום</button></div>`,()=>{body.querySelectorAll('.edit-person').forEach(b=>b.onclick=()=>editPerson(b.dataset.id));body.querySelector('#add').onclick=addPerson;body.querySelector('#clear').onclick=clearPeople;});}
function levels(c){return `${c.green?'🟢':''}${c.yellow?'🟡':''}${c.red?'🔴':''}`||'לא פעיל';}

function addPerson(){openDialog(`<button class="close-x" data-close aria-label="סגירה">×</button><h2>הוסף אדם</h2><p>בגרסת הווב מזינים ידנית. ב־Android אפשר גם לבחור מאנשי הקשר בלי לתת גישה לכל פנקס הכתובות.</p><div class="field"><label>שם<input id="name" autocomplete="name"></label></div><div class="field"><label>מספר טלפון<input id="phone" inputmode="tel" autocomplete="tel"></label></div><div class="field"><label>קשר/תפקיד<input id="role" placeholder="משפחה, חבר, חבר מהיחידה, מטפל..."></label></div><div class="actions"><button class="primary" id="save">הוסף</button><button class="text-btn" data-close>ביטול</button></div>`,()=>{body.querySelector('#save').onclick=async()=>{const name=body.querySelector('#name').value.trim(),phone=body.querySelector('#phone').value.trim(),role=body.querySelector('#role').value.trim()||'אדם קרוב';if(!name||digits(phone).length<7)return alert('צריך שם ומספר טלפון תקין.');if(state.contacts.some(c=>normalizeComparable(c.phone)===normalizeComparable(phone)))return alert('המספר כבר נמצא במעגל.');const c={id:id(),name,phone,role,green:true,yellow:true,red:true};state.contacts.push(c);if(state.contacts.length===1)state.redFirst=`contact:${c.id}`;await save();peopleManager();};});}

function editPerson(cid){const c=state.contacts.find(x=>x.id===cid);if(!c)return;openDialog(`<button class="close-x" data-close aria-label="סגירה">×</button><h2>${esc(c.name)}</h2><p>${mask(c.phone)}</p><div class="field"><label>קשר/תפקיד<input id="role" value="${esc(c.role)}"></label></div><div class="checks"><label class="check"><input id="g" type="checkbox" ${c.green?'checked':''}>🟢 יופיע כשמשהו מתחיל לעלות</label><label class="check"><input id="y" type="checkbox" ${c.yellow?'checked':''}>🟡 יופיע כשקשה לי עכשיו</label><label class="check"><input id="r" type="checkbox" ${c.red?'checked':''}>🔴 יופיע כשצריך עזרה עכשיו</label></div><div class="actions"><button class="primary" id="save">שמור</button><button class="secondary" id="primary" ${primary()?.id===c.id?'disabled':''}>★ קבע כאיש קשר ראשי</button><button class="secondary" id="coord">שלח הודעת תיאום מראש</button><button class="secondary" id="remove">הסר מהמעגל</button><button class="text-btn" data-close>סיום</button></div>`,()=>{
  body.querySelector('#save').onclick=async()=>{const g=body.querySelector('#g').checked,y=body.querySelector('#y').checked,r=body.querySelector('#r').checked;if(!g&&!y&&!r)return alert('בחר לפחות רמה אחת.');c.role=body.querySelector('#role').value.trim()||'אדם קרוב';c.green=g;c.yellow=y;c.red=r;await save();peopleManager();};
  body.querySelector('#primary').onclick=async()=>{state.contacts=state.contacts.filter(x=>x.id!==c.id);state.contacts.unshift(c);await save();peopleManager();};
  body.querySelector('#coord').onclick=()=>wa(c.phone,coordinationMessage());
  body.querySelector('#remove').onclick=async()=>{if(!confirm(`להסיר את ${c.name}?`))return;state.contacts=state.contacts.filter(x=>x.id!==c.id);if(state.redFirst===`contact:${c.id}`)state.redFirst='';await save();peopleManager();};
});}

async function clearPeople(){if(!confirm('למחוק את כל האנשים מהאפליקציה הזו?'))return;state.contacts=[];if(state.redFirst.startsWith('contact:'))state.redFirst='';await save();peopleManager();}

function officialManager(){openDialog(`<button class="close-x" data-close aria-label="סגירה">×</button><h2>עזרה רשמית</h2><p>הקווים האלה נפרדים מהמעגל הפרטי. אתה מחליט מה יוצג.</p><div class="checks">${OFFICIAL.map(s=>`<label class="check"><input class="official-check" data-id="${s.id}" type="checkbox" ${state.officialEnabled[s.id]?'checked':''}><span><b>${esc(s.name)} — ${esc(s.phone)}</b><small class="official-note">${esc(s.note)}</small></span></label>`).join('')}</div><div class="actions"><button class="primary" id="done">סיום</button></div>`,()=>{body.querySelector('#done').onclick=async()=>{body.querySelectorAll('.official-check').forEach(c=>state.officialEnabled[c.dataset.id]=c.checked);if(state.redFirst.startsWith('official:')&&!state.officialEnabled[state.redFirst.slice(9)])state.redFirst='';await save();closeDialog();};});}

function chooseOfficial(){const list=enabledOfficial();if(!list.length)return officialManager();openDialog(`<button class="close-x" data-close aria-label="סגירה">×</button><h2>קו סיוע</h2><div class="stack">${list.map(s=>`<button class="secondary official" data-id="${s.id}">${esc(s.name)} — ${esc(s.phone)}</button>`).join('')}</div><div class="actions"><button class="text-btn" id="manage">ניהול הרשימה</button><button class="text-btn" data-close>חזרה</button></div>`,()=>{body.querySelectorAll('.official').forEach(b=>b.onclick=()=>officialOptions(OFFICIAL.find(s=>s.id===b.dataset.id)));body.querySelector('#manage').onclick=officialManager;});}

function officialOptions(s){openDialog(`<button class="close-x" data-close aria-label="סגירה">×</button><h2>${esc(s.name)}</h2><p>${esc(s.note)}</p><div class="actions"><button class="danger" id="call">חייג ${esc(s.phone)}</button>${s.whatsapp?'<button class="secondary" id="wa">WhatsApp</button>':''}<button class="text-btn" data-close>חזרה</button></div>`,()=>{body.querySelector('#call').onclick=()=>call(s.phone);if(s.whatsapp)body.querySelector('#wa').onclick=()=>wa(s.whatsapp,'שלום, אני מבקש/ת קשר ותמיכה.');});}

function chooseRedFirst(){const opts=[...state.contacts.map(c=>({value:`contact:${c.id}`,label:`אדם: ${c.name} · ${c.role}`})),...enabledOfficial().map(s=>({value:`official:${s.id}`,label:`קו סיוע: ${s.name} · ${s.phone}`}))];if(!opts.length)return addPerson();openDialog(`<button class="close-x" data-close aria-label="סגירה">×</button><h2>מה יופיע ראשון באדום?</h2><div class="stack">${opts.map(o=>`<button class="secondary red-first" data-value="${esc(o.value)}">${esc(o.label)}</button>`).join('')}</div><div class="actions"><button class="text-btn" data-close>ביטול</button></div>`,()=>{body.querySelectorAll('.red-first').forEach(b=>b.onclick=async()=>{state.redFirst=b.dataset.value;await save();closeDialog();});});}

function messagesManager(){openDialog(`<button class="close-x" data-close aria-label="סגירה">×</button><h2>הודעות מוכנות</h2><p>עורכים בזמן רגוע. ההודעה מוצגת שוב לפני פתיחת WhatsApp או SMS.</p><div class="actions"><button class="secondary msg" data-level="green">🟢 משהו מתחיל לעלות</button><button class="secondary msg" data-level="yellow">🟡 קשה לי עכשיו</button><button class="secondary msg" data-level="red">🔴 צריך עזרה עכשיו</button><button class="text-btn" data-close>חזרה</button></div>`,()=>body.querySelectorAll('.msg').forEach(b=>b.onclick=()=>editMessage(b.dataset.level)));}
function editMessage(level){const m=levelMeta(level);openDialog(`<button class="close-x" data-close aria-label="סגירה">×</button><h2>${m.symbol} ${m.title}</h2><div class="field"><label>הודעה<textarea id="msg">${esc(state.messages[level])}</textarea></label></div><div class="actions"><button class="primary" id="save">שמור</button><button class="text-btn" data-close>ביטול</button></div>`,()=>{body.querySelector('#save').onclick=async()=>{const v=body.querySelector('#msg').value.trim();if(!v)return;state.messages[level]=v;await save();messagesManager();};});}

function emergency(){openDialog(`<button class="close-x" data-close aria-label="סגירה">×</button><h2>שירותי חירום</h2><p>אם נדרשת עזרה רפואית או ביטחונית מיידית, אפשר לפתוח את החייגן.</p><div class="actions"><button class="danger" id="mda">מד״א — 101</button><button class="secondary" id="police">משטרה — 100</button><button class="text-btn" data-close>חזרה</button></div>`,()=>{body.querySelector('#mda').onclick=()=>call('101');body.querySelector('#police').onclick=()=>call('100');});}

async function boot(){
  state=mergeState(await secureStore.load());
  updateButtonLabels();
  document.querySelectorAll('.level').forEach(b=>b.onclick=()=>handleLevel(b.dataset.level));
  document.getElementById('peopleBtn').onclick=peopleManager;
  document.getElementById('officialBtn').onclick=officialManager;
  document.getElementById('redFirstBtn').onclick=chooseRedFirst;
  document.getElementById('messagesBtn').onclick=messagesManager;
  if('serviceWorker' in navigator) navigator.serviceWorker.register('sw.js').catch(()=>{});
}
boot();
