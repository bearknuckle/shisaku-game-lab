# 試作ゲームラボ 作業ルール

このリポジトリ（`bearknuckle/shisaku-game-lab`）は「試作ゲームラボ」の置き場。公開アドレスは **https://kuma-music.onrender.com/lab/**（2026-12〜。KUMA MUSIC 公式サイトの Render のリライトで、Render の静的サイト `game-lab`＝https://game-lab-oj9t.onrender.com の中身をそのまま表示している。旧アドレスで開くと各ページの先頭のスクリプトで新アドレスへ移動する）。
複数の会話から同時に更新されるので、**他の人の変更を消さない**ことを最優先にする。

## 構成
- 2026-11-26 に `bearknuckle/boardgame-tutorial` の `lab` ブランチから、変更履歴ごと移した。boardgame-tutorial の `lab` ブランチは古いコピーなので、**そちらには push しない**
- `lab/` … Render の静的サイト `game-lab` が公開するフォルダ。push すると自動で反映される
  - `lab/index.html` … ホーム画面。ゲーム一覧は `GAMES`、カテゴリは `CATS`
  - `lab/<ゲームID>/index.html` … 各ゲーム（1ファイル完結）
  - `lab/icon.svg` / `lab/apple-touch-icon.png` / `lab/og.png` … アイコンとリンクプレビュー画像
- `lab-api/` … 遊んだ回数カウンター（Render の Web サービス `game-lab-api`）。main への push で再デプロイされる
- `tools/make_og.py` … `lab/og.png` を作り直すスクリプト
- `tools/make_sitemap.py` … `lab/sitemap.xml` を `GAMES` から作り直すスクリプト（Search Console には https://kuma-music.onrender.com/lab/sitemap.xml を送る）
- `lab/share.js` … 各ゲーム共通のシェアボタンとスタンプラリー。ゲーム側で `labShare.setResult('○○で優勝！')` を呼ぶと、その文をシェア文に使う。メニューには X・LINE・QRコード表示（外部サービスを使わずに share.js 内で生成）・リンクのコピーが並び、スマホでもこのメニューを出す（端末の共有は「アプリを選んでシェア」から）
  - ゲームが最後まで終わった所（最終結果を出す所）で `window.labShare&&labShare.finish();` を呼ぶと、そのゲームのスタンプが押される（この端末の localStorage の `labStamps`）。ラウンドごとの途中結果では呼ばない
  - ホームの「🏅 スタンプカード」（`lab/index.html` の `#stamps`）が `labStamps` と `GAMES` を読んで表示する

## 編集する前に必ず
1. `git fetch origin main` して、最新の `origin/main` の上で作業する
2. 古いコピーや会話の中に残っているファイルの中身で、ファイルを丸ごと上書きしない
   - 丸ごと書き直すときは、必ず最新のファイルを読んでから、下の「消してはいけないもの」を残す
3. push が拒否されたら `git fetch` → `git rebase origin/main` で取り込み直す。**force push はしない**
4. **ホーム（`lab/index.html`）は丸ごと書き直さない。** 最新のファイルの必要な箇所だけを部分的に書き換える（ゲームの追加なら `GAMES` と `UPDATES` に1件ずつ足すだけ）。見た目・今日の新作の枠・カテゴリの固定など、他の会話の変更が入っている
5. コミット前に `git diff origin/main -- lab/index.html` を見て、自分が変えたつもりのない行が消えていないか確かめる。消えていたら最新の `origin/main` からやり直す

## 消してはいけないもの（各ゲームの index.html）
- `<!-- 試作ゲームラボ: ... -->` のコメントと、その下の OG タグ（`og:title` `og:image` など）
- `icon.svg` / `apple-touch-icon.png` を読む `<link rel="icon">` `<link rel="apple-touch-icon">`
- 「← 試作ゲームラボに戻る」（または ⌂）など `href="../"` のリンク
- `<head>` 直後の「公開アドレスは KUMA MUSIC 公式サイトの中」のスクリプト（旧アドレスからの移動）。OG タグなどのアドレスは `https://kuma-music.onrender.com/lab/` を使う。サイト内のリンクは `../` のような相対パスで書き、`/` から始まるパスは使わない（/lab の下で動かなくなるため）
- `</head>` の前のパンくずリストのデータ（`"BreadcrumbList"`：KUMA MUSIC ＞ 試作ゲームラボ ＞ ゲーム名）。新しいゲームにも入れる（名前とアドレス `https://kuma-music.onrender.com/lab/<ゲームID>/` だけ変える）
- `</head>` の前の共通バーの1行 `<script src="https://kuma-music.onrender.com/kmbar.js" defer></script>`（KUMA MUSIC 全サイト共通のバー。ホームにも各ゲームにも入れる。新しいゲームにも入れる）
- 共通バーの1行のすぐ下のシェアボタンの1行 `<script src="../share.js" defer></script>`（「試作ゲームラボに戻る」リンクの横の「シェア」と、スタンプラリーを出す。新しいゲームにも入れる）
- ゲームの最終結果を出す所の `window.labShare&&labShare.finish();`（スタンプを押す。新しいゲームにも、最後まで遊んだ所に1か所入れる）
- カンパイ！の 20歳以上・飲みすぎ注意の一文
- YouTube の埋め込み動画は常に字幕なし：URL の `cc_load_policy=0&enablejsapi=1` と、`</body>` の前の「YouTube の字幕は常にオフ」のスクリプト（新しく動画を埋め込むときも同じものを入れる）

## ゲームを更新したとき（必須）
- `lab/index.html` の `GAMES` で、そのゲームの `version` を 0.1 上げ、`updated` を今日の日付（日本時間, YYYY-MM-DD）にする
- 同じファイルの `UPDATES` の**先頭**に1件足す：`{date, id, version, text}`（text は遊ぶ人に伝わる短い一文）
- 表示の調整や不具合修正だけなら、バージョンは上げずに `updated` だけ変えてもよい

## 姉妹版はいっしょに直す（必須）
- **せーの株（`lab/seeno-kabu/`）を変えたら、せーの株 どうぶつ版（`lab/doubutsu-kabu/`）にも同じ変更を入れる**（逆も同じ）
  - ルール・CPU・バランス・保存・画面の動きなど、遊び方に関わる変更はすべて両方に入れる
  - どうぶつ版は見た目と呼び名だけが違う（銘柄名・プレイヤー名・景気カードの呼び名・切り株/実り/伐採など）。変更を移すときは、どうぶつ版の呼び名に合わせて書き換える
  - 片方だけの見た目の調整（色・アイコン・言い回し）はそのゲームだけでよい
- 両方とも `GAMES` の `version` / `updated` を更新し、`UPDATES` にもそれぞれ1件ずつ足す
- コミットは1つにまとめてよい（例：「せーの株・どうぶつ版: ○○を追加」）

## ゲームを追加するとき
1. `lab/<ゲームID>/index.html` を作る（IDは英小文字・数字・ハイフン）
2. 上の「消してはいけないもの」を入れる（既存ゲームからコピーしてタイトルと説明だけ変える）
3. `lab/index.html` の `GAMES` に1件追加（`genre` は `CATS` の id と同じ、`version:'0.1'`、`updated` は今日）。`UPDATES` の先頭にも「新しく登場」を1件足す
4. 新しいカテゴリを作ったら `CATS` に追加し、`python3 tools/make_og.py` で `lab/og.png` を作り直す
5. `python3 tools/make_sitemap.py` で `lab/sitemap.xml`（Google 向けのページ一覧）を作り直し、いっしょにコミットする（ゲームを削除したときも同じ）
6. コミットメッセージは日本語で「ゲーム名: 変更内容」の形にする

## 文言のルール
- 「AIと考えた試作ゲーム」「AIが考えた」「オリジナル」などの説明文は、ホームにも各ゲームにも入れない
- ホームに「感想を送ってください」の類の呼びかけは入れない
- ホームのカテゴリには説明文（`CATS` の `note`）を付けない。見出しだけにする

## 複数人プレイ対応（新規ゲームは初期実装から）
- 新しいゲームは、最初から複数人プレイ（対人戦）にも対応できる設計にする。CPU対戦だけにしない（対人戦での遊び心地を確かめるためでもある）
- 対応形式はゲームの性質で決める：
  - 隠し情報がなく、同時選択もない → **1画面対戦**。陣地や手元が画面の両端に分かれるゲームは、上下（または上下左右）の**対面仕様**を基本にする（相手側は180度回転表示。例：アニマルドッジボール、カンパイ！）
  - 手札などの隠し情報がある → **スマホを回して遊ぶ**パス＆プレイ（手番の交代時に確認画面を挟み、自分の番だけ自分の情報を見る）
  - 同時選択（バッティング）がある → 隠し情報がなくても、各自が順番に秘密で選んでから一斉に公開する「回して遊ぶ」形式にする
- 既存ゲームを複数人対応にするときも、この方針に合わせる

## 共通バー
- 上部の共通バーは KUMA MUSIC 公式サイトの `kmbar.js` 1つで管理している（リンクの追加・並び替えは公式サイトのリポジトリで行う）
- ホームの最下部に「KUMA MUSIC 公式ホームページ」のカードや「関連コンテンツ」の欄は置かない（2026-12-08〜）
