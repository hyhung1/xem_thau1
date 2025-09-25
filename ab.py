# -*- coding: utf-8 -*-
"""
Trích danh sách 'Thông báo đấu thầu' trên https://tender.vietsov.com.vn/Pages/Home.aspx
và lưu ra 3 JSON:
- vsp_tenders_all.json: tất cả gói thầu
- vsp_tenders_today.json: gói có ngày 'từ' hoặc 'đến' trùng hôm nay (UTC+7)
- vsp_tenders_keywords.json: gói chứa bất kỳ từ khóa chỉ định (so khớp bỏ dấu, không phân biệt hoa/thường)

Các trường mỗi bản ghi:
- ma_tbmht: mã bắt đầu bằng DV- hoặc VT- (trích từ tiêu đề)
- noi_dung: tiêu đề/nội dung gói
- thoi_gian_sua_tbmht: mốc 'từ' trong dòng "Thời gian bán HSMT từ: ... đến: ..."
- thoi_diem_dong_thau: mốc 'đến' trong dòng "Thời gian bán HSMT từ: ... đến: ..."

Yêu cầu:
    pip install requests beautifulsoup4 lxml
"""

import re
import json
import sys
import time
import unicodedata
from typing import List, Dict, Optional
from datetime import datetime, timedelta, timezone

import requests
from bs4 import BeautifulSoup

URL = "https://tender.vietsov.com.vn/Pages/Home.aspx"

OUT_ALL = "vsp_tenders_all.json"
OUT_TODAY = "vsp_tenders_today.json"
OUT_KEYWORDS = "vsp_tenders_keywords.json"

# Regex tìm mã gói thầu bắt đầu bằng DV- hoặc VT-
RE_MA = re.compile(r"\b(?:(DV|VT)-[0-9A-Za-z./-]+)", re.UNICODE)

# Regex bắt nhóm thời gian "từ ... đến ..."
RE_TIME = re.compile(
    r"Thời\s*gia?n\s*bán\s*HSMT\s*từ:\s*(.*?)\s*đến:\s*(.*)",
    re.IGNORECASE | re.UNICODE,
)

# Bóc ngày dd/mm/yyyy trong chuỗi (dự phòng nếu parse datetime không được)
RE_DATE = re.compile(r"(\d{1,2}/\d{1,2}/\d{4})")

# Danh sách từ khóa (bạn đưa)
RAW_KEYWORDS = [
    "Kình Ngư Trắng Nam", "KNT", "KNTN",
    "Thiên Nga Hải Âu", "TNHA",
    "liên lạc", "telecom", "điện thoại",
    "CCTV", "Radio", "truyền dẫn",
    "fire", "báo cháy",
]

def vn_tz():
    # UTC+7 cho VN; không cần zoneinfo (hoạt động tốt từ Python 3.8)
    return timezone(timedelta(hours=7))

def normalize_no_accent(s: str) -> str:
    """Bỏ dấu tiếng Việt, chuyển lower để so khớp không dấu/không phân biệt hoa thường."""
    s = unicodedata.normalize("NFD", s)
    s = "".join(ch for ch in s if unicodedata.category(ch) != "Mn")
    return s.lower()

KEYWORDS_NORM = [normalize_no_accent(k) for k in RAW_KEYWORDS]

def fetch_html(url: str, retries: int = 3, timeout: int = 20) -> str:
    headers = {
        "User-Agent": (
            "Mozilla/5.0 (Windows NT 10.0; Win64; x64) "
            "AppleWebKit/537.36 (KHTML, like Gecko) "
            "Chrome/120.0.0.0 Safari/537.36"
        ),
        "Accept-Language": "vi,vi-VN;q=0.9,en;q=0.8",
    }
    last_err = None
    for _ in range(retries):
        try:
            resp = requests.get(url, headers=headers, timeout=timeout)
            resp.raise_for_status()
            resp.encoding = resp.apparent_encoding or "utf-8"
            return resp.text
        except Exception as e:
            last_err = e
            time.sleep(1.0)
    raise SystemExit(f"Không thể tải trang: {last_err}")

def extract_ma_tbmht(text: str) -> Optional[str]:
    """Tìm mã gói bắt đầu bằng DV- hoặc VT- trong tiêu đề."""
    m = RE_MA.search(text or "")
    if not m:
        return None
    code = m.group(0).strip()
    return code.rstrip(").,;")

def parse_time_range_node(text_node) -> Optional[tuple]:
    """
    Nhận vào một text node/parent text có chứa 'Thời gian bán HSMT ...'
    Trả về (tg_tu, tg_den) dạng string nguyên gốc nếu khớp, ngược lại None.
    """
    raw = " ".join(text_node.split()) if isinstance(text_node, str) else ""
    m = RE_TIME.search(raw)
    if not m and hasattr(text_node, "parent"):
        parent_text = " ".join(text_node.parent.get_text(separator=" ").split())
        m = RE_TIME.search(parent_text)
    if not m:
        return None
    tg_tu = m.group(1).strip()
    tg_den = m.group(2).strip()
    return tg_tu, tg_den

def parse_tenders(html: str) -> List[Dict[str, Optional[str]]]:
    soup = BeautifulSoup(html, "lxml")
    time_nodes = soup.find_all(
        string=lambda s: isinstance(s, str) and "Thời" in s and "HSMT" in s
    )

    results = []
    seen = set()

    for s in time_nodes:
        parsed = parse_time_range_node(s)
        if not parsed:
            continue
        tg_tu, tg_den = parsed

        # Lấy tiêu đề gói từ thẻ <a> gần nhất phía trước
        a_tag = s.find_previous("a")
        title = a_tag.get_text(strip=True) if (a_tag and a_tag.get_text(strip=True)) else None
        if not title:
            prev_block = s.find_previous(["p", "div", "li", "span"])
            title = prev_block.get_text(strip=True) if prev_block else None
        if not title:
            continue

        # Chống trùng
        key = (title, tg_tu, tg_den)
        if key in seen:
            continue
        seen.add(key)

        ma = extract_ma_tbmht(title)
        results.append(
            {
                "ma_tbmht": ma,
                "noi_dung": title,
                "thoi_gian_sua_tbmht": tg_tu,
                "thoi_diem_dong_thau": tg_den,
            }
        )
    return results

# ==== Xử lý 'Hôm nay' ====

def parse_vn_datetime(dt_str: str) -> Optional[datetime]:
    """
    Parse chuỗi thời gian kiểu 'dd/mm/yyyy HH:MM:SS SA/CH' hoặc 'dd/mm/yyyy HH:MM SA/CH'
    Trả về datetime (UTC+7), nếu không parse được trả None.
    """
    if not dt_str:
        return None
    s = dt_str.strip()

    # Chuẩn hóa: thay SA -> AM, CH -> PM để dễ parse
    s = s.replace(" SA", " AM").replace(" CH", " PM")
    s = s.replace("sa", " AM").replace("ch", " PM")

    # Thử nhiều pattern
    patterns = [
        "%d/%m/%Y %I:%M:%S %p",  # 12-giờ có giây
        "%d/%m/%Y %I:%M %p",     # 12-giờ không giây
        "%d/%m/%Y %H:%M:%S",     # 24-giờ có giây
        "%d/%m/%Y %H:%M",        # 24-giờ không giây
        "%d/%m/%Y",              # chỉ ngày
    ]
    for fmt in patterns:
        try:
            dt = datetime.strptime(s, fmt)
            # Gắn tz VN
            return dt.replace(tzinfo=vn_tz())
        except Exception:
            continue
    return None

def is_same_date_vn(dt_str: str, day: datetime) -> bool:
    """
    So sánh phần "ngày" của dt_str với day (đã có tz VN).
    Fallback: nếu không parse được, so khớp theo regex dd/mm/yyyy.
    """
    dt = parse_vn_datetime(dt_str)
    if dt:
        return dt.date() == day.date()

    # fallback: trích dd/mm/yyyy trong chuỗi
    m = RE_DATE.search(dt_str or "")
    if m:
        d, mth, y = m.group(1).split("/")
        try:
            d0 = datetime(int(y), int(mth), int(d), tzinfo=vn_tz())
            return d0.date() == day.date()
        except Exception:
            return False
    return False

def filter_today(items: List[Dict[str, Optional[str]]], today_dt: datetime) -> List[Dict[str, Optional[str]]]:
    """Giữ các gói có ngày 'từ' hoặc 'đến' trùng hôm nay theo VN (UTC+7)."""
    out = []
    for it in items:
        tu = it.get("thoi_gian_sua_tbmht") or ""
        den = it.get("thoi_diem_dong_thau") or ""
        if is_same_date_vn(tu, today_dt) or is_same_date_vn(den, today_dt):
            out.append(it)
    return out

# ==== Lọc theo từ khóa (bỏ dấu, không phân biệt hoa/thường) ====

def match_keywords(item: Dict[str, Optional[str]]) -> bool:
    hay = " ".join(
        x for x in [item.get("noi_dung") or "", item.get("ma_tbmht") or ""]
    )
    norm = normalize_no_accent(hay)
    return any(k in norm for k in KEYWORDS_NORM)

def filter_by_keywords(items: List[Dict[str, Optional[str]]]) -> List[Dict[str, Optional[str]]]:
    return [it for it in items if match_keywords(it)]

# ==== Ghi tệp JSON ====

def write_json(path: str, data) -> None:
    with open(path, "w", encoding="utf-8") as f:
        json.dump(data, f, ensure_ascii=False, indent=2)

def main():
    html = fetch_html(URL)
    all_items = parse_tenders(html)

    # Hôm nay theo giờ VN
    now_vn = datetime.now(vn_tz())
    today_items = filter_today(all_items, now_vn)

    # Theo từ khóa
    keyword_items = filter_by_keywords(all_items)

    write_json(OUT_ALL, all_items)
    write_json(OUT_TODAY, today_items)
    write_json(OUT_KEYWORDS, keyword_items)

    print(f"Đã lưu {len(all_items)} gói vào {OUT_ALL}")
    print(f"Hôm nay có {len(today_items)} gói -> {OUT_TODAY}")
    print(f"Gói khớp từ khóa: {len(keyword_items)} -> {OUT_KEYWORDS}")

    # In thử 1-2 dòng mẫu cho mỗi nhóm
    for label, arr in [("ALL", all_items), ("TODAY", today_items), ("KEYWORDS", keyword_items)]:
        print(f"\n== {label} (preview) ==")
        for row in arr[:2]:
            print(row)

if __name__ == "__main__":
    try:
        main()
    except Exception as exc:
        print(f"Lỗi: {exc}", file=sys.stderr)
        sys.exit(1)
