# AI Daily Summary

Windows PC 上の Ollama (`qwen3:8b`) だけで動く、無料・ローカル完結のAIニュース日報です。有料APIキーは不要です。RSS/公開JSONを集め、要約、厳格な事実確認、2段階の重複除外を内部で行い、GitHub Pages 用の [Webリーダー](index.html) とMarkdownを生成します。

## 最新ダイジェスト

<!-- LATEST_DIGEST_START -->
# AIデイリーまとめ — 2026-12-26

公開ソースをもとに整理したAIの新着です。キャンペーンの条件は必ずリンク先で再確認してください。

## 🎁 学割・無料キャンペーン・招待特典

- **グーグルがジェミニ開発者にクリスマスプレゼント：アンチグラビティクォータが週間リフレッシュを失わずリセット** — グーグルがジェミニ開発者向けにアンチグラビティクォータを週間リフレッシュを失わずリセットする特別なキャンペーンを実施しました。 [出典](https://news.google.com/rss/articles/CBMihwFBVV95cUxPWmlIOFg3ZzU4X3U3WmIyVFRRR1NSSFFXaFd0YnJLM2VTZWJsN0tSVkZ5bXk4LUFKLThZUExXZzQ5ckxORFF5SUxSRFRYOHphZHEyR1dPVGJsa0ZMMjE1dnRLMDlQTW1LWFVXLVVqZ0xtS2hkRUg1bnFOU2UwR1RfUjdVRGl4aUk?oc=5)

## 💰 料金・無料枠・プラン変更

該当する新着はありません。

## 📰 ChatGPT / OpenAI

- **チャットGPT** — AIアシスタントとして、チャットGPTは、自然言語処理に基づいて、ユーザーの質問や指示に応じて、情報を検索し、生成し、提供します。（料金: 無料で利用できます。） [出典](https://github.com/syrax90/mobaide)

- **AIと科学の未来：研究の現場でのAIの役割と課題** — AIは科学の研究現場でどのように活用されているのか？研究者たちはAIの助けを借りながら、新たな発見を追求しています。しかし、AIが科学の未来を担うのか、それとも補助的な役割にとどまるのか？（料金: この記事は、AIの進化と科学の未来に関する深い洞察を提供しています。AIが科学の現場で果たす役割と、その限界についての議論が含まれています。） [出典](https://nautil.us/a-biologist-on-collaborating-with-anthropic-on-the-claude-conjectures-1287909)

## 📰 Gemini / Google

該当する新着はありません。

## 📰 Claude / Anthropic

該当する新着はありません。

## 📰 Google Antigravity

- **グーグルのアンチ重力クリスマスプレゼント： Geminiがより多く、リセット日は同じ** — グーグルが提供するAntigravityサービスで、Geminiモデルが拡充され、リセット日は変更なし。 [出典](https://news.google.com/rss/articles/CBMiREFVX3lxTFAxdWVZbklSX2R6YnU3YTZubjNQSU0xdjJVNzl1ZWVwZUViYVdNRUdBUkxKVTA1NEpZOE9WdWg1NWJoR0tr?oc=5)

- **グーグルAIの同僚研究開発ガイドライン - 36Kr** — グーグルAIの研究開発に関する新しいガイドラインが発表されました。 [出典](https://news.google.com/rss/articles/CBMiU0FVX3lxTE5uMkZEUHJGel9MUl92bFdEbkRfaFFpaFBOUzVEdEFZeUZ5U24xczh5dkQtMHIxX0VNUEdtYTNuRG1KWVBPVlRGQnJuaDYxRFFpb2pJ?oc=5)

## 📰 Dia / The Browser Company

該当する新着はありません。

## 📰 Orca / エージェントIDE

該当する新着はありません。

## 📰 無料・オープンAI

該当する新着はありません。

## 📰 その他のAI

- **鳳凰高校、一部の職員・生徒にChatGPT Businessを導入 教員がCodexで卒業生の絵を動かす** — 鳳凰高校が一部の職員・生徒にChatGPT Businessを導入。教員がCodexを用いて卒業生の絵を動かす実験が行われた。 [出典](https://news.google.com/rss/articles/CBMia0FVX3lxTFBRcFRydHUxalRzRGRUczFmdy1tM2o0dy0yeGh3bW9fdHhLSDhGU3NtMmNLdzJTZUxES2E0cmhJN0E0cUFSS2psY0R5UVpTX2tULU9qbXBEZW8zQ2FvN3dNeWpuTjlGQkswUHQ0?oc=5)

## 📰 キャンペーン

該当する新着はありません。
<!-- LATEST_DIGEST_END -->

## アーカイブ

| 日付 | 要約 |
|---|---|
<!-- ARCHIVE_START -->
| 2026-12-26 | [要約](summaries/2026-12-26.md) |
| 2026-12-25 | [要約](summaries/2026-12-25.md) |
| 2026-12-24 | [要約](summaries/2026-12-24.md) |
| 2026-12-23 | [要約](summaries/2026-12-23.md) |
| 2026-12-22 | [要約](summaries/2026-12-22.md) |
| 2026-12-21 | [要約](summaries/2026-12-21.md) |
| 2026-12-20 | [要約](summaries/2026-12-20.md) |
<!-- ARCHIVE_END -->

## 使い方

- 手動実行: `python src/run_daily.py --max-items 12`。push も行う場合は `powershell -ExecutionPolicy Bypass -File scripts/run_and_push.ps1`。
- 既知の恒久情報は `state/known_facts.json` の `facts` に `title`、`summary`、`urls`、`category` を追加してください。価格、期限、対象条件の明確な更新だけは新規候補になり得ます。
- 実行時刻は `scripts/register_task.ps1 -Time '00:00'` の `-Time` を変更して再登録します。既定では05:00 JSTを公開締切とし、04:45以降は新規モデル処理を始めません（`--deadline-hour`、`--reserve-minutes`、`--max-runtime-minutes`で変更可）。PCのローカル時刻がJSTであることを確認してください。
- Google Drive for Desktop の `G:\My Drive\ai-daily-summary` が利用できる場合、`scripts/run_and_push.ps1` はそこへミラーします。未接続のときは安全にスキップされます。
- `index.html` は固定の手書きリーダーテンプレートです。夜間実行とOllamaはこのHTMLを生成・編集せず、`data/`、`summaries/`、`state/seen.json` だけを更新します。
