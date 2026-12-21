/* 試作ゲームラボ: シェアボタンとスタンプラリー（各ゲームの </head> の前で <script src="../share.js" defer></script> として読む）
   - 「試作ゲームラボに戻る」リンクの横に小さな「シェア」ボタンを置く
   - ゲームの最後に window.labShare.finish() を呼ぶと、そのゲームのスタンプを押し（この端末のブラウザに保存）、
     「スタンプゲット！」と「結果をシェア」の札を出す。途中のラウンドでは呼ばないこと
   - スマホは端末の共有メニュー、PCは X / LINE / リンクをコピー を出す
   - window.labShare.setResult('○○で優勝！') を呼ぶと、その文をシェア文に使う
   - スタンプは localStorage の "labStamps"（{ゲームID: {first:'YYYY-MM-DD', last:'YYYY-MM-DD', n:回数}}）。ホームのスタンプカードが読む
   - シェアメニューの「QRコードを表示」で、そのゲームのアドレスのQRコードを出す（目の前の人に読み取ってもらう用） */
(function () {
  if (window.labShare) return;
  var BASE = 'https://kuma-music.onrender.com/lab/';
  var TAG = '#試作ゲームラボ';
  // 結果の見出しを探すときの言葉
  var END_WORDS = /勝ち|勝利|優勝|負け|引き分け|ひきわけ|かち|まけ|クリア|閉店|ゲーム終了|試合終了|ライブ終了|ゲームセット|おわり|終了/;
  var STORE = 'labStamps';
  var custom = '';

  // ---- QRコード（バイトモード・誤り訂正M・バージョン1〜10。外部サービスを使わずに作る）----
  var QR = (function () {
    var ECC = [0, 10, 16, 26, 18, 24, 16, 18, 22, 22, 26];
    var BLK = [0, 1, 1, 1, 2, 2, 4, 4, 4, 5, 5];
    function rawModules(v) {
      var r = (16 * v + 128) * v + 64;
      if (v >= 2) { var n = Math.floor(v / 7) + 2; r -= (25 * n - 10) * n - 55; if (v >= 7) r -= 36; }
      return r;
    }
    function dataCw(v) { return Math.floor(rawModules(v) / 8) - ECC[v] * BLK[v]; }
    function gmul(x, y) { var z = 0; for (var i = 7; i >= 0; i--) { z = (z << 1) ^ ((z >>> 7) * 0x11D); z ^= ((y >>> i) & 1) * x; } return z & 255; }
    function rsDiv(deg) {
      var r = []; for (var i = 0; i < deg - 1; i++) r.push(0); r.push(1);
      var root = 1;
      for (var i = 0; i < deg; i++) {
        for (var j = 0; j < r.length; j++) { r[j] = gmul(r[j], root); if (j + 1 < r.length) r[j] ^= r[j + 1]; }
        root = gmul(root, 2);
      }
      return r;
    }
    function rsRem(data, div) {
      var r = div.map(function () { return 0; });
      data.forEach(function (b) {
        var f = b ^ r.shift(); r.push(0);
        div.forEach(function (c, i) { r[i] ^= gmul(c, f); });
      });
      return r;
    }
    function utf8(s) { var u = unescape(encodeURIComponent(s)), a = []; for (var i = 0; i < u.length; i++) a.push(u.charCodeAt(i)); return a; }
    function make(text) {
      var bytes = utf8(text), v;
      for (v = 1; v <= 10; v++) if (4 + (v < 10 ? 8 : 16) + bytes.length * 8 <= dataCw(v) * 8) break;
      if (v > 10) return null;
      var bits = [];
      function put(val, len) { for (var i = len - 1; i >= 0; i--) bits.push((val >>> i) & 1); }
      put(4, 4); put(bytes.length, v < 10 ? 8 : 16); bytes.forEach(function (b) { put(b, 8); });
      var cap = dataCw(v) * 8;
      put(0, Math.min(4, cap - bits.length)); put(0, (8 - bits.length % 8) % 8);
      for (var pad = 0xEC; bits.length < cap; pad ^= 0xEC ^ 0x11) put(pad, 8);
      var data = []; for (var i = 0; i < bits.length; i += 8) { var b = 0; for (var j = 0; j < 8; j++) b = (b << 1) | bits[i + j]; data.push(b); }
      // ブロックに分けて誤り訂正を付け、交互に並べる
      var nb = BLK[v], ecl = ECC[v], raw = Math.floor(rawModules(v) / 8), nShort = nb - raw % nb, shortLen = Math.floor(raw / nb);
      var div = rsDiv(ecl), blocks = [], k = 0;
      for (var i = 0; i < nb; i++) {
        var d = data.slice(k, k + shortLen - ecl + (i < nShort ? 0 : 1)); k += d.length;
        var e = rsRem(d, div); if (i < nShort) d.push(0); blocks.push(d.concat(e));
      }
      var cw = [];
      for (var i = 0; i < blocks[0].length; i++) blocks.forEach(function (bl, j) { if (i !== shortLen - ecl || j >= nShort) cw.push(bl[i]); });
      // 盤面
      var size = v * 4 + 17, m = [], fn = [];
      for (var y = 0; y < size; y++) { m.push([]); fn.push([]); for (var x = 0; x < size; x++) { m[y].push(false); fn[y].push(false); } }
      function set(x, y, d) { m[y][x] = d; fn[y][x] = true; }
      for (var i = 0; i < size; i++) { set(6, i, i % 2 === 0); set(i, 6, i % 2 === 0); }
      function finder(cx, cy) {
        for (var dy = -4; dy <= 4; dy++) for (var dx = -4; dx <= 4; dx++) {
          var d = Math.max(Math.abs(dx), Math.abs(dy)), x = cx + dx, y = cy + dy;
          if (x >= 0 && x < size && y >= 0 && y < size) set(x, y, d !== 2 && d !== 4);
        }
      }
      finder(3, 3); finder(size - 4, 3); finder(3, size - 4);
      var al = [];
      if (v > 1) { var n = Math.floor(v / 7) + 2, step = Math.floor((v * 8 + n * 3 + 5) / (n * 4 - 4)) * 2; for (var i = 0, p = size - 7; i < n - 1; i++, p -= step) al.unshift(p); al.unshift(6); }
      al.forEach(function (ay, i) { al.forEach(function (ax, j) {
        if ((i === 0 && j === 0) || (i === 0 && j === al.length - 1) || (i === al.length - 1 && j === 0)) return;
        for (var dy = -2; dy <= 2; dy++) for (var dx = -2; dx <= 2; dx++) set(ax + dx, ay + dy, Math.max(Math.abs(dx), Math.abs(dy)) !== 1);
      }); });
      function format(mask) {
        var d = (0 << 3) | mask, r = d; // 誤り訂正M = 00
        for (var i = 0; i < 10; i++) r = (r << 1) ^ ((r >>> 9) * 0x537);
        var b = ((d << 10) | r) ^ 0x5412;
        for (var i = 0; i <= 5; i++) set(8, i, ((b >>> i) & 1) === 1);
        set(8, 7, ((b >>> 6) & 1) === 1); set(8, 8, ((b >>> 7) & 1) === 1); set(7, 8, ((b >>> 8) & 1) === 1);
        for (var i = 9; i < 15; i++) set(14 - i, 8, ((b >>> i) & 1) === 1);
        for (var i = 0; i < 8; i++) set(size - 1 - i, 8, ((b >>> i) & 1) === 1);
        for (var i = 8; i < 15; i++) set(8, size - 15 + i, ((b >>> i) & 1) === 1);
        set(8, size - 8, true);
      }
      format(0);
      if (v >= 7) {
        var r = v; for (var i = 0; i < 12; i++) r = (r << 1) ^ ((r >>> 11) * 0x1F25);
        var b = (v << 12) | r;
        for (var i = 0; i < 18; i++) { var bit = ((b >>> i) & 1) === 1, a = size - 11 + i % 3, c = Math.floor(i / 3); set(a, c, bit); set(c, a, bit); }
      }
      // データを置く
      var idx = 0;
      for (var right = size - 1; right >= 1; right -= 2) {
        if (right === 6) right = 5;
        for (var vert = 0; vert < size; vert++) for (var j = 0; j < 2; j++) {
          var x = right - j, up = ((right + 1) & 2) === 0, y = up ? size - 1 - vert : vert;
          if (!fn[y][x] && idx < cw.length * 8) { m[y][x] = ((cw[idx >>> 3] >>> (7 - (idx & 7))) & 1) === 1; idx++; }
        }
      }
      function applyMask(mask) {
        for (var y = 0; y < size; y++) for (var x = 0; x < size; x++) {
          if (fn[y][x]) continue;
          var inv = [(x + y) % 2 === 0, y % 2 === 0, x % 3 === 0, (x + y) % 3 === 0, (Math.floor(x / 3) + Math.floor(y / 2)) % 2 === 0,
            x * y % 2 + x * y % 3 === 0, (x * y % 2 + x * y % 3) % 2 === 0, ((x + y) % 2 + x * y % 3) % 2 === 0][mask];
          if (inv) m[y][x] = !m[y][x];
        }
      }
      function penalty() {
        var p = 0, dark = 0;
        function runs(get) {
          for (var a = 0; a < size; a++) {
            var run = 1, line = [];
            for (var b = 0; b < size; b++) line.push(get(a, b));
            for (var b = 1; b <= size; b++) {
              if (b < size && line[b] === line[b - 1]) run++;
              else { if (run >= 5) p += run - 2; run = 1; }
            }
            var s = '0000' + line.map(function (d) { return d ? 1 : 0; }).join('') + '0000';
            var re = /(?=(10111010000|00001011101))/g; while (re.exec(s)) { p += 40; re.lastIndex++; }
          }
        }
        runs(function (a, b) { return m[a][b]; }); runs(function (a, b) { return m[b][a]; });
        for (var y = 0; y < size - 1; y++) for (var x = 0; x < size - 1; x++) { var c = m[y][x]; if (c === m[y][x + 1] && c === m[y + 1][x] && c === m[y + 1][x + 1]) p += 3; }
        for (var y = 0; y < size; y++) for (var x = 0; x < size; x++) if (m[y][x]) dark++;
        p += Math.max(0, Math.ceil(Math.abs(dark * 20 - size * size * 10) / (size * size)) - 1) * 10;
        return p;
      }
      var best = 0, bestP = Infinity;
      for (var mk = 0; mk < 8; mk++) { applyMask(mk); format(mk); var pp = penalty(); if (pp < bestP) { bestP = pp; best = mk; } applyMask(mk); }
      applyMask(best); format(best);
      return m;
    }
    return { make: make };
  })();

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
    '.lab-share-box canvas': RESET + 'display:block;width:240px;height:240px;margin:4px auto 10px;padding:0;border:0;background:#fff;image-rendering:pixelated',
    '.lab-share-box .lab-share-qrname': 'text-align:center;font-weight:700;color:#222;font-size:15px;margin-bottom:2px',
    '.lab-share-box .lab-share-qrurl': 'text-align:center;font-size:12px;color:#666',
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

  function drawQr(url) {
    var m = QR.make(url);
    var cv = document.createElement('canvas');
    if (!m) return cv;
    var quiet = 4, n = m.length + quiet * 2, scale = Math.max(4, Math.ceil(480 / n));
    cv.width = cv.height = n * scale;
    var g = cv.getContext('2d');
    g.fillStyle = '#fff'; g.fillRect(0, 0, cv.width, cv.height);
    g.fillStyle = '#000';
    for (var y = 0; y < m.length; y++) for (var x = 0; x < m.length; x++) if (m[y][x]) g.fillRect((x + quiet) * scale, (y + quiet) * scale, scale, scale);
    return cv;
  }

  function openMenu(text, url) {
    var old = document.querySelector('.lab-share-menu');
    if (old) old.remove();
    var full = text + '\n' + url;
    var bg = document.createElement('div');
    bg.className = 'lab-share-menu';
    var box = document.createElement('div');
    box.className = 'lab-share-box';
    box.setAttribute('role', 'dialog');
    box.setAttribute('aria-label', 'シェア');
    bg.appendChild(box);

    function showMain() {
      box.innerHTML = '<p></p>' +
        (navigator.share ? '<button type="button" data-k="native">アプリを選んでシェア</button>' : '') +
        '<a target="_blank" rel="noopener" data-k="x">X（旧Twitter）でシェア</a>' +
        '<a target="_blank" rel="noopener" data-k="line">LINEで送る</a>' +
        '<button type="button" data-k="qr">QRコードを表示</button>' +
        '<button type="button" data-k="copy">リンクをコピー</button>' +
        '<button type="button" class="lab-share-close" data-k="close">閉じる</button>';
      box.querySelector('p').textContent = full;
      box.querySelector('[data-k=x]').href = 'https://x.com/intent/post?text=' + encodeURIComponent(text) + '&url=' + encodeURIComponent(url);
      box.querySelector('[data-k=line]').href = 'https://line.me/R/share?text=' + encodeURIComponent(full);
    }

    function showQr() {
      box.innerHTML = '<p class="lab-share-qrname"></p><p class="lab-share-qrurl"></p>' +
        '<a data-k="save">画像を保存</a>' +
        '<button type="button" data-k="back">もどる</button>' +
        '<button type="button" class="lab-share-close" data-k="close">閉じる</button>';
      box.querySelector('.lab-share-qrname').textContent = gameName() + '｜試作ゲームラボ';
      box.querySelector('.lab-share-qrurl').textContent = 'スマホのカメラで読み取ってね\n' + url;
      var cv = drawQr(url);
      cv.setAttribute('aria-label', url + ' のQRコード');
      box.insertBefore(cv, box.querySelector('.lab-share-qrurl'));
      var save = box.querySelector('[data-k=save]');
      try {
        save.href = cv.toDataURL('image/png');
        save.download = 'qr-' + (url.replace(/\/+$/, '').split('/').pop() || 'lab') + '.png';
      } catch (_) { save.remove(); }
    }

    bg.addEventListener('click', function (e) {
      e.stopPropagation();
      var k = e.target.getAttribute && e.target.getAttribute('data-k');
      if (e.target === bg || k === 'close' || k === 'x' || k === 'line') { setTimeout(function () { bg.remove(); }, 0); }
      if (k === 'qr') showQr();
      if (k === 'back') showMain();
      if (k === 'native') {
        navigator.share({ title: gameName() + '｜試作ゲームラボ', text: text, url: url }).then(function () { bg.remove(); }, function () {});
      }
      if (k === 'copy') {
        var done = function () { e.target.textContent = 'コピーしました'; };
        if (navigator.clipboard && navigator.clipboard.writeText) navigator.clipboard.writeText(full).then(done, done);
        else { var t = document.createElement('textarea'); t.value = full; document.body.appendChild(t); t.select(); try { document.execCommand('copy'); } catch (_) {} t.remove(); done(); }
      }
    });
    showMain();
    document.body.appendChild(bg);
  }

  function share(result) {
    // スマホでもメニューを出す（QRコードを選べるように）。端末の共有は「アプリを選んでシェア」から
    openMenu(shareText(result), gameUrl());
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
    // 案内の外を押したら消す（再プレイ後に上部へ残らないように）
    function onOutside(e) { if (!pop.contains(e.target)) dismiss(); }
    function dismiss() {
      document.removeEventListener('pointerdown', onOutside, true);
      if (pop.isConnected) pop.remove();
    }
    document.addEventListener('pointerdown', onOutside, true);
    setTimeout(dismiss, 8000);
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
