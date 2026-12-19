# AI Daily Summary

Windows PC 上の Ollama (`qwen3:8b`) だけで動く、無料・ローカル完結のAIニュース日報です。有料APIキーは不要です。RSS/公開JSONを集め、要約、厳格な事実確認、2段階の重複除外を内部で行い、GitHub Pages 用の [Webリーダー](index.html) とMarkdownを生成します。

## 最新ダイジェスト

<!-- LATEST_DIGEST_START -->
# AIデイリーまとめ — 2026-12-20

公開ソースをもとに整理したAIの新着です。キャンペーンの条件は必ずリンク先で再確認してください。

## 🎁 学割・無料キャンペーン・招待特典

該当する新着はありません。

## 💰 料金・無料枠・プラン変更

該当する新着はありません。

## 📰 ChatGPT / OpenAI

該当する新着はありません。

## 📰 Gemini / Google

- **ジェミニエージェント** — ジェミニエージェントが登場しました。 [出典](https://blog.google/innovation-and-ai/products/gemini-app/new-gemini-agent)

## 📰 Claude / Anthropic

- **アントロピーがクラウドの安全対策を拡充してAI研究をブロック** — AI研究のためのクラウドの安全対策が拡充されました。 [出典](https://www.reuters.com/business/anthropic-expands-claude-safeguards-block-pretraining-research-2026-12-19)

## 📰 Google Antigravity

- **Antigravity CLIツールの再レビューのバグが使用量を引き上げる** — Antigravity CLIツールの再レビューに関するバグが使用量に影響を与える可能性があります。 [出典](https://github.com/google-antigravity/antigravity-cli/issues/1886)

## 📰 Orca / エージェントIDE

該当する新着はありません。

## 📰 無料・オープンAI

該当する新着はありません。

## 📰 その他のAI

該当する新着はありません。

## 📰 キャンペーン

該当する新着はありません。
<!-- LATEST_DIGEST_END -->

## アーカイブ

| 日付 | 要約 |
|---|---|
<!-- ARCHIVE_START -->
| 2026-12-20 | [要約](summaries/2026-12-20.md) |
<!-- ARCHIVE_END -->

## 使い方

- 手動実行: `python src/run_daily.py --max-items 12`。push も行う場合は `powershell -ExecutionPolicy Bypass -File scripts/run_and_push.ps1`。
- 既知の恒久情報は `state/known_facts.json` の `facts` に `title`、`summary`、`urls`、`category` を追加してください。価格、期限、対象条件の明確な更新だけは新規候補になり得ます。
- 内部の診断ログはローカル `logs/YYYY-MM-DD-review.json` に保存され、公開リーダーには表示されません。
- 実行時刻は `scripts/register_task.ps1 -Time '00:00'` の `-Time` を変更して再登録します。既定では05:00 JSTを公開締切とし、04:45以降は新規モデル処理を始めません（`--deadline-hour`、`--reserve-minutes`、`--max-runtime-minutes`で変更可）。PCのローカル時刻がJSTであることを確認してください。
- Google Drive for Desktop などのマウント先へコピーするには、`$env:GOOGLE_DRIVE_BACKUP_DIR='G:\My Drive\ai-daily-summary-backup'` を設定するか、`scripts/run_and_push.ps1 -BackupDir 'G:\My Drive\ai-daily-summary-backup'` を使います。未接続のパスは安全にスキップされます。
