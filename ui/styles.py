CSS = r"""

  *{margin:0;padding:0;box-sizing:border-box}
  body{font-family:-apple-system,'Segoe UI',sans-serif;background:#0f0f13;color:#e8e6f0;height:100vh;overflow:hidden;
    -webkit-app-region:no-drag}
  .titlebar,.nav-btn,.btn,.toggle,.badge,.card-label,.titlebar-btn,.titlebar-close,.section-title,
  .history-col-title,.online-since,.status-text{user-select:none}
  .titlebar{height:40px;background:#0f0f13;display:flex;align-items:center;padding:0 16px;
    -webkit-app-region:drag;border-bottom:0.5px solid rgba(255,255,255,0.06);justify-content:space-between}
  .titlebar-title{font-size:13px;color:rgba(255,255,255,0.4);display:flex;align-items:center;gap:8px}
  .heart{color:#d4537e}
  .titlebar-version-badge{
    -webkit-app-region:no-drag;
    display:inline-flex;
    align-items:center;
    gap:5px;
    padding:2px 7px;
    background:rgba(255,255,255,0.05);
    border:0.5px solid rgba(255,255,255,0.09);
    border-radius:10px;
    font-size:10.5px;
    color:rgba(255,255,255,0.45);
    cursor:pointer;
    transition:all .15s ease;
    user-select:none;
  }
  .titlebar-version-badge:hover{
    background:rgba(255,255,255,0.09);
    color:rgba(255,255,255,0.85);
    border-color:rgba(255,255,255,0.18);
  }
  .titlebar-version-badge .version-dot{
    width:5px;
    height:5px;
    border-radius:50%;
    background:rgba(255,255,255,0.25);
    transition:all .2s;
  }
  /* Состояние: Версия актуальна */
  .titlebar-version-badge.is-latest .version-dot{
    background:#1d9e75;
    box-shadow:0 0 5px rgba(29,158,117,0.7);
  }
  .titlebar-version-badge.is-latest{
    color:rgba(255,255,255,0.65);
  }
  /* Состояние: Доступно обновление */
  .titlebar-version-badge.has-update{
    background:linear-gradient(135deg, rgba(83,74,183,0.35), rgba(212,83,126,0.35));
    border-color:rgba(212,83,126,0.5);
    color:#ffadc9;
    font-weight:600;
    box-shadow:0 0 10px rgba(212,83,126,0.25);
  }
  .titlebar-version-badge.has-update .version-dot{
    background:#d4537e;
    box-shadow:0 0 6px #d4537e;
  }

  /* Плашка обновления вверху страницы */
  .update-banner{
    display:flex;
    align-items:center;
    justify-content:space-between;
    padding:9px 12px;
    margin-bottom:12px;
    background:linear-gradient(135deg, rgba(35,28,52,0.95), rgba(46,26,40,0.95));
    border:0.5px solid rgba(212,83,126,0.35);
    border-radius:12px;
    box-shadow:0 4px 16px rgba(0,0,0,0.25);
    animation:slideDownBanner 0.22s cubic-bezier(0.16,1,0.3,1);
  }
  @keyframes slideDownBanner{
    from{opacity:0;transform:translateY(-8px)}
    to{opacity:1;transform:translateY(0)}
  }
  .update-banner-left{
    display:flex;
    align-items:center;
    gap:9px;
    cursor:pointer;
    flex:1;
    min-width:0;
  }
  .update-banner-icon{
    font-size:16px;
    flex-shrink:0;
  }
  .update-banner-info{
    min-width:0;
  }
  .update-banner-title{
    font-size:12px;
    font-weight:600;
    color:#fff;
    line-height:1.3;
    white-space:nowrap;
    overflow:hidden;
    text-overflow:ellipsis;
  }
  .update-banner-title span{
    color:#ff9ec4;
  }
  .update-banner-sub{
    font-size:10.5px;
    color:rgba(255,255,255,0.45);
    line-height:1.2;
    margin-top:1px;
  }
  .update-banner-actions{
    display:flex;
    align-items:center;
    gap:6px;
    flex-shrink:0;
    margin-left:8px;
  }
  .update-banner-btn{
    padding:5px 12px;
    border-radius:7px;
    border:none;
    background:linear-gradient(135deg, #6c5ce7, #d4537e);
    color:#fff;
    font-size:11.5px;
    font-weight:600;
    cursor:pointer;
    transition:all .15s ease;
    box-shadow:0 2px 8px rgba(108,92,231,0.35);
  }
  .update-banner-btn:hover{
    opacity:0.92;
    transform:scale(1.02);
  }
  .update-banner-btn:active{
    transform:scale(0.97);
  }
  .update-banner-btn:disabled{
    opacity:0.5;
    pointer-events:none;
  }
  .update-banner-close{
    background:transparent;
    border:none;
    color:rgba(255,255,255,0.4);
    cursor:pointer;
    font-size:12px;
    padding:4px 6px;
    border-radius:4px;
    transition:background .15s, color .15s;
  }
  .update-banner-close:hover{
    background:rgba(255,255,255,0.08);
    color:#fff;
  }

  .titlebar-btns{-webkit-app-region:no-drag;display:flex;gap:4px}
  .titlebar-close{width:28px;height:28px;border-radius:6px;border:none;
    background:transparent;color:rgba(255,255,255,0.3);cursor:pointer;font-size:15px;
    display:flex;align-items:center;justify-content:center;transition:all .15s}
  .titlebar-close:hover{background:rgba(255,255,255,0.07);color:rgba(255,255,255,0.7)}
  .content{padding:16px;height:calc(100vh - 40px);overflow-y:auto}
  .content::-webkit-scrollbar{width:6px}
  .content::-webkit-scrollbar-track{background:transparent}
  .content::-webkit-scrollbar-thumb{background:rgba(255,255,255,0.12);border-radius:10px}
  .content::-webkit-scrollbar-thumb:hover{background:rgba(255,255,255,0.2)}
  .cards{display:grid;grid-template-columns:1fr 1fr;gap:10px;margin-bottom:16px}
  .card{background:#1a1820;border:0.5px solid rgba(255,255,255,0.07);border-radius:14px;
    padding:14px;border-top:2.5px solid transparent;transition:all 0.9s cubic-bezier(0.4, 0, 0.2, 1)}
  .card-you,.card-her{border-top-color:transparent}
  .gender-male{border-top-color:#534ab7 !important}
  .gender-female{border-top-color:#d4537e !important}
  .offline-card{opacity:.4;filter:grayscale(40%)}
  .afk-card{
    background:#110f17 !important;
    border-color:rgba(240,179,82,0.18) !important;
    border-top-color:rgba(240,179,82,0.4) !important;
    box-shadow:0 6px 26px rgba(0,0,0,0.45), inset 0 0 25px rgba(240,179,82,0.02);
    animation:afkSleepFade 4.5s ease-in-out infinite alternate;
  }
  @keyframes afkSleepFade{
    0%{opacity:0.62;filter:brightness(0.85) grayscale(20%)}
    100%{opacity:0.42;filter:brightness(0.68) grayscale(45%)}
  }
  .afk-card .card-app{color:rgba(220,218,240,0.5) !important}
  .afk-card .card-title{color:rgba(255,255,255,0.18) !important}
  .afk-card .avatar{filter:brightness(0.7) grayscale(30%);opacity:0.75;transition:all .8s ease}
  .afk-card .badge-idle{
    background:rgba(240,179,82,0.12) !important;
    color:#f0b352 !important;
    border:0.5px solid rgba(240,179,82,0.25);
    animation:afkBadgePulse 3s ease-in-out infinite;
  }
  @keyframes afkBadgePulse{
    0%,100%{transform:scale(1);opacity:0.8}
    50%{transform:scale(1.05);opacity:1}
  }
  .btn-heart-ping{position:absolute;top:10px;right:10px;width:28px;height:28px;border-radius:50%;
    border:none;background:rgba(212,83,126,0.18);color:#d4537e;cursor:pointer;font-size:14px;
    display:flex;align-items:center;justify-content:center;transition:all .2s ease;outline:none;
    z-index:10;opacity:1 !important;filter:none !important}
  .btn-heart-ping:hover{background:rgba(212,83,126,0.4);transform:scale(1.2)}
  .btn-heart-ping:active{transform:scale(0.9)}
  .btn-heart-ping.sent{animation:heartBeat 0.6s ease}
  .btn-heart-ping.cooldown{opacity:0.35 !important;cursor:not-allowed !important;pointer-events:none;transform:scale(0.85);filter:grayscale(60%) !important}
  .btn-afk-toggle{position:absolute;top:10px;right:10px;width:28px;height:28px;border-radius:50%;
    border:none;background:rgba(255,255,255,0.06);color:rgba(255,255,255,0.6);cursor:pointer;font-size:13px;
    display:flex;align-items:center;justify-content:center;transition:all .2s ease;outline:none;
    z-index:10}
  .btn-afk-toggle:hover{background:rgba(255,255,255,0.15);transform:scale(1.15);color:#fff}
  .btn-afk-toggle.active{background:rgba(240,179,82,0.25);color:#f0b352;box-shadow:0 0 10px rgba(240,179,82,0.35)}
  @keyframes heartBeat{0%{transform:scale(1)}30%{transform:scale(1.4)}60%{transform:scale(0.9)}100%{transform:scale(1)}}
  .heart-burst{position:fixed;inset:0;pointer-events:none;overflow:hidden;z-index:99999}
  .flying-heart{position:absolute;font-size:18px;animation:flyUp 1.2s ease-out forwards}
  @keyframes flyUp{0%{opacity:1;transform:translateY(0) scale(0.6)}50%{opacity:0.9;transform:translateY(-30px) scale(1.2)}100%{opacity:0;transform:translateY(-65px) scale(1.5)}}
  .avatar{width:36px;height:36px;border-radius:50%;display:flex;align-items:center;
    justify-content:center;font-weight:600;font-size:13px;margin-bottom:10px;
    background-size:cover;background-position:center;flex-shrink:0}
  .avatar.gender-male{background-color:rgba(83,74,183,0.2);color:#a89ef0}
  .avatar.gender-female{background-color:rgba(212,83,126,0.2);color:#e891b0}
  .avatar.has-img{color:transparent}
  .card-label{font-size:10px;color:rgba(255,255,255,0.25);margin-bottom:4px;
    text-transform:uppercase;letter-spacing:.05em}
  .card-app{font-size:14px;font-weight:500;color:#f0eeff;margin-bottom:3px;
    word-break:break-word;line-height:1.3;max-height:2.6em;overflow:hidden}
  .card-title{font-size:11px;color:rgba(255,255,255,0.3);
    word-break:break-word;line-height:1.3;max-height:2.6em;overflow:hidden;min-height:14px}
  .card-time{font-size:10px;color:rgba(255,255,255,0.2);margin-top:6px}
  .badge{display:inline-flex;align-items:center;gap:4px;font-size:10px;
    padding:2px 8px;border-radius:20px;margin-top:6px}
  .badge-gaming{background:rgba(83,74,183,0.2);color:#a89ef0}
  .badge-browser{background:rgba(23,100,165,0.2);color:#7ab8ef}
  .badge-chat{background:rgba(29,158,117,0.2);color:#5ddaaa}
  .badge-music{background:rgba(186,117,23,0.2);color:#f0b352}
  .badge-video{background:rgba(162,45,45,0.2);color:#f08080}
  .badge-work{background:rgba(99,152,34,0.2);color:#a8d865}
  .badge-idle,.badge-other,.badge-streaming{background:rgba(100,100,100,0.15);color:rgba(255,255,255,0.3)}

  .card-extra-info{
    position:absolute;
    bottom:12px;
    right:12px;
    z-index:25;
    display:inline-flex;
    align-items:center;
    justify-content:center;
    cursor:pointer;
  }
  .extra-info-icon{
    width:20px;
    height:20px;
    border-radius:50%;
    background:rgba(168,158,240,0.15);
    border:1px solid rgba(168,158,240,0.38);
    color:#c4bbff;
    font-size:11px;
    font-weight:700;
    display:flex;
    align-items:center;
    justify-content:center;
    box-shadow:0 0 8px rgba(168,158,240,0.18);
    transition:all 0.22s cubic-bezier(0.4, 0, 0.2, 1);
    user-select:none;
  }
  .card-extra-info:hover .extra-info-icon,
  .card-extra-info.show-tooltip .extra-info-icon{
    background:rgba(168,158,240,0.35);
    border-color:rgba(168,158,240,0.8);
    color:#fff;
    transform:scale(1.15);
    box-shadow:0 0 12px rgba(168,158,240,0.5);
  }
  .extra-info-tooltip{
    position:absolute;
    bottom:calc(100% + 6px);
    right:0;
    min-width:185px;
    max-width:220px;
    background:#161420;
    border:1px solid rgba(255,255,255,0.12);
    box-shadow:0 10px 26px rgba(0,0,0,0.7), 0 2px 6px rgba(0,0,0,0.5);
    border-radius:10px;
    padding:7px 8px;
    color:#e8e6f0;
    opacity:0;
    transform:translateY(5px);
    transition:opacity 0.18s ease, transform 0.18s ease;
    z-index:1000;
    cursor:default;
    pointer-events:none;
    user-select:text !important;
  }
  .extra-info-tooltip::after{
    content:'';
    position:absolute;
    top:100%;
    right:6px;
    border-width:5px;
    border-style:solid;
    border-color:#161420 transparent transparent transparent;
  }
  .card-extra-info:hover .extra-info-tooltip,
  .card-extra-info.show-tooltip .extra-info-tooltip{
    opacity:1;
    transform:translateY(0);
    pointer-events:auto;
  }
  .extra-popup-content{
    display:flex;
    flex-direction:column;
    gap:3px;
    user-select:text !important;
  }
  .extra-block{
    display:flex;
    flex-direction:column;
    gap:4px;
  }
  .extra-header{
    display:flex;
    align-items:center;
    justify-content:space-between;
    gap:6px;
  }
  .extra-title-group{
    display:flex;
    align-items:center;
    gap:4px;
    font-size:9.5px;
    font-weight:700;
    color:rgba(255,255,255,0.55);
    text-transform:uppercase;
    letter-spacing:0.3px;
  }
  .extra-icon{font-size:10.5px}
  .extra-pill{
    font-size:8px;
    font-weight:600;
    padding:1.5px 5.5px;
    border-radius:6px;
    text-transform:uppercase;
    letter-spacing:0.25px;
    white-space:nowrap;
  }
  .extra-pill.status-playing{
    background:rgba(93,218,170,0.14);
    color:#5ddaaa;
    border:0.5px solid rgba(93,218,170,0.3);
  }
  .extra-pill.status-paused{
    background:rgba(240,179,82,0.14);
    color:#f0b352;
    border:0.5px solid rgba(240,179,82,0.3);
  }
  .extra-pill.status-lobby{
    background:rgba(168,158,240,0.14);
    color:#a89ef0;
    border:0.5px solid rgba(168,158,240,0.3);
  }
  .extra-track-wrap{
    display:flex;
    align-items:center;
    justify-content:space-between;
    gap:6px;
    background:rgba(255,255,255,0.04);
    border:0.5px solid rgba(255,255,255,0.08);
    border-radius:6px;
    padding:4px 7px;
  }
  .extra-track-details{
    flex:1;
    min-width:0;
    user-select:text !important;
  }
  .extra-track-title{
    font-size:11px;
    font-weight:600;
    color:#f5f4fc;
    line-height:1.25;
    word-break:break-word;
    user-select:text !important;
  }
  .extra-track-artist{
    font-size:9.5px;
    color:rgba(255,255,255,0.5);
    margin-top:1px;
    line-height:1.15;
    word-break:break-word;
    user-select:text !important;
  }
  .extra-copy-btn{
    display:inline-flex;
    align-items:center;
    gap:3px;
    background:rgba(255,255,255,0.07);
    border:0.5px solid rgba(255,255,255,0.12);
    color:rgba(255,255,255,0.7);
    border-radius:4px;
    padding:2.5px 5px;
    font-size:8.5px;
    font-family:inherit;
    cursor:pointer;
    transition:all 0.15s ease;
    flex-shrink:0;
    user-select:none;
  }
  .extra-copy-btn:hover{
    background:rgba(108,92,231,0.35);
    border-color:rgba(108,92,231,0.6);
    color:#fff;
    transform:scale(1.04);
  }
  .extra-copy-btn:active{transform:scale(0.96)}
  .extra-copy-btn.copied{
    background:rgba(29,158,117,0.3) !important;
    border-color:rgba(29,158,117,0.6) !important;
    color:#5ddaaa !important;
  }
  .extra-divider{
    height:1px;
    background:rgba(255,255,255,0.08);
    margin:4px 0;
  }
  .extra-cs2-match-row{
    display:flex;
    align-items:center;
    justify-content:space-between;
    gap:6px;
    background:rgba(255,255,255,0.04);
    border:0.5px solid rgba(255,255,255,0.08);
    border-radius:6px;
    padding:4px 7px;
  }
  .extra-cs2-round{
    font-size:10px;
    font-weight:500;
    color:#e8e6f0;
  }
  .extra-cs2-score{
    display:inline-flex;
    align-items:center;
    gap:3px;
    font-size:10px;
    font-weight:700;
  }
  .score-ct{color:#7ab8ef}
  .score-sep{color:rgba(255,255,255,0.3)}
  .score-t{color:#f0b352}
  .extra-cs2-sub{
    font-size:9.5px;
    color:rgba(255,255,255,0.45);
    background:rgba(255,255,255,0.03);
    border-radius:5px;
    padding:3px 6px;
  }
  .status-row{display:flex;align-items:center;gap:6px;margin-bottom:14px}
  .dot{width:7px;height:7px;border-radius:50%;flex-shrink:0}
  .dot-online{background:#1d9e75;box-shadow:0 0 6px #1d9e75}
  .dot-waiting{background:#b87c1a;box-shadow:0 0 6px #b87c1a}

  .online-since{font-size:10px;margin-bottom:6px;display:flex;align-items:center;gap:5px}
  .online-since .dot{width:6px;height:6px}
  .online-since.is-online{color:#5ddaaa}
  .online-since.is-online .dot{background:#1d9e75;box-shadow:0 0 5px #1d9e75}
  .online-since.is-offline{color:#f0b352}
  .online-since.is-offline .dot{background:#b87c1a;box-shadow:0 0 5px #b87c1a}
  .status-text{font-size:12px;color:rgba(255,255,255,0.3)}
  .history-cols{display:grid;grid-template-columns:1fr 1fr;gap:10px;margin-bottom:8px}
  .history-col-title{font-size:10px;color:rgba(255,255,255,0.2);text-transform:uppercase;
    letter-spacing:.06em;margin-bottom:6px}
  .section-title{font-size:10px;color:rgba(255,255,255,0.2);
    text-transform:uppercase;letter-spacing:.06em;margin-bottom:10px}
  .timeline{display:flex;flex-direction:column;gap:5px}
  .tl-item{display:flex;align-items:flex-start;gap:8px;padding:7px 10px;
    background:#1a1820;border-radius:9px;border:0.5px solid rgba(255,255,255,0.05)}
  .tl-dot{width:5px;height:5px;border-radius:50%;flex-shrink:0;margin-top:4px}
  .tl-dot-you,.tl-dot-male{background:#534ab7}
  .tl-dot-her,.tl-dot-female{background:#d4537e}
  .tl-time{font-size:11px;color:rgba(255,255,255,0.2);min-width:36px;flex-shrink:0}
  .tl-app{font-size:12px;color:rgba(255,255,255,0.6);word-break:break-word;line-height:1.4}
  @keyframes slideIn{from{opacity:0;transform:translateY(-6px)}to{opacity:1;transform:translateY(0)}}
  .tl-item-new{animation:slideIn 0.25s ease}
  @keyframes fadeUpdate{0%{background:rgba(83,74,183,0.15)}100%{background:#1a1820}}
  .card-updated{animation:fadeUpdate 0.8s ease}
  @keyframes bannerPop{
    0%{opacity:0;transform:translate(-50%, -20px) scale(0.9)}
    15%{opacity:1;transform:translate(-50%, 0) scale(1.05)}
    25%{opacity:1;transform:translate(-50%, 0) scale(1)}
    85%{opacity:1;transform:translate(-50%, 0) scale(1)}
    100%{opacity:0;transform:translate(-50%, -15px) scale(0.95)}
  }
  .heart-banner{
    position:fixed;top:48px;left:50%;transform:translateX(-50%);
    background:rgba(212,83,126,0.92);color:#fff;
    padding:8px 16px;border-radius:24px;font-size:12px;font-weight:600;
    display:flex;align-items:center;gap:8px;
    box-shadow:0 8px 24px rgba(212,83,126,0.4);
    z-index:9999;pointer-events:none;animation:bannerPop 3.2s ease-in-out forwards;
  }
  #page-settings,#page-stats{display:none}

  /* НАСТРОЙКИ (современный карточный стиль) */
  .settings-page{
    padding-bottom:20px;
  }
  .settings-section-title{
    font-size:11px;
    font-weight:600;
    text-transform:uppercase;
    letter-spacing:0.8px;
    color:rgba(255,255,255,0.38);
    margin:18px 0 8px 4px;
    display:flex;
    align-items:center;
    gap:6px;
  }
  .settings-section-title:first-child{
    margin-top:2px;
  }
  .settings-card{
    background:#1a1820;
    border:0.5px solid rgba(255,255,255,0.08);
    border-radius:14px;
    padding:0 16px;
    box-shadow:0 4px 16px rgba(0,0,0,0.18);
  }
  .settings-row{
    display:flex;
    justify-content:space-between;
    align-items:center;
    padding:13px 0;
    border-bottom:0.5px solid rgba(255,255,255,0.05);
    gap:16px;
  }
  .settings-row:last-child{
    border-bottom:none;
  }
  .settings-row-main{
    flex:1;
    min-width:0;
  }
  .settings-row-title{
    color:#fff;
    font-weight:500;
    font-size:13px;
    line-height:1.3;
  }
  .settings-row-desc{
    color:rgba(255,255,255,0.42);
    font-size:11.5px;
    line-height:1.4;
    margin-top:2px;
  }
  .settings-row-ctrl{
    flex-shrink:0;
    display:flex;
    align-items:center;
    gap:8px;
  }

  .settings-input{
    background:rgba(0,0,0,0.3);
    border:0.5px solid rgba(255,255,255,0.12);
    border-radius:8px;
    padding:7px 12px;
    color:#fff;
    font-size:12.5px;
    font-family:inherit;
    outline:none;
    width:160px;
    transition:all 0.15s ease;
  }
  .settings-input:focus{
    border-color:#534ab7;
    box-shadow:0 0 0 2px rgba(83,74,183,0.3);
    background:rgba(0,0,0,0.45);
  }
  .settings-input::placeholder{
    color:rgba(255,255,255,0.25);
  }

  .key-ctrl{
    display:flex;
    align-items:center;
    gap:6px;
  }
  .key-ctrl .key-input{
    width:150px;
    letter-spacing:0.5px;
    font-family:monospace;
    font-size:12px;
  }

  .segmented-control{
    display:flex;
    background:rgba(0,0,0,0.3);
    border:0.5px solid rgba(255,255,255,0.1);
    border-radius:9px;
    padding:2px;
    gap:2px;
  }
  .segmented-btn{
    background:transparent;
    border:none;
    border-radius:7px;
    padding:5px 12px;
    color:rgba(255,255,255,0.5);
    font-size:11.5px;
    font-family:inherit;
    font-weight:500;
    cursor:pointer;
    transition:all 0.18s cubic-bezier(0.16,1,0.3,1);
  }
  .segmented-btn:hover{
    color:rgba(255,255,255,0.85);
  }
  .segmented-btn.active#gender-male{
    background:#534ab7;
    color:#fff;
    box-shadow:0 2px 8px rgba(83,74,183,0.45);
  }
  .segmented-btn.active#gender-female{
    background:#d4537e;
    color:#fff;
    box-shadow:0 2px 8px rgba(212,83,126,0.45);
  }

  .avatar-ctrl{
    display:flex;
    align-items:center;
    gap:8px;
  }
  .avatar-ctrl #settings-avatar-preview{
    width:36px;
    height:36px;
    margin-bottom:0;
    flex-shrink:0;
    font-size:13px;
    border-radius:50%;
    border:1.5px solid rgba(255,255,255,0.12);
  }

  .btn-settings-action{
    padding:6px 14px;
    border-radius:8px;
    border:0.5px solid rgba(255,255,255,0.12);
    background:rgba(255,255,255,0.06);
    color:#e8e6f0;
    cursor:pointer;
    font-size:12px;
    font-family:inherit;
    font-weight:500;
    transition:all 0.15s ease;
    white-space:nowrap;
  }
  .btn-settings-action:hover{
    background:rgba(255,255,255,0.12);
    color:#fff;
    border-color:rgba(255,255,255,0.2);
  }
  .btn-settings-action:active{
    transform:scale(0.97);
  }

  .btn-settings-icon{
    width:32px;
    height:32px;
    display:flex;
    align-items:center;
    justify-content:center;
    border-radius:8px;
    border:0.5px solid rgba(255,255,255,0.12);
    background:rgba(255,255,255,0.06);
    color:rgba(255,255,255,0.75);
    cursor:pointer;
    font-size:13px;
    transition:all 0.15s ease;
    padding:0;
    flex-shrink:0;
  }
  .btn-settings-icon:hover{
    background:rgba(255,255,255,0.12);
    color:#fff;
    border-color:rgba(255,255,255,0.2);
  }
  .btn-settings-icon.btn-danger{
    color:#d4537e;
    border-color:rgba(212,83,126,0.25);
  }
  .btn-settings-icon.btn-danger:hover{
    background:rgba(212,83,126,0.15);
    border-color:rgba(212,83,126,0.45);
  }

  .version-pill{
    display:inline-block;
    padding:1px 6px;
    background:rgba(83,74,183,0.25);
    border:0.5px solid rgba(83,74,183,0.45);
    color:#a89ef0;
    border-radius:6px;
    font-size:11px;
    font-weight:600;
    margin-left:6px;
  }
  .update-action-box{
    margin-top:10px;
    padding:12px 0 4px 0;
    border-top:0.5px solid rgba(255,255,255,0.06);
  }
  .update-notes{
    font-size:11.5px;
    color:rgba(255,255,255,0.7);
    margin-bottom:10px;
    max-height:80px;
    overflow-y:auto;
    white-space:pre-wrap;
    line-height:1.4;
  }

  .settings-accordion{
    margin-top:16px;
    background:#1a1820;
    border:0.5px solid rgba(255,255,255,0.08);
    border-radius:14px;
    overflow:hidden;
    transition:all 0.2s ease;
  }
  .settings-accordion-header{
    padding:12px 16px;
    cursor:pointer;
    font-size:12.5px;
    color:rgba(255,255,255,0.7);
    font-weight:500;
    user-select:none;
    outline:none;
    display:flex;
    justify-content:space-between;
    align-items:center;
  }
  .settings-accordion-header:hover{
    background:rgba(255,255,255,0.03);
    color:#fff;
  }
  .settings-accordion-body{
    padding:0 16px 14px 16px;
    border-top:0.5px solid rgba(255,255,255,0.05);
  }
  .diag-output{
    margin-top:8px;
    font-size:11px;
    color:rgba(255,255,255,0.5);
    max-height:140px;
    overflow-y:auto;
    white-space:pre-wrap;
    background:rgba(0,0,0,0.25);
    border-radius:8px;
    padding:8px;
  }
  .diag-output:empty{
    display:none;
  }
  .btn-full{
    width:100%;
  }

  input.si,select.si{background:#1a1820;border:0.5px solid rgba(255,255,255,0.1);border-radius:6px;
    padding:4px 10px;color:#e8e6f0;font-size:12px;width:140px;outline:none}
  input.si:focus,select.si:focus{border-color:rgba(83,74,183,0.5)}
  select.si{
    appearance:none;-webkit-appearance:none;-moz-appearance:none;
    cursor:pointer;
    background-image:url("data:image/svg+xml,%3Csvg xmlns='http://www.w3.org/2000/svg' width='10' height='6' viewBox='0 0 10 6'%3E%3Cpath d='M1 1l4 4 4-4' stroke='%23a89ef0' stroke-width='1.5' fill='none' stroke-linecap='round' stroke-linejoin='round'/%3E%3C/svg%3E");
    background-repeat:no-repeat;
    background-position:right 10px center;
    padding-right:26px;
  }
  select.si option{background:#1e1c26;color:#e8e6f0}
  .toggle{position:relative;width:42px;height:24px;flex-shrink:0;display:inline-block}
  .toggle input{opacity:0;width:0;height:0}
  .toggle-slider{position:absolute;cursor:pointer;inset:0;background:rgba(255,255,255,0.12);
    border-radius:24px;border:1px solid rgba(255,255,255,0.1);transition:all .25s cubic-bezier(0.16,1,0.3,1)}
  .toggle-slider:before{content:'';position:absolute;width:18px;height:18px;left:2px;bottom:2px;
    background:#ffffff;border-radius:50%;transition:all .25s cubic-bezier(0.16,1,0.3,1);
    box-shadow:0 2px 5px rgba(0,0,0,0.4)}
  .toggle input:checked+.toggle-slider{background:linear-gradient(135deg,#6c5ce7,#d4537e);border-color:rgba(255,255,255,0.25);box-shadow:0 0 10px rgba(108,92,231,0.4)}
  .toggle input:checked+.toggle-slider:before{transform:translateX(18px)}
  .btn{padding:7px 14px;border-radius:8px;border:0.5px solid rgba(255,255,255,0.1);
    background:rgba(255,255,255,0.05);color:rgba(255,255,255,0.55);cursor:pointer;
    font-size:12px;transition:all .15s}
  .btn:hover{background:rgba(255,255,255,0.09)}
  .btn:disabled,.btn[disabled]{opacity:0.45;pointer-events:none;cursor:not-allowed}
  .btn-primary{background:rgba(83,74,183,0.2);border-color:rgba(83,74,183,0.4);color:#a89ef0}
  .btn-primary:hover{background:rgba(83,74,183,0.3)}
  .btn-danger{border-color:rgba(212,83,126,0.3);color:#d4537e}
  .btn-danger:hover{background:rgba(212,83,126,0.1)}
  .nav{display:flex;gap:4px;margin-bottom:16px}
  .nav-btn{flex:1;padding:6px;border-radius:8px;border:none;background:transparent;
    color:rgba(255,255,255,0.3);cursor:pointer;font-size:12px;transition:all .15s}
  .nav-btn.active{background:rgba(255,255,255,0.07);color:rgba(255,255,255,0.8)}
  *{scrollbar-width:thin;scrollbar-color:rgba(255,255,255,0.12) transparent}
  ::-webkit-scrollbar{width:4px;height:4px}
  ::-webkit-scrollbar-button{display:none !important;width:0 !important;height:0 !important}
  ::-webkit-scrollbar-track{background:transparent}
  ::-webkit-scrollbar-thumb{background:rgba(255,255,255,0.12);border-radius:4px}
  ::-webkit-scrollbar-thumb:hover{background:rgba(255,255,255,0.22)}
    .titlebar-btn{
        width:28px;
        height:28px;
        border:none;
        border-radius:6px;
        background:transparent;
        color:rgba(255,255,255,.3);
        cursor:pointer;
        font-size:15px;
        display:flex;
        align-items:center;
        justify-content:center;
        transition:.15s;
    }

    .titlebar-btn:hover{
        background:rgba(255,255,255,.07);
        color:rgba(255,255,255,.7);
    }

  .volume-mixer-popup{
    position:fixed;
    top:44px;
    right:68px;
    width:250px;
    background:#1a1820;
    border:0.5px solid rgba(255,255,255,0.12);
    border-radius:12px;
    padding:12px 14px;
    box-shadow:0 12px 32px rgba(0,0,0,0.55);
    z-index:9999;
    animation:mixerPop .18s cubic-bezier(0,0,0.2,1);
  }
  @keyframes mixerPop{
    from{opacity:0;transform:translateY(-6px) scale(0.96)}
    to{opacity:1;transform:translateY(0) scale(1)}
  }
  .mixer-header{
    display:flex;
    justify-content:space-between;
    align-items:center;
    margin-bottom:12px;
    padding-bottom:6px;
    border-bottom:1px solid rgba(255,255,255,0.06);
  }
  .mixer-title{
    font-size:12px;
    font-weight:600;
    color:rgba(255,255,255,0.85);
  }
  .mixer-close{
    background:none;
    border:none;
    color:rgba(255,255,255,0.4);
    cursor:pointer;
    font-size:12px;
    padding:2px 4px;
    border-radius:4px;
    transition:background .15s,color .15s;
  }
  .mixer-close:hover{
    background:rgba(255,255,255,0.08);
    color:#fff;
  }
  .mixer-item{
    margin-bottom:6px;
  }
  .mixer-item-header{
    display:flex;
    justify-content:space-between;
    align-items:center;
    font-size:11.5px;
    color:rgba(255,255,255,0.7);
    margin-bottom:5px;
  }
  .mixer-val{
    font-size:11px;
    font-weight:600;
    color:#a89ef0;
    min-width:32px;
    text-align:right;
  }
  .mixer-val.is-muted{
    color:rgba(255,255,255,0.3);
  }
  .mixer-controls{
    display:flex;
    align-items:center;
    gap:8px;
  }
  .volume-slider{
    flex:1;
    -webkit-appearance:none;
    appearance:none;
    height:5px;
    background:rgba(255,255,255,0.1);
    border-radius:3px;
    outline:none;
    cursor:pointer;
    transition:background .15s;
  }
  .volume-slider:hover{
    background:rgba(255,255,255,0.18);
  }
  .volume-slider::-webkit-slider-thumb{
    -webkit-appearance:none;
    appearance:none;
    width:14px;
    height:14px;
    border-radius:50%;
    background:#534ab7;
    cursor:pointer;
    border:2px solid #e8e6f0;
    box-shadow:0 1px 4px rgba(0,0,0,0.4);
    transition:transform .12s,background .15s;
  }
  .volume-slider::-webkit-slider-thumb:hover{
    transform:scale(1.2);
    background:#685ec9;
  }
  .mixer-test-btn{
    width:24px;
    height:24px;
    border:none;
    border-radius:6px;
    background:rgba(83,74,183,0.2);
    color:#a89ef0;
    cursor:pointer;
    font-size:10px;
    display:flex;
    align-items:center;
    justify-content:center;
    transition:all .15s;
  }
  .mixer-test-btn:hover{
    background:rgba(83,74,183,0.4);
    color:#fff;
    transform:scale(1.1);
  }
  .mixer-test-btn:active{
    transform:scale(0.95);
  }

  /* Окно редактирования/подтверждения удаления в статистике — тот же
     визуальный стиль, что и confirm-overlay в окне чата (см.
     ui/chat_styles.py), только вынесен сюда под более общими именами,
     т.к. используется больше чем один тип попапа. */
  .modal-overlay{
    position:fixed;inset:0;background:rgba(0,0,0,0.55);
    display:flex;align-items:center;justify-content:center;z-index:50;
  }
  .modal-box{
    width:calc(100% - 48px);max-width:300px;background:#1e1c26;
    border:0.5px solid rgba(255,255,255,0.08);border-radius:14px;
    padding:16px;box-shadow:0 8px 24px rgba(0,0,0,0.4);
  }
  .modal-title{font-size:13px;color:rgba(255,255,255,0.85);margin-bottom:12px;font-weight:500}
  .modal-row{display:flex;justify-content:space-between;align-items:center;
    gap:10px;margin-bottom:10px;font-size:12px;color:rgba(255,255,255,0.5)}
  .modal-label{flex-shrink:0}
  .color-input{width:40px;height:26px;padding:0;border:none;border-radius:6px;
    background:transparent;cursor:pointer}
  .confirm-btns{display:flex;gap:8px}
  .confirm-btn{flex:1;border:none;border-radius:9px;padding:8px 0;font-size:12px;cursor:pointer}
  .confirm-cancel{background:rgba(255,255,255,0.08);color:rgba(255,255,255,0.6)}
  .confirm-ok{background:#534ab7;color:white}
  .confirm-text{font-size:12.5px;line-height:1.5;color:rgba(255,255,255,0.8);margin-bottom:14px}

  /* ✕ у строки статистики — скрыта пока не наведёшься на строку, чтобы не
     захламлять список визуально. */
  .stat-row{position:relative}
  .stat-del-btn{
    opacity:0;flex-shrink:0;width:20px;height:20px;border:none;border-radius:6px;
    background:rgba(212,83,126,0.15);color:#d4537e;cursor:pointer;font-size:11px;
    transition:opacity .15s,background .15s;
  }
  .stat-row:hover .stat-del-btn{opacity:1}
  .stat-del-btn:hover{background:rgba(212,83,126,0.3)}
"""