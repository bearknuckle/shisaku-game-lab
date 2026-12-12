/* 試作ゲームラボ: シェアボタン（各ゲームの </head> の前で <script src="../share.js" defer></script> として読む）
   - 「試作ゲームラボに戻る」リンクの横に小さな「シェア」ボタンを置く
   - 結果画面（#resultView など）が表示されたら、その中に「結果をシェア」ボタンを足す
   - スマホは端末の共有メニュー、PCは X / LINE / リンクをコピー を出す
   - ゲーム側で window.labShare.setResult('○○で優勝！') を呼ぶと、その文をシェア文に使う */
(function () {
  if (window.labShare) return;
  var BASE = 'https://kuma-music.onrender.com/lab/';
  var TAG = '#試作ゲームラボ';
  var RESULT_SEL = ['#resultView', '#resultPanel', '#result', '#endModal', '#endOv', '#end', '#final',
    '#over', '#result-overlay', '#phase-result', '#tour-final-panel', '#ovResult'];
  // 最終結果らしい画面だけに出す（ラウンドごとの途中結果には出さない）
  var END_WORDS = /勝ち|勝利|優勝|負け|引き分け|ゲーム終了|試合終了|ライブ終了|ゲームセット|最終結果|最終順位|けっか/;
  var MID_WORDS = /次の(ラウンド|月|期|区間|試合|回|巡|ホール|日)|次へ|つぎへ|続ける|つづける/;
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
    '.lab-share-wrap': RESET + 'display:flex;justify-content:center;width:100%;flex:0 0 100%;margin:14px 0 4px;padding:0;border:0;background:transparent',
    '.lab-share-big': RESET + 'display:inline-block;width:auto;height:auto;margin:0;padding:10px 22px;border-radius:999px;border:0;background:#f08a24;color:#fff;font-family:inherit;font-size:15px;font-weight:700;line-height:1.4;cursor:pointer;box-shadow:0 2px 0 rgba(0,0,0,.25);opacity:1;white-space:nowrap',
    '.lab-share-menu': RESET + 'position:fixed;inset:0;z-index:2147483000;display:flex;align-items:flex-end;justify-content:center;margin:0;padding:0;background:rgba(0,0,0,.45)',
    '.lab-share-box': RESET + 'display:block;width:min(420px,100%);margin:0 12px 16px;padding:14px;border-radius:16px;background:#fff;color:#222;font-family:system-ui,sans-serif;box-shadow:0 8px 30px rgba(0,0,0,.35)',
    '.lab-share-box p': RESET + 'display:block;margin:0 0 10px;font-size:13px;line-height:1.5;color:#444;word-break:break-all;white-space:pre-wrap',
    '.lab-share-box a, .lab-share-box button': RESET + 'display:block;width:100%;height:auto;margin:6px 0 0;padding:11px;border-radius:10px;border:1px solid #ddd;background:#f6f6f6;color:#222;font-family:system-ui,sans-serif;font-size:15px;font-weight:700;line-height:1.4;text-align:center;text-decoration:none;cursor:pointer;opacity:1;box-shadow:none',
    '.lab-share-box .lab-share-close': 'background:transparent;border:0;color:#666;font-weight:400'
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
    b.addEventListener('click', function (e) { stop(e); share(''); });
    back.insertAdjacentElement('afterend', b);
  }

  function visible(el) {
    if (!el || !el.getClientRects().length) return false;
    var cs = getComputedStyle(el);
    return cs.visibility !== 'hidden' && parseFloat(cs.opacity) > 0.05;
  }

  function headline(el) {
    var h = el.querySelector('h1,h2,h3,[id$="Title"],[id$="title"],[id$="-title"],[id$="Msg"],[id$="Text"],[id$="Big"],.title');
    return clip(h ? h.textContent : '', 40);
  }

  var initial = [];
  function scan() {
    for (var i = 0; i < RESULT_SEL.length; i++) {
      var el = document.querySelector(RESULT_SEL[i]);
      if (!el || initial.indexOf(el) >= 0) continue;
      var on = visible(el);
      var btn = el.querySelector('.lab-share-wrap');
      if (!on) continue;
      var txt = el.textContent || '';
      if (btn || !END_WORDS.test(txt) || MID_WORDS.test(txt)) continue;
      var wrap = document.createElement('div');
      wrap.className = 'lab-share-wrap';
      var b = document.createElement('button');
      b.type = 'button';
      b.className = 'lab-share-big';
      b.textContent = '📣 結果をシェア';
      b.addEventListener('click', (function (box) { return function (e) { stop(e); share(headline(box)); }; })(el));
      wrap.appendChild(b);
      var close = el.querySelector('.modal-box,.box,.panel,.card,.inner,.sheet,.dialog');
      (close && visible(close) ? close : el).appendChild(wrap);
    }
  }

  function start() {
    addStyle();
    addMini();
    // 最初から見えている要素は結果画面ではないとみなす（ゲーム中の表示欄にボタンを出さない）
    RESULT_SEL.forEach(function (s) { var el = document.querySelector(s); if (el && visible(el)) initial.push(el); });
    setInterval(scan, 800);
  }

  window.labShare = {
    share: function (text) { share(text || ''); },
    setResult: function (text) { custom = text || ''; }
  };
  if (document.readyState === 'loading') document.addEventListener('DOMContentLoaded', start);
  else start();
})();
