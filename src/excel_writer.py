"""
YouTube動画収集ツール - Excel出力モジュール
"""
from __future__ import annotations

import os
from datetime import datetime
from pathlib import Path

import openpyxl
from openpyxl.styles import Alignment, Font, PatternFill
from openpyxl.utils import get_column_letter

COLUMNS = [
    "動画タイトル",
    "動画URL",
    "videoId",
    "channelId",
    "チャンネル名",
    "検索キーワード",
    "投稿日",
    "データ取得日時",
    "再生時間（表示用）",
    "再生時間（秒）",
    "Shorts候補判定",
    "Shorts判定理由",
    "視聴回数",
    "高評価数",
    "コメント数",
    "エンゲージメント率",
    "拡散率",
    "チャンネル登録者数",
    "チャンネル開設日",
    "備考",
]

HEADER_FILL = PatternFill(start_color="1A73E8", end_color="1A73E8", fill_type="solid")
HEADER_FONT = Font(color="FFFFFF", bold=True, name="メイリオ", size=10)
BODY_FONT = Font(name="メイリオ", size=10)

COL_WIDTHS = {
    "動画タイトル": 40,
    "動画URL": 45,
    "videoId": 15,
    "channelId": 25,
    "チャンネル名": 25,
    "検索キーワード": 20,
    "投稿日": 13,
    "データ取得日時": 20,
    "再生時間（表示用）": 14,
    "再生時間（秒）": 12,
    "Shorts候補判定": 13,
    "Shorts判定理由": 22,
    "視聴回数": 12,
    "高評価数": 12,
    "コメント数": 12,
    "エンゲージメント率": 14,
    "拡散率": 10,
    "チャンネル登録者数": 16,
    "チャンネル開設日": 14,
    "備考": 20,
}

NUMBER_COLS = {"視聴回数", "高評価数", "コメント数", "再生時間（秒）", "チャンネル登録者数"}


def resolve_save_path(path_input: str, file_conflict: str) -> tuple[str, str | None]:
    """
    保存先パスを解決する。
    Returns: (resolved_path, error_message or None)
    """
    p = Path(path_input.strip())

    if p.suffix.lower() == ".xlsx":
        save_dir = p.parent
        filename = p.name
    else:
        save_dir = p
        filename = f"youtube_result_{datetime.now().strftime('%Y%m%d_%H%M%S')}.xlsx"

    if not save_dir.exists():
        return "", f"保存先ディレクトリが存在しません: {save_dir}"

    full_path = save_dir / filename

    if full_path.exists() and file_conflict == "リネーム保存（タイムスタンプ付与）":
        stem = full_path.stem
        ts = datetime.now().strftime("%Y%m%d_%H%M%S")
        full_path = save_dir / f"{stem}_{ts}.xlsx"

    return str(full_path), None


def export_to_excel(rows: list[dict], save_path: str) -> None:
    """
    行データを Excel ファイルに書き出す。
    """
    wb = openpyxl.Workbook()
    ws = wb.active
    ws.title = "YouTube動画データ"

    # ヘッダ行
    for col_idx, col_name in enumerate(COLUMNS, start=1):
        cell = ws.cell(row=1, column=col_idx, value=col_name)
        cell.fill = HEADER_FILL
        cell.font = HEADER_FONT
        cell.alignment = Alignment(horizontal="center", vertical="center", wrap_text=True)

    ws.row_dimensions[1].height = 30

    # データ行
    for row_idx, row in enumerate(rows, start=2):
        for col_idx, col_name in enumerate(COLUMNS, start=1):
            val = row.get(col_name, "")

            # 数値列の変換
            if col_name in NUMBER_COLS and isinstance(val, int):
                cell = ws.cell(row=row_idx, column=col_idx, value=val)
                cell.number_format = "#,##0"
            else:
                cell = ws.cell(row=row_idx, column=col_idx, value=val if val != "" else None)

            cell.font = BODY_FONT
            cell.alignment = Alignment(vertical="center")

            # URL列はハイパーリンク風に左寄せ
            if col_name == "動画URL" and isinstance(val, str) and val.startswith("http"):
                cell.hyperlink = val
                cell.font = Font(name="メイリオ", size=10, color="1A73E8", underline="single")

    # 列幅設定
    for col_idx, col_name in enumerate(COLUMNS, start=1):
        col_letter = get_column_letter(col_idx)
        ws.column_dimensions[col_letter].width = COL_WIDTHS.get(col_name, 15)

    # ウィンドウ枠固定（1行目）
    ws.freeze_panes = "A2"

    # オートフィルタ
    ws.auto_filter.ref = ws.dimensions

    wb.save(save_path)
