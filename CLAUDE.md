# AA4H プロジェクト

## 概要

**AI Assets for HMAX** — 日立の社内AIエージェントの索引サイト。
Excelに管理されたエージェント情報をJSONに変換し、静的HTMLで閲覧できるようにするプロトタイププロジェクト。

## ディレクトリ構成

```
AA4H/
├── AIエージェントリスト/          # 元データ（Excel）
│   └── ai-coe-assetscaling-assets-06092026.xlsx
├── build_data.py                  # Excel → agents.json 生成スクリプト
├── serve.py                       # ローカル開発サーバー（port 8766）
├── site/                          # 本番用サイト（ビルド済み）
│   ├── index.html
│   ├── agents.html
│   ├── agent.html
│   ├── patterns.html
│   ├── agents.json                # build_data.py の出力（コミット対象外）
│   ├── agents.js                  # 同上（file:// 向け JS 形式）
│   └── assets/
├── site 2/                        # 別バージョンのサイト
└── pattern_b_v2_home_prototype.html  # UIプロトタイプ
```

## よく使うコマンド

```bash
# データ再生成（Excel → JSON）
python build_data.py

# ローカルサーバー起動（http://localhost:8766）
python serve.py
```

## データフロー

```
Excel (アセットシート + Artifactsシート)
  ↓ build_data.py
site/agents.json  ←  サイトが読み込む
site/agents.js    ←  file:// アクセス用（fetchのCORS回避）
```

## build_data.py の主な仕様

- 対象: Excel の「言語 = 日本語」行のみ（約781件）
- カテゴリ自動分類: タイトルのキーワードマッチ（9カテゴリ + other）
- デモ用メタデータ: Asset IDをseedに決定論的生成（rating, 難易度, 部署, etc.）
- ピック選出: rating × log(views) スコアで9件選定（カテゴリ分散あり）

## カテゴリ一覧

| ID | 名前 | アイコン |
|---|---|---|
| service | サービス・プロダクト | ◆ |
| dev | 開発・コード支援 | </> |
| test | テスト・品質保証 | ✓ |
| doc | 資料・文書作成 | ✎ |
| analysis | データ分析・診断 | ◴ |
| research | 情報収集・調査 | ⌕ |
| sales | 営業・顧客対応 | ♚ |
| review | レビュー・チェック | ⚑ |
| knowledge | ナレッジ・業務支援 | ◈ |
| other | その他 | ✦ |
