JS = r"""

// app/title приходят от партнёра по сети (core/network.py слушает порт
// 39721 без пароля и шифрования) — значит это ЧУЖИЕ, непроверенные
// строки. Раньше они вставлялись в innerHTML напрямую: посторонний,
// подключившийся к порту, мог прислать поддельный activity-пакет с
// title вида '<img src=x onerror="...">' и выполнить свой JS прямо в
// этом окне (а оттуда — вызвать pywebview.api.get_settings() и утащить
// API-ключ). escapeHtml() экранирует спецсимволы перед вставкой.
function escapeHtml(str){
  return String(str ?? '').replace(/[&<>"']/g, ch => ({
    '&':'&amp;', '<':'&lt;', '>':'&gt;', '"':'&quot;', "'":'&#39;'
  }[ch]));
}

const BADGES={gaming:'🎮 игра',browser:'🌐 браузер',chat:'💬 чат',
  music:'🎵 музыка',video:'▶ видео',work:'💻 работа',
  idle:'😴 AFK',streaming:'📡 стрим',other:'•'};
const STATUS_LABEL={'active':'','afk':'😴 AFK'};

function runDebugScan(){
  const el=document.getElementById('debug-result');
  el.innerHTML='<div style="color:rgba(255,255,255,0.2)">сканирую...</div>';
  pywebview.api.debug_scan().then(rows=>{
    if(!rows||!rows.length){ el.innerHTML='<div>ничего не найдено</div>'; return; }
    el.innerHTML=rows.map(r=>`
      <div style="padding:4px 0;border-bottom:0.5px solid rgba(255,255,255,0.05);
        display:flex;justify-content:space-between;gap:8px">
        <span style="color:${r.ignored?'rgba(255,255,255,0.2)':'#a89ef0'}">${escapeHtml(r.proc)}</span>
        <span style="color:rgba(255,255,255,0.25);overflow:hidden;text-overflow:ellipsis;
          white-space:nowrap;flex:1;text-align:right">${escapeHtml(r.title)}</span>
        <span style="color:${r.ignored?'#d4537e':'#1d9e75'}">${r.ignored?('игнор'+(r.reason?': '+r.reason:'')):'учтён'}</span>
      </div>`).join('');
  }).catch(e=>{ el.innerHTML='<div style="color:#d4537e">ошибка: '+e+'</div>'; });
}
const CAT_COLORS = {
  gaming:'#a89ef0',
  browser:'#7ab8ef',
  chat:'#5ddaaa',
  music:'#f0b352',
  work:'#a8d865',
  tlauncher:'#006400',

  torrent:'#c678ff',
  photo:'#ff9ecb',
  vpn:'#58c4c4',
  archive:'#c9a66b',
  myapps:'#ff7b72',
  Paneltask:'#FFD700',

  video:'#f08080',
  idle:'rgba(255,255,255,0.15)',
  other:'rgba(255,255,255,0.15)'
};

const CAT_NAMES = {
    browser: '🌐 Браузер',
    chat: '💬 Общение',
    work: '💻 Работа',
    music: '🎵 Музыка',
    gaming: '🎮 Игры',
    Paneltask: '📟 Панель задач',

    torrent: '⬇️ Торренты',
    photo: '🖼️ Фото',
    vpn: '🔒 VPN',
    archive: '📦 Архивы',
    myapps: '🛠️ Мои приложения',
    tlauncher: "🧱 Майнкрафт",

    streaming: '📡 Стрим',
    idle: '😴 AFK',
    other: '• Другое'
};

function showPage(name,btn){
  ['main','stats','settings'].forEach(p=>{
    document.getElementById('page-'+p).style.display = p===name?'block':'none';
  });
  document.querySelectorAll('.nav-btn').forEach(b=>b.classList.remove('active'));
  btn.classList.add('active');
  if(name==='settings') loadSettings();
  if(name==='stats'){ loadStats('today'); loadTimeStats(); loadSessionHistory(); }
}

function loadSessionHistory(){
  pywebview.api.get_session_history().then(sessions=>{
    const el = document.getElementById('stats-sessions');
    if(!sessions || !sessions.length){
      el.innerHTML = '<div style="color:rgba(255,255,255,0.2)">пока пусто — появится после первого закрытия приложения</div>';
      return;
    }
    el.innerHTML = sessions.map(s=>{
      const start = new Date(s.started_at);
      const end   = new Date(s.ended_at);
      const now = new Date();
      const daysAgo = Math.round((new Date(now.toDateString()) - new Date(start.toDateString())) / 86400000);
      let dateStr;
      if(daysAgo===0) dateStr='сегодня';
      else if(daysAgo===1) dateStr='вчера';
      else if(daysAgo===2) dateStr='позавчера';
      else dateStr=start.toLocaleDateString([], {day:'2-digit', month:'2-digit'});
      const timeStr = `${start.toLocaleTimeString([],{hour:'2-digit',minute:'2-digit'})}–${end.toLocaleTimeString([],{hour:'2-digit',minute:'2-digit'})}`;
      const total = s.active + s.afk;
      const activePct = total ? Math.round(s.active/total*100) : 0;
      const isToday = daysAgo===0;
      return `<div style="display:flex;align-items:center;gap:10px;padding:9px 10px;
        margin-bottom:6px;background:#1a1820;border-radius:10px;
        border-left:2.5px solid ${isToday ? '#534ab7' : 'rgba(255,255,255,0.1)'}">
        <div style="flex:1;min-width:0">
          <div style="font-size:11px;color:rgba(255,255,255,0.75);margin-bottom:4px">
            ${isToday ? '<span style="color:#a89ef0">●</span> ' : ''}${dateStr}, ${timeStr}
          </div>
          <div style="height:4px;border-radius:2px;background:rgba(255,255,255,0.06);overflow:hidden;display:flex">
            <div style="width:${activePct}%;background:#534ab7"></div>
            <div style="width:${100-activePct}%;background:#f0b352"></div>
          </div>
        </div>
        <div style="text-align:right;flex-shrink:0">
          <div style="font-size:13px;font-weight:600;color:#e8e6f0">${fmtTime(total)}</div>
          <div style="font-size:9px;color:rgba(255,255,255,0.3)">${activePct}% активен</div>
        </div>
      </div>`;
    }).join('');
  }).catch(()=>{});
}

function timeSince(iso){
  if(!iso) return '';
  const m=Math.floor((Date.now()-new Date(iso))/60000);
  if(m<1) return 'только что';
  if(m<60) return m+' мин';
  return Math.floor(m/60)+' ч '+(m%60)+' мин';
}

function fmtTime(s){
  if(s<60) return s+'с';
  const m=Math.floor(s/60);
  if(m<60) return m+'м';
  const h=Math.floor(m/60);
  return h+'ч '+(m%60?(' '+(m%60)+'м'):'');
}

let _prevApp={my:'',her:''};
function updateCard(prefix,data,online){
  document.getElementById(prefix+'-card').classList.toggle('offline-card',!online);
  const newApp=online?(data.app||'—'):'не в сети';
  if(newApp!==_prevApp[prefix]){
    _prevApp[prefix]=newApp;
    const card=document.getElementById(prefix+'-card');
    card.classList.remove('card-updated');
    void card.offsetWidth;
    card.classList.add('card-updated');
  }
  document.getElementById(prefix+'-app').textContent=newApp;
  document.getElementById(prefix+'-title').textContent=online?(data.title||''):'';
  document.getElementById(prefix+'-time').textContent=online?timeSince(data.since):'';
  const avatarEl = document.getElementById(prefix+'-avatar');
  if(data.name){
    document.getElementById(prefix+'-label').textContent=data.name;
    const col=document.getElementById(prefix==='my'?'my-col-title':'her-col-title');
    if(col) col.textContent=data.name;
  }
  if(data.avatar){
    avatarEl.style.backgroundImage=`url("${data.avatar}")`;
    avatarEl.classList.add('has-img');
    avatarEl.textContent='';
  } else {
    avatarEl.style.backgroundImage='';
    avatarEl.classList.remove('has-img');
    if(data.name) avatarEl.textContent=data.name[0].toUpperCase();
  }
  const genderClass = data.gender==='female' ? 'gender-female' : 'gender-male';
  const cardEl = document.getElementById(prefix+'-card');
  cardEl.classList.remove('gender-male','gender-female');
  cardEl.classList.add(genderClass);
  avatarEl.classList.remove('gender-male','gender-female');
  const status=(data.afk||data.status==='afk')?'afk':(data.status||'active');
  const cat=status==='afk'?'idle':(data.category||'other');
  const badge=document.getElementById(prefix+'-badge');
  badge.className='badge badge-'+(online?cat:'idle');
  if(!online) badge.textContent='офлайн';
  else if(status==='afk') badge.textContent='😴 AFK';
  else badge.textContent=BADGES[cat]||cat;

  cardEl.classList.toggle('afk-card', online && status === 'afk');

  if(prefix==='my'){
    const afkBtn=document.getElementById('btn-toggle-afk');
    if(afkBtn){
      const isManual=!!data.manual_afk;
      afkBtn.classList.toggle('active',isManual);
      afkBtn.textContent=isManual?'💤':'🌙';
      afkBtn.title=isManual?'Режим AFK активен (нажми, чтобы снять)':'Объявить AFK (Я отошёл)';
    }
  }

  const extraEl = document.getElementById(prefix+'-extra-info');
  const tooltipEl = document.getElementById(prefix+'-extra-tooltip');
  if(extraEl){
    const hasData = online && hasExtraInfo(data.extra_info);
    if(hasData){
      extraEl.style.display = 'inline-flex';
      if(tooltipEl) tooltipEl.innerHTML = renderExtraTooltip(data.extra_info);
    } else {
      extraEl.style.display = 'none';
      if(tooltipEl) tooltipEl.innerHTML = '';
      extraEl.classList.remove('show-tooltip');
    }
  }
}

function hasExtraInfo(extra){
  if(!extra) return false;
  if(typeof extra === 'string') return extra.trim().length > 0;
  if(typeof extra === 'object'){
    return !!(extra.music || extra.cs2);
  }
  return false;
}

function renderExtraTooltip(data){
  if(!data) return '';
  if(typeof data === 'string'){
    return `<div class="extra-popup-content"><div class="extra-raw-text">${escapeHtml(data)}</div></div>`;
  }

  const music = data.music;
  const cs2 = data.cs2;
  if(!music && !cs2) return '';

  let html = '<div class="extra-popup-content">';

  // 1. Блок Яндекс Музыки
  if(music && music.title){
    const isPlaying = music.status === 'playing';
    const statusText = isPlaying ? '▶ Играет' : '⏸ Пауза';
    const statusClass = isPlaying ? 'status-playing' : 'status-paused';
    const artist = music.artist ? escapeHtml(music.artist) : '';
    const title = escapeHtml(music.title);
    const fullTrack = music.artist ? `${music.artist} — ${music.title}` : music.title;
    const safeTrackCopy = escapeHtml(fullTrack).replace(/"/g, '&quot;');

    html += `
      <div class="extra-block extra-music">
        <div class="extra-header">
          <div class="extra-title-group">
            <span class="extra-icon">🎵</span>
            <span class="extra-name">Яндекс Музыка</span>
          </div>
          <span class="extra-pill ${statusClass}">${statusText}</span>
        </div>
        <div class="extra-track-wrap">
          <div class="extra-track-details" title="Нажмите, чтобы скопировать" onclick="copyTrackToClipboard(event, '${safeTrackCopy}')" style="cursor:pointer">
            <div class="extra-track-title">${title}</div>
            ${artist ? `<div class="extra-track-artist">${artist}</div>` : ''}
          </div>
          <button class="extra-copy-btn" onclick="copyTrackToClipboard(event, '${safeTrackCopy}')" title="Скопировать название трека">
            <svg viewBox="0 0 24 24" width="10" height="10" fill="currentColor">
              <path d="M16 1H4C2.9 1 2 1.9 2 3v14h2V3h12V1zm3 4H8C6.9 5 6 5.9 6 7v14c0 1.1.9 2 2 2h11c1.1 0 2-.9 2-2V7c0-1.1-.9-2-2-2zm0 16H8V7h11v14z"/>
            </svg>
            <span class="copy-label">копия</span>
          </button>
        </div>
      </div>
    `;
  }

  // Разделитель, если оба блока активны
  if(music && music.title && cs2){
    html += '<div class="extra-divider"></div>';
  }

  // 2. Блок CS2
  if(cs2){
    const isMenu = cs2.activity === 'menu';
    const statusText = isMenu ? 'В лобби' : 'В игре';
    const statusClass = isMenu ? 'status-lobby' : 'status-playing';
    const mapName = cs2.map ? escapeHtml(cs2.map) : (isMenu ? 'Главное меню' : 'В матче');
    const roundNum = cs2.round;
    const phase = cs2.phase;
    const ctScore = cs2.ct_score ?? 0;
    const tScore = cs2.t_score ?? 0;

    let subHtml = '';
    if(isMenu){
      subHtml = '<div class="extra-cs2-sub">Поиск игры / Главное меню</div>';
    } else {
      let roundStr = '';
      if(phase === 'warmup'){
        roundStr = 'Разминка';
      } else if(roundNum != null){
        roundStr = `Раунд ${roundNum}`;
      }
      subHtml = `
        <div class="extra-cs2-match-row">
          ${roundStr ? `<span class="extra-cs2-round">${roundStr}</span>` : '<span></span>'}
          <div class="extra-cs2-score">
            <span class="score-ct">CT ${ctScore}</span>
            <span class="score-sep">:</span>
            <span class="score-t">${tScore} T</span>
          </div>
        </div>
      `;
    }

    html += `
      <div class="extra-block extra-cs2">
        <div class="extra-header">
          <div class="extra-title-group">
            <span class="extra-icon">🎮</span>
            <span class="extra-name">CS2: ${mapName}</span>
          </div>
          <span class="extra-pill ${statusClass}">${statusText}</span>
        </div>
        ${subHtml}
      </div>
    `;
  }

  html += '</div>';
  return html;
}

function copyTrackToClipboard(e, text){
  if(e){
    e.stopPropagation();
    e.preventDefault();
  }
  if(!text) return;

  const temp = document.createElement('textarea');
  temp.innerHTML = text;
  const decoded = temp.value;

  const fallbackCopy = () => {
    try {
      temp.value = decoded;
      document.body.appendChild(temp);
      temp.select();
      document.execCommand('copy');
      document.body.removeChild(temp);
      return true;
    } catch(err) {
      return false;
    }
  };

  const onSuccess = () => {
    let target = null;
    if(e && e.currentTarget){
      if(e.currentTarget.classList.contains('extra-copy-btn')){
        target = e.currentTarget;
      } else if(e.currentTarget.parentNode){
        target = e.currentTarget.parentNode.querySelector('.extra-copy-btn');
      }
    }
    if(target){
      const orig = target.innerHTML;
      target.classList.add('copied');
      target.innerHTML = `
        <svg viewBox="0 0 24 24" width="10" height="10" fill="currentColor">
          <path d="M9 16.2L4.8 12l-1.4 1.4L9 19 21 7l-1.4-1.4L9 16.2z"/>
        </svg>
        <span class="copy-label">готово!</span>
      `;
      setTimeout(()=>{
        target.classList.remove('copied');
        target.innerHTML = orig;
      }, 1800);
    }
  };

  if(navigator.clipboard && navigator.clipboard.writeText){
    navigator.clipboard.writeText(decoded).then(onSuccess).catch(()=>{
      if(fallbackCopy()) onSuccess();
    });
  } else {
    if(fallbackCopy()) onSuccess();
  }
}

function toggleExtraTooltip(e, id){
  if(e) e.stopPropagation();
  const el = document.getElementById(id);
  if(el) el.classList.toggle('show-tooltip');
}

document.addEventListener('click', ()=>{
  document.querySelectorAll('.card-extra-info.show-tooltip').forEach(el=>el.classList.remove('show-tooltip'));
});

let _prevFirst={you:'',her:''};
function updateTimeline(myH,herH,myGender,herGender){
  const renderCol=(items,gender,colKey)=>{
    const dotClass = gender === 'female' ? 'tl-dot-female' : 'tl-dot-male';
    if(!items||!items.length) return `
      <div class="tl-item">
        <div class="tl-time">—</div>
        <div class="tl-dot ${dotClass}"></div>
        <div class="tl-app">пусто</div>
      </div>`;
    const topKey = (items[0].app||'') + (items[0].title||'') + (items[0].time||'');
    const isNew = topKey !== _prevFirst[colKey];
    _prevFirst[colKey] = topKey;

    const filtered = [];
    for(const item of items){
      if(!item) continue;
      if(filtered.length && filtered[filtered.length-1].app === item.app && (filtered[filtered.length-1].title||'') === (item.title||'')) continue;
      filtered.push(item);
      if(filtered.length >= 20) break;
    }

    return filtered.map((h,i)=>{
      const isNewItem = (i === 0 && isNew);
      const app = escapeHtml(h.app);
      const title = h.title ? ' — '+escapeHtml(h.title) : '';
      return `<div class="tl-item${isNewItem?' tl-item-new':''}">
        <div class="tl-time">${escapeHtml(h.time)}</div>
        <div class="tl-dot ${dotClass}"></div>
        <div class="tl-app">${app}${title}</div>
      </div>`;
    }).join('');
  };
  const youHtml = renderCol(myH,myGender||'male','you');
  const herHtml = renderCol(herH,herGender||'female','her');
  const elYou = document.getElementById('timeline-you');
  const elHer = document.getElementById('timeline-her');
  if(elYou && elYou.innerHTML !== youHtml) elYou.innerHTML = youHtml;
  if(elHer && elHer.innerHTML !== herHtml) elHer.innerHTML = herHtml;
}

function updateStatus(c){
  document.getElementById('conn-dot').className='dot '+(c?'dot-online':'dot-waiting');
  document.getElementById('conn-text').textContent=c?'оба онлайн':'ожидание партнёра...';
}

function updatePartnerStatus(st){
  const el = document.getElementById('her-online-since');
  if(!st){ el.textContent=''; el.className='online-since'; return; }
  const verb = st.gender==='female' ? 'была' : 'был';
  if(st.online){
    el.className = 'online-since is-online';
    el.innerHTML = `<span class="dot"></span> в сети с ${st.since}`;
  } else {
    const mins = st.last_session_minutes || 0;
    const dur = mins >= 60 ? `${Math.floor(mins/60)}ч ${mins%60}м` : `${mins}м`;
    el.className = 'online-since is-offline';
    el.innerHTML = mins > 0
      ? `<span class="dot"></span> не в сети с ${st.since} (${verb} ${dur})`
      : `<span class="dot"></span> не в сети с ${st.since}`;
  }
}

function updateMyOnlineSince(since){
  const el = document.getElementById('my-online-since');
  if(!el) return;
  el.className = 'online-since is-online';
  el.innerHTML = since ? `<span class="dot"></span> в сети с ${since}` : '';
}

function renderAvatarPreview(dataUri){
  const el=document.getElementById('settings-avatar-preview');
  if(!el) return;
  if(dataUri){
    el.style.backgroundImage=`url("${dataUri}")`;
    el.classList.add('has-img');
    el.textContent='';
  } else {
    el.style.backgroundImage='';
    el.classList.remove('has-img');
    el.textContent='Я';
  }
}

function pickAvatar(){
  pywebview.api.pick_avatar().then(uri=>{
    if(uri) renderAvatarPreview(uri);
  });
}

function removeAvatar(){
  pywebview.api.remove_avatar().then(()=>renderAvatarPreview(null));
}

// ── Настройки: отслеживание несохранённых изменений ──────────────
// Раньше "Приватный режим" сохранялся мгновенно по своему onchange, в
// обход кнопки "Сохранить" — а остальные поля ждали нажатия кнопки.


function generatePairingKey(){
  const chars = 'abcdefghjkmnpqrstuvwxyz23456789';
  const part = (len) => Array.from({length: len}, () => chars[Math.floor(Math.random() * chars.length)]).join('');
  const key = `tgt-${part(4)}-${part(4)}-${part(4)}`;
  const inp = document.getElementById('inp-pairing-key');
  if(inp){
    inp.value = key;
    autoSaveSettings();
  }
}

function copyPairingKey(btn){
  const inp = document.getElementById('inp-pairing-key');
  if(!inp || !inp.value) return;
  const text = inp.value;
  
  const showSuccess = () => {
    if(btn){
      const old = btn.textContent;
      btn.textContent = '✓';
      btn.style.color = '#78dce8';
      setTimeout(()=>{
        btn.textContent = old;
        btn.style.color = '';
      }, 1500);
    }
  };

  // 1. Стандартный execCommand через временный input
  try {
    inp.select();
    inp.setSelectionRange(0, 99999);
    if(document.execCommand('copy')){
      showSuccess();
      return;
    }
  } catch(e) {}

  // 2. Fallback через navigator.clipboard
  if(navigator.clipboard && navigator.clipboard.writeText){
    navigator.clipboard.writeText(text).then(showSuccess).catch(()=>{
      // 3. Через создание невидимого textarea
      const ta = document.createElement('textarea');
      ta.value = text;
      ta.style.position = 'fixed';
      ta.style.opacity = '0';
      document.body.appendChild(ta);
      ta.select();
      document.execCommand('copy');
      document.body.removeChild(ta);
      showSuccess();
    });
  }
}

let _autoSaveTimer = null;

function autoSaveSettings(){
  const nameEl = document.getElementById('inp-name');
  const genderEl = document.getElementById('inp-gender');
  const keyEl = document.getElementById('inp-pairing-key');
  const privEl = document.getElementById('tog-private');

  if(!nameEl || !genderEl || !keyEl || !privEl) return;

  const name = nameEl.value;
  const gender = genderEl.value;
  const pairing_key = keyEl.value;
  const private_mode = privEl.checked;

  // Моментально обновляем интерфейс своей карточки
  const myCard = document.getElementById('my-card');
  if(myCard){
    myCard.classList.remove('gender-male', 'gender-female');
    myCard.classList.add(gender === 'female' ? 'gender-female' : 'gender-male');
  }
  const myAvatar = document.getElementById('my-avatar');
  if(myAvatar && !myAvatar.classList.contains('has-img') && name){
    myAvatar.textContent = name[0].toUpperCase();
  }
  const myLabel = document.getElementById('my-label');
  if(myLabel && name) myLabel.textContent = name;

  pywebview.api.save_settings({
    name: name,
    gender: gender,
    pairing_key: pairing_key,
    private_mode: private_mode,
  }).catch(e=>console.error('autoSaveSettings error:', e));
}

function triggerAutoSave(debounceMs = 350){
  clearTimeout(_autoSaveTimer);
  _autoSaveTimer = setTimeout(autoSaveSettings, debounceMs);
}

let _settingsAutoSaveWired = false;
function _wireSettingsAutoSave(){
  if(_settingsAutoSaveWired) return;
  _settingsAutoSaveWired = true;

  const inpName = document.getElementById('inp-name');
  if(inpName){
    inpName.addEventListener('input', ()=>triggerAutoSave(350));
    inpName.addEventListener('change', autoSaveSettings);
  }
  const inpGender = document.getElementById('inp-gender');
  if(inpGender){
    inpGender.addEventListener('change', autoSaveSettings);
  }
  const inpKey = document.getElementById('inp-pairing-key');
  if(inpKey){
    inpKey.addEventListener('input', ()=>triggerAutoSave(500));
    inpKey.addEventListener('change', autoSaveSettings);
  }
  const togPrivate = document.getElementById('tog-private');
  if(togPrivate){
    togPrivate.addEventListener('change', autoSaveSettings);
  }
}

function setGender(val){
  const inp = document.getElementById('inp-gender');
  if(inp) inp.value = val;
  updateGenderUI(val);
  autoSaveSettings();
}

function updateGenderUI(val){
  const maleBtn = document.getElementById('gender-male');
  const femaleBtn = document.getElementById('gender-female');
  if(maleBtn) maleBtn.classList.toggle('active', val === 'male');
  if(femaleBtn) femaleBtn.classList.toggle('active', val === 'female');
  const preview = document.getElementById('settings-avatar-preview');
  if(preview){
    preview.classList.remove('gender-male', 'gender-female');
    preview.classList.add(val === 'female' ? 'gender-female' : 'gender-male');
  }
}

function loadSettings(){
  _wireSettingsAutoSave();
  pywebview.api.get_app_version().then(v=>{
    const b = document.getElementById('app-version-badge');
    if(b) b.textContent = 'v' + v;
  }).catch(()=>{});
  pywebview.api.get_settings().then(s=>{
    document.getElementById('inp-name').value=s.name||'';
    const gender = s.gender || 'male';
    const inpGender = document.getElementById('inp-gender');
    if(inpGender) inpGender.value = gender;
    updateGenderUI(gender);
    document.getElementById('inp-pairing-key').value=s.pairing_key||'';
    const autoTog = document.getElementById('tog-autostart');
    if (autoTog) autoTog.checked = s.autostart || false;
    const autoBtn = document.getElementById('btn-autostart');
    if (autoBtn) autoBtn.textContent = s.autostart ? 'включён ✓' : 'выключен';
    document.getElementById('tog-private').checked=s.private_mode||false;
    renderAvatarPreview(s.avatar||'');
  });
}

let _updateInfo = null;
let _bannerDismissed = false;

function dismissUpdateBanner(){
  _bannerDismissed = true;
  const banner = document.getElementById('update-banner');
  if(banner) banner.style.display = 'none';
}

function onUpdateBannerClick(){
  const navBtns = document.querySelectorAll('.nav-btn');
  if(navBtns && navBtns[2]) showPage('settings', navBtns[2]);
}

function applyUpdateFromBanner(){
  const bannerBtn = document.getElementById('btn-banner-update');
  if(bannerBtn){
    bannerBtn.disabled = true;
    bannerBtn.textContent = '⏳ Загрузка...';
  }
  applyUpdate();
}

function onTitlebarVersionClick(){
  if(_updateInfo && _updateInfo.has_update){
    const navBtns = document.querySelectorAll('.nav-btn');
    if(navBtns && navBtns[2]) showPage('settings', navBtns[2]);
  } else {
    checkUpdate(false);
  }
}

function checkUpdate(silent = false){
  const btn = document.getElementById('btn-check-update');
  const statusEl = document.getElementById('update-status-text');
  const actionBox = document.getElementById('update-action-box');
  const notesEl = document.getElementById('update-notes');
  const badge = document.getElementById('app-version-badge');
  const titlebarBadge = document.getElementById('titlebar-version-badge');
  const titlebarText = document.getElementById('titlebar-version-text');

  if(btn && !silent) btn.textContent = '⏳ Поиск...';
  if(statusEl && !silent) statusEl.textContent = 'Проверяем GitHub Releases...';
  if(!silent && titlebarBadge) titlebarBadge.title = 'Проверяем обновления...';

  pywebview.api.get_app_version().then(v=>{
    if(badge) badge.textContent = 'v' + v;
  }).catch(()=>{});

  pywebview.api.check_for_updates().then(res=>{
    if(btn) btn.textContent = 'Проверить';
    if(!res){
      if(statusEl && !silent) statusEl.textContent = 'Не удалось проверить обновления';
      return;
    }
    const currentVer = res.current_version || '';
    if(badge && currentVer) {
      badge.textContent = 'v' + currentVer;
    }

    if(res.has_update && res.download_url){
      _updateInfo = res;
      if(statusEl) {
        statusEl.innerHTML = `<span style="color:#6ee7b7;font-weight:600">Доступна новая версия v${res.latest_version}!</span>`;
      }
      if(notesEl) {
        notesEl.textContent = res.release_notes || `Доступна новая версия Together v${res.latest_version}`;
      }
      if(actionBox) {
        actionBox.style.display = 'block';
      }

      // Бейдж в заголовке
      if(titlebarBadge){
        titlebarBadge.classList.remove('is-latest');
        titlebarBadge.classList.add('has-update');
        titlebarBadge.title = `Доступно обновление Together v${res.latest_version}! Нажмите для перехода к обновлению`;
      }
      if(titlebarText){
        titlebarText.textContent = `v${currentVer} → v${res.latest_version} 🚀`;
      }

      // Плашка вверху страницы
      const updateBanner = document.getElementById('update-banner');
      const updateBannerVer = document.getElementById('update-banner-ver');
      if(updateBanner && !_bannerDismissed){
        if(updateBannerVer) updateBannerVer.textContent = 'v' + res.latest_version;
        updateBanner.style.display = 'flex';
      }
    } else {
      _updateInfo = null;
      if(actionBox) actionBox.style.display = 'none';
      const updateBanner = document.getElementById('update-banner');
      if(updateBanner) updateBanner.style.display = 'none';

      if(res.error){
        if(statusEl && !silent) statusEl.textContent = res.error;
        if(titlebarBadge){
          titlebarBadge.classList.remove('is-latest', 'has-update');
          titlebarBadge.title = `Together v${currentVer} (${res.error})`;
        }
      } else {
        if(statusEl){
          statusEl.textContent = `У вас последняя версия (v${currentVer})`;
        }
        if(titlebarBadge){
          titlebarBadge.classList.add('is-latest');
          titlebarBadge.classList.remove('has-update');
          titlebarBadge.title = `У вас актуальная версия Together v${currentVer} (обновлений не требуется)`;
        }
        if(titlebarText){
          titlebarText.textContent = `v${currentVer} ✓`;
        }
      }
    }
  }).catch(e=>{
    if(btn) btn.textContent = 'Проверить';
    if(statusEl && !silent) statusEl.textContent = 'Ошибка проверки: ' + e;
  });
}

function applyUpdate(){
  if(!_updateInfo || !_updateInfo.download_url) return;
  const btn = document.getElementById('btn-apply-update');
  const checkBtn = document.getElementById('btn-check-update');
  const bannerBtn = document.getElementById('btn-banner-update');
  const statusEl = document.getElementById('update-status-text');

  if(_updateInfo && _updateInfo.is_simulation){
    if(statusEl){
      statusEl.innerHTML = '<span style="color:#6ee7b7;font-weight:600">✓ Тест успешен! Кнопка работает (симуляция завершена)</span>';
    }
    if(bannerBtn){
      bannerBtn.textContent = '✓ Проверено';
      bannerBtn.disabled = false;
    }
    if(btn){
      btn.textContent = '✓ Тест завершён';
      btn.disabled = false;
    }
    setTimeout(()=>{
      dismissUpdateBanner();
    }, 1800);
    return;
  }

  if(btn) {
    btn.disabled = true;
    btn.textContent = '⏳ Загрузка обновления...';
  }
  if(bannerBtn) {
    bannerBtn.disabled = true;
    bannerBtn.textContent = '⏳ Загрузка...';
  }
  if(checkBtn) {
    checkBtn.disabled = true;
  }
  pywebview.api.apply_update(_updateInfo.download_url).then(res=>{
    if(res && res.success){
      if(res.restarting){
        if(btn) {
          btn.disabled = true;
          btn.textContent = '🚀 Перезапуск приложения...';
        }
        if(bannerBtn) {
          bannerBtn.textContent = '🚀 Перезапуск...';
        }
      } else if(res.dev_mode){
        alert(res.message);
        if(btn) {
          btn.disabled = false;
          btn.textContent = '📥 Скачать и установить обновление';
        }
        if(bannerBtn) {
          bannerBtn.disabled = false;
          bannerBtn.textContent = 'Обновить';
        }
        if(checkBtn) checkBtn.disabled = false;
      }
    } else {
      alert('Ошибка при установке обновления: ' + ((res && res.error) || 'неизвестная ошибка'));
      if(btn) {
        btn.disabled = false;
        btn.textContent = '📥 Скачать и установить обновление';
      }
      if(bannerBtn) {
        bannerBtn.disabled = false;
        bannerBtn.textContent = 'Обновить';
      }
      if(checkBtn) checkBtn.disabled = false;
    }
  }).catch(e=>{
    alert('Ошибка при скачивании: ' + e);
    if(btn) {
      btn.disabled = false;
      btn.textContent = '📥 Скачать и установить обновление';
    }
    if(bannerBtn) {
      bannerBtn.disabled = false;
      bannerBtn.textContent = 'Обновить';
    }
    if(checkBtn) checkBtn.disabled = false;
  });
}

function onUpdateProgress(pct){
  const btn = document.getElementById('btn-apply-update');
  if(btn) {
    btn.disabled = true;
    btn.textContent = `⏳ Загрузка (${pct}%)...`;
  }
  const bannerBtn = document.getElementById('btn-banner-update');
  if(bannerBtn) {
    bannerBtn.disabled = true;
    bannerBtn.textContent = `⏳ ${pct}%`;
  }
}

function showNetworkLog(){
  const el=document.getElementById('network-log-result');
  el.textContent='читаю лог...';
  pywebview.api.get_network_log(20).then(text=>{
    el.textContent = text && text.length ? text : 'лог пуст — событий пока не было';
  }).catch(e=>{ el.textContent='ошибка чтения лога: '+e; });
}

function reconnectNetwork(){
  const btn=document.getElementById('btn-reconnect');
  if(btn) btn.textContent='⏳ Переподключение...';
  pywebview.api.reconnect_network().then(()=>{
    setTimeout(()=>{
      if(btn) btn.textContent='🔄 Переподключиться к серверу';
      showNetworkLog();
    }, 1500);
  }).catch(e=>{
    if(btn) btn.textContent='🔄 Переподключиться к серверу';
  });
}

function toggleAutostart(){
  pywebview.api.toggle_autostart().then(on=>{
    const autoTog = document.getElementById('tog-autostart');
    if (autoTog) autoTog.checked = on;
    const autoBtn = document.getElementById('btn-autostart');
    if (autoBtn) autoBtn.textContent = on ? 'включён ✓' : 'выключен';
  });
}

function fmtHMS(s){
  if(!s||s<60) return s+'с';
  const m=Math.floor(s/60);
  if(m<60) return m+'м';
  const h=Math.floor(m/60);
  return h+'ч'+(m%60?' '+(m%60)+'м':'');
}

function loadTimeStats(){
  pywebview.api.get_time_stats().then(t=>{
    if(!t) return;
    const wholeSession = (t.active||0) + (t.afk||0);
    if(!wholeSession) return;
    const pctA = Math.round(t.active / wholeSession * 100);
    const el = document.getElementById('session-time');
    if(!el) return;
    el.innerHTML = `
      <div style="display:flex;justify-content:space-between;font-size:11px;color:rgba(255,255,255,0.35);margin-bottom:6px">
        <span>За сессию: <b style="color:rgba(255,255,255,0.7)">${fmtHMS(t.total)}</b></span>
        <span style="color:rgba(255,255,255,0.2)">${fmtHMS(t.afk)} AFK</span>
      </div>
      <div style="display:flex;height:6px;border-radius:3px;overflow:hidden;gap:2px">
        <div style="width:${pctA}%;background:#534ab7;border-radius:3px;transition:width .5s"></div>
        <div style="width:${100-pctA}%;background:rgba(255,255,255,0.08);border-radius:3px;transition:width .5s"></div>
      </div>
      <div style="display:flex;gap:12px;margin-top:5px;font-size:10px;color:rgba(255,255,255,0.25)">
        <span><span style="color:#a89ef0">■</span> активен ${fmtHMS(t.active)}</span>
        <span><span style="color:rgba(255,255,255,0.3)">■</span> AFK ${fmtHMS(t.afk)}</span>
      </div>`;
  }).catch(()=>{});
}

let _statsAppsCache = [];

function loadStats(period){
  document.getElementById('btn-today').className='btn'+(period==='today'?' btn-primary':'');
  document.getElementById('btn-week').className ='btn'+(period==='week' ?' btn-primary':'');
  document.getElementById('btn-all').className  ='btn'+(period==='all'  ?' btn-primary':'');
  window._lastStatsPeriod = period;
  pywebview.api.get_stats(period).then(data=>{
    document.getElementById('stats-date').textContent=
      period==='today'?'сегодня':(period==='week'?'последние 7 дней':'за всё время (топ-30)');
    const total=data.total||1;
    document.getElementById('stats-categories').innerHTML=
      (data.categories||[]).length===0
        ? '<div style="color:rgba(255,255,255,0.2);font-size:12px;margin-bottom:8px">нет данных — запусти и поработай немного</div>'
        : (data.categories||[]).map(c=>{
            const pct=Math.round(c.seconds/total*100);
            const color=CAT_COLORS[c.category]||'rgba(255,255,255,0.2)';
            return `<div style="margin-bottom:8px">
              <div style="display:flex;justify-content:space-between;font-size:11px;
                color:rgba(255,255,255,0.4);margin-bottom:4px">
                <span>${CAT_NAMES[c.category] || c.category}</span>
                <span>${fmtTime(c.seconds)}</span></div>
              <div style="height:4px;background:rgba(255,255,255,0.06);border-radius:2px">
                <div style="height:4px;width:${pct}%;background:${color};
                  border-radius:2px;transition:width .5s ease"></div>
              </div></div>`;
          }).join('');

    _statsAppsCache = data.apps || [];
    document.getElementById('stats-apps').innerHTML=
      _statsAppsCache.length===0
        ? '<div style="color:rgba(255,255,255,0.2);font-size:12px">нет данных</div>'
        : _statsAppsCache.map((a,i)=>{
            const color = a.color || CAT_COLORS[a.category] || 'rgba(255,255,255,0.2)';
            const label = a.display_name || a.app;
            return `<div class="tl-item stat-row" style="margin-bottom:5px;cursor:pointer" onclick="openStatEdit(${i})">
              <div style="font-size:11px;color:rgba(255,255,255,0.2);min-width:16px">${i+1}</div>
              <div style="width:6px;height:6px;border-radius:50%;background:${color};flex-shrink:0;margin-top:3px"></div>
              <div style="flex:1;font-size:12px;color:rgba(255,255,255,0.7)">${escapeHtml(label)}</div>
              <div style="font-size:11px;color:rgba(255,255,255,0.3)">${fmtTime(a.seconds)}</div>
              <button class="stat-del-btn" title="Удалить из статистики" onclick="event.stopPropagation();promptDeleteStat(${i})">✕</button>
            </div>`;
          }).join('');
  }).catch(()=>{});
}

// ── Редактирование/исключение приложения в статистике ────────────────
function openStatEdit(i){
  const a = _statsAppsCache[i];
  if(!a) return;
  window._statEditApp = a.app;
  document.getElementById('stat-edit-title').textContent = a.app;
  document.getElementById('stat-edit-name').value = a.display_name || a.app;

  const sel = document.getElementById('stat-edit-category');
  sel.innerHTML = Object.keys(CAT_NAMES).map(k=>
    `<option value="${k}">${CAT_NAMES[k]}</option>`).join('')
    + `<option value="__new__">+ своя категория…</option>`;
  sel.value = a.category;
  document.getElementById('stat-edit-newcat-name').value = '';
  toggleNewCategoryRow();

  document.getElementById('stat-edit-color').value =
    (a.color || CAT_COLORS[a.category] || '#a89ef0');

  pywebview.api.get_stat_customization(a.app).then(c=>{
    document.getElementById('stat-edit-excluded').checked = !!(c && c.excluded);
  });

  document.getElementById('stat-edit-overlay').style.display = 'flex';
}

function closeStatEdit(){
  document.getElementById('stat-edit-overlay').style.display = 'none';
}

function toggleNewCategoryRow(){
  const sel = document.getElementById('stat-edit-category');
  const row = document.getElementById('stat-edit-newcat-row');
  if(row) row.style.display = (sel.value === '__new__') ? 'flex' : 'none';
}

function saveStatEdit(){
  const app = window._statEditApp;
  if(!app) return;
  const sel = document.getElementById('stat-edit-category');
  const color = document.getElementById('stat-edit-color').value;

  const finish = (categoryKey) => {
    const data = {
      display_name: document.getElementById('stat-edit-name').value.trim(),
      category:     categoryKey,
      color:        color,
      excluded:     document.getElementById('stat-edit-excluded').checked,
    };
    pywebview.api.save_stat_customization(app, data).then(()=>{
      closeStatEdit();
      loadStats(window._lastStatsPeriod || 'today');
    });
  };

  if(sel.value === '__new__'){
    const name = document.getElementById('stat-edit-newcat-name').value.trim();
    if(!name) return;  // без названия новую категорию не создаём
    pywebview.api.add_custom_category(name, color).then(cat=>{
      if(!cat) return;
      CAT_NAMES[cat.key]  = cat.name;
      CAT_COLORS[cat.key] = cat.color;
      finish(cat.key);
    });
  } else {
    finish(sel.value);
  }
}

function promptDeleteStat(i){
  const a = _statsAppsCache[i];
  if(!a) return;
  window._statDeleteApp = a.app;
  document.getElementById('stat-delete-text').textContent =
    `Удалить «${a.display_name || a.app}» из статистики? Удалятся все дни, не только сегодня.`;
  document.getElementById('stat-delete-overlay').style.display = 'flex';
}

function closeStatDelete(){
  document.getElementById('stat-delete-overlay').style.display = 'none';
}

function confirmDeleteStat(){
  const app = window._statDeleteApp;
  if(!app) return;
  pywebview.api.delete_stat(app).then(()=>{
    closeStatDelete();
    loadStats(window._lastStatsPeriod || 'today');
  });
}


function tick(){
  if(!window.pywebview) return;
  pywebview.api.get_state().then(s=>{
    const myGender = (s.my && s.my.gender) || 'male';
    const herGender = (s.partner && s.partner.gender) || (myGender === 'male' ? 'female' : 'male');
    if(s.my) updateCard('my',s.my,true);
    updateStatus(s.connected);
    updatePartnerStatus(s.partner_status);
    updateMyOnlineSince(s.my_online_since);
    const statsPage = document.getElementById('page-stats');
    if(statsPage && statsPage.style.display === 'block') loadTimeStats();
    if(s.partner && s.connected){
      updateCard('her',s.partner,true);
      updateTimeline(s.my_history,s.partner.history||[],myGender,herGender);
    } else {
      updateCard('her',s.partner||{},false);
      updateTimeline(s.my_history,[],myGender,herGender);
    }
    if(!document.hidden && !_windowIsHidden && _pendingHeartSender){
      const s = _pendingHeartSender;
      _pendingHeartSender = null;
      setTimeout(()=>triggerHeartCelebration(s), 200);
    }
  }).catch(()=>{});
}

window.addEventListener('pywebviewready',()=>{
  tick(); setInterval(tick,1500);
  loadCustomCategories();
  loadSoundVolumes();
  setTimeout(()=>checkUpdate(true), 3500);
});

// Категории, которые пользователь добавил сам через "+ своя категория" в
// окне редактирования приложения в статистике — подмешиваем поверх
// встроенных CAT_NAMES/CAT_COLORS один раз при старте.
function loadCustomCategories(){
  pywebview.api.get_custom_categories().then(cats=>{
    Object.entries(cats||{}).forEach(([key,c])=>{
      CAT_NAMES[key]  = c.name;
      CAT_COLORS[key] = c.color;
    });
  }).catch(()=>{});
}

// ── Микшер громкости ────────────────────────────────────────────────
let _volumes = { chat: 80, heart: 80 };

function toggleVolumeMixer(){
  const popup = document.getElementById('volume-mixer-popup');
  if(!popup) return;
  const isHidden = popup.style.display === 'none' || !popup.style.display;
  if(isHidden){
    loadSoundVolumes();
    popup.style.display = 'block';
  } else {
    popup.style.display = 'none';
  }
}

// Клик вне микшера закрывает его
document.addEventListener('click', (e)=>{
  const popup = document.getElementById('volume-mixer-popup');
  const btn = document.getElementById('btn-volume');
  if(!popup || popup.style.display === 'none') return;
  if(!popup.contains(e.target) && (!btn || !btn.contains(e.target)) && !e.target.closest('[onclick*="toggleVolumeMixer"]')){
    popup.style.display = 'none';
  }
});

function loadSoundVolumes(){
  if(window.pywebview && window.pywebview.api && window.pywebview.api.get_sound_volumes){
    window.pywebview.api.get_sound_volumes().then(v=>{
      if(!v) return;
      _volumes.chat = (v.chat !== undefined) ? v.chat : 80;
      _volumes.heart = (v.heart !== undefined) ? v.heart : 80;
      updateMixerUI();
    }).catch(()=>{});
  }
}

function updateMixerUI(){
  const sHeart = document.getElementById('slider-heart');
  const sChat = document.getElementById('slider-chat');
  const vHeart = document.getElementById('mixer-val-heart');
  const vChat = document.getElementById('mixer-val-chat');
  const btnVol = document.getElementById('btn-volume');

  if(sHeart) sHeart.value = _volumes.heart;
  if(sChat) sChat.value = _volumes.chat;

  if(vHeart){
    vHeart.textContent = _volumes.heart > 0 ? (_volumes.heart + '%') : 'Выкл';
    vHeart.classList.toggle('is-muted', _volumes.heart === 0);
  }
  if(vChat){
    vChat.textContent = _volumes.chat > 0 ? (_volumes.chat + '%') : 'Выкл';
    vChat.classList.toggle('is-muted', _volumes.chat === 0);
  }
  if(btnVol){
    const allMuted = (_volumes.heart === 0 && _volumes.chat === 0);
    btnVol.textContent = allMuted ? '🔇' : '🔊';
    btnVol.title = allMuted ? 'Звуки выключены (микшер)' : `Громкость: Сердечко ${_volumes.heart}%, Чат ${_volumes.chat}%`;
  }
}

let _volumeSaveTimer = null;
function onVolumeSliderInput(kind, val){
  const num = parseInt(val, 10) || 0;
  _volumes[kind] = num;
  const label = document.getElementById(kind === 'heart' ? 'mixer-val-heart' : 'mixer-val-chat');
  if(label){
    label.textContent = num > 0 ? (num + '%') : 'Выкл';
    label.classList.toggle('is-muted', num === 0);
  }
  const btnVol = document.getElementById('btn-volume');
  if(btnVol){
    const allMuted = (_volumes.heart === 0 && _volumes.chat === 0);
    btnVol.textContent = allMuted ? '🔇' : '🔊';
  }
  clearTimeout(_volumeSaveTimer);
  _volumeSaveTimer = setTimeout(() => {
    if(window.pywebview && window.pywebview.api && window.pywebview.api.set_sound_volume){
      window.pywebview.api.set_sound_volume(kind, num).catch(()=>{});
    }
  }, 120);
}

function onVolumeSliderChange(kind, val){
  const num = parseInt(val, 10) || 0;
  _volumes[kind] = num;
  updateMixerUI();
  if(window.pywebview && window.pywebview.api && window.pywebview.api.set_sound_volume){
    window.pywebview.api.set_sound_volume(kind, num).catch(e=>console.error('set_sound_volume error:', e));
  }
}

function testSound(kind){
  if(window.pywebview && window.pywebview.api && window.pywebview.api.test_sound){
    window.pywebview.api.test_sound(kind, _volumes[kind]).catch(e=>console.error('test_sound error:', e));
  }
}

function openChat(){
  setChatBadge(false);           // открываем чат — считаем что всё прочитано
  pywebview.api.open_chat();
}

function setChatBadge(show){
  const b = document.getElementById('chat-badge');
  if(b) b.style.display = show ? 'block' : 'none';
}

let _lastHeartSent = 0;
function sendHeartPing(){
  const now = Date.now();
  if(now - _lastHeartSent < 1500) return; // Защита от спама и автокликера (1.5 сек КД)
  _lastHeartSent = now;

  const btn = document.getElementById('btn-send-heart');
  if(btn){
    btn.classList.add('sent', 'cooldown');
    btn.disabled = true;
    setTimeout(()=>btn.classList.remove('sent'), 600);
    setTimeout(()=>{
      btn.classList.remove('cooldown');
      btn.disabled = false;
    }, 1500);
  }
  spawnHeartAnimation();
  showHeartBanner('ОХАЁ)');
  if(window.pywebview && window.pywebview.api && window.pywebview.api.send_heart){
    window.pywebview.api.send_heart().catch(e=>console.error('Heart send error:', e));
  }
}

function toggleAfk(){
  if(window.pywebview && window.pywebview.api && window.pywebview.api.toggle_afk){
    window.pywebview.api.toggle_afk().then(isAfk=>{
      const btn = document.getElementById('btn-toggle-afk');
      if(btn){
        btn.classList.toggle('active', isAfk);
        btn.textContent = isAfk ? '💤' : '🌙';
        btn.title = isAfk ? 'Режим AFK активен (нажми, чтобы снять)' : 'Объявить AFK (Я отошёл)';
      }
      tick();
    }).catch(e=>console.error('toggle_afk error:', e));
  }
}

let _windowIsHidden = false;
let _pendingHeartSender = null;

function onWindowHidden(){
  _windowIsHidden = true;
}

function onWindowRestored(){
  _windowIsHidden = false;
  if(_pendingHeartSender){
    const s = _pendingHeartSender;
    _pendingHeartSender = null;
    setTimeout(()=>triggerHeartCelebration(s), 250);
  }
}

function queuePendingHeart(senderName){
  _pendingHeartSender = senderName || 'Партнёр';
}

function onHeartReceived(senderName){
  const sender = senderName || 'Партнёр';
  if (document.hidden || _windowIsHidden) {
    _pendingHeartSender = sender;
  } else {
    triggerHeartCelebration(sender);
  }
}

function showHeartBanner(text){
  const old = document.querySelector('.heart-banner');
  if(old) old.remove();
  const banner = document.createElement('div');
  banner.className = 'heart-banner';
  banner.innerHTML = `<span>❤️</span> <span>${escapeHtml(text)}</span>`;
  document.body.appendChild(banner);
  setTimeout(()=>{ if(banner.parentNode) banner.remove(); }, 3200);
}

function triggerHeartCelebration(senderName){
  showHeartBanner('ОХАЁ)');
  spawnHeartAnimation();
  const card = document.getElementById('her-card');
  if(card){
    card.classList.remove('offline-card');
    card.classList.add('card-updated');
    setTimeout(()=>card.classList.remove('card-updated'), 1200);
  }
}

window.addEventListener('focus', ()=>{
  _windowIsHidden = false;
  if(_pendingHeartSender){
    const s = _pendingHeartSender;
    _pendingHeartSender = null;
    setTimeout(()=>triggerHeartCelebration(s), 250);
  }
});

document.addEventListener('visibilitychange', ()=>{
  if(!document.hidden){
    _windowIsHidden = false;
    if(_pendingHeartSender){
      const s = _pendingHeartSender;
      _pendingHeartSender = null;
      setTimeout(()=>triggerHeartCelebration(s), 250);
    }
  } else {
    _windowIsHidden = true;
  }
});

function spawnHeartAnimation(){
  const container = document.getElementById('heart-burst');
  if(!container) return;
  const hearts = ['❤️', '💖', '💕', '✨', '💓', '💗'];
  for(let i = 0; i < 6; i++){
    setTimeout(()=>{
      const el = document.createElement('div');
      el.className = 'flying-heart';
      el.textContent = hearts[Math.floor(Math.random() * hearts.length)];
      el.style.left = (15 + Math.random() * 70) + '%';
      el.style.top = (40 + Math.random() * 40) + '%';
      container.appendChild(el);
      setTimeout(()=>el.remove(), 1200);
    }, i * 120);
  }
}

"""