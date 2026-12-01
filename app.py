import fitz  # PyMuPDF
import streamlit as st

st.set_page_config(page_title="PDF Amount Box Generator", layout="centered")
st.title("PDF 金額輸入框 & Sub Total 產生器")

uploaded_pdf = st.file_uploader("1. 上傳底版 PDF", type=["pdf"])

col1, col2 = st.columns(2)
with col1:
    page_num = st.number_input("目標頁數（由 1 開始）", min_value=1, value=1, step=1)
    field_x_left = st.number_input("輸入框左邊界 X", value=445.0, step=5.0)
    field_x_right = st.number_input("輸入框右邊界 X", value=520.0, step=5.0)
with col2:
    field_height = st.number_input("輸入框高度", value=16.0, step=1.0)
    font_size = st.number_input("字體大小", value=10.0, step=0.5)
    subtotal_offset_y = st.number_input("Sub Total 向下偏移 (pt)", value=24.0, step=2.0)

labels_text = st.text_area(
    "2. 每行輸入一個 Item 定位文字（一行一個）",
    value="\n".join([f"From page OPTA/{i}" for i in range(1, 10)]),
    height=180,
)
subtotal_anchor = st.text_input("3. Sub Total 參考行文字（放喺呢行下方）", value="From page OPTA/9")


def add_number_field(page, rect, field_name, default_val="0", read_only=False, fsize=10.0):
    widget = fitz.Widget()
    widget.field_name = field_name
    widget.field_type = fitz.PDF_WIDGET_TYPE_TEXT
    widget.rect = rect
    widget.text_font = "Helv"
    widget.text_fontsize = fsize
    widget.text_color = (0, 0, 0)
    widget.fill_color = (1, 1, 1) if not read_only else (0.96, 0.96, 0.96)
    widget.border_color = (0.7, 0.7, 0.7) if not read_only else (0.4, 0.4, 0.4)
    widget.border_width = 0.5 if not read_only else 0.8
    widget.text_align = fitz.TEXT_ALIGN_RIGHT
    widget.field_value = default_val
    if read_only:
        widget.field_flags |= fitz.PDF_FIELD_IS_READ_ONLY
    else:
        widget.script_blur = (
            "var v = event.value.replace(/,/g, '').trim();"
            "if (v !== '' && !isNaN(v)) {"
            "  event.value = Number(v).toLocaleString('en-US', {maximumFractionDigits: 2});"
            "} else if (v === '') {"
            "  event.value = '0';"
            "}"
        )
    page.add_widget(widget)


if uploaded_pdf is not None and st.button("產生可填寫 PDF", type="primary"):
    doc = fitz.open(stream=uploaded_pdf.read(), filetype="pdf")
    idx_page = int(page_num) - 1

    if idx_page < 0 or idx_page >= len(doc):
        st.error(f"頁數超出範圍，呢份 PDF 只有 {len(doc)} 頁。")
    else:
        page = doc[idx_page]
        item_labels = [line.strip() for line in labels_text.splitlines() if line.strip()]
        item_field_names = []
        missing = []

        for i, label in enumerate(item_labels, start=1):
            rects = page.search_for(label)
            if not rects:
                missing.append(label)
                continue
            r = rects[0]
            y_center = (r.y0 + r.y1) / 2.0
            box_rect = fitz.Rect(
                field_x_left,
                y_center - field_height / 2.0,
                field_x_right,
                y_center + field_height / 2.0,
            )
            fname = f"amt_p{page_num}_item_{i}"
            item_field_names.append(fname)
            add_number_field(page, box_rect, fname, default_val="0", read_only=False, fsize=font_size)

        sub_rects = page.search_for(subtotal_anchor.strip()) if subtotal_anchor.strip() else []
        if sub_rects and item_field_names:
            sr = sub_rects[0]
            sub_y_center = ((sr.y0 + sr.y1) / 2.0) + subtotal_offset_y
            sub_rect = fitz.Rect(
                field_x_left,
                sub_y_center - field_height / 2.0,
                field_x_right,
                sub_y_center + field_height / 2.0,
            )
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
            sub_widget.field_name = f"subtotal_p{page_num}"
            sub_widget.field_type = fitz.PDF_WIDGET_TYPE_TEXT
            sub_widget.rect = sub_rect
            sub_widget.text_font = "Helv"
            sub_widget.text_fontsize = font_size
            sub_widget.text_color = (0, 0, 0)
            sub_widget.fill_color = (0.96, 0.96, 0.96)
            sub_widget.border_color = (0.4, 0.4, 0.4)
            sub_widget.border_width = 0.8
            sub_widget.text_align = fitz.TEXT_ALIGN_RIGHT
            sub_widget.field_value = "0"
            sub_widget.field_flags |= fitz.PDF_FIELD_IS_READ_ONLY
            sub_widget.script_calculate = js_calc
            page.add_widget(sub_widget)

        out_bytes = doc.tobytes()
        doc.close()

        st.success(f"完成！已建立 {len(item_field_names)} 個金額輸入框。")
        if missing:
            st.warning("以下文字搵唔到對應行，已略過：" + ", ".join(missing))

        st.download_button(
            label="下載 fillable_quote.pdf",
            data=out_bytes,
            file_name="fillable_quote.pdf",
            mime="application/pdf",
        )
