const OFFICIAL = [{"id":"natal","name":"נט״ל","phone":"*3362","whatsapp":"","note":"קו סיוע לטראומה על רקע מלחמה וטרור — יש לאמת מול המקור הרשמי לפני כל שחרור"},{"id":"one_soul","name":"נפש אחת — אגף השיקום","phone":"*8944","whatsapp":"","note":"קו תמיכה של אגף השיקום — יש לאמת מול המקור הרשמי לפני כל שחרור"},{"id":"eran","name":"ער״ן","phone":"1201","whatsapp":"","note":"עזרה ראשונה נפשית — יש לאמת מול המקור הרשמי לפני כל שחרור"},{"id":"halumbulance","name":"הלומבולנס","phone":"02-6466466","whatsapp":"97226466466","note":"קו עמיתים ותמיכה קהילתי — יש לאמת מול הארגון לפני הפצה רחבה"}];

const DEFAULTS = {
  version:3,
  contacts:[],
  officialEnabled:{natal:true,one_soul:true,eran:true,halumbulance:true},
  redFirstContactId:'',
  messages:{
    green:"משהו מתחיל לעלות. אני רוצה קשר. לא צריך לפתור או לתחקר — רק להיות איתי. אם אפשר, צור/י איתי קשר.",
    yellow:"קשה לי עכשיו. אני צריך/ה קשר בהקדם. ייתכן שיהיה לי קשה להסביר או לדבר. בבקשה צור/י איתי קשר כשאת/ה רואה את ההודעה.",
    red:"צריך עזרה עכשיו. אני צריך/ה שמישהו יהיה איתי עכשיו. ייתכן שיהיה לי קשה לדבר או להסביר. בבקשה צור/י איתי קשר עכשיו."
  }
};

let state = structuredClone(DEFAULTS);
let securePersistenceAvailable = true;
const dlg = document.getElementById('dialog');
const body = document.getElementById('dialogBody');
const esc = s => String(s ?? '').replace(/[&<>'"]/g, c => ({'&':'&amp;','<':'&lt;','>':'&gt;',"'":'&#39;','"':'&quot;'}[c]));
const id = () => (globalThis.crypto?.randomUUID ? crypto.randomUUID() : `${Date.now()}-${Math.random()}`);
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
  base.redFirstContactId=String(v.redFirstContactId||'');
  if(!base.redFirstContactId && typeof v.redFirst==='string' && v.redFirst.startsWith('contact:')) base.redFirstContactId=v.redFirst.slice(8);
  if(!base.contacts.some(c=>c.id===base.redFirstContactId && c.red)) base.redFirstContactId='';
  base.messages={...base.messages,...(v.messages||{})};
  return base;
}

const secureStore = (()=>{
  const DB='lo-mehakim-secure', STORE='keys', KEY='config-key', DATA='lo-mehakim-config-v3', OLD='lo-mehakim-config-v2';
  const supported=()=>Boolean(globalThis.isSecureContext && globalThis.crypto?.subtle && globalThis.indexedDB);
  function openDB(){
    return new Promise((res,rej)=>{
      const r=indexedDB.open(DB,1);
      r.onupgradeneeded=()=>{if(!r.result.objectStoreNames.contains(STORE))r.result.createObjectStore(STORE);};
      r.onsuccess=()=>res(r.result); r.onerror=()=>rej(r.error);
    });
  }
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
    available:supported,
    async save(obj){
      if(!supported()) throw new Error('SECURE_STORAGE_UNAVAILABLE');
      const key=await getKey();
      const iv=crypto.getRandomValues(new Uint8Array(12));
      const plain=new TextEncoder().encode(JSON.stringify(obj));
      const ct=await crypto.subtle.encrypt({name:'AES-GCM',iv},key,plain);
      localStorage.setItem(DATA,JSON.stringify({iv:b64(iv),ct:b64(ct)}));
      localStorage.removeItem(OLD);
    },
    async load(){
      if(!supported()) return null;
      const raw=localStorage.getItem(DATA) || localStorage.getItem(OLD);
      if(!raw) return null;
      try{
        const rec=JSON.parse(raw);
        if(rec.plain){ localStorage.removeItem(DATA); localStorage.removeItem(OLD); return null; }
        const key=await getKey();
        const plain=await crypto.subtle.decrypt({name:'AES-GCM',iv:unb64(rec.iv)},key,unb64(rec.ct));
        const parsed=JSON.parse(new TextDecoder().decode(plain));
        if(localStorage.getItem(OLD)){localStorage.removeItem(OLD); await this.save(parsed);}
        return parsed;
      }catch(e){return null;}
    },
    clear(){localStorage.removeItem(DATA);localStorage.removeItem(OLD);}
  };
})();

async function save(){
  try{
    await secureStore.save(state);
    securePersistenceAvailable=true;
    updateButtonLabels();
    updateStorageNote();
    return true;
  }catch(e){
    securePersistenceAvailable=false;
    updateStorageNote();
    alert('במכשיר או בדפדפן הזה אין כרגע אחסון מוצפן זמין. כדי לא לשמור פרטים אישיים בצורה חלשה, השינויים יישארו רק עד סגירת הדף.');
    return false;
  }
}

function closeDialog(){if(dlg.open)dlg.close();}
function openDialog(html, after){body.innerHTML=html; dlg.showModal(); body.querySelectorAll('[data-close]').forEach(x=>x.onclick=closeDialog); if(after)after();}
function enabledOfficial(){return OFFICIAL.filter(s=>state.officialEnabled[s.id]);}
function eligible(level){return state.contacts.filter(c=>c[level]);}
function primary(){return state.contacts[0]||null;}
function redFirstContact(){return state.contacts.find(c=>c.id===state.redFirstContactId && c.red) || eligible('red')[0] || null;}
function updateStorageNote(){
  const n=document.getElementById('storageNote'); if(!n)return;
  n.textContent=securePersistenceAvailable?'הפרטים האישיים נשמרים מוצפנים בדפדפן במכשיר הזה.':'אחסון מוצפן לא זמין כרגע — פרטים אישיים לא יישמרו אחרי סגירת הדף.';
}
function updateButtonLabels(){
  document.getElementById('peopleBtn').textContent=`👥 האנשים שלי (${state.contacts.length}/8)`;
  const c=redFirstContact();
  document.getElementById('redFirstBtn').textContent=`🔴 מי האדם הראשון באדום${c?` — ${c.name}`:''}`;
}

function coordinationMessage(){return "אני מגדיר/ה אותך במעגל התמיכה שלי באפליקציה ‘לא מחכים לקצה’. אם תקבל/י ממני הודעה עם 🟢, 🟡 או 🔴, הדבר העיקרי שאני מבקש/ת הוא ליצור איתי קשר ולהיות איתי לפי מה שסיכמנו מראש. לא חייבים לפתור או לחקור — קודם להיות בקשר.";}
function wa(phone,msg){const p=normalizeWA(phone); if(!p)return; location.href=`https://wa.me/${p}?text=${encodeURIComponent(msg)}`;}
function sms(phone,msg){location.href=`sms:${encodeURIComponent(phone)}?body=${encodeURIComponent(msg)}`;}
function call(phone){location.href=`tel:${encodeURIComponent(phone)}`;}
function levelMeta(level){return {green:{symbol:'🟢',title:"משהו מתחיל לעלות"},yellow:{symbol:'🟡',title:"קשה לי עכשיו"},red:{symbol:'🔴',title:"צריך עזרה עכשיו"}}[level];}

function handleLevel(level){
  const list=eligible(level);
  if(!list.length) return noContact(level);
  if(level==='red') return redFlow();
  const c=list[0], m=levelMeta(level);
  openDialog(`<button class="close-x" data-close aria-label="סגירה">×</button><h2>${m.symbol} ${m.title}</h2><p>הרמזור פונה רק לאנשים שהגדרת לרמה הזו.</p><div class="actions"><button class="primary big-first" id="first">${esc(c.name)} — בקשת קשר</button>${list.length>1?'<button class="secondary" id="other">אדם אחר מהמעגל שלי</button>':''}<button class="text-btn" data-close>חזרה</button></div>`,()=>{
    body.querySelector('#first').onclick=()=>sendOptions(c,level);
    const other=body.querySelector('#other'); if(other)other.onclick=()=>choosePerson(level);
  });
}

function noContact(level){
  const m=levelMeta(level);
  openDialog(`<button class="close-x" data-close aria-label="סגירה">×</button><h2>${m.symbol} ${m.title}</h2><p>עוד לא הגדרת אדם לכפתור הזה. הרמזור פונה רק לאנשים שאתה בוחר בעצמך.</p><div class="actions"><button class="primary" id="people">האנשים שלי</button><button class="text-btn" data-close>חזרה</button></div>`,()=>{body.querySelector('#people').onclick=peopleManager;});
}

function redFlow(){
  const list=eligible('red'), first=redFirstContact();
  if(!first) return noContact('red');
  openDialog(`<button class="close-x" data-close aria-label="סגירה">×</button><h2>🔴 צריך עזרה עכשיו</h2><p>מוצג קודם האדם שבחרת בזמן רגוע. שום גוף רשמי לא מקבל את הלחיצה.</p><div class="actions"><button class="danger big-first" id="first">${esc(first.name)} — בקשת קשר עכשיו</button>${list.length>1?'<button class="secondary" id="people">אדם אחר מהאדום</button>':''}<button class="text-btn" data-close>חזרה</button></div>`,()=>{
    body.querySelector('#first').onclick=()=>sendOptions(first,'red');
    const people=body.querySelector('#people'); if(people)people.onclick=()=>choosePerson('red');
  });
}

function choosePerson(level){
  const list=eligible(level); if(!list.length)return noContact(level);
  openDialog(`<button class="close-x" data-close aria-label="סגירה">×</button><h2>למי לפנות?</h2><div class="stack">${list.map((c,i)=>`<button class="secondary person" data-id="${esc(c.id)}">${i===0?'★ ':''}${esc(c.name)} · ${esc(c.role)} · ${mask(c.phone)}</button>`).join('')}</div><div class="actions"><button class="text-btn" id="manage">ניהול המעגל</button><button class="text-btn" data-close>חזרה</button></div>`,()=>{
    body.querySelectorAll('.person').forEach(b=>b.onclick=()=>sendOptions(state.contacts.find(c=>c.id===b.dataset.id),level));
    body.querySelector('#manage').onclick=peopleManager;
  });
}

function sendOptions(c,level){
  const m=levelMeta(level), msg=`${m.symbol} ${m.title}\n${state.messages[level]}`;
  openDialog(`<button class="close-x" data-close aria-label="סגירה">×</button><h2>${m.symbol} ${m.title}</h2><p><b>עבור:</b> ${esc(c.name)} · ${esc(c.role)}</p><p class="muted">שום דבר לא נשלח עד שתבחר פעולה באפליקציה החיצונית.</p><div class="row">${esc(msg).replace(/\n/g,'<br>')}</div><div class="actions"><button class="primary" id="wa">WhatsApp — הודעה מוכנה</button><button class="secondary" id="sms">SMS — הודעה מוכנה</button><button class="secondary" id="call">חייג ל־${esc(c.name)}</button><button class="text-btn" data-close>ביטול</button></div>`,()=>{
    body.querySelector('#wa').onclick=()=>wa(c.phone,msg);
    body.querySelector('#sms').onclick=()=>sms(c.phone,msg);
    body.querySelector('#call').onclick=()=>call(c.phone);
  });
}

function peopleManager(){
  openDialog(`<button class="close-x" data-close aria-label="סגירה">×</button><h2>האנשים שלי</h2><p>רק אנשים שאתה מוסיף נמצאים כאן. הראשון הוא איש הקשר הראשי.</p><div class="stack">${state.contacts.length?state.contacts.map((c,i)=>`<button class="secondary edit-person" data-id="${esc(c.id)}">${i===0?'★ ':''}${esc(c.name)} · ${esc(c.role)} · ${levels(c)}</button>`).join(''):'<div class="empty">עדיין לא הוספת אנשים.</div>'}</div><div class="actions"><button class="primary" id="add" ${state.contacts.length>=8?'disabled':''}>＋ הוסף אדם</button><button class="secondary" id="clear" ${!state.contacts.length?'disabled':''}>נקה את המעגל הפרטי</button><button class="text-btn" data-close>סיום</button></div>`,()=>{
    body.querySelectorAll('.edit-person').forEach(b=>b.onclick=()=>editPerson(b.dataset.id));
    body.querySelector('#add').onclick=addPerson;
    body.querySelector('#clear').onclick=clearPeople;
  });
}
function levels(c){return `${c.green?'🟢':''}${c.yellow?'🟡':''}${c.red?'🔴':''}`||'לא פעיל';}

function addPerson(){
  openDialog(`<button class="close-x" data-close aria-label="סגירה">×</button><h2>הוסף אדם</h2><p>בגרסת הווב מזינים ידנית. ב־Android אפשר גם לבחור איש קשר בלי לתת גישה לכל פנקס הכתובות.</p><div class="field"><label>שם<input id="name" autocomplete="name"></label></div><div class="field"><label>מספר טלפון<input id="phone" inputmode="tel" autocomplete="tel"></label></div><div class="field"><label>קשר/תפקיד<input id="role" placeholder="משפחה, חבר, חבר מהיחידה, מטפל..."></label></div><div class="actions"><button class="primary" id="save">הוסף</button><button class="text-btn" data-close>ביטול</button></div>`,()=>{
    body.querySelector('#save').onclick=async()=>{
      const name=body.querySelector('#name').value.trim(), phone=body.querySelector('#phone').value.trim(), role=body.querySelector('#role').value.trim()||'אדם קרוב';
      if(!name||digits(phone).length<7)return alert('צריך שם ומספר טלפון תקין.');
      if(state.contacts.some(c=>normalizeComparable(c.phone)===normalizeComparable(phone)))return alert('המספר כבר נמצא במעגל.');
      const c={id:id(),name,phone,role,green:true,yellow:true,red:true};
      state.contacts.push(c); if(state.contacts.length===1)state.redFirstContactId=c.id; await save(); peopleManager();
    };
  });
}

function editPerson(cid){
  const c=state.contacts.find(x=>x.id===cid); if(!c)return;
  openDialog(`<button class="close-x" data-close aria-label="סגירה">×</button><h2>${esc(c.name)}</h2><p>${mask(c.phone)}</p><div class="field"><label>קשר/תפקיד<input id="role" value="${esc(c.role)}"></label></div><div class="checks"><label class="check"><input id="g" type="checkbox" ${c.green?'checked':''}>🟢 יופיע כשמשהו מתחיל לעלות</label><label class="check"><input id="y" type="checkbox" ${c.yellow?'checked':''}>🟡 יופיע כשקשה לי עכשיו</label><label class="check"><input id="r" type="checkbox" ${c.red?'checked':''}>🔴 יופיע כשצריך עזרה עכשיו</label></div><div class="actions"><button class="primary" id="save">שמור</button><button class="secondary" id="primary" ${primary()?.id===c.id?'disabled':''}>★ קבע כאיש קשר ראשי</button><button class="secondary" id="coord">שלח הודעת תיאום מראש</button><button class="secondary" id="remove">הסר מהמעגל</button><button class="text-btn" data-close>סיום</button></div>`,()=>{
    body.querySelector('#save').onclick=async()=>{
      const g=body.querySelector('#g').checked,y=body.querySelector('#y').checked,r=body.querySelector('#r').checked;
      if(!g&&!y&&!r)return alert('בחר לפחות רמה אחת.');
      c.role=body.querySelector('#role').value.trim()||'אדם קרוב'; c.green=g;c.yellow=y;c.red=r;
      if(!r && state.redFirstContactId===c.id)state.redFirstContactId=''; await save(); peopleManager();
    };
    body.querySelector('#primary').onclick=async()=>{state.contacts=state.contacts.filter(x=>x.id!==c.id);state.contacts.unshift(c);if(!state.redFirstContactId&&c.red)state.redFirstContactId=c.id;await save();peopleManager();};
    body.querySelector('#coord').onclick=()=>wa(c.phone,coordinationMessage());
    body.querySelector('#remove').onclick=async()=>{if(!confirm(`להסיר את ${c.name}?`))return;state.contacts=state.contacts.filter(x=>x.id!==c.id);if(state.redFirstContactId===c.id)state.redFirstContactId='';await save();peopleManager();};
  });
}

async function clearPeople(){if(!confirm('למחוק את כל האנשים מהאפליקציה הזו?'))return;state.contacts=[];state.redFirstContactId='';await save();peopleManager();}

function officialManager(){
  openDialog(`<button class="close-x" data-close aria-label="סגירה">×</button><h2>קווי תמיכה חיצוניים</h2><p>הקווים האלה נפרדים לגמרי מהרמזור. אתה מחליט מה יוצג כאן.</p><div class="checks">${OFFICIAL.map(s=>`<label class="check"><input class="official-check" data-id="${s.id}" type="checkbox" ${state.officialEnabled[s.id]?'checked':''}><span><b>${esc(s.name)} — ${esc(s.phone)}</b><small class="official-note">${esc(s.note)}</small></span></label>`).join('')}</div><div class="actions"><button class="primary" id="done">שמור וסיים</button><button class="secondary" id="open">פתח את קווי התמיכה</button></div>`,()=>{
    body.querySelector('#done').onclick=async()=>{body.querySelectorAll('.official-check').forEach(c=>state.officialEnabled[c.dataset.id]=c.checked);await save();closeDialog();};
    body.querySelector('#open').onclick=()=>{body.querySelectorAll('.official-check').forEach(c=>state.officialEnabled[c.dataset.id]=c.checked);chooseOfficial();};
  });
}

function chooseOfficial(){
  const list=enabledOfficial(); if(!list.length)return officialManager();
  openDialog(`<button class="close-x" data-close aria-label="סגירה">×</button><h2>קווי תמיכה וחירום</h2><p>המסך הזה נפרד מהרמזור. בחירה כאן בלבד פותחת קו חיצוני.</p><div class="stack">${list.map(s=>`<button class="secondary official" data-id="${s.id}">${esc(s.name)} — ${esc(s.phone)}</button>`).join('')}</div><div class="actions"><button class="danger" id="em">שירותי חירום</button><button class="text-btn" id="manage">ניהול הרשימה</button><button class="text-btn" data-close>חזרה</button></div>`,()=>{
    body.querySelectorAll('.official').forEach(b=>b.onclick=()=>officialOptions(OFFICIAL.find(s=>s.id===b.dataset.id)));
    body.querySelector('#em').onclick=emergency; body.querySelector('#manage').onclick=officialManager;
  });
}

function officialOptions(s){
  openDialog(`<button class="close-x" data-close aria-label="סגירה">×</button><h2>${esc(s.name)}</h2><p>${esc(s.note)}</p><div class="actions"><button class="danger" id="call">חייג ${esc(s.phone)}</button>${s.whatsapp?'<button class="secondary" id="wa">WhatsApp</button>':''}<button class="text-btn" data-close>חזרה</button></div>`,()=>{
    body.querySelector('#call').onclick=()=>call(s.phone); const w=body.querySelector('#wa'); if(w)w.onclick=()=>wa(s.whatsapp,'שלום, אני מבקש/ת קשר ותמיכה.');
  });
}

function chooseRedFirst(){
  const opts=eligible('red'); if(!opts.length)return noContact('red');
  openDialog(`<button class="close-x" data-close aria-label="סגירה">×</button><h2>מי האדם הראשון באדום?</h2><p>רק אנשים שהגדרת לאדום מופיעים כאן.</p><div class="stack">${opts.map(c=>`<button class="secondary red-first" data-value="${esc(c.id)}">${esc(c.name)} · ${esc(c.role)}</button>`).join('')}</div><div class="actions"><button class="text-btn" data-close>ביטול</button></div>`,()=>{
    body.querySelectorAll('.red-first').forEach(b=>b.onclick=async()=>{state.redFirstContactId=b.dataset.value;await save();closeDialog();});
  });
}

function messagesManager(){openDialog(`<button class="close-x" data-close aria-label="סגירה">×</button><h2>הודעות מוכנות</h2><p>עורכים בזמן רגוע. ההודעה מוצגת שוב לפני פתיחת WhatsApp או SMS.</p><div class="actions"><button class="secondary msg" data-level="green">🟢 משהו מתחיל לעלות</button><button class="secondary msg" data-level="yellow">🟡 קשה לי עכשיו</button><button class="secondary msg" data-level="red">🔴 צריך עזרה עכשיו</button><button class="text-btn" data-close>חזרה</button></div>`,()=>body.querySelectorAll('.msg').forEach(b=>b.onclick=()=>editMessage(b.dataset.level)));}
function editMessage(level){const m=levelMeta(level);openDialog(`<button class="close-x" data-close aria-label="סגירה">×</button><h2>${m.symbol} ${m.title}</h2><div class="field"><label>הודעה<textarea id="msg">${esc(state.messages[level])}</textarea></label></div><div class="actions"><button class="primary" id="save">שמור</button><button class="text-btn" data-close>ביטול</button></div>`,()=>{body.querySelector('#save').onclick=async()=>{const v=body.querySelector('#msg').value.trim();if(!v)return;state.messages[level]=v;await save();messagesManager();};});}

function emergency(){
  openDialog(`<button class="close-x" data-close aria-label="סגירה">×</button><h2>שירותי חירום</h2><p>פתיחת החייגן נעשית רק אחרי בחירה מפורשת.</p><div class="actions"><button class="danger" id="mda">מד״א — 101</button><button class="secondary" id="police">משטרה — 100</button><button class="text-btn" data-close>חזרה</button></div>`,()=>{body.querySelector('#mda').onclick=()=>call('101');body.querySelector('#police').onclick=()=>call('100');});
}

async function boot(){
  securePersistenceAvailable=secureStore.available();
  state=mergeState(await secureStore.load());
  updateButtonLabels(); updateStorageNote();
  document.querySelectorAll('.level').forEach(b=>b.onclick=()=>handleLevel(b.dataset.level));
  document.getElementById('peopleBtn').onclick=peopleManager;
  document.getElementById('officialBtn').onclick=chooseOfficial;
  document.getElementById('redFirstBtn').onclick=chooseRedFirst;
  document.getElementById('messagesBtn').onclick=messagesManager;
  if('serviceWorker' in navigator) navigator.serviceWorker.register('sw.js').catch(()=>{});
}
boot();
