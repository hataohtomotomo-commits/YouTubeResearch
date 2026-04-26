"""
YouTube動画収集ツール - コアロジック
検索・詳細取得・タイプ判定・重複処理・指標計算を担当
"""
from __future__ import annotations

import re
import time
from datetime import datetime, timedelta, timezone
from typing import Generator

import isodate
from googleapiclient.discovery import build
from googleapiclient.errors import HttpError

JST = timezone(timedelta(hours=9))
UTC = timezone.utc

ORDER_MAP = {
    "投稿日順": "date",
    "視聴回数順": "viewCount",
    "関連度順": "relevance",
}


# ──────────────────────────────────────────────
# キーワード処理
# ──────────────────────────────────────────────

def parse_keywords(raw: str) -> list[str]:
    """カンマ区切り文字列をキーワードリストに変換する。"""
    seen: set[str] = set()
    result: list[str] = []
    for kw in raw.split(","):
        kw = kw.strip()
        if kw and kw not in seen:
            seen.add(kw)
            result.append(kw)
    return result


# ──────────────────────────────────────────────
# 日付処理
# ──────────────────────────────────────────────

def generate_date_range(start: "date", end: "date", reverse: bool) -> list["date"]:
    """日次の日付リストを生成する（順行 or 逆行）。"""
    from datetime import date as _date
    days: list[_date] = []
    cur = start
    while cur <= end:
        days.append(cur)
        cur += timedelta(days=1)
    if reverse:
        days.reverse()
    return days


def day_to_utc_range(d: "date") -> tuple[str, str]:
    """JST の 1 日を UTC の RFC3339 文字列ペアに変換する。"""
    jst_start = datetime(d.year, d.month, d.day, 0, 0, 0, tzinfo=JST)
    jst_end = datetime(d.year, d.month, d.day, 23, 59, 59, tzinfo=JST)
    return (
        jst_start.astimezone(UTC).strftime("%Y-%m-%dT%H:%M:%SZ"),
        jst_end.astimezone(UTC).strftime("%Y-%m-%dT%H:%M:%SZ"),
    )


# ──────────────────────────────────────────────
# YouTube API クライアント
# ──────────────────────────────────────────────

def build_client(api_key: str):
    return build("youtube", "v3", developerKey=api_key)


def search_videos_for_day(
    client,
    keyword: str,
    published_after: str,
    published_before: str,
    order: str,
    max_pages: int = 10,
    stop_flag: list[bool] | None = None,
) -> list[dict]:
    """1 日分の search.list を取得してビデオ ID リストを返す。"""
    video_ids: list[str] = []
    next_page_token = None
    for _ in range(max_pages):
        if stop_flag and stop_flag[0]:
            break
        params = dict(
            part="snippet",
            q=keyword,
            type="video",
            publishedAfter=published_after,
            publishedBefore=published_before,
            order=order,
            maxResults=50,
        )
        if next_page_token:
            params["pageToken"] = next_page_token
        resp = client.search().list(**params).execute()
        for item in resp.get("items", []):
            vid = item.get("id", {}).get("videoId")
            if vid:
                video_ids.append(vid)
        next_page_token = resp.get("nextPageToken")
        if not next_page_token:
            break
    return video_ids


def fetch_video_details(client, video_ids: list[str]) -> dict[str, dict]:
    """videos.list で動画詳細を一括取得する（50件ずつ）。"""
    details: dict[str, dict] = {}
    for i in range(0, len(video_ids), 50):
        chunk = video_ids[i : i + 50]
        resp = client.videos().list(
            part="snippet,contentDetails,statistics",
            id=",".join(chunk),
        ).execute()
        for item in resp.get("items", []):
            details[item["id"]] = item
    return details


def fetch_channel_details(client, channel_ids: list[str]) -> dict[str, dict]:
    """channels.list でチャンネル詳細を一括取得する（50件ずつ）。"""
    details: dict[str, dict] = {}
    for i in range(0, len(channel_ids), 50):
        chunk = list(set(channel_ids[i : i + 50]))
        resp = client.channels().list(
            part="snippet,statistics",
            id=",".join(chunk),
        ).execute()
        for item in resp.get("items", []):
            details[item["id"]] = item
    return details


# ──────────────────────────────────────────────
# パース・変換ユーティリティ
# ──────────────────────────────────────────────

def parse_duration(iso_duration: str) -> int:
    """ISO 8601 duration → 秒数 (int)。失敗時は 0。"""
    try:
        return int(isodate.parse_duration(iso_duration).total_seconds())
    except Exception:
        return 0


def seconds_to_display(sec: int) -> str:
    """秒数を HH:MM:SS または M:SS 形式に変換する。"""
    h = sec // 3600
    m = (sec % 3600) // 60
    s = sec % 60
    if h > 0:
        return f"{h}:{m:02d}:{s:02d}"
    return f"{m}:{s:02d}"


def safe_int(val) -> int | None:
    try:
        return int(val)
    except (TypeError, ValueError):
        return None


# ──────────────────────────────────────────────
# タイプ判定
# ──────────────────────────────────────────────

def judge_shorts(title: str, description: str, duration_sec: int) -> tuple[str, str]:
    """
    Shorts候補判定。
    Returns: (判定結果: "Yes"/"No", 判定理由)
    """
    has_short_duration = duration_sec <= 60
    has_shorts_tag = bool(
        re.search(r"#shorts", title, re.IGNORECASE)
        or re.search(r"#shorts", description, re.IGNORECASE)
    )

    if has_short_duration and has_shorts_tag:
        return "Yes", "60秒以下 + #shortsあり"
    if has_short_duration:
        return "Yes", "60秒以下"
    if has_shorts_tag:
        return "Yes", "#shortsあり"
    return "No", "該当なし"


def has_videos_tag(title: str) -> bool:
    return bool(re.search(r"#videos", title, re.IGNORECASE))


def is_normal_video(title: str, duration_sec: int, shorts_result: str) -> bool:
    """通常動画判定（#videos あり・60秒以上・Shorts 非該当）。"""
    return has_videos_tag(title) and duration_sec >= 60 and shorts_result == "No"


# ──────────────────────────────────────────────
# 指標計算
# ──────────────────────────────────────────────

def calc_engagement(views: int | None, likes: int | None, comments: int | None) -> str:
    if views is None or views == 0:
        return "視聴回数なし"
    likes = likes or 0
    comments = comments or 0
    rate = (likes + comments) / views * 100
    return f"{rate:.1f}%"


def calc_diffusion(views: int | None, subscribers: int | None) -> str:
    if subscribers is None:
        return "NA"
    if views is None or subscribers == 0:
        return "NA"
    return f"{views / subscribers:.2f}"


# ──────────────────────────────────────────────
# 重複処理
# ──────────────────────────────────────────────

def merge_results(
    existing: list[dict],
    new_rows: list[dict],
    dup_mode: str,
) -> list[dict]:
    """
    dup_mode:
      "重複は最新の値に更新" → 同一 videoId の行を上書き
      "重複はそのまま蓄積"  → 常に追記
    """
    if dup_mode == "重複はそのまま蓄積":
        return existing + new_rows

    index: dict[str, int] = {row["videoId"]: i for i, row in enumerate(existing)}
    result = list(existing)
    for row in new_rows:
        vid = row["videoId"]
        if vid in index:
            result[index[vid]] = row
        else:
            index[vid] = len(result)
            result.append(row)
    return result


# ──────────────────────────────────────────────
# メイン収集ジェネレータ
# ──────────────────────────────────────────────

def collect(
    api_key: str,
    keywords: list[str],
    start_date,
    end_date,
    reverse: bool,
    video_type: str,
    order_label: str,
    dup_mode: str,
    stop_flag: list[bool],
) -> Generator[dict, None, None]:
    """
    検索を実行しながら進捗を yield する。

    yield する dict のキー:
      - type: "progress" | "result" | "error" | "done"
      - day_index: int (現在の日インデックス、1始まり)
      - total_days: int
      - count: int (累計取得件数)
      - rows: list[dict] (新規取得行)
      - message: str (エラー/完了メッセージ)
    """
    from datetime import date as _date

    client = build_client(api_key)
    order = ORDER_MAP.get(order_label, "date")
    date_list = generate_date_range(start_date, end_date, reverse)
    total_days = len(date_list)
    all_rows: list[dict] = []
    fetched_at = datetime.now(JST).strftime("%Y/%m/%d %H:%M:%S")

    for day_idx, day in enumerate(date_list, start=1):
        if stop_flag[0]:
            yield {"type": "done", "message": "処理が停止されました。", "rows": all_rows, "count": len(all_rows)}
            return

        pub_after, pub_before = day_to_utc_range(day)

        try:
            day_rows: list[dict] = []
            for kw in keywords:
                if stop_flag[0]:
                    break

                video_ids = search_videos_for_day(
                    client, kw, pub_after, pub_before, order, stop_flag=stop_flag
                )
                if not video_ids:
                    continue

                video_details = fetch_video_details(client, video_ids)
                channel_ids = [
                    v.get("snippet", {}).get("channelId", "")
                    for v in video_details.values()
                ]
                channel_details = fetch_channel_details(client, channel_ids)

                for vid_id, vd in video_details.items():
                    snippet = vd.get("snippet", {})
                    stats = vd.get("statistics", {})
                    content = vd.get("contentDetails", {})

                    title = snippet.get("title", "")
                    description = snippet.get("description", "")
                    channel_id = snippet.get("channelId", "")
                    channel_name = snippet.get("channelTitle", "")
                    published_at_raw = snippet.get("publishedAt", "")
                    try:
                        published_date = datetime.fromisoformat(
                            published_at_raw.replace("Z", "+00:00")
                        ).astimezone(JST).strftime("%Y/%m/%d")
                    except Exception:
                        published_date = ""

                    duration_iso = content.get("duration", "PT0S")
                    duration_sec = parse_duration(duration_iso)
                    duration_display = seconds_to_display(duration_sec)

                    views = safe_int(stats.get("viewCount"))
                    likes = safe_int(stats.get("likeCount"))
                    comments = safe_int(stats.get("commentCount"))

                    shorts_result, shorts_reason = judge_shorts(title, description, duration_sec)

                    # タイプフィルタ
                    if video_type == "通常動画" and not is_normal_video(title, duration_sec, shorts_result):
                        continue
                    if video_type == "Shorts候補" and shorts_result != "Yes":
                        continue

                    ch = channel_details.get(channel_id, {})
                    ch_stats = ch.get("statistics", {})
                    ch_snippet = ch.get("snippet", {})
                    subscribers = safe_int(ch_stats.get("subscriberCount"))
                    ch_created_raw = ch_snippet.get("publishedAt", "")
                    try:
                        ch_created = datetime.fromisoformat(
                            ch_created_raw.replace("Z", "+00:00")
                        ).astimezone(JST).strftime("%Y/%m/%d")
                    except Exception:
                        ch_created = ""

                    row = {
                        "動画タイトル": title,
                        "動画URL": f"https://www.youtube.com/watch?v={vid_id}",
                        "videoId": vid_id,
                        "channelId": channel_id,
                        "チャンネル名": channel_name,
                        "検索キーワード": kw,
                        "投稿日": published_date,
                        "データ取得日時": fetched_at,
                        "再生時間（表示用）": duration_display,
                        "再生時間（秒）": duration_sec,
                        "Shorts候補判定": shorts_result,
                        "Shorts判定理由": shorts_reason,
                        "視聴回数": views if views is not None else "NA",
                        "高評価数": likes if likes is not None else "NA",
                        "コメント数": comments if comments is not None else "NA",
                        "エンゲージメント率": calc_engagement(views, likes, comments),
                        "拡散率": calc_diffusion(views, subscribers),
                        "チャンネル登録者数": subscribers if subscribers is not None else "NA",
                        "チャンネル開設日": ch_created,
                        "備考": "",
                    }
                    day_rows.append(row)

            all_rows = merge_results(all_rows, day_rows, dup_mode)

            yield {
                "type": "progress",
                "day_index": day_idx,
                "total_days": total_days,
                "count": len(all_rows),
                "rows": all_rows,
            }

        except HttpError as e:
            reason = e.reason if hasattr(e, "reason") else str(e)
            if "quotaExceeded" in str(e):
                yield {
                    "type": "error",
                    "message": f"APIクォータを超過しました。途中結果（{len(all_rows)}件）を保持しています。\n詳細: {reason}",
                    "rows": all_rows,
                    "count": len(all_rows),
                }
                return
            yield {
                "type": "error",
                "message": f"APIエラーが発生しました: {reason}",
                "rows": all_rows,
                "count": len(all_rows),
            }
            return

        except Exception as e:
            yield {
                "type": "error",
                "message": f"予期しないエラーが発生しました: {e}",
                "rows": all_rows,
                "count": len(all_rows),
            }
            return

    yield {
        "type": "done",
        "message": f"取得が完了しました。合計 {len(all_rows):,} 件のデータを収集しました。",
        "rows": all_rows,
        "count": len(all_rows),
    }
