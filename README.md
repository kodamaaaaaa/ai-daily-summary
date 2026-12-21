# AI Daily Summary

Windows PC 上の Ollama (`qwen3:8b`) だけで動く、無料・ローカル完結のAIニュース日報です。有料APIキーは不要です。RSS/公開JSONを集め、要約、厳格な事実確認、2段階の重複除外を内部で行い、GitHub Pages 用の [Webリーダー](index.html) とMarkdownを生成します。

## 最新ダイジェスト

<!-- LATEST_DIGEST_START -->
# AIデイリーまとめ — 2026-12-21

公開ソースをもとに整理したAIの新着です。キャンペーンの条件や期限は必ずリンク先で再確認してください。

## 🎁 学割・無料キャンペーン・招待特典

- **Google One AI Pro / AI Plus 学生向け1年無料オファー（申込期限: 2026年12月31日）** — 大学・高等教育機関の学生を対象に、12か月間無料でGoogle AIの上位プランを利用できる公式キャンペーンが2026年12月31日まで受付中です。 [出典](https://gemini.google/students/)
- **GitHub Student Developer Pack：Copilot Student が無料＆100種以上の開発特典** — 在学確認を通過した学生は、無制限のコード補完を備えた GitHub Copilot Student や GitHub Pro、クラウドクレジットを無料で利用できます。 [出典](https://education.github.com/pack)
- **OpenAI「Codex for Students」：米国・カナダの大学生に $100（2,500クレジット）付与** — 米国・カナダの大学に在籍・居住する学生を対象に、Codex の利用枠を拡張する $100 相当のクレジットが付与されます。 [出典](https://chatgpt.com/codex/)
- **Perplexity Education Pro：学生・教職員は通常の半額（月額$10 / 50%オフ）** — 完全無料の学生プランは終了していますが、SheerID認証で Perplexity Pro 同等の Education Pro を月額$10（通常$20の半額）で利用できます。 [出典](https://www.perplexity.ai/students)
- **Figma for Education：Professional プランが完全無料＋月 3,000 AI クレジット** — 認証済みの大学生・高等教育機関の学生は、Figma の Professional プランを無料で利用でき、月3,000の Figma AI クレジットも付帯します。 [出典](https://www.figma.com/education/)
- **JetBrains Student Pack：プロ向け全IDEが無料＋基本AI機能付き** — 認定課程の学生は、IntelliJ IDEA Ultimate や PyCharm Professional など JetBrains の全プロ向けIDEを非商用・学習目的で無料利用できます。 [出典](https://www.jetbrains.com/academy/student-pack/)
- **Notion Education Plan：Plus 相当が無料＆GitHub学生パック連携でAI枠拡張** — 学校メールの登録で Notion の Plus 相当プランを無料利用でき、GitHub Student Developer Pack 連携なら AI 応答枠付き特典も解放できます。 [出典](https://www.notion.com/product/notion-for-education)

## 💰 料金・無料枠・プラン変更

- **ChatGPT 料金体系（Free / Go $8 / Plus $20 / Pro $100–$500）と GPT-6系 API 単価** — ChatGPT の個人プランは Go（$8）から Pro（$100/$200/$500）まで多層化し、API はサブスクとは完全別課金で GPT-6 系モデルごとに単価が分かれています。 [出典](https://chatgpt.com/pricing/)
- **Google Gemini API 無料枠（AI Studio）：対象モデル・3種制限・データ学習規約に注意** — クレジットカード不要で試せる無料枠は Flash / Flash-Lite 等に限定され、送信データが Google の製品改善に利用される点に注意が必要です。 [出典](https://aistudio.google.com/docs/rate-limits?auto_signin=false)
- **Anthropic Claude 料金プラン：Free / Pro $20 / Max $100 / Ultra $200 と API クレジット特典** — Max（$100）に月$100分、Ultra（$200）に月$200分の API クレジットが付帯し、Pro 比5倍〜10倍の週間枠で運用できます。 [出典](https://claude.com/pricing)
- **Windsurf 料金体系（Devin 料金ページ統合）：無料枠は無制限 Tab 補完＋軽量 Cascade 枠** — windsurf.com/pricing は devin.ai/pricing へリダイレクトされており、個人向けの無料枠では無制限の補完・編集機能を引き続き利用できます。 [出典](https://devin.ai/pricing)

## 📰 ChatGPT / OpenAI

該当する新着はありません。

## 📰 Gemini / Google

該当する新着はありません。

## 📰 Claude / Anthropic

- **Claude 現行4モデル体系（Fable 5.2 / Opus 5.5 / Sonnet 5.5 / Haiku 5.5）— 全1Mトークン対応** — Anthropic 公式ドキュメントの現行主力4モデルは、全モデルで 100万トークン入力・最大 128K 出力とアダプティブ思考制御に対応しています。 [出典](https://platform.claude.com/docs/en/models/overview)

## 📰 Google Antigravity

- **Google Antigravity に「Gemini Helium」登場：出力トークン40%超削減＆最大2倍高速化** — 高頻度ワークフローや並列サブエージェント向けに最適化された Gemini Helium が Antigravity や AI Studio で展開され、CLI も大幅強化されています。 [出典](https://antigravity.google/blog/)
- **Google Cloud「SpannerCG」公開：MCP コードグラフで AI のトークン消費を最大50%削減** — リポジトリの関数・呼び出し関係をグラフ化して MCP 経由で提供するオープンソースツールが登場し、総当たりファイル検索を減らします。 [出典](https://github.com/cloudspannerecosystem/spannercg)

## 📰 Orca / エージェントIDE

- **「Skills over MCP」（SEP-2640）ベータ展開：MCP サーバーから SKILL.md を配信する新規格** — MCP がツール接続だけでなく「手順書パッケージ（Agent Skills / SKILL.md）」そのものをオンデマンド配信できる拡張仕様が進行中です。 [出典](https://github.com/modelcontextprotocol/modelcontextprotocol)

## 📰 無料・オープンAI

- **DeepSeek-V4.1-Flash-1214 公開：並列ツール呼び出し強化のオープンウェイト MoE モデル** — DeepSeek が2026年12月中旬に公開したオープンウェイトのマルチモーダル MoE モデルが、エージェント・コーディング用途で注目を集めています。 [出典](https://huggingface.co/deepseek-ai/DeepSeek-V4.1-Flash-1214)
- **Alibaba「Qwen4-35B-A3B」公開：総35B・アクティブ3Bで100万トークン対応のローカル向け MoE** — 単一GPUでの実用を意識した軽量 MoE 構造ながら、100万トークンの長文脈と画像・動画・ツール利用に対応するオープンソースモデルが登場しました。 [出典](https://huggingface.co/Qwen/Qwen4-35B-A3B)
- **Mistral 5 Nano Preview 公開：NVIDIA 協業の 95.2B/6.7B MoE・100万トークン対応** — Mistral AI が次期世代のプレビュー重み（NemoChonk-Nano-95B-A7B-Preview）を公開。単一H100規模での動作とツール呼び出しを重視しています。 [出典](https://huggingface.co/mistralai/NemoChonk-Nano-95B-A7B-Preview)

## 📰 その他のAI

- **AIブラウザ「Dia」大型更新（Windows版・Splits改善）＆ Arc は明日2026年12月22日で終了** — The Browser Company の Arc ブラウザが2026年12月22日に公式終了し、後継の AI ブラウザ「Dia」への移行・データ書き出しが急務となっています。 [出典](https://www.diabrowser.com/)

## 📰 キャンペーン

該当する新着はありません。
<!-- LATEST_DIGEST_END -->

## アーカイブ

| 日付 | 要約 |
|---|---|
<!-- ARCHIVE_START -->
| 2026-12-21 | [要約](summaries/2026-12-21.md) |
| 2026-12-20 | [要約](summaries/2026-12-20.md) |
<!-- ARCHIVE_END -->

## 使い方

- 手動実行: `python src/run_daily.py --max-items 12`。push も行う場合は `powershell -ExecutionPolicy Bypass -File scripts/run_and_push.ps1`。
- 既知の恒久情報は `state/known_facts.json` の `facts` に `title`、`summary`、`urls`、`category` を追加してください。価格、期限、対象条件の明確な更新だけは新規候補になり得ます。
- 実行時刻は `scripts/register_task.ps1 -Time '00:00'` の `-Time` を変更して再登録します。既定では05:00 JSTを公開締切とし、04:45以降は新規モデル処理を始めません（`--deadline-hour`、`--reserve-minutes`、`--max-runtime-minutes`で変更可）。PCのローカル時刻がJSTであることを確認してください。
- Google Drive for Desktop の `G:\My Drive\ai-daily-summary` が利用できる場合、`scripts/run_and_push.ps1` はそこへミラーします。未接続のときは安全にスキップされます。
- `index.html` は固定の手書きリーダーテンプレートです。夜間実行とOllamaはこのHTMLを生成・編集せず、`data/`、`summaries/`、`state/seen.json` だけを更新します。
