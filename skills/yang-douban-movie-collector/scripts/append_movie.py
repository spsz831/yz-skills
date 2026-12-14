# -*- coding: utf-8 -*-
"""
append_movie.py — 向影视收藏表 xlsx 追加或更新影视条目
用法：
  python append_movie.py --xlsx <表格路径> --json '<JSON数组>' [--update] [--force]
JSON 数组元素字段（除 name 外均可选）：
  name 必填；link 网盘链接；link2 第二个网盘链接；code 提取码；country 国家地区；year 年份；
  genre 类型；director 导演；rating 豆瓣评分；status 观看状态(默认"想看")；
  date 收藏日期(默认今天)；remark 备注
行为：
  1. 按表头名定位列，序号自动顺延
  2. 按豆瓣 ID 或“片名+年份+媒体类型”定位条目，同名候选不唯一时跳过
  3. 样式从上一数据行整行复制，日期列写 date 并使用 yyyy-mm-dd 格式
  4. 网盘链接和豆瓣链接写入 Excel 原生超链接，显示为可点击短标签
  4. 使用同目录临时文件原子替换；目标文件被占用时返回 LOCKED，不生成 _new.xlsx
输出：JSON 摘要（写入行号 / 跳过的重复项 / 保存状态）
"""
import sys, json, argparse, copy, re, os, tempfile
from datetime import datetime, date
from pathlib import Path
from openpyxl.utils import get_column_letter
from openpyxl import load_workbook
from openpyxl.styles import PatternFill
from openpyxl.worksheet.datavalidation import DataValidation


def norm(s):
    """归一化电影名用于查重：去空白、全半角统一、去书名号"""
    if s is None:
        return ""
    s = str(s).strip().replace("《", "").replace("》", "")
    return re.sub(r"\s+", "", s).lower()


OPTIONAL_COLUMNS = [
    "媒体类型", "集数", "季数", "豆瓣ID", "豆瓣链接", "评分核验日期",
]
MEDIA_TYPES = {"电影", "电视剧", "迷你剧", "综艺", "纪录片"}
WATCH_STATUSES = {"想看", "已看", "弃看", "重看"}
STATUS_COLORS = {
    "想看": "DDEBF7",
    "已看": "E2F0D9",
    "弃看": "E7E6E6",
    "重看": "FCE4D6",
}
MEDIA_ROW_COLORS = {
    "电影": "EAF3FF",
    "电视剧": "E8F4FB",
    "迷你剧": "F1ECFA",
    "综艺": "FFF3E0",
    "纪录片": "FFF9E6",
}


def ensure_columns(ws, header, enabled=True, include_series_columns=False):
    """为旧模板追加可选字段；已有表头不重复创建。"""
    if not enabled:
        return header
    next_col = ws.max_column + 1
    columns = OPTIONAL_COLUMNS if include_series_columns else [
        name for name in OPTIONAL_COLUMNS if name not in ("集数", "季数")
    ]
    for name in columns:
        key = re.sub(r"[\s/]+", "", name)
        if key in header:
            continue
        cell = ws.cell(row=1, column=next_col)
        cell.value = name
        if ws.max_column >= 1:
            src = ws.cell(row=1, column=max(1, next_col - 1))
            cell._style = copy.copy(src._style)
        header[key] = next_col
        next_col += 1
    return header


def as_int(value, field):
    if value in (None, ""):
        return None
    try:
        return int(value)
    except (TypeError, ValueError) as exc:
        raise ValueError(f"{field} 必须是整数") from exc


def as_positive_int(value, field):
    value = as_int(value, field)
    if value is not None and value < 1:
        raise ValueError(f"{field} 必须大于等于 1")
    return value


def as_media_type(value):
    if value in (None, ""):
        return None
    value = {"韩剧": "电视剧", "国剧": "电视剧", "美剧": "电视剧"}.get(str(value).strip(), str(value).strip())
    if value not in MEDIA_TYPES:
        raise ValueError(f"media_type 必须是：{'、'.join(sorted(MEDIA_TYPES))}")
    return value


def as_status(value):
    if value in (None, ""):
        return "想看"
    value = str(value).strip()
    if value not in WATCH_STATUSES:
        raise ValueError(f"status 必须是：{'、'.join(WATCH_STATUSES)}")
    return value


def default_media_type(movie):
    return as_media_type(movie.get("media_type") or ("电视剧" if movie.get("episodes") else "电影"))


def sheet_for_media_type(media_type):
    return "电影收藏" if media_type == "电影" else "电视剧收藏"


def as_rating(value):
    if value in (None, ""):
        return None
    try:
        value = float(value)
    except (TypeError, ValueError) as exc:
        raise ValueError("rating 必须是 0-10 的数字") from exc
    if not 0 <= value <= 10:
        raise ValueError("rating 必须在 0-10 之间")
    return value


def as_date(value, field="date"):
    if value in (None, ""):
        return date.today()
    if isinstance(value, datetime):
        return value.date()
    if isinstance(value, date):
        return value
    try:
        return datetime.strptime(str(value), "%Y-%m-%d").date()
    except ValueError as exc:
        raise ValueError(f"{field} 必须是 YYYY-MM-DD") from exc


def strip_source_tags(text):
    """剥离备注中的片源/画质/字幕描述，保留剧情简介本身。

    常见的冗余片源词：分辨率（1080P/4K/720P）、压制品类（WEB-DL/BDRip/蓝光原盘）、
    字幕/语言（中字/国语/英语/泰语/多字幕）、"资源"字样。
    清洗后若为空字符串则返回 None，让列留空而非填空白。
    """
    if text is None or not str(text).strip():
        return None
    s = str(text).strip()

    # 定义所有需要剥离的片源标签（按长度从长到短，避免部分匹配）
    tags_to_remove = [
        # 分辨率
        '1080Pi', '1080PK', '1080P', '1080p', '720P', '4K', '4k', '480P', '2160P',
        # 压制格式
        '蓝光原盘', 'BDRip', 'bdstrip', 'BD Rip', 'WEB-DL', 'web-dl', 'WEB DL', 'WEBRip', 'webr-rip',
        'HDRip', 'HDTV', 'hdtv', 'CAM', 'TS', 'TC', 'DVDRip', 'dvdrip', 'remux',
        # 字幕/语言
        '中字', '国语', '英语', '泰语', '日语', '韩语', '中文', '日文', '韩文',
        '多字幕', '多国字幕', '原声', '中英字幕', '国语配音', '无字幕', '中英双字',
        '字幕组', '字幕', '配音', '翻译', '译制',
        # 资源相关
        '资源',
    ]

    for tag in tags_to_remove:
        s = s.replace(tag, '')

    # 清理残留的分隔符和空白
    s = re.sub(r'[；;·•\-—]+\s*', ' ', s)  # 分隔符变空格
    s = re.sub(r'\s{2,}', ' ', s)  # 多个空格变一个
    s = s.strip().rstrip(' ,')

    # 清理空括号
    s = re.sub(r'[（(）)]', '', s)

    # 如果只剩下空白或空字符串，返回 None
    if not s:
        return None

    return s


def set_native_hyperlink(cell, value, label):
    """写入可点击的 Excel 原生超链接，同时保留当前单元格底色。"""
    if value in (None, ""):
        return
    value = str(value).strip()
    if not re.match(r"^https?://", value, re.I):
        cell.value = value
        return
    cell.value = label
    cell.hyperlink = value
    font = copy.copy(cell.font)
    font.color = "0563C1"
    font.underline = "single"
    cell.font = font
    alignment = copy.copy(cell.alignment)
    alignment.horizontal = "center"
    alignment.vertical = "center"
    cell.alignment = alignment


def apply_status_style(cell, value):
    """给观看状态添加轻量底色，不改变整行媒体类型底色。"""
    status = str(value or "").strip()
    if status in STATUS_COLORS:
        cell.fill = PatternFill(fill_type="solid", fgColor=STATUS_COLORS[status])
        font = copy.copy(cell.font)
        font.bold = True
        cell.font = font


def apply_media_row_style(ws, row_no, media_type):
    """按媒体类型重设整行底色，避免复制上一行导致颜色串行。"""
    color = MEDIA_ROW_COLORS.get(str(media_type or "").strip())
    if not color:
        return
    fill = PatternFill(fill_type="solid", fgColor=color)
    for cell in ws[row_no]:
        cell.fill = copy.copy(fill)


def ensure_status_controls(ws, c_stat):
    if not c_stat:
        return
    col_letter = get_column_letter(c_stat)
    formula = '"想看,已看,弃看,重看"'
    exists = any(getattr(dv, "formula1", None) == formula for dv in ws.data_validations.dataValidation)
    if not exists:
        dv = DataValidation(type="list", formula1=formula, allow_blank=True)
        dv.error = "请选择：想看、已看、弃看或重看"
        dv.errorTitle = "观看状态无效"
        dv.prompt = "请选择观看状态"
        dv.promptTitle = "观看状态"
        dv.add(f"{col_letter}2:{col_letter}{max(ws.max_row + 100, 100)}")
        ws.add_data_validation(dv)
    for r in range(2, ws.max_row + 1):
        apply_status_style(ws.cell(row=r, column=c_stat), ws.cell(row=r, column=c_stat).value)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--xlsx", required=True)
    ap.add_argument("--json", required=True, help="影片信息 JSON 数组字符串")
    ap.add_argument("--sheet", default=None, help="工作表名；不指定时按媒体类型自动选择")
    ap.add_argument("--force", action="store_true", help="允许写入重复电影名")
    ap.add_argument("--update", action="store_true", help="命中已有条目时更新非空字段，而不是跳过")
    ap.add_argument("--no-schema", action="store_true", help="不自动追加媒体类型/豆瓣ID等可选列")
    args = ap.parse_args()

    movies = json.loads(args.json)
    if isinstance(movies, dict):
        movies = [movies]
    if not movies:
        print(json.dumps({"ok": False, "error": "empty input"}, ensure_ascii=False))
        return 1

    xlsx_path = Path(args.xlsx)
    wb = load_workbook(xlsx_path)

    def _norm_header(s):
        return re.sub(r"[\s/]+", "", str(s))

    def sheet_has_match(sheet, movie):
        headers = {_norm_header(cell.value): cell.column for cell in sheet[1] if cell.value not in (None, "")}
        name_col = headers.get(_norm_header("电影名称"))
        id_col = headers.get(_norm_header("豆瓣ID"))
        target_name = norm(movie.get("name"))
        target_id = str(movie.get("douban_id") or "").strip()
        for row in range(2, sheet.max_row + 1):
            if name_col and norm(sheet.cell(row, name_col).value) == target_name:
                return True
            if target_id and id_col and str(sheet.cell(row, id_col).value or "").strip() == target_id:
                return True
        return False

    # 定位工作表；一批数据必须属于同一媒体类别，避免误写到同一张表。
    if args.sheet:
        if args.sheet not in wb.sheetnames:
            print(json.dumps({"ok": False, "error": f"找不到工作表: {args.sheet}"}, ensure_ascii=False))
            return 1
        ws = wb[args.sheet]
    else:
        implicit_update = args.update and all(not m.get("media_type") and not m.get("episodes") for m in movies)
        if implicit_update:
            matched_sheets = [
                name for name in ("电影收藏", "电视剧收藏")
                if name in wb.sheetnames and any(sheet_has_match(wb[name], movie) for movie in movies)
            ]
            if len(matched_sheets) > 1:
                print(json.dumps({"ok": False, "error": "未指定媒体类型，但条目同时命中电影和电视剧工作表，请使用 --sheet"}, ensure_ascii=False))
                return 1
            if len(matched_sheets) == 1:
                ws = wb[matched_sheets[0]]
            else:
                ws = wb["电影收藏"] if "电影收藏" in wb.sheetnames else wb[wb.sheetnames[0]]
        else:
            target_sheets = {sheet_for_media_type(default_media_type(m)) for m in movies}
            if len(target_sheets) > 1:
                print(json.dumps({"ok": False, "error": "一批数据包含电影和电视剧，请分成两批写入"}, ensure_ascii=False))
                return 1
            target_sheet = target_sheets.pop()
            if target_sheet not in wb.sheetnames:
                print(json.dumps({"ok": False, "error": f"找不到工作表: {target_sheet}"}, ensure_ascii=False))
                return 1
            ws = wb[target_sheet]

    # 表头 → 列号映射（第 1 行）；匹配时归一化：去空格和 "/"，兼容「国家/地区」「国家地区」等写法
    header = {}
    for c in range(1, ws.max_column + 1):
        v = ws.cell(row=1, column=c).value
        if v is not None and str(v).strip():
            header[_norm_header(v)] = c
    header = ensure_columns(
        ws,
        header,
        enabled=not args.no_schema,
        include_series_columns=ws.title == "电视剧收藏",
    )

    def col(*names):
        """按候选名找列号（归一化后匹配）"""
        for n in names:
            if _norm_header(n) in header:
                return header[_norm_header(n)]
        return None

    c_idx  = col("序号")
    c_name = col("电影名称", "片名")
    c_link = col("网盘链接", "链接")
    c_link2 = col("网盘链接2")

    def ensure_second_link(item):
        nonlocal c_link2
        if item.get("link2") in (None, "") or c_link2:
            return
        if args.no_schema:
            raise ValueError("表格缺少网盘链接2列；请允许更新表头或先添加该列")
        c_link2 = ws.max_column + 1
        cell = ws.cell(row=1, column=c_link2, value="网盘链接2")
        cell._style = copy.copy(ws.cell(row=1, column=c_link2 - 1)._style)
    c_code = col("提取码")
    c_country = col("国家地区", "国家")
    c_year = col("年份")
    c_genre = col("类型")
    c_dir  = col("导演")
    c_rate = col("豆瓣评分")
    c_stat = col("观看状态")
    c_date = col("收藏日期")
    c_remark = col("备注")
    c_media = col("媒体类型")
    c_episodes = col("集数")
    c_seasons = col("季数")
    c_douban_id = col("豆瓣ID")
    c_douban_url = col("豆瓣链接")
    c_rating_date = col("评分核验日期")
    if c_name is None or c_link is None:
        print(json.dumps({"ok": False, "error": f"找不到关键列，现有表头: {list(header)}"}, ensure_ascii=False))
        return 1

    ensure_status_controls(ws, c_stat)

    # 修复历史数据中的串色，并为后续新增记录建立唯一的媒体类型配色规则。
    if c_media:
        for r in range(2, ws.max_row + 1):
            apply_media_row_style(ws, r, ws.cell(row=r, column=c_media).value)
            if c_stat:
                apply_status_style(ws.cell(row=r, column=c_stat), ws.cell(row=r, column=c_stat).value)

    def put_link(row_no, cno, value, label):
        if cno and value not in (None, ""):
            set_native_hyperlink(ws.cell(row=row_no, column=cno), value, label)

    # 找最后有内容的数据行，并建立安全查重索引
    last_row, last_serial, existing = 1, 0, {}
    existing_meta = {}
    existing_ids = {}
    for r in range(2, ws.max_row + 1):
        nm = ws.cell(row=r, column=c_name).value
        lk = ws.cell(row=r, column=c_link).value if c_link else None
        if (nm is not None and str(nm).strip()) or (lk is not None and str(lk).strip()):
            last_row = r
            if c_idx:
                sv = ws.cell(row=r, column=c_idx).value
                try:
                    last_serial = max(last_serial, int(sv))
                except (TypeError, ValueError):
                    pass
            if nm:
                key = norm(nm)
                existing.setdefault(key, []).append(r)
                existing_meta[r] = {
                    "year": ws.cell(row=r, column=c_year).value if c_year else None,
                    "media_type": ws.cell(row=r, column=c_media).value if c_media else None,
                }
            if c_douban_id and ws.cell(row=r, column=c_douban_id).value:
                existing_ids.setdefault(str(ws.cell(row=r, column=c_douban_id).value).strip(), []).append(r)

    written, skipped = [], []
    for m in movies:
        name = str(m.get("name") or "").strip()
        if not name:
            skipped.append({"movie": m, "reason": "缺少电影名"})
            continue
        key = norm(name)
        douban_id = str(m.get("douban_id") or "").strip()
        media_type = as_media_type(m.get("media_type"))
        year = as_int(m.get("year"), "year")
        if douban_id:
            candidate_rows = existing_ids.get(douban_id, [])
        else:
            candidate_rows = existing.get(key, [])
            if len(candidate_rows) > 1 and (year is not None or media_type):
                candidate_rows = [
                    r for r in candidate_rows
                    if (year is None or existing_meta[r]["year"] == year)
                    and (not media_type or existing_meta[r]["media_type"] == media_type)
                ]
        if len(candidate_rows) > 1:
            skipped.append({"movie": name, "reason": "匹配到多条记录，请先检查重复豆瓣 ID 或确认影片版本"})
            continue
        matched_row = candidate_rows[0] if candidate_rows else None
        if matched_row and args.update:
            ensure_second_link(m)
            def update(cno, val):
                if cno and val not in (None, ""):
                    ws.cell(row=matched_row, column=cno).value = val
            update(c_name, name)
            update(c_country, m.get("country"))
            update(c_year, year)
            update(c_genre, m.get("genre"))
            update(c_dir, m.get("director"))
            update(c_rate, as_rating(m.get("rating")))
            if c_stat and m.get("status") not in (None, ""):
                update(c_stat, as_status(m.get("status")))
                apply_status_style(ws.cell(row=matched_row, column=c_stat), ws.cell(row=matched_row, column=c_stat).value)
            if c_link and m.get("link") not in (None, ""):
                set_native_hyperlink(ws.cell(row=matched_row, column=c_link), m.get("link"), "打开网盘")
            if c_link2 and m.get("link2") not in (None, ""):
                set_native_hyperlink(ws.cell(row=matched_row, column=c_link2), m.get("link2"), "打开网盘2")
            update(c_code, m.get("code"))
            update(c_media, media_type)
            update(c_episodes, as_positive_int(m.get("episodes"), "episodes"))
            update(c_seasons, as_positive_int(m.get("seasons"), "seasons"))
            update(c_douban_id, douban_id)
            if c_douban_url and m.get("douban_url") not in (None, ""):
                set_native_hyperlink(ws.cell(row=matched_row, column=c_douban_url), m.get("douban_url"), "打开豆瓣")
            update(c_remark, strip_source_tags(m.get("remark")))
            if c_rating_date and m.get("rating") not in (None, ""):
                ws.cell(row=matched_row, column=c_rating_date).value = as_date(m.get("rating_date"), "rating_date")
                ws.cell(row=matched_row, column=c_rating_date).number_format = "yyyy-mm-dd"
            if c_date and m.get("date") not in (None, ""):
                ws.cell(row=matched_row, column=c_date).value = as_date(m["date"])
                ws.cell(row=matched_row, column=c_date).number_format = "yyyy-mm-dd"
            if c_media:
                apply_media_row_style(ws, matched_row, ws.cell(row=matched_row, column=c_media).value)
                if c_stat:
                    apply_status_style(ws.cell(row=matched_row, column=c_stat), ws.cell(row=matched_row, column=c_stat).value)
            written.append({"row": matched_row, "name": name, "action": "updated"})
            continue
        if matched_row and not args.force:
            skipped.append({"movie": name, "reason": f"已存在于第 {matched_row} 行（查重命中，可用 --update 更新）"})
            continue

        ensure_second_link(m)
        row = last_row + 1
        src_row = last_row  # 样式来源行
        # 整行复制上一数据行样式（字体/填充/边框/对齐/数字格式）
        for c in range(1, ws.max_column + 1):
            src = ws.cell(row=src_row, column=c)
            dst = ws.cell(row=row, column=c)
            dst._style = copy.copy(src._style)

        def put(cno, val):
            if cno:
                ws.cell(row=row, column=cno).value = val

        put(c_idx, last_serial + 1)
        put(c_name, name)
        put(c_country, m.get("country"))
        put(c_year, year)
        put(c_genre, m.get("genre"))
        put(c_dir, m.get("director"))
        rt = as_rating(m.get("rating"))
        put(c_rate, rt)
        status = as_status(m.get("status"))
        put(c_stat, status)
        if c_stat:
            apply_status_style(ws.cell(row=row, column=c_stat), status)
        dt = as_date(m.get("date"))
        if c_date:
            cd = ws.cell(row=row, column=c_date)
            cd.value = dt
            cd.number_format = "yyyy-mm-dd"
        put_link(row, c_link, m.get("link"), "打开网盘")
        put_link(row, c_link2, m.get("link2"), "打开网盘2")
        put(c_code, m.get("code"))
        normalized_media_type = media_type or default_media_type(m)
        put(c_media, normalized_media_type)
        put(c_episodes, as_positive_int(m.get("episodes"), "episodes"))
        put(c_seasons, as_positive_int(m.get("seasons"), "seasons"))
        put(c_douban_id, douban_id or None)
        put_link(row, c_douban_url, m.get("douban_url"), "打开豆瓣")
        if c_rating_date and rt is not None:
            ws.cell(row=row, column=c_rating_date).value = as_date(m.get("rating_date"), "rating_date")
            ws.cell(row=row, column=c_rating_date).number_format = "yyyy-mm-dd"
        # 备注清洗：只保留剧情简介，剥离片源/画质/字幕描述
        raw_remark = m.get("remark")
        put(c_remark, strip_source_tags(raw_remark))
        if c_media:
            apply_media_row_style(ws, row, normalized_media_type)
            if c_stat:
                apply_status_style(ws.cell(row=row, column=c_stat), status)

        written.append({"row": row, "name": name, "serial": last_serial + 1})
        existing.setdefault(key, []).append(row)
        existing_meta[row] = {"year": year, "media_type": normalized_media_type}
        if douban_id:
            existing_ids.setdefault(douban_id, []).append(row)
        last_row, last_serial = row, last_serial + 1

    if not written:
        wb.close()
        print(json.dumps({"ok": True, "status": "no_changes", "saved_to": None,
                          "written": written, "skipped": skipped}, ensure_ascii=False, indent=2))
        return 0

    if last_row >= 1:
        ws.auto_filter.ref = f"A1:{get_column_letter(ws.max_column)}{last_row}"

    # 原子保存；被占用时不生成容易混淆的 _new 副本
    saved = str(xlsx_path)
    status = "ok"
    temp_path = None
    try:
        fd, temp_name = tempfile.mkstemp(prefix=xlsx_path.stem + ".", suffix=".tmp.xlsx", dir=xlsx_path.parent)
        os.close(fd)
        temp_path = Path(temp_name)
        wb.save(temp_path)
        # Validate the staged file before replacing the original workbook.
        wb.close()
        check_wb = load_workbook(temp_path, read_only=True, data_only=False)
        try:
            check_ws = check_wb[ws.title]
            for item in written:
                if check_ws.cell(row=item["row"], column=c_name).value != item["name"]:
                    raise ValueError(f"保存前复核失败：第 {item['row']} 行名称与预期不符")
        finally:
            check_wb.close()
        os.replace(temp_path, xlsx_path)
    except PermissionError:
        status = "LOCKED"
    except Exception as e:
        status = f"error:{type(e).__name__}"
    finally:
        wb.close()
        if temp_path and temp_path.exists():
            temp_path.unlink()

    print(json.dumps({
        "ok": status == "ok", "status": status, "saved_to": saved if status == "ok" else None,
        "written": written, "skipped": skipped,
    }, ensure_ascii=False, indent=2))
    return 0 if status == "ok" else 1


if __name__ == "__main__":
    sys.exit(main())
