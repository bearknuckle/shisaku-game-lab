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
