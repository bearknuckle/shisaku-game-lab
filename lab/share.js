/* 試作ゲームラボ: シェアボタンとスタンプラリー（各ゲームの </head> の前で <script src="../share.js" defer></script> として読む）
   - 「試作ゲームラボに戻る」リンクの横に小さな「シェア」ボタンを置く
   - ゲームの最後に window.labShare.finish() を呼ぶと、そのゲームのスタンプを押し（この端末のブラウザに保存）、
     「スタンプゲット！」と「結果をシェア」の札を出す。途中のラウンドでは呼ばないこと
   - スマホは端末の共有メニュー、PCは X / LINE / リンクをコピー を出す
   - window.labShare.setResult('○○で優勝！') を呼ぶと、その文をシェア文に使う
   - スタンプは localStorage の "labStamps"（{ゲームID: {first:'YYYY-MM-DD', last:'YYYY-MM-DD', n:回数}}）。ホームのスタンプカードが読む */
(function () {
  if (window.labShare) return;
  var BASE = 'https://kuma-music.onrender.com/lab/';
  var TAG = '#試作ゲームラボ';
  // 結果の見出しを探すときの言葉
  var END_WORDS = /勝ち|勝利|優勝|負け|引き分け|ひきわけ|かち|まけ|クリア|閉店|ゲーム終了|試合終了|ライブ終了|ゲームセット|おわり|終了/;
  var STORE = 'labStamps';
  var custom = '';

  function meta(p) { var m = document.querySelector('meta[property="' + p + '"]'); return m ? m.content : ''; }
  function gameName() { return (meta('og:title') || document.title).replace(/\s*[｜|]\s*試作ゲームラボ\s*$/, '').trim(); }
  function gameUrl() {
    var u = meta('og:url');
    if (u) return u;
    var id = location.pathname.replace(/\/+$/, '').split('/').pop();
    return BASE + (id ? id + '/' : '');
  }
  function clip(s, n) { s = (s || '').replace(/\s+/g, ' ').trim(); return s.length > n ? s.slice(0, n - 1) + '…' : s; }

  function shareText(result) {
    var r = custom || result;
    return '『' + gameName() + '』' + (r ? 'で遊んだよ！「' + clip(r, 40) + '」' : 'を遊んだよ！') + ' ' + TAG;
  }

  // ゲーム側の button / a のスタイルに負けないよう、すべて !important を付ける
  var RESET = 'all:revert;box-sizing:border-box;writing-mode:horizontal-tb;text-transform:none;letter-spacing:normal;transform:none;animation:none;transition:none;min-width:0;min-height:0;max-width:none;float:none;position:static;';
  var RULES = {
    '.lab-share-mini': RESET + 'display:inline-flex;align-items:center;align-self:center;flex:0 0 auto;width:auto;height:auto;margin:0 0 0 8px;padding:3px 10px;border-radius:999px;border:1px solid currentColor;background:transparent;color:inherit;font-family:inherit;font-size:12px;font-weight:700;line-height:1.4;cursor:pointer;opacity:.9;vertical-align:middle;white-space:nowrap;box-shadow:none;text-decoration:none',
    '.lab-share-big': RESET + 'display:inline-block;width:auto;height:auto;margin:0;padding:10px 22px;border-radius:999px;border:0;background:#f08a24;color:#fff;font-family:inherit;font-size:15px;font-weight:700;line-height:1.4;cursor:pointer;box-shadow:0 2px 0 rgba(0,0,0,.25);opacity:1;white-space:nowrap',
    '.lab-share-menu': RESET + 'position:fixed;inset:0;z-index:2147483000;display:flex;align-items:flex-end;justify-content:center;margin:0;padding:0;background:rgba(0,0,0,.45)',
    '.lab-share-box': RESET + 'display:block;width:min(420px,100%);margin:0 12px 16px;padding:14px;border-radius:16px;background:#fff;color:#222;font-family:system-ui,sans-serif;box-shadow:0 8px 30px rgba(0,0,0,.35)',
    '.lab-share-box p': RESET + 'display:block;margin:0 0 10px;font-size:13px;line-height:1.5;color:#444;word-break:break-all;white-space:pre-wrap',
    '.lab-share-box a, .lab-share-box button': RESET + 'display:block;width:100%;height:auto;margin:6px 0 0;padding:11px;border-radius:10px;border:1px solid #ddd;background:#f6f6f6;color:#222;font-family:system-ui,sans-serif;font-size:15px;font-weight:700;line-height:1.4;text-align:center;text-decoration:none;cursor:pointer;opacity:1;box-shadow:none',
    '.lab-share-box .lab-share-close': 'background:transparent;border:0;color:#666;font-weight:400',
    '.lab-stamp-pop': RESET + 'position:fixed;left:50%;top:12px;z-index:2147482000;display:flex;align-items:center;gap:10px;width:min(400px,calc(100% - 24px));margin:0;padding:10px 10px 10px 12px;border-radius:16px;background:#fffaf0;color:#2a1d14;border:2px solid #f08a24;font-family:system-ui,sans-serif;box-shadow:0 8px 24px rgba(0,0,0,.3);transform:translateX(-50%)',
    '.lab-stamp-pop .lab-stamp-mark': RESET + 'display:flex;align-items:center;justify-content:center;flex:0 0 46px;width:46px;height:46px;border-radius:50%;border:3px solid #d9472b;color:#d9472b;font-size:24px;line-height:1;transform:rotate(-12deg);background:#fff',
    '.lab-stamp-pop .lab-stamp-txt': RESET + 'display:block;flex:1 1 auto;min-width:0;font-size:13px;line-height:1.4;color:#2a1d14',
    '.lab-stamp-pop .lab-stamp-txt b': RESET + 'display:block;font-size:15px;font-weight:800;color:#d9472b',
    '.lab-stamp-pop .lab-stamp-txt a': RESET + 'color:#1a5fb4;font-size:12px;text-decoration:underline;cursor:pointer',
    '.lab-stamp-pop .lab-share-big': 'padding:8px 12px;font-size:13px',
    '.lab-stamp-pop .lab-stamp-x': RESET + 'display:block;flex:0 0 auto;margin:0;padding:4px 6px;border:0;background:transparent;color:#888;font-size:18px;line-height:1;cursor:pointer'
  };
  var css = Object.keys(RULES).map(function (sel) {
    var body = RULES[sel].split(';').filter(Boolean).map(function (d) { return d + ' !important'; }).join(';');
    // セレクタを重ねて詳細度を上げる
    var strong = sel.split(',').map(function (s) { s = s.trim(); return 'html body ' + s.replace(/^(\.[\w-]+)/, '$1$1'); }).join(',');
    return strong + '{' + body + '}';
  }).join('\n');

  function addStyle() {
    if (document.getElementById('lab-share-style')) return;
    var st = document.createElement('style');
    st.id = 'lab-share-style';
    st.textContent = css;
    document.head.appendChild(st);
  }

  function openMenu(text, url) {
    var old = document.querySelector('.lab-share-menu');
    if (old) old.remove();
    var full = text + '\n' + url;
    var bg = document.createElement('div');
    bg.className = 'lab-share-menu';
    bg.innerHTML = '<div class="lab-share-box" role="dialog" aria-label="シェア"><p></p>' +
      '<a target="_blank" rel="noopener" data-k="x">X（旧Twitter）でシェア</a>' +
      '<a target="_blank" rel="noopener" data-k="line">LINEで送る</a>' +
      '<button type="button" data-k="copy">リンクをコピー</button>' +
      '<button type="button" class="lab-share-close" data-k="close">閉じる</button></div>';
    bg.querySelector('p').textContent = full;
    bg.querySelector('[data-k=x]').href = 'https://x.com/intent/post?text=' + encodeURIComponent(text) + '&url=' + encodeURIComponent(url);
    bg.querySelector('[data-k=line]').href = 'https://line.me/R/share?text=' + encodeURIComponent(full);
    bg.addEventListener('click', function (e) {
      e.stopPropagation();
      var k = e.target.getAttribute && e.target.getAttribute('data-k');
      if (e.target === bg || k === 'close' || k === 'x' || k === 'line') { setTimeout(function () { bg.remove(); }, 0); }
      if (k === 'copy') {
        var done = function () { e.target.textContent = 'コピーしました'; };
        if (navigator.clipboard && navigator.clipboard.writeText) navigator.clipboard.writeText(full).then(done, done);
        else { var t = document.createElement('textarea'); t.value = full; document.body.appendChild(t); t.select(); try { document.execCommand('copy'); } catch (_) {} t.remove(); done(); }
      }
    });
    document.body.appendChild(bg);
  }

  function share(result) {
    var text = shareText(result), url = gameUrl();
    var touch = window.matchMedia && window.matchMedia('(pointer:coarse)').matches;
    if (touch && navigator.share) {
      navigator.share({ title: gameName() + '｜試作ゲームラボ', text: text, url: url }).catch(function (err) {
        if (err && err.name !== 'AbortError') openMenu(text, url);
      });
    } else {
      openMenu(text, url);
    }
  }

  function stop(e) { e.preventDefault(); e.stopPropagation(); }

  function addMini() {
    var back = document.querySelector('a[href="../"]');
    if (!back || document.querySelector('.lab-share-mini')) return;
    var b = document.createElement('button');
    b.type = 'button';
    b.className = 'lab-share-mini';
    b.textContent = 'シェア';
    b.setAttribute('aria-label', 'このゲームをシェア');
    b.addEventListener('click', function (e) { stop(e); share(lastResult); });
    back.insertAdjacentElement('afterend', b);
  }

  function visible(el) {
    if (!el || !el.getClientRects().length) return false;
    var cs = getComputedStyle(el);
    return cs.visibility !== 'hidden' && parseFloat(cs.opacity) > 0.05;
  }

  // 画面に出ている勝敗の見出し（例：「あなたの勝ち！」）をシェア文に使う
  function findHeadline() {
    var els = document.querySelectorAll('h1,h2,h3,[id$="Title"],[id$="title"],[id$="-title"],[id$="Msg"],[id$="Text"],[id$="Big"],[id*="erdict"],[id="winner"],.title,.big');
    for (var i = 0; i < els.length; i++) {
      var s = clip(els[i].textContent, 40);
      if (s && END_WORDS.test(s) && visible(els[i]) && !els[i].closest('.lab-stamp-pop')) return s;
    }
    return '';
  }

  function gameId() {
    var m = gameUrl().match(/\/lab\/([a-z0-9-]+)\/?$/);
    return m ? m[1] : '';
  }
  function today() {
    var d = new Date(Date.now() + 9 * 3600 * 1000);
    return d.toISOString().slice(0, 10);
  }
  function loadStamps() {
    try { return JSON.parse(localStorage.getItem(STORE) || '{}') || {}; } catch (_) { return {}; }
  }
  function addStamp(id) {
    var all = loadStamps(), s = all[id], isNew = !s;
    s = s || { first: today(), n: 0 };
    s.n = (s.n || 0) + 1;
    s.last = today();
    all[id] = s;
    try { localStorage.setItem(STORE, JSON.stringify(all)); } catch (_) {}
    return { isNew: isNew, n: s.n, total: Object.keys(all).length };
  }

  var lastFinish = 0, lastResult = '';
  function showPop(st) {
    var old = document.querySelector('.lab-stamp-pop');
    if (old) old.remove();
    var pop = document.createElement('div');
    pop.className = 'lab-stamp-pop';
    pop.setAttribute('role', 'status');
    pop.innerHTML = '<span class="lab-stamp-mark">済</span><span class="lab-stamp-txt"><b></b><span></span><br><a href="../#stamps">スタンプカードを見る</a></span>' +
      '<button type="button" class="lab-share-big">📣 シェア</button><button type="button" class="lab-stamp-x" aria-label="閉じる">×</button>';
    pop.querySelector('b').textContent = st.isNew ? 'スタンプゲット！' : 'クリア ' + st.n + '回目';
    pop.querySelector('.lab-stamp-txt span').textContent = 'あつめたスタンプ ' + st.total + '個';
    pop.querySelector('.lab-share-big').addEventListener('click', function (e) { stop(e); share(lastResult); });
    pop.querySelector('.lab-stamp-x').addEventListener('click', function (e) { stop(e); pop.remove(); });
    pop.addEventListener('click', function (e) { e.stopPropagation(); });
    document.body.appendChild(pop);
    setTimeout(function () { if (pop.isConnected) pop.remove(); }, 12000);
  }

  // ゲームの最後に呼ぶ。続けて呼ばれても1回だけ数える
  function finish(text) {
    var now = Date.now();
    if (now - lastFinish < 5000) return;
    lastFinish = now;
    var id = gameId();
    if (!id) return;
    var st = addStamp(id);
    setTimeout(function () {
      lastResult = text || findHeadline();
      addStyle();
      showPop(st);
    }, 700);
  }

  function start() {
    addStyle();
    addMini();
  }

  window.labShare = {
    share: function (text) { share(text || lastResult || ''); },
    setResult: function (text) { custom = text || ''; },
    finish: finish,
    stamps: loadStamps
  };
  if (document.readyState === 'loading') document.addEventListener('DOMContentLoaded', start);
  else start();
})();
