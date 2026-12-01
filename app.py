import fitz  # PyMuPDF
import streamlit as st

st.set_page_config(page_title="PDF 填價錢工具", layout="centered")
st.title("PDF 金額輸入框 & Sub Total 產生器")

# 1. 上傳底版 PDF
uploaded_pdf = st.file_uploader("1. 上傳 PDF", type=["pdf"])

# 2. 輸入每行 Item 文字（一行一個）
labels_text = st.text_area(
    "2. 每行輸入一個 Item 定位文字（一行一個）",
    value="\n".join([f"From page OPTA/{i}" for i in range(1, 10)]),
    height=170,
)

# 3. Sub Total 放喺邊行下面
subtotal_anchor = st.text_input(
    "3. Sub Total 參考行文字（放喺呢行下方）",
    value="From page OPTA/9",
)

# 預設常用位置（唔使次次改；要微調先開嚟改）
with st.expander("位置微調（預設已啱用，唔使理住）"):
    page_num = st.number_input("頁數（由 1 開始）", min_value=1, value=1, step=1)
    field_x_left = st.number_input("左邊界 X", value=445.0, step=5.0)
    field_x_right = st.number_input("右邊界 X", value=520.0, step=5.0)
    subtotal_offset_y = st.number_input("Sub Total 向下距離 (pt)", value=24.0, step=2.0)

field_height = 16.0
font_size = 10.0


def add_amount_box(page, rect, field_name, read_only=False):
    w = fitz.Widget()
    w.field_name = field_name
    w.field_type = fitz.PDF_WIDGET_TYPE_TEXT
    w.rect = rect
    w.text_font = "Helv"
    w.text_fontsize = font_size
    w.text_color = (0, 0, 0)
    w.fill_color = (1, 1, 1) if not read_only else (0.96, 0.96, 0.96)
    w.border_color = (0.7, 0.7, 0.7) if not read_only else (0.4, 0.4, 0.4)
    w.border_width = 0.5 if not read_only else 0.8
    w.text_align = fitz.TEXT_ALIGN_RIGHT
    w.field_value = "0"
    if read_only:
        w.field_flags |= fitz.PDF_FIELD_IS_READ_ONLY
    else:
        w.script_blur = (
            "var v = event.value.replace(/,/g, '').trim();"
            "if (v !== '' && !isNaN(v)) {"
            "  event.value = Number(v).toLocaleString('en-US', {maximumFractionDigits: 2});"
            "} else if (v === '') {"
            "  event.value = '0';"
            "}"
        )
    page.add_widget(w)


if uploaded_pdf is not None and st.button("產生可填寫 PDF", type="primary"):
    doc = fitz.open(stream=uploaded_pdf.read(), filetype="pdf")
    p_idx = int(page_num) - 1

    if p_idx < 0 or p_idx >= len(doc):
        st.error(f"頁數超出範圍（總共 {len(doc)} 頁）。")
    else:
        page = doc[p_idx]
        labels = [line.strip() for line in labels_text.splitlines() if line.strip()]
        field_names = []
        missing = []

        for idx, label in enumerate(labels, start=1):
            rects = page.search_for(label)
            if not rects:
                missing.append(label)
                continue
            r = rects[0]
            y_mid = (r.y0 + r.y1) / 2.0
            rect = fitz.Rect(field_x_left, y_mid - field_height / 2, field_x_right, y_mid + field_height / 2)
            fname = f"item_{idx}"
            field_names.append(fname)
            add_amount_box(page, rect, fname, read_only=False)

        sub_rects = page.search_for(subtotal_anchor.strip()) if subtotal_anchor.strip() else []
        if sub_rects and field_names:
            sr = sub_rects[0]
            sub_y = ((sr.y0 + sr.y1) / 2.0) + subtotal_offset_y
            sub_rect = fitz.Rect(field_x_left, sub_y - field_height / 2, field_x_right, sub_y + field_height / 2)

            sum_expr = " + ".join(
                [
                    f"(Number((this.getField('{n}') ? this.getField('{n}').value : '0').toString().replace(/,/g, '')) || 0)"
                    for n in field_names
                ]
            )
            add_amount_box(page, sub_rect, "sub_total", read_only=True)
            for w in page.widgets():
                if w.field_name == "sub_total":
                    w.script_calculate = (
                        f"var total = {sum_expr};"
                        "event.value = Number(total).toLocaleString('en-US', {maximumFractionDigits: 2});"
                    )
                    w.update()

        pdf_bytes = doc.tobytes()
        doc.close()

        st.success(f"完成！已加 {len(field_names)} 個金額框。")
        if missing:
            st.warning("以下文字搵唔到，已略過：" + ", ".join(missing))

        st.download_button(
            label="下載可填寫 PDF",
            data=pdf_bytes,
            file_name="filled_quote.pdf",
            mime="application/pdf",
        )
