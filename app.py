import re


def detect_amount_column(page, default_left=495.0, default_right=565.0):
    rects = page.search_for("AMOUNT")
    if not rects:
        return default_left, default_right
    r = rects[0]
    return max(r.x0 - 5.0, 420.0), max(r.x1 + 10.0, r.x0 + 65.0)


def find_item_rows(page, item_col_max_x=95.0):
    """只搵左邊 ITEM 欄嘅項目代號（例如 A, A1, B1, 1, 1.1），每個 Item 只取一個 y 位置"""
    words = page.get_text("words")
    item_pattern = re.compile(r"^[A-Z]?\d+(\.\d+)?$|^[A-Z]$")
    rows = []

    for w in sorted(words, key=lambda x: (x[1], x[0])):
        x0, y0, x1, y1, text = w[0], w[1], w[2], w[3], w[4].strip()
        if y0 < 95:  # 跳過表頭
            continue
        if x0 <= item_col_max_x and item_pattern.match(text):
            y_mid = (y0 + y1) / 2.0
            if not rows or abs(rows[-1][1] - y_mid) > 10.0:
                rows.append((text, y_mid))
    return rows
