import io
import re
import zipfile
import fitz
import streamlit as st

st.set_page_config(page_title="PDF 金額框工具", layout="centered")
st.title("PDF Amount 欄自動加框 & 計數")

uploaded_files = st.file_uploader(
    "上傳 PDF（可揀 1 個或多個）",
    type=["pdf"],
    accept_multiple_files=True,
)

with st.expander("欄位置微調（預設已啱大部分表格）"):
    x_left = st.number_input("Amount 欄左邊界 X", value=495.0, step=5.0)
    x_right = st.number_input("Amount 欄右邊界 X", value=565.0, step=5.0)
    box_height = st.number_input("文字框高度", value=15.0, step=1.0)
    font_size = st.number_input("字體大小", value=9.5, step=0.5)
    add_subtotal = st.checkbox("每頁最尾自動加 Sub Total 框", value=True)


def get_amount_x_range(page, default_left, default_right):
    rects = page.search_for("AMOUNT") or page.search_for("Amount")
    if not rects:
        return default_left, default_right
    r = rects[0]
    return max(r.x0 - 5.0, 420.0), max(r.x1 + 10.0, r.x0 + 65.0)


def get_row_y_list(page, item_max_x=95.0):
    words = page.get_text("words")
    item_pat = re.compile(r"^[A-Z]?\d+(\.\d+)?$|^[A-Z]$")
    ys = []
    for w in sorted(words, key=lambda x: (x[1], x[0])):
        x0, y0, x1, y1, txt = w[0], w[1], w[2], w[3], w[4].strip()
        if y0 < 95:
            continue
        if x0 <= item_max_x and item_pat.match(txt):
            y_mid = (y0 + y1) / 2.0
            if not ys or abs(ys[-1] - y_mid) > 10.0:
                ys.append(y_mid)
    return ys


def add_box(page, rect, name, read_only=False):
    w = fitz.Widget()
    w.field_name = name
    w.field_type = fitz.PDF_WIDGET_TYPE_TEXT
    w.rect = rect
    w.text_font = "Helv"
    w.text_fontsize = font_size
    w.text_color = (0, 0, 0)
    w.fill_color = (1, 1, 1) if not read_only else (0.95, 0.95, 0.95)
    w.border_color = (0.65, 0.65, 0.65) if not read_only else (0.35, 0.35, 0.35)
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


def process_pdf(pdf_bytes):
    doc = fitz.open(stream=pdf_bytes, filetype="pdf")
    box_count = 0

    for p_idx, page in enumerate(doc):
        left, right = get_amount_x_range(page, x_left, x_right)
        ys = get_row_y_list(page)
        names = []

        for r_idx, y_mid in enumerate(ys, start=1):
            rect = fitz.Rect(left, y_mid - box_height / 2.0, right, y_mid + box_height / 2.0)
            fname = f"p{p_idx + 1}_amt_{r_idx}"
            names.append(fname)
            add_box(page, rect, fname, read_only=False)
            box_count += 1

        if add_subtotal and ys and names:
            sub_y = ys[-1] + 24.0
            sub_rect = fitz.Rect(left, sub_y - box_height / 2.0, right, sub_y + box_height / 2.0)
            sub_name = f"p{p_idx + 1}_subtotal"
            add_box(page, sub_rect, sub_name, read_only=True)

            expr = " + ".join(
                [
                    f"(Number((this.getField('{n}') ? this.getField('{n}').value : '0').toString().replace(/,/g, '')) || 0)"
                    for n in names
                ]
            )
            for w in page.widgets():
                if w.field_name == sub_name:
                    w.script_calculate = (
                        f"var total = {expr};"
                        "event.value = Number(total).toLocaleString('en-US', {maximumFractionDigits: 2});"
                    )
                    w.update()

    out = doc.tobytes()
    doc.close()
    return out, box_count


if uploaded_files and st.button("產生可填寫 PDF", type="primary"):
    results = []
    total_boxes = 0
    for f in uploaded_files:
        out_data, cnt = process_pdf(f.read())
        total_boxes += cnt
        results.append((f.name.rsplit(".", 1)[0] + "_fillable.pdf", out_data))

    st.success(f"完成！共處理 {len(results)} 份 PDF，建立 {total_boxes} 個金額框。")

    if len(results) == 1:
        out_name, out_data = results[0]
        st.download_button(f"下載 {out_name}", data=out_data, file_name=out_name, mime="application/pdf")
    else:
        buf = io.BytesIO()
        with zipfile.ZipFile(buf, "w", zipfile.ZIP_DEFLATED) as zf:
            for out_name, out_data in results:
                zf.writestr(out_name, out_data)
        st.download_button(
            f"一鍵下載全部 {len(results)} 份（ZIP）",
            data=buf.getvalue(),
            file_name="fillable_pdfs.zip",
            mime="application/zip",
        )
