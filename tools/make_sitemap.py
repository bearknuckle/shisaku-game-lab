"""試作ゲームラボのサイトマップ lab/sitemap.xml を作り直す。

lab/index.html の GAMES に載っているゲームを、公開アドレス
（https://kuma-music.onrender.com/lab/）の下のURLとして並べる。
ゲームを追加・削除したら実行する（ゲームの中身を直しただけなら不要）。
Google Search Console には https://kuma-music.onrender.com/lab/sitemap.xml を送信する。
使い方: python3 tools/make_sitemap.py
"""
import re
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
LAB = ROOT / "lab"
BASE = "https://kuma-music.onrender.com/lab/"


def game_ids():
    html = (LAB / "index.html").read_text(encoding="utf-8")
    start = html.index("const GAMES=[")
    block = html[start:html.index("\n];", start)]
    ids = []
    for gid in re.findall(r"\bid:'([a-z0-9-]+)'", block):
        if gid not in ids and (LAB / gid / "index.html").exists():
            ids.append(gid)
    return ids


def build():
    urls = [BASE] + [f"{BASE}{gid}/" for gid in game_ids()]
    lines = ['<?xml version="1.0" encoding="UTF-8"?>',
             '<urlset xmlns="http://www.sitemaps.org/schemas/sitemap/0.9">']
    lines += [f"  <url><loc>{u}</loc></url>" for u in urls]
    lines.append("</urlset>")
    return "\n".join(lines) + "\n", len(urls)


if __name__ == "__main__":
    xml, n = build()
    (LAB / "sitemap.xml").write_text(xml, encoding="utf-8")
    print(f"lab/sitemap.xml: {n} URL")
