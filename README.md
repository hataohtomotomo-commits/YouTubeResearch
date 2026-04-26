# YouTube 動画収集ツール

YouTube Data API を使って、指定した条件に合った動画を一括収集し、Excel へ出力する Streamlit 製ツールです。

---

## 動作要件

| 項目 | バージョン |
|------|-----------|
| Python | 3.10 以上 |
| OS | macOS / Windows / Linux |

---

## セットアップ

### 1. リポジトリのクローン（またはフォルダの配置）

```bash
cd /Users/xxx/tools/YouTubeSearch
```

### 2. 仮想環境の作成と有効化

```bash
python3 -m venv .venv
source .venv/bin/activate   # Windows の場合: .venv\Scripts\activate
```

### 3. 依存パッケージのインストール

```bash
pip install -r src/requirements.txt
```

### 4. API キーの設定

プロジェクトルートの `.env` ファイルに YouTube Data API v3 のキーを記入します。

```
YOUTUBE_API_KEY=AIzaSy...（ここに自分のキーを入力）
```

> **API キーの取得方法**
> 1. [Google Cloud Console](https://console.cloud.google.com/) でプロジェクトを作成
> 2. 「API とサービス」→「ライブラリ」から **YouTube Data API v3** を有効化
> 3. 「認証情報」→「API キーを作成」でキーを発行
> 4. 発行されたキーを `.env` に貼り付ける

---

## 起動方法

```bash
cd /Users/xxx/tools/YouTubeSearch
source .venv/bin/activate
streamlit run src/app.py
```

起動後、ブラウザで `http://localhost:8501` が自動的に開きます。

---

## 使い方

### 入力項目

| 項目 | 説明 |
|------|------|
| YouTube Data API Key | 発行した API キー（`.env` から自動読み込みも可） |
| 検索キーワード | カンマ区切りで複数指定可（例：`にじさんじ 切り抜き, 歌ってみた`） |
| 開始日 / 終了日 | 収集対象の期間 |
| 検索方向 | **逆行**（終了日→開始日）/ **順行**（開始日→終了日） |
| タイプ | `すべて` / `通常動画` / `Shorts候補` |
| 並び順 | `投稿日順` / `視聴回数順` / `関連度順` |
| 重複の扱い | `重複は最新の値に更新` / `重複はそのまま蓄積` |
| Excel 保存先 | フォルダパスまたは `.xlsx` ファイルパス |
| 同名ファイル時の扱い | `上書き保存` / `リネーム保存（タイムスタンプ付与）` |

### 操作ボタン

| ボタン | 動作 |
|--------|------|
| 🔍 検索開始 | 条件に基づいて動画を収集（完了後に自動で Excel 出力） |
| ⛔ 処理停止 | 実行中の収集を途中で止める（取得済みデータは保持） |
| 📥 Excel 出力 | 取得済みデータを手動で Excel へ出力 |

---

## 出力 Excel の列一覧

| 列名 | 内容 |
|------|------|
| 動画タイトル | 動画のタイトル |
| 動画URL | `https://www.youtube.com/watch?v={videoId}` |
| videoId | 動画 ID |
| channelId | チャンネル ID |
| チャンネル名 | チャンネル名 |
| 検索キーワード | ヒットしたキーワード |
| 投稿日 | 動画の公開日 |
| データ取得日時 | API 取得時刻 |
| 再生時間（表示用） | `HH:MM:SS` 形式 |
| 再生時間（秒） | 整数値 |
| Shorts候補判定 | `Yes` / `No` |
| Shorts判定理由 | `60秒以下` / `#shortsあり` / `60秒以下 + #shortsあり` / `該当なし` |
| 視聴回数 | 視聴回数 |
| 高評価数 | 高評価数 |
| コメント数 | コメント数 |
| エンゲージメント率 | `(高評価数 + コメント数) ÷ 視聴回数`（%表示） |
| 拡散率 | `視聴回数 ÷ チャンネル登録者数` |
| チャンネル登録者数 | 登録者数（非公開の場合 `NA`） |
| チャンネル開設日 | チャンネル作成日 |
| 備考 | 将来拡張用 |

---

## ファイル構成

```
YouTubeSearch/
├── .env                    # API キー設定ファイル（要編集）
├── .gitignore
├── README.md               # 本ファイル
├── docs/
│   └── 機能設計書_YouTube動画収集ツール.md
└── src/
    ├── app.py              # Streamlit UI
    ├── youtube_collector.py # 動画収集ロジック
    ├── excel_writer.py     # Excel 出力ロジック
    └── requirements.txt    # 依存パッケージ
```

---

## 注意事項

- YouTube Data API には **1日あたりのクォータ制限**（デフォルト 10,000 ユニット）があります。大量収集を行う場合は制限に注意してください。
- 高評価数が非公開の動画は `NA` として記録されます。
- `.env` ファイルには API キーが含まれるため、**Git などで外部に公開しないよう注意**してください（`.gitignore` に設定済み）。
