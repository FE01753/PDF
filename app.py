def make_safe_rect(page, x0, y0, x1, y1):
    pr = page.rect
    left = max(pr.x0 + 2.0, min(x0, x1))
    right = min(pr.x1 - 2.0, max(x0, x1))
    top = max(pr.y0 + 2.0, min(y0, y1))
    bottom = min(pr.y1 - 2.0, max(y0, y1))
    if right - left < 10.0 or bottom - top < 6.0:
        return None
    rect = fitz.Rect(left, top, right, bottom)
    return rect if (rect.is_valid and not rect.is_empty) else None


def add_box(page, rect, name, read_only=False):
    w = fitz.Widget()
    w.field_name = str(name)
    w.field_type = fitz.PDF_WIDGET_TYPE_TEXT
    w.rect = rect
    w.text_font = "Helv"
    w.text_fontsize = float(font_size)
    w.text_color = (0.0, 0.0, 0.0)
    w.fill_color = (1.0, 1.0, 1.0) if not read_only else (0.95, 0.95, 0.95)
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
            rect = make_safe_rect(
                page,
                left,
                y_mid - box_height / 2.0,
                right,
                y_mid + box_height / 2.0,
            )
            if rect is None:
                continue
            fname = f"p{p_idx + 1}_amt_{r_idx}"
            add_box(page, rect, fname, read_only=False)
            names.append(fname)
            box_count += 1

        if add_subtotal and ys and names:
            sub_y = ys[-1] + 24.0
            sub_rect = make_safe_rect(
                page,
                left,
                sub_y - box_height / 2.0,
                right,
                sub_y + box_height / 2.0,
            )
            if sub_rect is not None:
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
