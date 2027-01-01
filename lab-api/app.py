"""試作ゲームラボの「遊んだ回数」カウンター。

POST /api/plays/<game_id>  回数を1増やす
GET  /api/plays            全ゲームの回数を返す
POST /api/intro-votes/<game_id>?mechanic=<仕組み名>  入門投票を1票増やす
GET  /api/intro-votes      入門投票の票数を返す
GET/POST /api/setori-rank  セトリ職人 KUMA MUSIC版「今日の公演」のランキング
POST /api/kuma-questions    「教えてくま店長！」の質問を匿名で集計（質問文・タブ・回答可否・日付・チップ/自由入力のみ）
GET  /api/kuma-questions    質問集計の読み出し（日別・コンテンツ別・上位のみ）
GET  /api/kuma-subs        KUMA MUSIC（トピックチャンネル）のサブスク曲の動画ID・再生リストIDを返す（ジュークボックス用）

REDIS_URL があれば Render Key Value に保存、なければプロセス内メモリ。
無料の Key Value はメモリ保存なので、再起動で回数が0に戻る（ラボでは「最近の人気」として表示）。
"""
import json
import os
import re
import string
import threading
import time
import urllib.request
import xml.etree.ElementTree as ET

from flask import Flask, abort, jsonify, make_response, request

app = Flask(__name__)

LAB_ORIGINS = {o.strip() for o in os.getenv(
    "LAB_ORIGINS", "https://game-lab-oj9t.onrender.com").split(",") if o.strip()}
# 2026-12 から公開アドレスは KUMA MUSIC 公式サイトの中（/lab/）。新しいアドレスからの記録も常に許可
LAB_ORIGINS |= {"https://kuma-music.onrender.com", "https://game-lab-oj9t.onrender.com"}
ID_CHARS = set(string.ascii_lowercase + string.digits + "-")
HASH_KEY = "lab:plays"
MAX_GAMES = 200

_plays = {}
_lock = threading.Lock()
_redis = None


def store():
    global _redis
    url = os.getenv("REDIS_URL", "").strip()
    if not url:
        return None
    if _redis is None:
        import redis
        _redis = redis.Redis.from_url(url, socket_timeout=2, socket_connect_timeout=2, decode_responses=True)
    return _redis


def valid_id(game_id):
    return 0 < len(game_id) <= 40 and set(game_id) <= ID_CHARS


@app.after_request
def headers(response):
    origin = request.headers.get("Origin", "")
    if origin in LAB_ORIGINS:
        response.headers["Access-Control-Allow-Origin"] = origin
        response.headers["Vary"] = "Origin"
    response.headers["Cache-Control"] = "no-store"
    response.headers["X-Content-Type-Options"] = "nosniff"
    return response


@app.get("/api/plays")
def get_plays():
    try:
        s = store()
        if s is not None:
            counts = {k: int(v) for k, v in s.hgetall(HASH_KEY).items()}
        else:
            with _lock:
                counts = dict(_plays)
    except Exception:
        app.logger.exception("read failed")
        return jsonify({"plays": {}, "ok": False})
    return jsonify({"plays": counts, "ok": True})


@app.post("/api/plays/<game_id>")
def add_play(game_id):
    if not valid_id(game_id):
        abort(400)
    try:
        s = store()
        if s is not None:
            if s.hexists(HASH_KEY, game_id) or s.hlen(HASH_KEY) < MAX_GAMES:
                s.hincrby(HASH_KEY, game_id, 1)
        else:
            with _lock:
                if game_id in _plays or len(_plays) < MAX_GAMES:
                    _plays[game_id] = _plays.get(game_id, 0) + 1
    except Exception:
        app.logger.exception("write failed")
    return make_response("", 204)


# ===== メカニクス入門投票 =====
VOTE_HASH_KEY = "lab:intro-votes"
MAX_VOTE_FIELDS = 2000
_votes = {}
MECHANIC_RE = re.compile(r"^[^\s|<>\"\'&\x00-\x1f\x7f]{1,30}$")


def valid_mechanic(mechanic):
    return bool(MECHANIC_RE.match(mechanic or ""))


@app.get("/api/intro-votes")
def get_intro_votes():
    try:
        s = store()
        if s is not None:
            raw = s.hgetall(VOTE_HASH_KEY)
        else:
            with _lock:
                raw = dict(_votes)
    except Exception:
        app.logger.exception("votes read failed")
        return jsonify({"votes": {}, "ok": False})
    votes = {}
    for field, v in raw.items():
        mechanic, sep, game_id = field.partition("|")
        if not sep or not mechanic or not game_id:
            continue
        try:
            votes.setdefault(mechanic, {})[game_id] = int(v)
        except Exception:
            continue
    return jsonify({"votes": votes, "ok": True})


@app.post("/api/intro-votes/<game_id>")
def add_intro_vote(game_id):
    mechanic = request.args.get("mechanic", "")
    if not valid_id(game_id) or not valid_mechanic(mechanic):
        abort(400)
    field = mechanic + "|" + game_id
    try:
        s = store()
        if s is not None:
            if s.hexists(VOTE_HASH_KEY, field) or s.hlen(VOTE_HASH_KEY) < MAX_VOTE_FIELDS:
                s.hincrby(VOTE_HASH_KEY, field, 1)
        else:
            with _lock:
                if field in _votes or len(_votes) < MAX_VOTE_FIELDS:
                    _votes[field] = _votes.get(field, 0) + 1
    except Exception:
        app.logger.exception("votes write failed")
    return make_response("", 204)


# ===== KUMA MUSIC ジュークボックス用 =====
KUMA_TOPIC_CHANNEL = os.getenv("KUMA_TOPIC_CHANNEL", "UCRlaIisipjF9qL1zYkMMCug")
KUMA_CACHE_SEC = 6 * 60 * 60
_kuma_cache = {"at": 0, "data": None}
_kuma_lock = threading.Lock()
VIDEO_ID = re.compile(r'"videoId":"([A-Za-z0-9_-]{11})"')
PLAYLIST_ID = re.compile(r'"playlistId":"((?:OLAK5uy_|PL|UU)[A-Za-z0-9_-]{10,60})"')


def _get(url):
    req = urllib.request.Request(url, headers={
        "User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/124.0 Safari/537.36",
        "Accept-Language": "ja,en;q=0.8",
        "Cookie": "CONSENT=YES+1; SOCS=CAI",
    })
    with urllib.request.urlopen(req, timeout=10) as r:
        return r.read().decode("utf-8", "replace")


def _uniq(items):
    seen, out = set(), []
    for x in items:
        if x not in seen:
            seen.add(x)
            out.append(x)
    return out


YT_API = "https://www.googleapis.com/youtube/v3/"


def yt_key():
    return os.getenv("YOUTUBE_API_KEY", "").strip()


def yt_api(path, **params):
    """YouTube Data API v3（公式）。キーは環境変数 YOUTUBE_API_KEY"""
    import urllib.parse
    params["key"] = yt_key()
    with urllib.request.urlopen(YT_API + path + "?" + urllib.parse.urlencode(params), timeout=10) as r:
        return json.loads(r.read().decode("utf-8"))


def yt_playlist_items(playlist_id, limit=500):
    out, token = [], ""
    while len(out) < limit:
        d = yt_api("playlistItems", part="snippet", playlistId=playlist_id, maxResults=50, pageToken=token)
        for it in d.get("items", []):
            sn = it.get("snippet", {})
            vid = (sn.get("resourceId") or {}).get("videoId")
            if vid and sn.get("title") not in ("Private video", "Deleted video"):
                out.append({"id": vid, "title": sn.get("title", "")})
        token = d.get("nextPageToken")
        if not token:
            break
    return out


def fetch_kuma_subs_api(channel, scraped_playlists):
    """APIで、トピックチャンネルのアルバム・シングルを全部集めて、その中の曲を返す"""
    playlists, errors = list(scraped_playlists), []
    # チャンネルの再生リスト
    try:
        token = ""
        for _ in range(10):
            d = yt_api("playlists", part="id", channelId=channel, maxResults=50, pageToken=token)
            playlists += [it["id"] for it in d.get("items", [])]
            token = d.get("nextPageToken")
            if not token:
                break
    except Exception as ex:
        errors.append("api-playlists:" + type(ex).__name__)
    # 検索（アルバム・シングルの再生リスト）
    try:
        token = ""
        for _ in range(4):
            d = yt_api("search", part="id", channelId=channel, type="playlist", maxResults=50, pageToken=token)
            playlists += [it["id"].get("playlistId") for it in d.get("items", []) if it.get("id", {}).get("playlistId")]
            token = d.get("nextPageToken")
            if not token:
                break
    except Exception as ex:
        errors.append("api-search:" + type(ex).__name__)
    # アップロード一覧
    uploads = []
    try:
        uploads = yt_playlist_items("UU" + channel[2:])
    except Exception as ex:
        errors.append("api-uploads:" + type(ex).__name__)
    playlists = [p for p in _uniq(playlists) if p and not p.startswith("UU")][:100]
    videos, seen = [], set()
    for v in uploads:
        if v["id"] not in seen:
            seen.add(v["id"]); videos.append(v)
    for pl in playlists:
        try:
            for v in yt_playlist_items(pl, 100):
                if v["id"] not in seen:
                    seen.add(v["id"]); videos.append(v)
        except Exception as ex:
            errors.append("api-items:" + type(ex).__name__)
    return {"videos": videos, "playlists": playlists, "errors": errors, "api": True}


def fetch_kuma_subs(channel=None):
    channel = channel or KUMA_TOPIC_CHANNEL
    videos, titles, playlists, errors = [], {}, [], []
    # 1. RSS（新しい15曲まで。曲名つき）
    try:
        root = ET.fromstring(_get("https://www.youtube.com/feeds/videos.xml?channel_id=" + channel))
        ns = {"a": "http://www.w3.org/2005/Atom", "yt": "http://www.youtube.com/xml/schemas/2015"}
        for e in root.findall("a:entry", ns):
            vid = e.findtext("yt:videoId", default="", namespaces=ns)
            if vid:
                videos.append(vid)
                titles[vid] = e.findtext("a:title", default="", namespaces=ns)
    except Exception as ex:
        errors.append("rss:" + type(ex).__name__)
    # 2. チャンネルページ（リリース一覧・動画一覧）から再生リストIDと動画IDを拾う
    for tab in ("releases", ""):
        try:
            html = _get("https://www.youtube.com/channel/%s/%s" % (channel, tab))
            m = re.search(r"ytInitialData\s*=\s*(\{.*?\});\s*</script>", html, re.S)
            text = m.group(1) if m else html
            # アルバム・シングル（OLAK…）はリリース一覧とホームの両方から集める。動画IDはリリース一覧からだけ
            playlists += [p for p in PLAYLIST_ID.findall(text) if p.startswith("OLAK5uy_") or tab == "releases"]
            if tab == "releases":
                videos += VIDEO_ID.findall(text)
        except Exception as ex:
            errors.append(tab + ":" + type(ex).__name__)
    playlists = [p for p in _uniq(playlists) if p != "UU" + channel[2:]][:60]
    videos = _uniq(videos)[:300]
    if yt_key():
        try:
            d = fetch_kuma_subs_api(channel, playlists)
            if d["videos"]:
                d["errors"] = errors + d["errors"]
                return d
            errors += d["errors"]
        except Exception as ex:
            errors.append("api:" + type(ex).__name__)
    return {"videos": [{"id": v, "title": titles.get(v, "")} for v in videos],
            "playlists": playlists, "errors": errors}


@app.get("/api/kuma-subs")
def kuma_subs():
    with _kuma_lock:
        fresh = _kuma_cache["data"] is not None and time.time() - _kuma_cache["at"] < KUMA_CACHE_SEC
        if not fresh or (request.args.get("refresh") == "1" and time.time() - _kuma_cache["at"] > 60):
            data = fetch_kuma_subs()
            if data["videos"] or data["playlists"] or _kuma_cache["data"] is None:
                _kuma_cache.update(at=time.time(), data=data)
        data = _kuma_cache["data"]
    return jsonify(data)


KUMA_FPAG_CHANNEL = os.getenv("KUMA_FPAG_CHANNEL", "UCFvOwDfHVEBwu-GTv81da1g")
_fpag_cache = {"at": 0, "data": None}
PL_WITH_TITLE = re.compile(r'"playlistId":"((?:PL|OLAK5uy_)[A-Za-z0-9_-]{10,60})".{0,800}?"title":\{(?:"simpleText":"([^"]+)"|"runs":\[\{"text":"([^"]+)")', re.S)


@app.get("/api/kuma-playlists")
def kuma_playlists():
    """F-Pagチャンネルの再生リスト（ID・名前）。ジュークボックスで曲だけのリストを使うため"""
    with _kuma_lock:
        if _fpag_cache["data"] is None or time.time() - _fpag_cache["at"] > KUMA_CACHE_SEC:
            found, errors = {}, []
            try:
                html = _get("https://www.youtube.com/channel/%s/playlists" % KUMA_FPAG_CHANNEL)
                for pid, t1, t2 in PL_WITH_TITLE.findall(html):
                    found.setdefault(pid, t1 or t2)
            except Exception as ex:
                errors.append(type(ex).__name__)
            _fpag_cache.update(at=time.time(), data={
                "playlists": [{"id": k, "title": v} for k, v in found.items()][:50], "errors": errors})
        data = _fpag_cache["data"]
    return jsonify(data)


_info_cache = {}
ONE_VIDEO = re.compile(r"^[A-Za-z0-9_-]{11}$")
ISO_DUR = re.compile(r"P(?:(\d+)D)?T?(?:(\d+)H)?(?:(\d+)M)?(?:(\d+)S)?")


def iso_seconds(text):
    m = ISO_DUR.fullmatch(text or "")
    if not m:
        return None
    d, h, mi, se = (int(x or 0) for x in m.groups())
    return ((d * 24 + h) * 60 + mi) * 60 + se


@app.get("/api/yt-info")
def yt_info():
    """動画の長さ（秒）・ジャンル（categoryId）・ライブかどうか。APIキーがあるときだけ"""
    ids = [i for i in request.args.get("ids", "").split(",") if ONE_VIDEO.match(i)][:50]
    if not yt_key():
        return jsonify({"info": {}, "api": False})
    todo = [i for i in ids if i not in _info_cache]
    if todo:
        try:
            d = yt_api("videos", part="contentDetails,snippet", id=",".join(todo), maxResults=50)
            for it in d.get("items", []):
                sn = it.get("snippet", {})
                if len(_info_cache) < 5000:
                    _info_cache[it["id"]] = {"sec": iso_seconds(it.get("contentDetails", {}).get("duration")),
                                             "cat": sn.get("categoryId", ""), "title": sn.get("title", ""),
                                             "live": sn.get("liveBroadcastContent", "none")}
        except Exception:
            app.logger.exception("yt-info failed")
    return jsonify({"info": {i: _info_cache[i] for i in ids if i in _info_cache}, "api": True})


# ===== セトリ職人 KUMA MUSIC版：今日の公演ランキング =====
# 1日ごとに、端末（client）ごとのベスト点だけを残す。3日で自動的に消える
import datetime
import unicodedata

RANK_TTL = 3 * 24 * 60 * 60
RANK_MAX_ENTRIES = 3000
RANK_POST_PER_IP = 40
_rank = {}
_rank_ip = {}
JST = datetime.timezone(datetime.timedelta(hours=9))


def _rank_dates():
    today = datetime.datetime.now(JST).date()
    return {today.isoformat(), (today - datetime.timedelta(days=1)).isoformat()}


def _clean(text, limit):
    text = unicodedata.normalize("NFKC", str(text or ""))
    text = "".join(ch for ch in text if unicodedata.category(ch)[0] not in "C")
    return text.strip()[:limit]


def _rank_entries(date):
    s = store()
    if s is not None:
        raw = s.hgetall("setori:rank:" + date)
    else:
        with _lock:
            raw = dict(_rank.get(date, {}))
    out = []
    for cid, v in raw.items():
        try:
            e = json.loads(v)
            out.append({"cid": cid, "name": e["name"], "score": int(e["score"]), "title": e.get("title", ""), "at": e.get("at", 0)})
        except Exception:
            continue
    out.sort(key=lambda e: (-e["score"], e["at"]))
    return out


@app.get("/api/setori-rank")
def setori_rank_get():
    date = request.args.get("date", "")
    cid = request.args.get("cid", "")
    if date not in _rank_dates():
        return jsonify({"ok": False, "top": [], "count": 0})
    try:
        entries = _rank_entries(date)
    except Exception:
        app.logger.exception("rank read failed")
        return jsonify({"ok": False, "top": [], "count": 0})
    mine = None
    for i, e in enumerate(entries):
        if cid and e["cid"] == cid:
            mine = {"rank": i + 1, "score": e["score"]}
            break
    top = [{"name": e["name"], "score": e["score"], "title": e["title"]} for e in entries[:20]]
    return jsonify({"ok": True, "top": top, "count": len(entries), "mine": mine})


@app.post("/api/setori-rank")
def setori_rank_post():
    if request.headers.get("Origin", "") not in LAB_ORIGINS:
        abort(403)
    try:
        body = json.loads(request.get_data(as_text=True) or "{}")
    except Exception:
        abort(400)
    date = str(body.get("date", ""))
    cid = str(body.get("cid", ""))
    try:
        score = int(body.get("score"))
    except Exception:
        abort(400)
    if date not in _rank_dates() or not re.fullmatch(r"[A-Za-z0-9]{8,32}", cid) or not -50 <= score <= 300:
        abort(400)
    name = _clean(body.get("name"), 12) or "名無しの職人"
    title = _clean(body.get("title"), 24)
    ip = (request.headers.get("X-Forwarded-For", "") or request.remote_addr or "").split(",")[0].strip()
    key = "setori:rank:" + date
    entry = json.dumps({"name": name, "score": score, "title": title, "at": time.time()}, ensure_ascii=False)
    try:
        s = store()
        if s is not None:
            ipkey = "setori:rankip:" + date + ":" + ip
            n = s.incr(ipkey)
            s.expire(ipkey, RANK_TTL)
            if n > RANK_POST_PER_IP:
                abort(429)
            old = s.hget(key, cid)
            if old is None and s.hlen(key) >= RANK_MAX_ENTRIES:
                abort(429)
            if old is None or json.loads(old)["score"] < score:
                s.hset(key, cid, entry)
            elif json.loads(old)["name"] != name:
                e = json.loads(old); e["name"] = name
                s.hset(key, cid, json.dumps(e, ensure_ascii=False))
            s.expire(key, RANK_TTL)
        else:
            with _lock:
                for d in list(_rank):
                    if d not in _rank_dates():
                        _rank.pop(d, None)
                k = date + ":" + ip
                _rank_ip[k] = _rank_ip.get(k, 0) + 1
                if _rank_ip[k] > RANK_POST_PER_IP:
                    abort(429)
                board = _rank.setdefault(date, {})
                old = board.get(cid)
                if old is None and len(board) >= RANK_MAX_ENTRIES:
                    abort(429)
                if old is None or json.loads(old)["score"] < score:
                    board[cid] = entry
                elif json.loads(old)["name"] != name:
                    e = json.loads(old); e["name"] = name
                    board[cid] = json.dumps(e, ensure_ascii=False)
    except Exception as e:
        if getattr(e, "code", None) in (403, 429):
            raise
        app.logger.exception("rank write failed")
        return jsonify({"ok": False})
    entries = _rank_entries(date)
    rank = next((i + 1 for i, e in enumerate(entries) if e["cid"] == cid), None)
    best = next((e["score"] for e in entries if e["cid"] == cid), score)
    return jsonify({"ok": True, "rank": rank, "count": len(entries), "best": best})



# ===== 教えてくま店長！：質問の匿名集計 =====
# 集めるのは質問文（マスク済み）・選んでいたコンテンツ・答えられたか・日付・チップ/自由入力だけ。
# 名前・IPアドレス・端末識別子は保存しない。日別ハッシュで数え、90日で自動的に消える。
QUESTION_GAMES = {"setori", "sugoroku", "cafe", "lab", "bgp", "playable"}
QUESTION_TTL = 90 * 24 * 60 * 60
QUESTION_MAX_FIELDS_PER_DAY = 2000
QUESTION_MAX_COUNT_PER_FIELD = 1000
QUESTION_MAX_LEN = 120
_questions = {}

_EMAIL_RE = re.compile(r"[A-Za-z0-9._%+\-]+@[A-Za-z0-9.\-]+\.[A-Za-z]{2,}")
_URL_RE = re.compile(r"(?:https?://|www\.)\S+", re.I)
_PHONE_RE = re.compile(r"(?<!\d)\+?\d[\d\- ]{5,}\d(?!\d)")


def mask_question(text):
    """個人情報らしい文字列を保存前に伏せる。空になったら空文字を返す。"""
    text = unicodedata.normalize("NFKC", str(text or ""))
    text = "".join(ch for ch in text if unicodedata.category(ch)[0] not in "C")
    text = re.sub(r"\s+", " ", text).strip()
    text = _EMAIL_RE.sub("[マスク]", text)
    text = _URL_RE.sub("[マスク]", text)

    def _phone(m):
        return "[マスク]" if sum(ch.isdigit() for ch in m.group(0)) >= 7 else m.group(0)

    text = _PHONE_RE.sub(_phone, text)
    text = re.sub(r"\d{7,}", "[マスク]", text)
    text = text.replace("|", "｜").strip()
    return text[:QUESTION_MAX_LEN].strip()


def _question_today():
    return datetime.datetime.now(JST).date()


def _prune_questions(today):
    keep = {(today - datetime.timedelta(days=i)).isoformat() for i in range(90)}
    for d in list(_questions):
        if d not in keep:
            _questions.pop(d, None)


@app.post("/api/kuma-questions")
def kuma_questions_post():
    if request.headers.get("Origin", "") not in LAB_ORIGINS:
        abort(403)
    try:
        body = json.loads(request.get_data(as_text=True) or "{}")
    except Exception:
        abort(400)
    if not isinstance(body, dict):
        abort(400)
    q_raw = body.get("q")
    game = body.get("game")
    answered = body.get("answered")
    other = body.get("other", False)
    source = body.get("source")
    if (not isinstance(q_raw, str) or not 0 < len(q_raw) <= 500
            or game not in QUESTION_GAMES
            or not isinstance(answered, bool) or not isinstance(other, bool)
            or source not in ("chip", "free")):
        abort(400)
    q = mask_question(q_raw)
    if not q or q == "[マスク]":
        abort(400)
    date = _question_today().isoformat()
    field = "|".join([game, "1" if answered else "0", "1" if other else "0", source, q])
    key = "kuma:questions:" + date
    try:
        s = store()
        if s is not None:
            cur = s.hget(key, field)
            if cur is None and s.hlen(key) >= QUESTION_MAX_FIELDS_PER_DAY:
                return make_response("", 204)
            if cur is None or int(cur) < QUESTION_MAX_COUNT_PER_FIELD:
                s.hincrby(key, field, 1)
            s.expire(key, QUESTION_TTL)
        else:
            with _lock:
                _prune_questions(_question_today())
                day = _questions.setdefault(date, {})
                if field not in day and len(day) >= QUESTION_MAX_FIELDS_PER_DAY:
                    return make_response("", 204)
                if day.get(field, 0) < QUESTION_MAX_COUNT_PER_FIELD:
                    day[field] = day.get(field, 0) + 1
    except Exception:
        app.logger.exception("questions write failed")
    return make_response("", 204)


@app.get("/api/kuma-questions")
def kuma_questions_get():
    """集計済みの上位だけを返す（全質問文の丸ごと読み出しはしない）。

    days: 何日分を集計するか（1〜90、既定7）。
    since: YYYY-MM-DD を付けると、その日以降に初めて出た質問（new_questions）も返す。
           初出の判定は保持期間90日分の記録で行う。
    daily には日ごとの内訳（その日の上位30件。いつ・どのコンテンツで・
    答えられたか・チップ/自由入力・件数）が入る。
    """
    try:
        days = int(request.args.get("days", "7"))
    except Exception:
        abort(400)
    if not 1 <= days <= 90:
        abort(400)
    today = _question_today()
    since = request.args.get("since", "")
    since_date = None
    if since:
        try:
            since_date = datetime.date.fromisoformat(since)
        except Exception:
            abort(400)
        if not today - datetime.timedelta(days=89) <= since_date <= today:
            abort(400)
    dates = [(today - datetime.timedelta(days=i)).isoformat() for i in range(days)]
    # since 判定には保持期間いっぱい（90日）を読む
    scan_days = 90 if since_date else days
    scan_dates = [(today - datetime.timedelta(days=i)).isoformat() for i in range(scan_days)]
    by_game, by_day, daily, top, unanswered = {}, {}, {}, {}, {}
    first_seen, new_agg = {}, {}
    total = 0
    try:
        s = store()
        for date in reversed(scan_dates):
            if s is not None:
                raw = s.hgetall("kuma:questions:" + date)
            else:
                with _lock:
                    raw = dict(_questions.get(date, {}))
            in_range = date in dates
            day_total = day_unanswered = 0
            day_q = {}
            for field, v in raw.items():
                parts = field.split("|", 4)
                if len(parts) != 5:
                    continue
                game, ans, oth, source, q = parts
                if game not in QUESTION_GAMES or source not in ("chip", "free"):
                    continue
                try:
                    n = int(v)
                except Exception:
                    continue
                key = (game, q)
                if key not in first_seen:
                    first_seen[key] = date
                if since_date and date >= since:
                    na = new_agg.setdefault(key, {"q": q, "game": game, "count": 0,
                                                  "answered": 0, "unanswered": 0})
                    na["count"] += n
                    na["answered" if ans == "1" else "unanswered"] += n
                if not in_range:
                    continue
                total += n
                day_total += n
                g = by_game.setdefault(game, {"total": 0, "answered": 0, "unanswered": 0,
                                               "other": 0, "chip": 0, "free": 0})
                g["total"] += n
                g["answered" if ans == "1" else "unanswered"] += n
                if oth == "1":
                    g["other"] += n
                g[source] += n
                t = top.setdefault(key, {"q": q, "game": game, "count": 0, "answered": 0})
                t["count"] += n
                dq = day_q.setdefault(key, {"q": q, "game": game, "count": 0, "answered": 0,
                                            "unanswered": 0, "other": 0, "chip": 0, "free": 0})
                dq["count"] += n
                dq["answered" if ans == "1" else "unanswered"] += n
                if oth == "1":
                    dq["other"] += n
                dq[source] += n
                if ans == "1":
                    t["answered"] += n
                else:
                    day_unanswered += n
                    u = unanswered.setdefault(key, {"q": q, "game": game, "count": 0})
                    u["count"] += n
            if in_range:
                by_day[date] = {"total": day_total, "unanswered": day_unanswered}
                daily[date] = sorted(day_q.values(),
                                      key=lambda e: (-e["count"], e["game"], e["q"]))[:30]
    except Exception:
        app.logger.exception("questions read failed")
        return jsonify({"ok": False})
    sort_top = lambda d: sorted(d.values(), key=lambda e: (-e["count"], e["game"], e["q"]))[:30]
    out = {"ok": True, "days": days, "from": dates[-1], "to": dates[0],
           "total": total, "by_game": by_game, "by_day": by_day, "daily": daily,
           "top": sort_top(top), "unanswered": sort_top(unanswered)}
    if since_date:
        news = [dict(v, first_seen=first_seen[k]) for k, v in new_agg.items()
                if first_seen.get(k, "") >= since]
        news.sort(key=lambda e: (e["first_seen"], e["count"], e["game"], e["q"]), reverse=True)
        out["since"] = since
        out["new_questions"] = news[:100]
    return jsonify(out)


@app.get("/healthz")
def health():
    return "ok"
