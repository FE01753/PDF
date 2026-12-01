import io
import zipfile
import fitz  # PyMuPDF
import streamlit as st

st.set_page_config(page_title="PDF Amount 欄自動加框工具", layout="centered")
st.title("PDF Amount 欄自動加框 & 計數工具")

# 1. 支援一次上傳 1 張或多張 PDF（幾十張都得）
uploaded_files = st.file_uploader(
    "1. 上傳 PDF（可揀 1 個或多個檔案）",
    type=["pdf"],
    accept_multiple_files=True,
)

st.subheader("2. Amount 欄位置設定")
col1, col2 = st.columns(2)
with col1:
    auto_detect_col = st.checkbox("自動搵 Amount 欄位置", value=True)
    x_left = st.number_input("Amount 欄左邊界 X", value=440.0, step=5.0)
    x_right = st.number_input("Amount 欄右邊界 X", value=525.0, step=5.0)
with col2:
    add_subtotal = st.checkbox("每頁最尾自動加 Sub Total 框", value=True)
    box_height = st.number_input("文字框高度", value=16.0, step=1.0)
    font_size = st.number_input("字體大小", value=10.0, step=0.5)


def detect_amount_column(page, default_left, default_right):
    """嘗試自動搵 'Amount' 標題所在嘅水平範圍"""
    rects = page.search_for("Amount")
    if not rects:
        return default_left, default_right
    r = rects[0]
    left = max(r.x0 - 20.0, default_left)
    right = max(r.x1 + 25.0, default_right)
    return left, right


def find_row_y_centers(page, col_left, col_right):
    """
    搵出頁面入面有內容嘅每一行垂直中心 y 坐標：
    - 優先搵 Amount 欄內已有嘅文字/數字
    - 若該欄未有字，就用左邊描述欄同一水平線嘅行高去排
    """
    words = page.get_text("words")  # (x0, y0, x1, y1, word, block_no, line_no, word_no)
    if not words:
        return []

    # 過濾掉明顯係頁眉/表頭上方嘅字（例如 y < 95）
    body_words = [w for w in words if w[1] > 95]
    if not body_words:
        body_words = words

    # 將同一行（y0 相近，相差 <= 6pt）歸為一行
    lines = []
    for w in sorted(body_words, key=lambda item: (item[1], item[0])):
        y_mid = (w[1] + w[3]) / 2.0
        placed = False
        for line in lines:
            if abs(line["y_mid"] - y_mid) <= 6.0:
                line["words"].append(w)
                line["y_mid"] = sum((x[1] + x[3]) / 2.0 for x in line["words"]) / len(line["words"])
                placed = True
                break
        if not placed:
            lines.append({"y_mid": y_mid, "words": [w]})

    # 排除明顯唔係金額行嘅字句（例如表頭、標題、Total 字眼）
    skip_keywords = ("item", "description", "amount", "hk$", "collection", "sub total", "subtotal", "total")
    row_ys = []
    for line in sorted(lines, key=lambda item: item["y_mid"]):
        line_text = " ".join(x[4] for x in sorted(line["words"], key=lambda item: item[0])).strip().lower()
        if not line_text:
            continue
        if any(k in line_text for k in skip_keywords):
            continue
        row_ys.append(line["y_mid"])

    return row_ys


def add_right_aligned_box(page, rect, field_name, default_val="", read_only=False, fsize=10.0):
    w = fitz.Widget()
    w.field_name = field_name
    w.field_type = fitz.PDF_WIDGET_TYPE_TEXT
    w.rect = rect
    w.text_font = "Helv"
    w.text_fontsize = fsize
    w.text_color = (0, 0, 0)
    w.fill_color = (1, 1, 1) if not read_only else (0.96, 0.96, 0.96)
    w.border_color = (0.65, 0.65, 0.65) if not read_only else (0.35, 0.35, 0.35)
    w.border_width = 0.5 if not read_only else 0.8
    w.text_align = fitz.TEXT_ALIGN_RIGHT
    w.field_value = default_val

    if read_only:
        w.field_flags |= fitz.PDF_FIELD_IS_READ_ONLY
    else:
        w.script_blur = (
            "var v = event.value.replace(/,/g, '').trim();"
            "if (v !== '' && !isNaN(v)) {"
            "  event.value = Number(v).toLocaleString('en-US', {maximumFractionDigits: 2});"
            "}"
        )
    page.add_widget(w)


def process_single_pdf(pdf_bytes):
    doc = fitz.open(stream=pdf_bytes, filetype="pdf")
    total_boxes = 0

    for p_idx, page in enumerate(doc):
        if auto_detect_col:
            left, right = detect_amount_column(page, x_left, x_right)
        else:
            left, right = x_left, x_right

        row_ys = find_row_y_centers(page, left, right)
        field_names = []

        for r_idx, y_mid in enumerate(row_ys, start=1):
            rect = fitz.Rect(left, y_mid - box_height / 2.0, right, y_mid + box_height / 2.0)
            fname = f"p{p_idx + 1}_amt_{r_idx}"
            field_names.append(fname)
            add_right_aligned_box(page, rect, fname, default_val="", read_only=False, fsize=font_size)
            total_boxes += 1

        if add_subtotal and row_ys and field_names:
            last_y = row_ys[-1] + 24.0
            sub_rect = fitz.Rect(left, last_y - box_height / 2.0, right, last_y + box_height / 2.0)
            sub_name = f"p{p_idx + 1}_subtotal"
            add_right_aligned_box(page, sub_rect, sub_name, default_val="0", read_only=True, fsize=font_size)

            sum_expr = " + ".join(
                [
                    f"(Number((this.getField('{n}') ? this.getField('{n}').value : '0').toString().replace(/,/g, '')) || 0)"
                    for n in field_names
                ]
            )
            for w in page.widgets():
                if w.field_name == sub_name:
                    w.script_calculate = (
                        f"var total = {sum_expr};"
                        "event.value = Number(total).toLocaleString('en-US', {maximumFractionDigits: 2});"
                    )
                    w.update()

    out = doc.tobytes()
    doc.close()
    return out, total_boxes


if uploaded_files and st.button("一鍵產生可填寫 PDF", type="primary"):
    results = []
    grand_boxes = 0

    for f in uploaded_files:
        out_bytes, count = process_single_pdf(f.read())
        grand_boxes += count
        out_name = f.name.rsplit(".", 1)[0] + "_fillable.pdf"
        results.append((out_name, out_bytes))

    st.success(f"完成！共處理 {len(results)} 份 PDF，自動加咗 {grand_boxes} 個金額框。")

    if len(results) == 1:
        fname, data = results[0]
        st.download_button(
            label=f"下載 {fname}",
            data=data,
            file_name=fname,
            mime="application/pdf",
        )
    else:
        zip_buf = io.BytesIO()
        with zipfile.ZipFile(zip_buf, "w", zipfile.ZIP_DEFLATED) as zf:
            for fname, data in results:
                zf.writestr(fname, data)
        st.download_button(
            label=f"一鍵下載全部 {len(results)} 份（ZIP）",
            data=zip_buf.getvalue(),
            file_name="fillable_pdfs.zip",
            mime="application/zip",
        )
