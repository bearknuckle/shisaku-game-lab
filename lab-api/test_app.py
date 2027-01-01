import app as m


def c():
    m._plays.clear()
    m._votes.clear()
    return m.app.test_client()


def test_counts():
    t = c()
    assert t.post("/api/plays/onechord").status_code == 204
    t.post("/api/plays/onechord"); t.post("/api/plays/uwasa-kabu")
    assert t.get("/api/plays").get_json() == {"ok": True, "plays": {"onechord": 2, "uwasa-kabu": 1}}


def test_bad_ids():
    t = c()
    assert t.post("/api/plays/Bad_ID!").status_code == 400
    assert t.post("/api/plays/" + "a" * 41).status_code == 400


def test_cors():
    t = c()
    assert t.get("/api/plays", headers={"Origin": "https://game-lab-oj9t.onrender.com"}).headers["Access-Control-Allow-Origin"]
    assert "Access-Control-Allow-Origin" not in t.get("/api/plays", headers={"Origin": "https://x.example"}).headers


def test_kuma_subs(monkeypatch):
    rss = """<feed xmlns="http://www.w3.org/2005/Atom" xmlns:yt="http://www.youtube.com/xml/schemas/2015">
<entry><yt:videoId>AAAAAAAAAAA</yt:videoId><title>ボードゲームと猫</title></entry></feed>"""
    page = 'var ytInitialData = {"a":{"playlistId":"OLAK5uy_abcdefghijklmnop"},"b":{"videoId":"BBBBBBBBBBB"}};</script>'
    monkeypatch.setattr(m, "_get", lambda url: rss if "feeds" in url else page)
    m._kuma_cache.update(at=0, data=None)
    d = c().get("/api/kuma-subs").get_json()
    assert d["videos"][0] == {"id": "AAAAAAAAAAA", "title": "ボードゲームと猫"}
    assert {"id": "BBBBBBBBBBB", "title": ""} in d["videos"]
    assert d["playlists"] == ["OLAK5uy_abcdefghijklmnop"]



def test_iso_seconds():
    assert m.iso_seconds("PT3M25S") == 205
    assert m.iso_seconds("PT1H2M") == 3720
    assert m.iso_seconds("P0D") == 0


def test_yt_info_without_key(monkeypatch):
    monkeypatch.delenv("YOUTUBE_API_KEY", raising=False)
    assert c().get("/api/yt-info?ids=AAAAAAAAAAA").get_json() == {"info": {}, "api": False}


def _today():
    import datetime
    return datetime.datetime.now(m.JST).date().isoformat()


def test_setori_rank():
    m._rank.clear(); m._rank_ip.clear()
    t = c()
    o = {"Origin": "https://kuma-music.onrender.com"}
    import json
    d = _today()
    post = lambda body, h=o: t.post("/api/setori-rank", data=json.dumps(body), headers=h)
    assert post({"date": d, "cid": "abcdefgh12", "name": "くま", "score": 30, "title": "熱狂"}).get_json()["rank"] == 1
    assert post({"date": d, "cid": "zzzzzzzz99", "name": "", "score": 40}).get_json()["rank"] == 1
    r = post({"date": d, "cid": "abcdefgh12", "name": "くま", "score": 20}).get_json()
    assert r["rank"] == 2 and r["best"] == 30
    g = t.get("/api/setori-rank?date=" + d + "&cid=abcdefgh12").get_json()
    assert [e["score"] for e in g["top"]] == [40, 30] and g["top"][0]["name"] == "名無しの職人"
    assert g["mine"] == {"rank": 2, "score": 30}
    assert post({"date": "2000-01-01", "cid": "abcdefgh12", "score": 1}).status_code == 400
    assert post({"date": d, "cid": "x", "score": 1}).status_code == 400
    assert post({"date": d, "cid": "abcdefgh12", "score": 999}).status_code == 400
    assert post({"date": d, "cid": "abcdefgh12", "score": 1}, {"Origin": "https://x.example"}).status_code == 403


def test_intro_votes():
    t = c()
    assert t.post("/api/intro-votes/kurabito-trick?mechanic=トリックテイキング").status_code == 204
    t.post("/api/intro-votes/kurabito-trick?mechanic=トリックテイキング")
    t.post("/api/intro-votes/animal-mori-trick?mechanic=トリックテイキング")
    t.post("/api/intro-votes/pittari-truck?mechanic=バッティング")
    assert t.get("/api/intro-votes").get_json() == {
        "ok": True,
        "votes": {
            "トリックテイキング": {"kurabito-trick": 2, "animal-mori-trick": 1},
            "バッティング": {"pittari-truck": 1},
        },
    }


def test_intro_votes_bad():
    t = c()
    assert t.post("/api/intro-votes/Bad_ID!?mechanic=バッティング").status_code == 400
    assert t.post("/api/intro-votes/onechord").status_code == 400
    assert t.post("/api/intro-votes/onechord?mechanic=").status_code == 400
    assert t.post("/api/intro-votes/onechord?mechanic=a|b").status_code == 400
    assert t.post("/api/intro-votes/onechord?mechanic=" + "あ" * 31).status_code == 400
    assert t.get("/api/intro-votes").get_json() == {"ok": True, "votes": {}}


def test_kuma_questions():
    import json
    m._questions.clear()
    t = c()
    o = {"Origin": "https://kuma-music.onrender.com"}
    post = lambda body, h=o: t.post("/api/kuma-questions", data=json.dumps(body), headers=h)
    assert post({"q": "メカニクスとは？", "game": "lab", "answered": True, "source": "chip"}).status_code == 204
    post({"q": "メカニクスとは？", "game": "lab", "answered": True, "source": "chip"})
    post({"q": "分からない質問", "game": "cafe", "answered": False, "source": "free"})
    post({"q": "株って何？", "game": "cafe", "answered": True, "other": True, "source": "free"})
    d = t.get("/api/kuma-questions?days=7").get_json()
    assert d["ok"] and d["total"] == 4
    assert d["by_game"]["lab"] == {"total": 2, "answered": 2, "unanswered": 0, "other": 0, "chip": 2, "free": 0}
    assert d["by_game"]["cafe"]["unanswered"] == 1 and d["by_game"]["cafe"]["other"] == 1
    assert d["top"][0] == {"q": "メカニクスとは?", "game": "lab", "count": 2, "answered": 2}
    assert d["unanswered"] == [{"q": "分からない質問", "game": "cafe", "count": 1}]
    assert list(d["by_day"].values())[-1] == {"total": 4, "unanswered": 1}


def test_kuma_questions_mask_and_bad():
    import json
    m._questions.clear()
    t = c()
    o = {"Origin": "https://kuma-music.onrender.com"}
    post = lambda body, h=o: t.post("/api/kuma-questions", data=json.dumps(body), headers=h)
    post({"q": "連絡先は test@example.com か 090-1234-5678、https://example.com/x を見て",
          "game": "bgp", "answered": False, "source": "free"})
    d = t.get("/api/kuma-questions").get_json()
    q = d["unanswered"][0]["q"]
    assert "test@example.com" not in q and "090" not in q and "example.com" not in q and q.count("[マスク]") == 3
    # 長い質問は上限で切る
    post({"q": "あ" * 300, "game": "bgp", "answered": False, "source": "free"})
    d = t.get("/api/kuma-questions").get_json()
    assert max(len(e["q"]) for e in d["unanswered"]) == m.QUESTION_MAX_LEN
    # 不正入力
    assert post({"q": "", "game": "bgp", "answered": True, "source": "free"}).status_code == 400
    assert post({"q": "あ" * 501, "game": "bgp", "answered": True, "source": "free"}).status_code == 400
    assert post({"q": "x", "game": "unknown", "answered": True, "source": "free"}).status_code == 400
    assert post({"q": "x", "game": "bgp", "answered": "yes", "source": "free"}).status_code == 400
    assert post({"q": "x", "game": "bgp", "answered": True, "source": "voice"}).status_code == 400
    assert post({"q": "test@example.com", "game": "bgp", "answered": True, "source": "free"}).status_code == 400
    assert post({"q": "x", "game": "bgp", "answered": True, "source": "free"},
                {"Origin": "https://x.example"}).status_code == 403
    assert t.get("/api/kuma-questions?days=0").status_code == 400
    assert t.get("/api/kuma-questions?days=91").status_code == 400
    assert t.get("/api/kuma-questions?days=abc").status_code == 400


def test_kuma_questions_caps(monkeypatch):
    import json
    m._questions.clear()
    monkeypatch.setattr(m, "QUESTION_MAX_FIELDS_PER_DAY", 2)
    monkeypatch.setattr(m, "QUESTION_MAX_COUNT_PER_FIELD", 3)
    t = c()
    o = {"Origin": "https://kuma-music.onrender.com"}
    post = lambda q: t.post("/api/kuma-questions", headers=o, data=json.dumps(
        {"q": q, "game": "lab", "answered": True, "source": "free"}))
    for _ in range(5):
        post("同じ質問")
    post("別の質問")
    post("上限を超える質問")  # フィールド数上限で入らない
    d = t.get("/api/kuma-questions").get_json()
    assert d["total"] == 4  # 同じ質問は3件まで＋別の質問1件
    assert {e["q"] for e in d["top"]} == {"同じ質問", "別の質問"}


def test_kuma_questions_daily_and_new():
    import datetime, json
    m._questions.clear()
    t = c()
    o = {"Origin": "https://kuma-music.onrender.com"}
    post = lambda body: t.post("/api/kuma-questions", data=json.dumps(body), headers=o)
    today = m._question_today()
    yesterday = (today - datetime.timedelta(days=1)).isoformat()
    # 昨日の分を直接入れる（古くからある質問）
    m._questions[yesterday] = {"lab|1|0|chip|前からある質問": 5, "cafe|0|0|free|昨日の未回答": 1}
    post({"q": "前からある質問", "game": "lab", "answered": True, "source": "chip"})
    post({"q": "今日の新しい質問", "game": "bgp", "answered": False, "source": "free"})
    d = t.get("/api/kuma-questions?days=7&since=" + today.isoformat()).get_json()
    # 日別内訳
    assert d["daily"][yesterday][0]["q"] == "前からある質問" and d["daily"][yesterday][0]["count"] == 5
    today_q = {e["q"]: e for e in d["daily"][today.isoformat()]}
    assert today_q["今日の新しい質問"] == {"q": "今日の新しい質問", "game": "bgp", "count": 1,
                                           "answered": 0, "unanswered": 1, "other": 0, "chip": 0, "free": 1}
    # 新しくあった質問は今日初出のものだけ
    assert [e["q"] for e in d["new_questions"]] == ["今日の新しい質問"]
    assert d["new_questions"][0]["first_seen"] == today.isoformat()
    assert d["new_questions"][0]["unanswered"] == 1
    # since=昨日なら昨日の初出も入る
    d2 = t.get("/api/kuma-questions?days=7&since=" + yesterday).get_json()
    assert {e["q"] for e in d2["new_questions"]} == {"前からある質問", "昨日の未回答", "今日の新しい質問"}
    assert t.get("/api/kuma-questions?since=abc").status_code == 400
    assert t.get("/api/kuma-questions?since=2000-01-01").status_code == 400
