let _stickersCache = null;
let _myName = "Я";
let _renderedKeys = [];
let _unreadBelowCount = 0;

function applyTheme(theme) {
    const t = (theme === "graphite" || theme === "light") ? theme : "night";
    document.documentElement.setAttribute("data-theme", t);
}

function _formatDateLabel(dateObj) {
    if (!dateObj || isNaN(dateObj.getTime())) return "";
    const today = new Date();
    const d0 = new Date(today.getFullYear(), today.getMonth(), today.getDate());
    const d1 = new Date(dateObj.getFullYear(), dateObj.getMonth(), dateObj.getDate());
    const diffDays = Math.round((d0 - d1) / 86400000);
    if (diffDays === 0) return "Сегодня";
    if (diffDays === 1) return "Вчера";
    return dateObj.toLocaleDateString("ru-RU", { day: "numeric", month: "short" });
}

function jumpToMessage(msgUid) {
    if (!msgUid) return;
    const target = document.querySelector(`.message[data-msg-uid="${CSS.escape(msgUid)}"]`);
    if (!target) return;
    target.scrollIntoView({ behavior: "smooth", block: "center" });
    target.classList.remove("reply-highlight");
    void target.offsetWidth;
    target.classList.add("reply-highlight");
    setTimeout(() => target.classList.remove("reply-highlight"), 1200);
}

async function getStickersMap() {
    if (_stickersCache) return _stickersCache;
    try {
        if (window.pywebview && pywebview.api && pywebview.api.get_stickers) {
            _stickersCache = await pywebview.api.get_stickers();
        }
    } catch(e) {
        console.error("getStickersMap error:", e);
        _stickersCache = {};
    }
    return _stickersCache || {};
}

function scrollToBottom(smooth = false) {
    const chat = document.getElementById("chat-list");
    if (!chat) return;
    if (smooth) {
        chat.scrollTo({ top: chat.scrollHeight, behavior: "smooth" });
    } else {
        chat.scrollTop = chat.scrollHeight;
    }
}

function isUserNearBottom() {
    const chat = document.getElementById("chat-list");
    if (!chat) return true;
    const distanceToBottom = chat.scrollHeight - chat.scrollTop - chat.clientHeight;
    return distanceToBottom <= 90;
}

function updateScrollBottomBtn() {
    const btn = document.getElementById("scroll-bottom-btn");
    const badge = document.getElementById("scroll-bottom-badge");
    if (!btn) return;
    const nearBottom = isUserNearBottom();
    if (nearBottom) {
        _unreadBelowCount = 0;
        btn.classList.remove("visible");
        if (badge) badge.style.display = "none";
    } else {
        btn.classList.add("visible");
        if (badge) {
            if (_unreadBelowCount > 0) {
                badge.textContent = _unreadBelowCount > 99 ? "99+" : String(_unreadBelowCount);
                badge.style.display = "flex";
            } else {
                badge.style.display = "none";
            }
        }
    }
}

function scrollToBottomClicked() {
    _unreadBelowCount = 0;
    scrollToBottom(true);
    setTimeout(updateScrollBottomBtn, 250);
}

function _msgKey(msg, idx) {
    return msg.msg_uid || `${msg.time || ""}|${msg.incoming ? 1 : 0}|${idx}`;
}

function createMessageElement(msg, stickersMap, isGrouped, animateNew = false) {
    const div = document.createElement("div");
    div.className = (msg.incoming ? "message partner" : "message me")
        + (isGrouped ? " grouped" : "")
        + (animateNew ? " msg-appear" : "");
    if (msg.msg_uid) {
        div.dataset.msgUid = msg.msg_uid;
    }

    if (msg.incoming && !isGrouped) {
        const sender = document.createElement("div");
        sender.className = "sender";
        sender.textContent = msg.sender || "Партнёр";
        div.appendChild(sender);
    }

    if (msg.reply_text) {
        const quote = document.createElement("div");
        quote.className = "reply-quote";
        if (msg.reply_to_uid) {
            quote.dataset.replyUid = msg.reply_to_uid;
            quote.title = "Перейти к сообщению";
            quote.onclick = (e) => {
                e.stopPropagation();
                jumpToMessage(msg.reply_to_uid);
            };
        }
        const quoteSender = document.createElement("div");
        quoteSender.className = "reply-quote-sender";
        quoteSender.textContent = msg.reply_sender || "Сообщение";
        const quoteText = document.createElement("div");
        quoteText.className = "reply-quote-text";
        quoteText.textContent = msg.reply_text;
        quote.appendChild(quoteSender);
        quote.appendChild(quoteText);
        div.appendChild(quote);
    }

    if (msg.sticker) {
        div.classList.add("has-sticker");
        if (!msg.text) {
            div.classList.add("sticker-only");
        }
        const stickerBox = document.createElement("div");
        stickerBox.className = "msg-sticker-container";
        const img = document.createElement("img");
        img.className = "msg-sticker-img";
        let src = msg.sticker;
        if (stickersMap && stickersMap[msg.sticker]) {
            src = stickersMap[msg.sticker];
        }
        img.src = src;
        const sLabel = STICKER_LABELS[msg.sticker] || "Стикер";
        img.alt = sLabel;
        img.title = `${sLabel} 🐾`;
        img.draggable = false;
        img.onclick = (e) => {
            e.stopPropagation();
            img.style.transform = "scale(1.18) rotate(4deg)";
            setTimeout(() => { img.style.transform = ""; }, 220);
        };
        stickerBox.appendChild(img);
        div.appendChild(stickerBox);
    }

    if (msg.text) {
        const body = document.createElement("div");
        body.className = "msg-text";
        body.textContent = msg.text;
        if (isOnlyEmojis(msg.text) && !msg.sticker) {
            body.classList.add("big-emoji");
        }
        div.appendChild(body);
    }

    const footer = document.createElement("div");
    footer.className = "msg-footer";
    const time = new Date(msg.time);
    const timeEl = document.createElement("span");
    timeEl.className = "time";
    timeEl.textContent = time.toLocaleTimeString([], {
        hour: "2-digit",
        minute: "2-digit"
    });
    footer.appendChild(timeEl);

    if (!msg.incoming) {
        const delivEl = document.createElement("span");
        delivEl.className = "msg-delivery";
        const dState = (msg.delivery_state !== undefined && msg.delivery_state !== null)
            ? Number(msg.delivery_state)
            : (msg.delivered === false ? 0 : 1);
        _applyDeliveryState(delivEl, dState);
        footer.appendChild(delivEl);
    }
    div.appendChild(footer);

    const actions = document.createElement("div");
    actions.className = "msg-actions";

    const replyBtn = document.createElement("button");
    replyBtn.className = "action-pill-btn";
    replyBtn.title = "Ответить";
    replyBtn.textContent = "↩";
    replyBtn.onclick = (e) => {
        e.stopPropagation();
        startReply(msg);
    };
    actions.appendChild(replyBtn);

    const copyBtn = document.createElement("button");
    copyBtn.className = "action-pill-btn";
    copyBtn.title = "Скопировать сообщение";
    copyBtn.textContent = "📋";
    copyBtn.onclick = (e) => {
        e.stopPropagation();
        copyMessageText(msg.text || (msg.sticker ? "🖼 Стикер" : ""), copyBtn);
    };
    actions.appendChild(copyBtn);

    div.appendChild(actions);
    return div;
}

const STICKER_LABELS = {
    cat: "Котик",
    heart: "Сердечко",
    homyak: "Хомяк",
    tyanka: "Тянка",
    krytoi: "Крутой",
    dayn: "Даун",
    shluha: "Шлюха",
};

function _applyDeliveryState(el, state) {
    if (!el) return;
    const s = Number(state);
    el.classList.remove("pending", "delivered", "read");
    if (s >= 2) {
        el.classList.add("read");
        el.textContent = "✓✓";
        el.title = "Прочитано";
    } else if (s === 1) {
        el.classList.add("delivered");
        el.textContent = "✓";
        el.title = "Доставлено";
    } else {
        el.classList.add("pending");
        el.textContent = "⏳";
        el.title = "Не отправлено (ожидает связи)";
    }
}

function updateMessageDelivery(msgUid, state) {
    if (!msgUid) return;
    const el = document.querySelector(`.message[data-msg-uid="${CSS.escape(msgUid)}"] .msg-delivery`);
    if (el) {
        _applyDeliveryState(el, state);
    }
}

function markMessageDelivered(msgUid) {
    updateMessageDelivery(msgUid, 1);
}

let _readReceiptTimer = null;
function notifyReadIfFocused() {
    if (document.hidden) return;
    if (typeof document.hasFocus === "function" && !document.hasFocus()) return;
    if (_readReceiptTimer) clearTimeout(_readReceiptTimer);
    _readReceiptTimer = setTimeout(() => {
        if (window.pywebview && pywebview.api && pywebview.api.mark_chat_read) {
            pywebview.api.mark_chat_read().catch(() => {});
        }
    }, 250);
}

async function loadChat(options = {}) {
    let stickersMap = {};
    try {
        stickersMap = await getStickersMap();
    } catch(e) {
        console.error("getStickersMap failed:", e);
    }

    let messages = [];
    try {
        if (window.pywebview && pywebview.api && pywebview.api.get_chat_history) {
            messages = await pywebview.api.get_chat_history();
        }
    } catch(e) {
        console.error("get_chat_history failed:", e);
    }

    const chat = document.getElementById("chat-list");
    const container = document.getElementById("messages-body") || chat;
    const wasNearBottom = isUserNearBottom();
    const prevScrollTop = chat ? chat.scrollTop : 0;

    if (!messages || messages.length === 0) {
        _renderedKeys = [];
        _unreadBelowCount = 0;
        container.innerHTML = `
            <div class="empty-chat">
                <div class="empty-chat-icon">💌</div>
                <div class="empty-chat-title">Здесь пока тихо</div>
                <div class="empty-chat-desc">Напишите партнёру тёплое сообщение!</div>
            </div>
        `;
        if (wasNearBottom) scrollToBottom(false);
        updateScrollBottomBtn();
        return;
    }

    const newKeys = messages.map((m, idx) => _msgKey(m, idx));
    let canAppendOnly = _renderedKeys.length > 0 && newKeys.length >= _renderedKeys.length;
    if (canAppendOnly) {
        for (let i = 0; i < _renderedKeys.length; i++) {
            if (_renderedKeys[i] !== newKeys[i]) {
                canAppendOnly = false;
                break;
            }
        }
    }

    if (canAppendOnly) {
        // Обновляем статус доставки/прочтения на уже отрисованных своих сообщениях
        for (let i = 0; i < _renderedKeys.length; i++) {
            const m = messages[i];
            if (!m.incoming && m.msg_uid) {
                const dState = (m.delivery_state !== undefined && m.delivery_state !== null)
                    ? Number(m.delivery_state)
                    : (m.delivered === false ? 0 : 1);
                updateMessageDelivery(m.msg_uid, dState);
            }
        }

        const startIdx = _renderedKeys.length;
        if (startIdx < messages.length) {
            const prevMsg = messages[startIdx - 1];
            const prevMsgDate = prevMsg && prevMsg.time ? new Date(prevMsg.time) : null;
            let prevDateKey = (prevMsgDate && !isNaN(prevMsgDate.getTime()))
                ? `${prevMsgDate.getFullYear()}-${prevMsgDate.getMonth()}-${prevMsgDate.getDate()}`
                : null;
            let prevSenderKey = prevMsg ? (prevMsg.incoming ? `partner:${prevMsg.sender || ""}` : "me") : null;
            let prevTimeMs = (prevMsgDate && !isNaN(prevMsgDate.getTime())) ? prevMsgDate.getTime() : 0;

            let incomingAdded = 0;
            for (let i = startIdx; i < messages.length; i++) {
                const msg = messages[i];
                const msgDate = msg.time ? new Date(msg.time) : null;
                const dateKey = (msgDate && !isNaN(msgDate.getTime()))
                    ? `${msgDate.getFullYear()}-${msgDate.getMonth()}-${msgDate.getDate()}`
                    : null;
                if (dateKey && dateKey !== prevDateKey) {
                    const divider = document.createElement("div");
                    divider.className = "date-divider";
                    divider.textContent = _formatDateLabel(msgDate);
                    container.appendChild(divider);
                    prevDateKey = dateKey;
                    prevSenderKey = null;
                }
                const senderKey = msg.incoming ? `partner:${msg.sender || ""}` : "me";
                const msgTimeMs = (msgDate && !isNaN(msgDate.getTime())) ? msgDate.getTime() : 0;
                const isGrouped = (prevSenderKey === senderKey) && prevTimeMs && msgTimeMs && ((msgTimeMs - prevTimeMs) < 5 * 60 * 1000);
                prevSenderKey = senderKey;
                prevTimeMs = msgTimeMs;

                container.appendChild(createMessageElement(msg, stickersMap, isGrouped, true));
                if (msg.incoming) incomingAdded++;
            }
            _renderedKeys = newKeys;

            if (!wasNearBottom && !(options && options.forceScrollBottom) && incomingAdded > 0) {
                _unreadBelowCount += incomingAdded;
            }
        }
    } else {
        container.innerHTML = "";
        let prevDateKey = null;
        let prevSenderKey = null;
        let prevTimeMs = 0;

        for (const msg of messages) {
            const msgDate = msg.time ? new Date(msg.time) : null;
            const dateKey = (msgDate && !isNaN(msgDate.getTime()))
                ? `${msgDate.getFullYear()}-${msgDate.getMonth()}-${msgDate.getDate()}`
                : null;

            if (dateKey && dateKey !== prevDateKey) {
                const divider = document.createElement("div");
                divider.className = "date-divider";
                divider.textContent = _formatDateLabel(msgDate);
                container.appendChild(divider);
                prevDateKey = dateKey;
                prevSenderKey = null;
            }

            const senderKey = msg.incoming ? `partner:${msg.sender || ""}` : "me";
            const msgTimeMs = (msgDate && !isNaN(msgDate.getTime())) ? msgDate.getTime() : 0;
            const isGrouped = (prevSenderKey === senderKey) && prevTimeMs && msgTimeMs && ((msgTimeMs - prevTimeMs) < 5 * 60 * 1000);
            prevSenderKey = senderKey;
            prevTimeMs = msgTimeMs;

            container.appendChild(createMessageElement(msg, stickersMap, isGrouped, false));
        }
        _renderedKeys = newKeys;
    }

    const bubble = document.getElementById("typing-bubble");
    if (bubble) {
        bubble.style.display = _partnerIsTyping ? "inline-flex" : "none";
    }
    if (options && options.forceScrollBottom) {
        _unreadBelowCount = 0;
        if (chat) chat.scrollTop = prevScrollTop;
        requestAnimationFrame(() => scrollToBottom(true));
        setTimeout(() => {
            scrollToBottom(true);
            updateScrollBottomBtn();
        }, 60);
    } else if (wasNearBottom) {
        scrollToBottom(false);
        updateScrollBottomBtn();
    } else {
        if (chat) chat.scrollTop = prevScrollTop;
        updateScrollBottomBtn();
    }
    notifyReadIfFocused();
}

// ── Ответ на конкретное сообщение ─────────────────────────────────────
function startReply(msg) {
    window._replyingTo = {
        msg_uid: msg.msg_uid || null,
        sender: msg.incoming ? (msg.sender || "Партнёр") : (msg.sender || _myName || "Я"),
        text: msg.text || (msg.sticker ? "🖼 Стикер" : ""),
    };
    document.getElementById("reply-preview-sender").textContent = window._replyingTo.sender;
    document.getElementById("reply-preview-text").textContent = window._replyingTo.text;
    document.getElementById("reply-preview").style.display = "flex";
    requestAnimationFrame(() => {
        if (isUserNearBottom()) {
            scrollToBottom(true);
            setTimeout(() => scrollToBottom(true), 50);
        }
    });
    const input = document.getElementById("message");
    if (input) input.focus();
}

async function sendSticker(stickerId, btnEl) {
    if (!stickerId) return;
    if (btnEl) {
        btnEl.style.transform = "scale(0.88)";
        setTimeout(() => { btnEl.style.transform = ""; }, 180);
    }
    const picker = document.getElementById("emoji-picker");
    if (picker) picker.style.display = "none";

    const input = document.getElementById("message");
    const text = input ? input.value.trim().slice(0, 500) : "";
    const replying = window._replyingTo || null;

    if (input) {
        input.value = "";
        autoResizeMessageBox();
        updateCharCounter();
        input.focus();
    }
    cancelReply();
    if (_typingTimer) clearTimeout(_typingTimer);
    _typingTimer = null;
    if (_lastSentTyping > 0) {
        reportTyping(false);
        _lastSentTyping = 0;
    }

    try {
        if (window.pywebview && pywebview.api && pywebview.api.send_message) {
            await pywebview.api.send_message(
                text,
                replying ? replying.msg_uid : null,
                replying ? replying.sender : null,
                replying ? replying.text : null,
                stickerId
            );
        }
        await loadChat({ forceScrollBottom: true });
    } catch(e) {
        console.error("sendSticker error:", e);
    }
}

function sendCatSticker(btnEl) {
    return sendSticker("cat", btnEl);
}

function cancelReply() {
    window._replyingTo = null;
    document.getElementById("reply-preview").style.display = "none";
    requestAnimationFrame(() => {
        if (isUserNearBottom()) {
            scrollToBottom(false);
        }
    });
}

function copyMessageText(text, btn) {
    const showCopied = () => {
        if (!btn) return;
        const original = btn.textContent;
        btn.textContent = "✓";
        setTimeout(() => { btn.textContent = original; }, 1200);
    };
    if (navigator.clipboard && navigator.clipboard.writeText) {
        navigator.clipboard.writeText(text).then(showCopied).catch(() => _fallbackCopy(text, showCopied));
    } else {
        _fallbackCopy(text, showCopied);
    }
}

function _fallbackCopy(text, cb) {
    try {
        const ta = document.createElement("textarea");
        ta.value = text;
        ta.style.position = "fixed";
        ta.style.left = "-9999px";
        document.body.appendChild(ta);
        ta.select();
        document.execCommand("copy");
        document.body.removeChild(ta);
        if (cb) cb();
    } catch (e) {
        console.error("copy failed:", e);
    }
}

async function sendMessage() {
    const input = document.getElementById("message");
    const text = input.value.trim().slice(0, 500);
    if (!text) return;

    const replying = window._replyingTo || null;

    input.value = "";
    autoResizeMessageBox();
    updateCharCounter();
    cancelReply();
    if (_typingTimer) clearTimeout(_typingTimer);
    _typingTimer = null;
    if (_lastSentTyping > 0) {
        reportTyping(false);
        _lastSentTyping = 0;
    }
    input.disabled = true;
    try {
        await pywebview.api.send_message(
            text,
            replying ? replying.msg_uid : null,
            replying ? replying.sender : null,
            replying ? replying.text : null
        );
        await loadChat({ forceScrollBottom: true });
    } catch (e) {
        console.error("send_message failed:", e);
    } finally {
        input.disabled = false;
        input.focus();
    }
}

function autoResizeMessageBox() {
    const input = document.getElementById("message");
    if (!input) return;
    if (!input.value) {
        input.style.height = "38px";
        input.style.overflowY = "hidden";
        input.classList.remove("has-scroll");
        return;
    }
    input.style.height = "auto";
    const scrollH = input.scrollHeight;
    if (scrollH > 110) {
        input.style.height = "110px";
        input.style.overflowY = "auto";
        input.classList.add("has-scroll");
    } else {
        input.style.height = Math.max(38, scrollH) + "px";
        input.style.overflowY = "hidden";
        input.classList.remove("has-scroll");
    }
}

function updateCharCounter() {
    const input = document.getElementById("message");
    const counter = document.getElementById("char-counter");
    if (!input || !counter) return;
    const len = input.value.length;
    if (len >= 350) {
        counter.textContent = `${len}/500`;
        counter.style.display = "block";
        input.style.paddingRight = "48px";
        if (len >= 500) {
            counter.className = "char-counter limit";
        } else if (len >= 450) {
            counter.className = "char-counter warn";
        } else {
            counter.className = "char-counter";
        }
    } else {
        counter.style.display = "none";
        input.style.paddingRight = "12px";
    }
}

function isOnlyEmojis(str) {
    if (!str) return false;
    const clean = str.trim();
    if (!clean) return false;
    const emojiRegex = /^(?:\p{Extended_Pictographic}|\u200d|\ufe0f|\u20e3|\s)+$/u;
    if (!emojiRegex.test(clean)) return false;
    const count = [...clean.replace(/\s+/g, '')].length;
    return count > 0 && count <= 8;
}

const ALL_EMOJIS = [
    "😀","😃","😄","😁","😆","😅","🤣","😂","🙂","🙃",
    "😉","😊","😇","🥰","😍","🤩","😘","😗","😚","😙",
    "😋","😛","😜","🤪","😝","🤑","🤗","🤭","🤫","🤔",
    "🤐","🤨","😐","😑","😶","😏","😒","🙄","😬","🤥",
    "😌","😔","😪","🤤","😴","😷","🤒","🤕","🤢","🤮",
    "🤧","🥵","🥶","🥴","😵","🤯","🤠","🥳","🥸","😎",
    "🤓","🧐","😕","😟","🙁","😮","😯","😲","😳","🥺",
    "😦","😧","😰","😥","😢","😭","😱","😖","😣","😞",
    "😓","😩","😫","🥱","😤","😡","😠","🤬","😈","👿",
    "💀","☠️","💩","🤡","👻","👽","🤖","👾","🙈","👀",
    "❤️","🧡","💛","💚","💙","💜","🖤","🤍","🤎","💔",
    "❣️","💕","💞","💓","💗","💖","💘","💝","💟","💌",
    "💋","🫂","💍","💎","💐","🌸","💮","🏵️","🌹","🥀",
    "🌺","🌻","🌼","🌷","🪷","✨","🎀","🧸","🕊️","🕯️",
    "🐱","😸","😹","😻","😼","😽","🙀","😿","😾","🐈",
    "🐶","🐕","🦮","🐩","🐺","🦊","🦝","🦁","🐯","🐅",
    "🐆","🐴","🐎","🦄","🦓","🦌","🐮","🐂","🐷","🐖",
    "🐽","🐏","🐑","🐐","🐪","🐫","🦒","🐘","🐭","🐁",
    "🐹","🐰","🐇","🐿️","🦔","🦇","🐻","🐨","🐼","🦥",
    "🐾","🐦","🐧","🦆","🦉","🐸","🐢","🦎","🐙","🐬",
    "☕","🍵","🧃","🥤","🧋","🍶","🍺","🍻","🥂","🍷",
    "🥃","🍸","🍹","🍾","🍕","🍔","🍟","🌭","🍿","🥓",
    "🍳","🧇","🥞","🍞","🥐","🥖","🥨","🧀","🥗","🥪",
    "🌮","🌯","🍜","🍝","🍣","🍱","🥟","🍤","🍙","🍚",
    "🍦","🍨","🍩","🍪","🎂","🍰","🧁","🍫","🍬","🍭",
    "🍎","🍓","🍒","🍑","🍇","🍉","🍌","🍋","🍊","🥑",
    "👍","👎","👊","✊","🤛","🤜","👏","🙌","👐","🤲",
    "🤝","🙏","✍️","💅","🤳","💪","✌️","🤞","🤟","🤘",
    "🤙","👈","👉","👆","👇","☝️","👋","🤚","🖐️","✋",
    "🖖","💫","⭐","🌟","⚡","💥","🔥","💯","💢","💨",
    "💦","💤","🎵","🎶","🎮","🎯","🎲","🎁","🎈","🎉"
];

const ALL_KAOMOJIS = [
    "(◕‿◕)", "(｡♥‿♥｡)", "(づ｡◕‿‿◕｡)づ", "(ﾉ◕ヮ◕)ﾉ*:･ﾟ✧",
    "(◡‿◡✿)", "(⁄ ⁄>⁄ ▽ ⁄<⁄ ⁄)", "(◕‿◕)♡", "(*^▽^*)",
    "(≧◡≦)", "(o˘◡˘o)", "(っ˘з(˘⌣˘ )", "(♡-_-♡)",
    "(੭ु´･ω･`)੭ु⁾⁾", "(๑•̀ㅂ•́)و✧", "(=^･ω･^=)", "(ฅ^•ﻌ•^ฅ)",
    "(ง'̀-'́)ง", "(╯°□°)╯︵ ┻━┻", "┬─┬ノ( º _ ºノ)", "¯\\_(ツ)_/¯",
    "(｡•́︿•̀｡)", "(╥﹏╥)", "( ˘ ³˘)♥", "(o´∀`o)",
    "(★ω★)", "＼(＾▽＾)／", "(¬‿¬)", "(¬_¬)",
    "(~˘▾˘)~", "(ಥ﹏ಥ)", "٩(◕‿◕｡)۶", "╰(▔∀▔)╯"
];

let _emojiPickerFilled = false;

function escapeHtml(str) {
    if (!str) return "";
    return String(str)
        .replace(/&/g, "&amp;")
        .replace(/</g, "&lt;")
        .replace(/>/g, "&gt;")
        .replace(/"/g, "&quot;")
        .replace(/'/g, "&#039;");
}

function isEligibleRecentEmoji(item) {
    if (!item || typeof item !== "string") return false;
    if (Object.prototype.hasOwnProperty.call(STICKER_LABELS, item)) return false;
    if (ALL_KAOMOJIS.includes(item)) return false;
    if (/[()[\]{}~^\\/|_~*ノツД∀▔‿˘з⌣]/.test(item)) return false;
    return true;
}

const DEFAULT_RECENTS = ["❤️", "✨", "🥰", "😊", "😂", "🥺", "🔥", "😘"];
let _recentItems = [...DEFAULT_RECENTS];
let _recentLoadedFromBackend = false;

async function loadRecentFromBackend() {
    if (_recentLoadedFromBackend) return _recentItems;
    try {
        if (window.pywebview && pywebview.api && pywebview.api.get_recent_emojis) {
            const res = await pywebview.api.get_recent_emojis();
            if (Array.isArray(res) && res.length > 0) {
                _recentItems = res.filter(isEligibleRecentEmoji).slice(0, 16);
                _recentLoadedFromBackend = true;
            }
        }
    } catch(e) {}
    _recentItems = _recentItems.filter(isEligibleRecentEmoji);
    if (_recentItems.length === 0) _recentItems = [...DEFAULT_RECENTS];
    return _recentItems;
}

function recordRecentItem(item) {
    if (!isEligibleRecentEmoji(item)) return;
    try {
        _recentItems = [item, ..._recentItems.filter(x => x !== item && isEligibleRecentEmoji(x))].slice(0, 16);
        renderRecentEmojis();
        if (window.pywebview && pywebview.api && pywebview.api.save_recent_emojis) {
            pywebview.api.save_recent_emojis(_recentItems).catch(() => {});
        }
    } catch(e) {
        console.error("recordRecentItem error:", e);
    }
}

function renderRecentEmojis() {
    const rGrid = document.getElementById("recent-emoji-grid");
    if (!rGrid) return;
    rGrid.innerHTML = "";
    for (const item of _recentItems) {
        if (!isEligibleRecentEmoji(item)) continue;
        const el = document.createElement("span");
        el.className = "emoji-item";
        el.textContent = item;
        el.onclick = () => insertEmoji(item);
        rGrid.appendChild(el);
    }
}

async function renderStickersPicker() {
    const sGrid = document.getElementById("stickers-grid");
    if (!sGrid) return;
    sGrid.innerHTML = "";
    const stickersMap = await getStickersMap();
    if (!stickersMap) return;
    for (const [sid, src] of Object.entries(stickersMap)) {
        if (!src) continue;
        const label = STICKER_LABELS[sid] || sid;
        const item = document.createElement("div");
        item.className = "sticker-item";
        item.title = label;
        const img = document.createElement("img");
        img.src = src;
        img.alt = label;
        item.appendChild(img);
        item.onclick = (e) => {
            e.stopPropagation();
            sendSticker(sid, item);
        };
        sGrid.appendChild(item);
    }
}

async function toggleEmojiPicker() {
    const panel = document.getElementById("emoji-picker");
    if (!panel) return;

    if (panel.style.display === "block") {
        panel.style.display = "none";
        return;
    }

    await loadRecentFromBackend();
    await renderStickersPicker();
    await renderRecentEmojis();

    if (!_emojiPickerFilled) {
        const grid = document.getElementById("emoji-grid");
        if (grid) {
            grid.innerHTML = "";
            for (const emoji of ALL_EMOJIS) {
                const el = document.createElement("span");
                el.className = "emoji-item";
                el.textContent = emoji;
                el.onclick = () => insertEmoji(emoji);
                grid.appendChild(el);
            }
        }
        const kGrid = document.getElementById("kaomoji-grid");
        if (kGrid) {
            kGrid.innerHTML = "";
            for (const km of ALL_KAOMOJIS) {
                const el = document.createElement("span");
                el.className = "kaomoji-item";
                el.textContent = km;
                el.onclick = () => insertEmoji(km);
                kGrid.appendChild(el);
            }
        }
        _emojiPickerFilled = true;
    }
    panel.style.display = "block";
}

function insertEmoji(emoji) {
    recordRecentItem(emoji);
    const input = document.getElementById("message");
    if (input) {
        const start = input.selectionStart ?? input.value.length;
        const end   = input.selectionEnd   ?? input.value.length;
        const current = input.value;
        const before = current.slice(0, start);
        const after = current.slice(end);
        const allowed = 500 - (before.length + after.length);
        if (allowed > 0) {
            const inserted = emoji.slice(0, allowed);
            input.value = before + inserted + after;
            const caret = start + inserted.length;
            input.focus();
            input.setSelectionRange(caret, caret);
            autoResizeMessageBox();
            updateCharCounter();
        }
    }
    document.getElementById("emoji-picker").style.display = "none";
}

document.addEventListener("click", (ev) => {
    const panel = document.getElementById("emoji-picker");
    const btn   = document.getElementById("emoji-toggle-btn");
    if (!panel || panel.style.display !== "block") return;
    if (!panel.contains(ev.target) && ev.target !== btn) {
        panel.style.display = "none";
    }
});

async function clearChat() {
    document.getElementById("confirm-overlay").style.display = "flex";
}

function hideConfirm() {
    document.getElementById("confirm-overlay").style.display = "none";
}

async function confirmClearChat() {
    hideConfirm();
    try {
        await pywebview.api.clear_chat();
        await loadChat();
    } catch (e) {
        console.error("clear_chat failed:", e);
    }
}

let _typingTimer = null;
let _lastSentTyping = 0;

function reportTyping(isTyping) {
    if (window.pywebview && pywebview.api && pywebview.api.send_typing_status) {
        pywebview.api.send_typing_status(!!isTyping).catch(() => {});
    }
}

function handleUserTyping() {
    const input = document.getElementById("message");
    const val = input ? input.value.trim() : "";
    const now = Date.now();

    if (!val) {
        if (_typingTimer) clearTimeout(_typingTimer);
        _typingTimer = null;
        if (_lastSentTyping > 0) {
            reportTyping(false);
            _lastSentTyping = 0;
        }
        return;
    }

    if (now - _lastSentTyping > 2500) {
        reportTyping(true);
        _lastSentTyping = now;
    }

    if (_typingTimer) clearTimeout(_typingTimer);
    _typingTimer = setTimeout(() => {
        reportTyping(false);
        _lastSentTyping = 0;
    }, 3500);
}

let _partnerTypingTimer = null;
let _partnerIsTyping = false;

function onPartnerTyping(isTyping) {
    const wasAlreadyTyping = _partnerIsTyping;
    _partnerIsTyping = !!isTyping;
    const bubble = document.getElementById("typing-bubble");

    if (_partnerTypingTimer) {
        clearTimeout(_partnerTypingTimer);
        _partnerTypingTimer = null;
    }

    if (!bubble) return;

    if (isTyping) {
        const nearBottom = isUserNearBottom();
        bubble.style.display = "inline-flex";
        if (nearBottom && !wasAlreadyTyping) {
            scrollToBottom(true);
        }
        _partnerTypingTimer = setTimeout(() => {
            _partnerIsTyping = false;
            bubble.style.display = "none";
        }, 5000);
    } else {
        bubble.style.display = "none";
    }
}

let _testTypingInterval = null;
function toggleTestTyping() {
    const btn = document.getElementById("btn-test-typing");
    if (_testTypingInterval || _partnerIsTyping) {
        if (_testTypingInterval) clearInterval(_testTypingInterval);
        _testTypingInterval = null;
        onPartnerTyping(false);
        if (btn) {
            btn.style.background = "";
            btn.style.color = "#a29bfe";
        }
    } else {
        onPartnerTyping(true);
        if (btn) {
            btn.style.background = "rgba(108, 92, 231, 0.35)";
            btn.style.color = "#fff";
        }
        _testTypingInterval = setInterval(() => {
            onPartnerTyping(true);
        }, 2500);
    }
}

window.addEventListener("pywebviewready", () => {
    if (window.pywebview && pywebview.api && pywebview.api.get_settings) {
        pywebview.api.get_settings().then(s => {
            if (s && s.name) _myName = s.name;
            if (s && s.theme) applyTheme(s.theme);
        }).catch(() => {});
    }
    loadChat();
    loadRecentFromBackend();
    window.addEventListener("focus", notifyReadIfFocused);

    const chatList = document.getElementById("chat-list");
    if (chatList) {
        chatList.addEventListener("scroll", updateScrollBottomBtn);
    }

    const input = document.getElementById("message");
    if (input) {
        autoResizeMessageBox();
        input.focus();
        input.addEventListener("keydown", (e) => {
            if (e.key === "Enter" && !e.shiftKey) {
                e.preventDefault();
                sendMessage();
            }
        });
        input.addEventListener("input", () => {
            autoResizeMessageBox();
            updateCharCounter();
            handleUserTyping();
        });
        input.addEventListener("blur", () => {
            if (_typingTimer) clearTimeout(_typingTimer);
            _typingTimer = null;
            if (_lastSentTyping > 0) {
                reportTyping(false);
                _lastSentTyping = 0;
            }
        });

        input.addEventListener("paste", (e) => {
            const cd = e.clipboardData;
            if (!cd) return;
            const text = cd.getData("text/plain");
            if (!text) {
                e.preventDefault();
                e.stopPropagation();
            }
        });
    }

    document.addEventListener("keydown", (e) => {
        if (e.key === "Escape") {
            hideConfirm();
            const picker = document.getElementById("emoji-picker");
            if (picker && picker.style.display === "block") {
                picker.style.display = "none";
            }
        }
        if (typeof IS_TEST_INSTANCE !== "undefined" && IS_TEST_INSTANCE) {
            if (e.ctrlKey && e.altKey && (e.key === "t" || e.key === "T" || e.key === "е" || e.key === "Е")) {
                e.preventDefault();
                toggleTestTyping();
            }
        }
    });
});

function onHeartReceived(senderName) {
    showHeartBanner('ОХАЁ)');
    spawnHeartAnimation();
}

function showHeartBanner(text) {
    const old = document.querySelector('.heart-banner');
    if (old) old.remove();
    const banner = document.createElement('div');
    banner.className = 'heart-banner';
    banner.innerHTML = `<span>❤️</span> <span>${escapeHtml(text)}</span>`;
    document.body.appendChild(banner);
    setTimeout(() => { if (banner.parentNode) banner.remove(); }, 3200);
}

function spawnHeartAnimation() {
    const container = document.getElementById('heart-burst');
    if (!container) return;
    const hearts = ['❤️', '💖', '💕', '✨', '💓', '💗'];
    for (let i = 0; i < 7; i++) {
        setTimeout(() => {
            const el = document.createElement('div');
            el.className = 'flying-heart';
            el.textContent = hearts[Math.floor(Math.random() * hearts.length)];
            el.style.left = (15 + Math.random() * 70) + '%';
            el.style.top = (40 + Math.random() * 40) + '%';
            container.appendChild(el);
            setTimeout(() => el.remove(), 1200);
        }, i * 110);
    }
}
