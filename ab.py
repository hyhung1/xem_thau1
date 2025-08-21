# -*- coding: utf-8 -*-
"""
Trích tên các gói thầu (Thông báo mời thầu) của Vietsovpetro từ dauthau.asia
và lưu vào file TXT (mỗi dòng 1 gói).
Yêu cầu: pip install requests beautifulsoup4 lxml
"""

import re
import os
import requests
from bs4 import BeautifulSoup

URL = ("https://dauthau.asia/thongbao/moithau/?q=Li%C3%AAn+doanh+Vi%E1%BB%87t-Nga+Vietsovpetro"
       "&type_search=1&type_info=1&type_info3=1&ketqua_luachon_tochuc_dgts=0&sfrom=21%2F08%2F2025&sto=21%2F08%2F2025"
       "&is_advance=0&is_province=0&is_kqlcnt=0&type_choose_id=0&type_choose_id=0&search_idprovincekq=1&search_idprovince_khtt=1"
       "&goods_2=0&searchkind=0&type_view_open=0&sl_nhathau=0&sl_nhathau_cgtt=0&search_idprovince=1&type_org=1&goods=0&cat=0"
       "&keyword_id_province=0&search_keyword_id_province=1&oda=0&khlcnt=0&search_rq_province=-1&search_rq_province=1&rq_form_value=0&searching=1")

OUTPUT_TXT = "vietsovpetro_tbmt2.txt"

HEADERS = {
    # Header nhẹ để tránh bị chặn truy cập đơn giản
    "User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/119 Safari/537.36",
    "Accept-Language": "vi,vi-VN;q=0.9,en;q=0.8",
}


def clean_text(s: str) -> str:
    s = re.sub(r"\s+", " ", s or "").strip()
    return s


def extract_titles_from_table(soup: BeautifulSoup):
    """Chiến lược 1: Trang dạng bảng (như ảnh bạn gửi)."""
    titles = []
    for tr in soup.select("table tr"):
        tds = tr.find_all("td")
        if not tds:
            continue
        # Cột đầu thường chứa mã gói (IB...) + tiêu đề gói (anchor dài hơn)
        links = tds[0].find_all("a", href=True)
        if not links:
            continue

        # Lấy anchor có text dài nhất và không phải mã 'IB...'
        best = ""
        for a in links:
            txt = clean_text(a.get_text())
            if not txt:
                continue
            if re.match(r"^IB\d{9,}-\d{2}$", txt):  # lọc mã gói
                continue
            if len(txt) > len(best):
                best = txt

        if best and len(best) >= 10:
            titles.append(best)

    return titles


def extract_titles_from_cards(soup: BeautifulSoup):
    """Chiến lược 2: Nếu trang hiển thị dạng 'thẻ' thay vì bảng."""
    titles = []
    # đoán các selector thường gặp
    candidates = soup.select(
        ".list-package-item a, .package-name a, .pkg-name a, .title a, h3 a"
    )
    for a in candidates:
        txt = clean_text(a.get_text())
        if not txt:
            continue
        if re.match(r"^IB\d{9,}-\d{2}$", txt):
            continue
        # loại các link không phải tiêu đề gói
        if len(txt) >= 10:
            titles.append(txt)
    return titles


def dedup_keep_order(items):
    seen = set()
    out = []
    for x in items:
        if x not in seen:
            seen.add(x)
            out.append(x)
    return out


def fetch_titles(url: str):
    resp = requests.get(url, headers=HEADERS, timeout=30)
    resp.raise_for_status()
    soup = BeautifulSoup(resp.text, "lxml")

    titles = extract_titles_from_table(soup)
    if not titles:
        titles = extract_titles_from_cards(soup)

    titles = [clean_text(t) for t in titles]
    titles = [t for t in titles if t]          # bỏ rỗng
    titles = dedup_keep_order(titles)

    return titles


def main():
    titles = fetch_titles(URL)
    if not titles:
        print("⚠️ Không tìm thấy tiêu đề gói thầu nào. Có thể trang yêu cầu đăng nhập/JS.")
        return

    with open(OUTPUT_TXT, "w", encoding="utf-8") as f:
        for t in titles:
            f.write(t + "\n")

    print(f"✅ Đã lưu {len(titles)} gói thầu vào: {os.path.abspath(OUTPUT_TXT)}")
    # In thử vài dòng đầu
    for i, t in enumerate(titles[:5], 1):
        print(f"{i:02d}. {t}")


if __name__ == "__main__":
    main()
