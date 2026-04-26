"""
YouTube動画収集ツール - Streamlit UI
"""
import os
from datetime import date, timedelta
from pathlib import Path

import pandas as pd
import streamlit as st
from dotenv import load_dotenv

from excel_writer import export_to_excel, resolve_save_path
from youtube_collector import collect, parse_keywords

load_dotenv(Path(__file__).parent.parent / ".env")

# ──────────────────────────────────────────────
# ページ設定
# ──────────────────────────────────────────────
st.set_page_config(
    page_title="YouTube動画収集ツール",
    page_icon="▶️",
    layout="wide",
    initial_sidebar_state="collapsed",
)

# ──────────────────────────────────────────────
# カスタム CSS
# ──────────────────────────────────────────────
st.markdown(
    """
    <style>
    /* 全体フォント */
    html, body, [class*="css"] {
        font-family: "Meiryo", "Hiragino Kaku Gothic Pro", sans-serif;
    }

    /* タイトルバー */
    .tool-header {
        background: linear-gradient(135deg, #1A73E8 0%, #0D47A1 100%);
        color: white;
        padding: 1.2rem 1.8rem;
        border-radius: 12px;
        margin-bottom: 1.5rem;
        display: flex;
        align-items: center;
        gap: 0.8rem;
    }
    .tool-header h1 {
        margin: 0;
        font-size: 1.6rem;
        font-weight: 700;
        letter-spacing: 0.02em;
    }
    .tool-header p {
        margin: 0.2rem 0 0;
        font-size: 0.85rem;
        opacity: 0.85;
    }

    /* セクションカード */
    .section-card {
        background: white;
        border: 1px solid #E0E0E0;
        border-radius: 10px;
        padding: 1.2rem 1.4rem;
        margin-bottom: 1rem;
        box-shadow: 0 1px 4px rgba(0,0,0,0.07);
    }
    .section-title {
        font-size: 0.9rem;
        font-weight: 700;
        color: #1A73E8;
        text-transform: uppercase;
        letter-spacing: 0.06em;
        margin-bottom: 0.8rem;
        border-bottom: 2px solid #E8F0FE;
        padding-bottom: 0.4rem;
    }

    /* ステータスバッジ */
    .status-badge {
        display: inline-flex;
        align-items: center;
        gap: 6px;
        padding: 0.4rem 1rem;
        border-radius: 20px;
        font-size: 0.9rem;
        font-weight: 600;
    }
    .status-waiting  { background: #F5F5F5; color: #757575; }
    .status-running  { background: #E8F5E9; color: #2E7D32; }
    .status-done     { background: #E3F2FD; color: #1565C0; }
    .status-error    { background: #FFEBEE; color: #C62828; }
    .status-stopped  { background: #FFF8E1; color: #F57F17; }

    /* 進捗カード */
    .progress-row {
        display: flex;
        gap: 1rem;
        flex-wrap: wrap;
        margin-top: 0.6rem;
    }
    .metric-chip {
        background: #F0F4FF;
        border-radius: 8px;
        padding: 0.4rem 0.9rem;
        font-size: 0.88rem;
        color: #1A237E;
        font-weight: 600;
    }

    /* ボタン上書き */
    div[data-testid="stButton"] > button {
        border-radius: 8px;
        font-weight: 600;
        transition: all 0.15s;
    }

    /* 必須マーク */
    .required { color: #D32F2F; margin-left: 2px; }

    /* データテーブル */
    [data-testid="stDataFrame"] {
        border-radius: 8px;
        overflow: hidden;
    }
    </style>
    """,
    unsafe_allow_html=True,
)


# ──────────────────────────────────────────────
# セッション状態初期化
# ──────────────────────────────────────────────
def init_session():
    defaults = {
        "status": "待機中",
        "results": [],
        "is_running": False,
        "stop_flag": [False],
        "progress_day": 0,
        "total_days": 0,
        "count": 0,
        "error_msg": "",
        "done_msg": "",
        "last_save_path": "",
        # 入力値保持
        "api_key": os.environ.get("YOUTUBE_API_KEY", ""),
        "keywords": "",
        "start_date": date.today() - timedelta(days=7),
        "end_date": date.today(),
        "direction": "逆行",
        "video_type": "すべて",
        "sort_order": "投稿日順",
        "dup_mode": "重複は最新の値に更新",
        "excel_path": str(os.path.expanduser("~/Desktop")),
        "file_conflict": "上書き保存",
    }
    for k, v in defaults.items():
        if k not in st.session_state:
            st.session_state[k] = v


init_session()


# ──────────────────────────────────────────────
# ヘッダー
# ──────────────────────────────────────────────
st.markdown(
    """
    <div class="tool-header">
      <span style="font-size:2rem;">▶️</span>
      <div>
        <h1>YouTube 動画収集ツール</h1>
        <p>YouTube Data API を使って条件に合った動画を一括収集・Excel 出力します</p>
      </div>
    </div>
    """,
    unsafe_allow_html=True,
)


# ──────────────────────────────────────────────
# バリデーション
# ──────────────────────────────────────────────
def validate_inputs(
    api_key, keywords_raw, start_date, end_date, excel_path
) -> list[str]:
    errors: list[str] = []
    if not api_key.strip():
        errors.append("YouTube Data API Key は必須です。")
    if not keywords_raw.strip():
        errors.append("検索キーワードは必須です。")
    if start_date > end_date:
        errors.append("開始日は終了日以前に設定してください。")
    if not excel_path.strip():
        errors.append("Excel保存先は必須です。")
    return errors


# ──────────────────────────────────────────────
# レイアウト：左カラム（入力）/ 右カラム（ステータス）
# ──────────────────────────────────────────────
left_col, right_col = st.columns([3, 2], gap="large")

with left_col:
    # ── 認証・キーワード ──────────────────────────
    st.markdown('<div class="section-title">🔑 認証・検索条件</div>', unsafe_allow_html=True)

    st.session_state.api_key = st.text_input(
        "YouTube Data API Key ＊",
        value=st.session_state.api_key,
        type="password",
        placeholder="AIzaSy...",
        help="Google Cloud Console で発行した YouTube Data API v3 のキー",
    )

    st.session_state.keywords = st.text_area(
        "検索キーワード ＊（カンマ区切りで複数指定）",
        value=st.session_state.keywords,
        height=80,
        placeholder="にじさんじ 切り抜き, ゲーム実況, 歌ってみた",
        help="複数キーワードはカンマで区切ってください",
    )

    st.markdown('<div class="section-title" style="margin-top:1rem;">📅 期間・検索オプション</div>', unsafe_allow_html=True)

    date_col1, date_col2 = st.columns(2)
    with date_col1:
        st.session_state.start_date = st.date_input(
            "開始日 ＊",
            value=st.session_state.start_date,
        )
    with date_col2:
        st.session_state.end_date = st.date_input(
            "終了日 ＊",
            value=st.session_state.end_date,
        )

    opt_col1, opt_col2, opt_col3 = st.columns(3)
    with opt_col1:
        st.session_state.direction = st.selectbox(
            "検索方向 ＊",
            options=["逆行", "順行"],
            index=["逆行", "順行"].index(st.session_state.direction),
            help="逆行：終了日→開始日 ／ 順行：開始日→終了日",
        )
    with opt_col2:
        st.session_state.video_type = st.selectbox(
            "タイプ ＊",
            options=["すべて", "通常動画", "Shorts候補"],
            index=["すべて", "通常動画", "Shorts候補"].index(st.session_state.video_type),
        )
    with opt_col3:
        st.session_state.sort_order = st.selectbox(
            "並び順 ＊",
            options=["投稿日順", "視聴回数順", "関連度順"],
            index=["投稿日順", "視聴回数順", "関連度順"].index(st.session_state.sort_order),
        )

    dup_col1, dup_col2 = st.columns(2)
    with dup_col1:
        st.session_state.dup_mode = st.selectbox(
            "重複の扱い ＊",
            options=["重複は最新の値に更新", "重複はそのまま蓄積"],
            index=["重複は最新の値に更新", "重複はそのまま蓄積"].index(st.session_state.dup_mode),
        )

    st.markdown('<div class="section-title" style="margin-top:1rem;">💾 出力設定</div>', unsafe_allow_html=True)

    st.session_state.excel_path = st.text_input(
        "Excel 保存先 ＊（フォルダパス または .xlsx ファイルパス）",
        value=st.session_state.excel_path,
        placeholder="/Users/xxx/Desktop または /Users/xxx/Desktop/result.xlsx",
    )

    st.session_state.file_conflict = st.selectbox(
        "同名ファイル時の扱い ＊",
        options=["上書き保存", "リネーム保存（タイムスタンプ付与）"],
        index=["上書き保存", "リネーム保存（タイムスタンプ付与）"].index(st.session_state.file_conflict),
    )


# ──────────────────────────────────────────────
# 右カラム：ステータス・進捗・操作ボタン
# ──────────────────────────────────────────────
with right_col:
    st.markdown('<div class="section-title">📊 実行ステータス</div>', unsafe_allow_html=True)

    # ステータスバッジ
    status = st.session_state.status
    badge_class = {
        "待機中": "status-waiting",
        "実行中": "status-running",
        "完了": "status-done",
        "エラー": "status-error",
        "停止": "status-stopped",
    }.get(status, "status-waiting")
    status_icon = {
        "待機中": "⏸",
        "実行中": "⚙️",
        "完了": "✅",
        "エラー": "❌",
        "停止": "⛔",
    }.get(status, "⏸")

    st.markdown(
        f'<span class="status-badge {badge_class}">{status_icon} {status}</span>',
        unsafe_allow_html=True,
    )

    # 進捗情報
    progress_placeholder = st.empty()
    progress_bar_placeholder = st.empty()

    def render_progress():
        td = st.session_state.total_days
        pd_val = st.session_state.progress_day
        cnt = st.session_state.count
        if td > 0:
            progress_placeholder.markdown(
                f"""
                <div class="progress-row">
                  <div class="metric-chip">📅 {pd_val} / {td} 日処理完了</div>
                  <div class="metric-chip">🎬 取得件数 {cnt:,} 件</div>
                </div>
                """,
                unsafe_allow_html=True,
            )
            progress_bar_placeholder.progress(pd_val / td if td > 0 else 0)
        else:
            progress_placeholder.markdown(
                '<div class="metric-chip" style="margin-top:0.4rem;">⏸ 待機中</div>',
                unsafe_allow_html=True,
            )

    render_progress()

    # メッセージ表示エリア
    msg_placeholder = st.empty()
    if st.session_state.error_msg:
        msg_placeholder.error(st.session_state.error_msg)
    elif st.session_state.done_msg:
        msg_placeholder.success(st.session_state.done_msg)
    if st.session_state.last_save_path:
        st.info(f"📁 保存先: `{st.session_state.last_save_path}`")

    st.markdown("---")
    st.markdown('<div class="section-title">🕹 操作</div>', unsafe_allow_html=True)

    btn_col1, btn_col2 = st.columns(2)

    with btn_col1:
        search_btn = st.button(
            "🔍 検索開始",
            use_container_width=True,
            disabled=st.session_state.is_running,
            type="primary",
        )
    with btn_col2:
        stop_btn = st.button(
            "⛔ 処理停止",
            use_container_width=True,
            disabled=not st.session_state.is_running,
        )

    export_btn = st.button(
        "📥 Excel 出力",
        use_container_width=True,
        disabled=len(st.session_state.results) == 0,
    )


# ──────────────────────────────────────────────
# ボタン処理
# ──────────────────────────────────────────────

# 処理停止
if stop_btn:
    st.session_state.stop_flag[0] = True
    st.session_state.is_running = False
    st.session_state.status = "停止"

# Excel出力
if export_btn:
    if st.session_state.results:
        resolved_path, err = resolve_save_path(
            st.session_state.excel_path,
            st.session_state.file_conflict,
        )
        if err:
            st.error(err)
        else:
            try:
                export_to_excel(st.session_state.results, resolved_path)
                st.session_state.last_save_path = resolved_path
                st.session_state.done_msg = f"Excelを出力しました: {resolved_path}"
                st.success(st.session_state.done_msg)
            except Exception as e:
                st.error(f"Excel出力に失敗しました: {e}")

# 検索開始
if search_btn:
    errors = validate_inputs(
        st.session_state.api_key,
        st.session_state.keywords,
        st.session_state.start_date,
        st.session_state.end_date,
        st.session_state.excel_path,
    )
    if errors:
        for e in errors:
            st.error(e)
    else:
        # 実行前にリセット
        st.session_state.status = "実行中"
        st.session_state.is_running = True
        st.session_state.stop_flag = [False]
        st.session_state.results = []
        st.session_state.error_msg = ""
        st.session_state.done_msg = ""
        st.session_state.last_save_path = ""
        st.session_state.progress_day = 0
        st.session_state.total_days = 0
        st.session_state.count = 0

        keywords = parse_keywords(st.session_state.keywords)

        # 収集ジェネレータを実行
        # Streamlit の実行モデル上、ジェネレータを逐次消費しながら画面更新
        gen = collect(
            api_key=st.session_state.api_key,
            keywords=keywords,
            start_date=st.session_state.start_date,
            end_date=st.session_state.end_date,
            reverse=(st.session_state.direction == "逆行"),
            video_type=st.session_state.video_type,
            order_label=st.session_state.sort_order,
            dup_mode=st.session_state.dup_mode,
            stop_flag=st.session_state.stop_flag,
        )

        # ライブ進捗表示用プレースホルダ
        live_status = st.empty()
        live_progress = st.empty()
        live_bar = st.empty()
        live_table = st.empty()

        for event in gen:
            etype = event.get("type")

            if etype == "progress":
                st.session_state.progress_day = event["day_index"]
                st.session_state.total_days = event["total_days"]
                st.session_state.count = event["count"]
                st.session_state.results = event["rows"]

                live_status.markdown(
                    '<span class="status-badge status-running">⚙️ 実行中</span>',
                    unsafe_allow_html=True,
                )
                live_progress.markdown(
                    f"""
                    <div class="progress-row">
                      <div class="metric-chip">📅 {event['day_index']} / {event['total_days']} 日処理完了</div>
                      <div class="metric-chip">🎬 取得件数 {event['count']:,} 件</div>
                    </div>
                    """,
                    unsafe_allow_html=True,
                )
                live_bar.progress(event["day_index"] / event["total_days"])

                if event["rows"]:
                    preview_df = pd.DataFrame(event["rows"]).head(20)
                    display_cols = [
                        "動画タイトル", "投稿日", "視聴回数",
                        "Shorts候補判定", "エンゲージメント率", "チャンネル名",
                    ]
                    preview_df = preview_df[[c for c in display_cols if c in preview_df.columns]]
                    live_table.dataframe(preview_df, use_container_width=True, hide_index=True)

            elif etype == "error":
                st.session_state.status = "エラー"
                st.session_state.is_running = False
                st.session_state.error_msg = event["message"]
                st.session_state.results = event.get("rows", [])
                st.session_state.count = event.get("count", 0)
                live_status.markdown(
                    '<span class="status-badge status-error">❌ エラー</span>',
                    unsafe_allow_html=True,
                )
                st.error(event["message"])
                break

            elif etype == "done":
                st.session_state.status = "完了" if not st.session_state.stop_flag[0] else "停止"
                st.session_state.is_running = False
                st.session_state.done_msg = event["message"]
                st.session_state.results = event.get("rows", [])
                st.session_state.count = event.get("count", 0)
                live_status.markdown(
                    f'<span class="status-badge status-done">✅ {st.session_state.status}</span>',
                    unsafe_allow_html=True,
                )
                st.success(event["message"])

                # 自動Excel出力
                resolved_path, path_err = resolve_save_path(
                    st.session_state.excel_path,
                    st.session_state.file_conflict,
                )
                if path_err:
                    st.warning(f"自動Excel出力をスキップ: {path_err}")
                elif st.session_state.results:
                    try:
                        export_to_excel(st.session_state.results, resolved_path)
                        st.session_state.last_save_path = resolved_path
                        st.info(f"📁 Excel出力完了: `{resolved_path}`")
                    except Exception as ex:
                        st.warning(f"Excel出力に失敗しました: {ex}")
                break

        st.rerun()


# ──────────────────────────────────────────────
# 結果テーブル（実行後）
# ──────────────────────────────────────────────
if st.session_state.results and not st.session_state.is_running:
    st.markdown("---")
    st.markdown(
        f'<div class="section-title">📋 取得結果プレビュー（{len(st.session_state.results):,} 件）</div>',
        unsafe_allow_html=True,
    )

    display_cols = [
        "動画タイトル", "投稿日", "視聴回数", "高評価数", "コメント数",
        "エンゲージメント率", "拡散率", "Shorts候補判定", "再生時間（表示用）",
        "チャンネル名", "チャンネル登録者数", "検索キーワード",
    ]
    df = pd.DataFrame(st.session_state.results)
    df_display = df[[c for c in display_cols if c in df.columns]]

    st.dataframe(
        df_display,
        use_container_width=True,
        hide_index=True,
        height=400,
    )
