# -*- coding: utf-8 -*-
"""
Scrape TBMT (dauthau.asia) -> JSON có thêm mã TBMT (IB........-..)
Yêu cầu: pip install requests beautifulsoup4 lxml
"""

import re
import json
import requests
from bs4 import BeautifulSoup

URL = ("https://dauthau.asia/thongbao/moithau/?q=Thi%C3%AAn+Nga+H%E1%BA%A3i+%C3%82u&type_search=1&type_info=1"
       "&type_info3=1&ketqua_luachon_tochuc_dgts=0&sfrom=20%2F08%2F2025&sto=05%2F09%2F2025&is_advance=1"
       "&is_province=0&is_kqlcnt=0&q2=Li%C3%AAn+doanh+Vi%E1%BB%87t-Nga+Vietsovpetro&type_choose_id=0&type_choose_id=0"
       "&search_idprovincekq=1&search_idprovince_khtt=1&goods_2=0&searchkind=0&type_view_open=0&sl_nhathau=0"
       "&sl_nhathau_cgtt=0&search_idprovince=1&type_org=1&goods=0&cat=0&keyword_id_province=0&search_keyword_id_province=1"
       "&oda=0&khlcnt=0&search_rq_province=-1&search_rq_province=1&rq_form_value=0&searching=1")

OUTPUT_JSON = "moi_thau_ab.json"

HEADERS = {
    "User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) "
                  "AppleWebKit/537.36 (KHTML, like Gecko) Chrome/119.0 Safari/537.36"
}

def find_tbmt_table(soup: BeautifulSoup):
    """Tìm bảng có các tiêu đề chứa 'GÓI THẦU', 'NGÀY ĐĂNG TẢI', 'ĐÓNG THẦU'."""
    for table in soup.select("table"):
        ths = [th.get_text(strip=True).upper() for th in table.select("thead th")]
        if not ths:
            ths = [th.get_text(strip=True).upper() for th in table.select("tr th")]
        if {"GÓI THẦU", "NGÀY ĐĂNG TẢI", "ĐÓNG THẦU"} <= set(ths):
            idx = {name: ths.index(name) for name in ["GÓI THẦU", "NGÀY ĐĂNG TẢI", "ĐÓNG THẦU"]}
            return table, idx
    return None, None

# regex nhận diện mã TBMT kiểu IB2500330944-02 (đuôi -02 có/không đều được)
RE_IB_ANYWHERE = re.compile(r"IB\d{10}(?:-\d+)?", flags=re.I)

# Các pattern để nhận diện dòng "mã" (không phải tên gói)
RE_IB_LINE = re.compile(r"^\(?\s*IB\d{10}(?:-\d+)?\s*\)?$", flags=re.I)
RE_DVN_LINE = re.compile(r"^\(?\s*DVN[-A-Z0-9/_.()]+?\s*\)?$", flags=re.I)

def is_code_line(s: str) -> bool:
    return bool(RE_IB_LINE.match(s)) or bool(RE_DVN_LINE.match(s))

def normalize_space(s: str) -> str:
    s = re.sub(r"\s+", " ", s, flags=re.UNICODE)
    return s.lstrip("_–-• ").strip()

def extract_ma_tbmt(td) -> str:
    """Trích mã TBMT (IB...) từ cột GÓI THẦU (ưu tiên text, fallback href/thẻ con)."""
    text = td.get_text(" ", strip=True)
    m = RE_IB_ANYWHERE.search(text)
    if m:
        return m.group(0).upper()
    # Fallback: tìm trong href/title của các thẻ a
    for a in td.select("a[href]"):
        src = (a.get_text(" ", strip=True) or "") + " " + (a.get("href") or "") + " " + (a.get("title") or "")
        m = RE_IB_ANYWHERE.search(src)
        if m:
            return m.group(0).upper()
    return ""

def extract_ten_goi(td) -> str:
    """
    Lấy tên gói thầu ổn định:
    - Lấy theo dòng
    - Bỏ các dòng là mã (IB..., DVN-VT...)
    - Ưu tiên dòng có chữ thường/TV; lấy dòng dài nhất để tránh mảnh vụn như "/3164)"
    """
    raw = td.get_text(separator="\n", strip=True)
    lines = [normalize_space(ln) for ln in raw.split("\n") if ln.strip()]
    cand = [ln for ln in lines if ln and not is_code_line(ln)]
    cand_lower = [ln for ln in cand if re.search(r"[a-zà-ỹ]", ln, flags=re.IGNORECASE)]
    if cand_lower:
        return max(cand_lower, key=len)
    return max(cand, key=len) if cand else ""

def scrape_to_json(url: str, out_json: str):
    resp = requests.get(url, headers=HEADERS, timeout=30)
    resp.raise_for_status()
    soup = BeautifulSoup(resp.text, "lxml")

    table, idx = find_tbmt_table(soup)
    if not table:
        raise RuntimeError("Không tìm thấy bảng 'THÔNG BÁO MỜI THẦU' có các cột yêu cầu.")

    rows = table.select("tbody tr")
    results = []
    for tr in rows:
        tds = tr.find_all("td")
        if len(tds) < max(idx.values()) + 1:
            continue

        ma_tbmt  = extract_ma_tbmt(tds[idx["GÓI THẦU"]])
        ten_goi  = extract_ten_goi(tds[idx["GÓI THẦU"]])
        ngay_dang = normalize_space(tds[idx["NGÀY ĐĂNG TẢI"]].get_text(" ", strip=True))
        dong_thau = normalize_space(tds[idx["ĐÓNG THẦU"]].get_text(" ", strip=True))

        if ten_goi or ma_tbmt:
            results.append({
                "ma_tbmt": ma_tbmt,                  # <-- THÊM TRƯỜNG NÀY
                "noi_dung": ten_goi,
                "ngay_dang_tai": ngay_dang,
                "ngay_dong_thau": dong_thau
            })

    if not results:
        raise RuntimeError("Không trích được dòng nào. Có thể trang yêu cầu đăng nhập hoặc cấu trúc HTML thay đổi.")

    with open(out_json, "w", encoding="utf-8") as f:
        json.dump(results, f, ensure_ascii=False, indent=2)

    print(f"Đã lưu {len(results)} item vào: {out_json}")

if __name__ == "__main__":
    scrape_to_json(URL, OUTPUT_JSON)
