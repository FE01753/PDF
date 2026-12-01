import fitz  # PyMuPDF

# ================= 設定區（按你份 PDF 調整） =================
INPUT_PDF = "template.pdf"
OUTPUT_PDF = "fillable_quote.pdf"

# 目標頁數（0-based index；例如第 1 頁填 0）
TARGET_PAGE = 0

# 每行用來定位 y 坐標嘅左邊文字，最後一格為 Sub Total 顯示位置
ITEM_LABELS = [
    "From page OPTA/1",
    "From page OPTA/2",
    "From page OPTA/3",
    "From page OPTA/4",
    "From page OPTA/5",
    "From page OPTA/6",
    "From page OPTA/7",
    "From page OPTA/8",
    "From page OPTA/9",
]
SUBTOTAL_ANCHOR_TEXT = "From page OPTA/9"  # Sub Total 框放喺呢行下方（亦可改用專屬文字定位）

# Amount HK$ 欄嘅文字框水平範圍（points）
FIELD_X_LEFT = 445.0
FIELD_X_RIGHT = 520.0
FIELD_HEIGHT = 16.0
SUBTOTAL_OFFSET_Y = 24.0  # Sub Total 框喺 SUBTOTAL_ANCHOR_TEXT 向下移幾多 pt

FONT_NAME = "Helv"
FONT_SIZE = 10.0
# ===============================================================


def add_number_field(page, rect, field_name, default_val="0", read_only=False):
    widget = fitz.Widget()
    widget.field_name = field_name
    widget.field_type = fitz.PDF_WIDGET_TYPE_TEXT
    widget.rect = rect
    widget.text_font = FONT_NAME
    widget.text_fontsize = FONT_SIZE
    widget.text_color = (0, 0, 0)
    widget.fill_color = (1, 1, 1)
    widget.border_color = (0.7, 0.7, 0.7)
    widget.border_width = 0.5
    widget.text_align = fitz.TEXT_ALIGN_RIGHT
    widget.field_value = default_val
    if read_only:
        widget.field_flags |= fitz.PDF_FIELD_IS_READ_ONLY

    # 離開欄位時自動格式化做千分位（例如 595,400）
    if not read_only:
        widget.script_blur = (
            "var v = event.value.replace(/,/g, '').trim();"
            "if (v !== '' && !isNaN(v)) {"
            "  event.value = Number(v).toLocaleString('en-US', {maximumFractionDigits: 2});"
            "} else if (v === '') {"
            "  event.value = '0';"
            "}"
        )

    page.add_widget(widget)


def main():
    doc = fitz.open(INPUT_PDF)
    page = doc[TARGET_PAGE]

    item_field_names = []

    for idx, label in enumerate(ITEM_LABELS, start=1):
        rects = page.search_for(label)
        if not rects:
            print(f"[警告] 搵唔到文字：'{label}'，已略過。")
            continue

        r = rects[0]
        y_center = (r.y0 + r.y1) / 2.0
        box_rect = fitz.Rect(
            FIELD_X_LEFT,
            y_center - FIELD_HEIGHT / 2.0,
            FIELD_X_RIGHT,
            y_center + FIELD_HEIGHT / 2.0,
        )

        fname = f"amt_p{TARGET_PAGE + 1}_item_{idx}"
        item_field_names.append(fname)
        add_number_field(page, box_rect, fname, default_val="0", read_only=False)

    # 建立 Sub Total 文字框
    sub_rects = page.search_for(SUBTOTAL_ANCHOR_TEXT)
    if sub_rects and item_field_names:
        sr = sub_rects[0]
        sub_y_center = ((sr.y0 + sr.y1) / 2.0) + SUBTOTAL_OFFSET_Y
        sub_rect = fitz.Rect(
            FIELD_X_LEFT,
            sub_y_center - FIELD_HEIGHT / 2.0,
            FIELD_X_RIGHT,
            sub_y_center + FIELD_HEIGHT / 2.0,
        )

        # 組合 PDF JavaScript 加總所有 item 欄位
        sum_expr = " + ".join(
            [
                f"(Number((this.getField('{name}') ? this.getField('{name}').value : '0').toString().replace(/,/g, '')) || 0)"
                for name in item_field_names
            ]
        )
        js_calc = (
            f"var total = {sum_expr};"
            "event.value = Number(total).toLocaleString('en-US', {maximumFractionDigits: 2});"
        )

        sub_widget = fitz.Widget()
        sub_widget.field_name = f"subtotal_p{TARGET_PAGE + 1}"
        sub_widget.field_type = fitz.PDF_WIDGET_TYPE_TEXT
        sub_widget.rect = sub_rect
        sub_widget.text_font = FONT_NAME
        sub_widget.text_fontsize = FONT_SIZE
        sub_widget.text_color = (0, 0, 0)
        sub_widget.fill_color = (0.96, 0.96, 0.96)
        sub_widget.border_color = (0.4, 0.4, 0.4)
        sub_widget.border_width = 0.8
        sub_widget.text_align = fitz.TEXT_ALIGN_RIGHT
        sub_widget.field_value = "0"
        sub_widget.field_flags |= fitz.PDF_FIELD_IS_READ_ONLY
        sub_widget.script_calculate = js_calc

        page.add_widget(sub_widget)

        # 確保 PDF 計算順序包含 Sub Total 欄位
        doc.set_metadata(doc.metadata)

    doc.save(OUTPUT_PDF)
    doc.close()
    print(f"完成！已產生可填寫 PDF：{OUTPUT_PDF}")


if __name__ == "__main__":
    main()
