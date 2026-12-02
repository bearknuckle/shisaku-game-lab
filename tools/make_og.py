"""試作ゲームラボのリンクプレビュー画像 lab/og.png を作り直す。

KUMA MUSIC公式サイトの関連コンテンツのバナーと同じデザイン（2026-12 に統一）。
この画像は公式サイト・PLAYABLE LAB の関連コンテンツのバナー（services/game-lab.jpg）にも使う。
必要なもの: pip install cairosvg fonttools / Noto Sans CJK フォント（fonts-noto-cjk）
使い方: python3 tools/make_og.py
"""
from pathlib import Path

import cairosvg
from fontTools.pens.svgPathPen import SVGPathPen
from fontTools.pens.transformPen import TransformPen
from fontTools.ttLib import TTCollection

ROOT = Path(__file__).resolve().parent.parent
LAB = ROOT / "lab"
FONT_DIR = Path("/usr/share/fonts/opentype/noto")


def jp_font(name):
    col = TTCollection(str(FONT_DIR / name))
    return next(t for t in col.fonts if "JP" in t["name"].getDebugName(1))


def text_path(font, text):
    gs, cmap = font.getGlyphSet(), font.getBestCmap()
    pen, x = SVGPathPen(gs), 0
    for ch in text:
        g = cmap[ord(ch)]
        gs[g].draw(TransformPen(pen, (1, 0, 0, -1, x, 0)))
        x += gs[g].width
    return x, pen.getCommands()


def main():
    black, bold = jp_font("NotoSansCJK-Black.ttc"), jp_font("NotoSansCJK-Bold.ttc")
    icon = (LAB / "icon.svg").read_text()
    inner = icon.split('viewBox="0 0 512 512">', 1)[1].rsplit("</svg>", 1)[0]
    inner = inner.replace('id="bg"', 'id="ibg"').replace("url(#bg)", "url(#ibg)")
    # 公式サイトの関連コンテンツと同じデザイン（左に角丸アイコン、右に2行タイトル＋3本線＋2行の説明）
    t1, t2 = text_path(black, "試作ゲーム"), text_path(black, "ラボ")
    sc = min(0.088, 540 / max(t1[0], t2[0]))
    parts = [
        '<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 1200 630" width="1200" height="630">',
        '<defs><radialGradient id="og" cx=".3" cy="0" r="1.1"><stop stop-color="#45367f"/>'
        '<stop offset="1" stop-color="#120f22"/></radialGradient>'
        '<filter id="sh" x="-20%" y="-20%" width="140%" height="140%"><feDropShadow dx="0" dy="14" '
        'stdDeviation="22" flood-color="#000" flood-opacity=".45"/></filter></defs>',
        '<rect width="1200" height="630" fill="url(#og)"/>',
        f'<g filter="url(#sh)" transform="translate(90 115) scale(0.78)">{inner}</g>',
        f'<path transform="translate(556 212) scale({sc:.5f})" fill="#f2eff8" d="{t1[1]}"/>',
        f'<path transform="translate(556 304) scale({sc:.5f})" fill="#f2eff8" d="{t2[1]}"/>',
    ]
    for i, (color, x, w) in enumerate(zip(("#4f8cff", "#a06bff", "#ff8a3d"), (556, 586, 616), (378, 318, 258))):
        parts.append(f'<rect x="{x}" y="{330 + i * 17}" width="{w}" height="8" rx="4" fill="{color}"/>')
    for i, line in enumerate(("試作ゲームを、", "ブラウザですぐ遊べる")):
        _, d = text_path(bold, line)
        parts.append(f'<path transform="translate(556 {442 + i * 50}) scale(0.034)" fill="#cfc8e2" d="{d}"/>')
    parts.append("</svg>")
    cairosvg.svg2png(bytestring="\n".join(parts).encode(), write_to=str(LAB / "og.png"),
                     output_width=1200, output_height=630)
    print("wrote", LAB / "og.png")


if __name__ == "__main__":
    main()
