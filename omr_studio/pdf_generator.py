"""
High-Resolution Vector PDF Generator for OMR Bubble Sheets, Auto-Fit Question Papers,
Combined Paper + OMR Packets, Testing-Agency Entry Test Roll Number Slips,
Hall Attendance Sheets, Answer Keys, and Question Data Bank Booklets.
"""
import io
import math
import os
from decimal import Decimal
from xml.sax.saxutils import escape as xml_escape

import qrcode
from reportlab.lib import colors
from reportlab.lib.pagesizes import A4, LEGAL, LETTER
from reportlab.lib.styles import ParagraphStyle
from reportlab.lib.units import mm
from reportlab.lib.utils import ImageReader
from reportlab.pdfgen import canvas
from reportlab.platypus import Paragraph


def _hex_color(hex_str, fallback="#142d4c"):
    try:
        return colors.HexColor(hex_str or fallback)
    except Exception:
        return colors.HexColor(fallback)


def _get_pagesize(paper_size="A4"):
    key = (paper_size or "A4").strip().upper()
    if key == "LEGAL":
        return LEGAL
    if key == "LETTER":
        return LETTER
    return A4


def _make_qr_reader(data_str):
    qr = qrcode.QRCode(
        version=1,
        error_correction=qrcode.constants.ERROR_CORRECT_M,
        box_size=6,
        border=1,
    )
    qr.add_data(data_str)
    qr.make(fit=True)
    img = qr.make_image(fill_color="black", back_color="white")
    buf = io.BytesIO()
    img.save(buf, format="PNG")
    buf.seek(0)
    return ImageReader(buf)


def _draw_watermark(c, page_w, page_h, text):
    if not text:
        return
    c.saveState()
    c.translate(page_w / 2.0, page_h / 2.0)
    c.rotate(38)
    c.setFillColor(colors.Color(0.88, 0.90, 0.93, alpha=0.35))
    c.setFont("Helvetica-Bold", 44)
    c.drawCentredString(0, 0, text.upper()[:32])
    c.restoreState()


def _draw_fiducial_markers(c, page_w, page_h, margin=8 * mm, size=3.8 * mm):
    """Draws 4 corner black OMR registration squares (exact scanner alignment markers)."""
    c.saveState()
    c.setFillColor(colors.black)
    # Top-Left
    c.rect(margin, page_h - margin - size, size, size, stroke=0, fill=1)
    # Top-Right
    c.rect(page_w - margin - size, page_h - margin - size, size, size, stroke=0, fill=1)
    # Bottom-Left
    c.rect(margin, margin, size, size, stroke=0, fill=1)
    # Bottom-Right
    c.rect(page_w - margin - size, margin, size, size, stroke=0, fill=1)
    c.restoreState()


def _draw_school_header_box(c, x, top_y, width, branding, banner_text, accent_hex="#142d4c", compact=False):
    """
    Draws the institutional header box matching the OMR/Paper Studio design:
    - Crisp bordered white/tint header box with optional school logo(s)
    - Bold centered school name + subtitle/address
    - Solid navy/accent banner bar below
    Returns the y-coordinate directly beneath the header box.
    """
    accent = _hex_color(accent_hex)
    header_h = 16 * mm if compact else 20 * mm
    banner_h = 6.2 * mm if compact else 7.2 * mm
    total_h = header_h + banner_h
    box_bottom = top_y - total_h

    c.saveState()
    # Outer frame
    c.setFillColor(colors.HexColor("#f8fafc"))
    c.setStrokeColor(accent)
    c.setLineWidth(1.0)
    c.rect(x, box_bottom, width, total_h, stroke=1, fill=1)

    # Banner bar at bottom of header box
    c.setFillColor(accent)
    c.rect(x, box_bottom, width, banner_h, stroke=0, fill=1)

    # Logos (left & optional right)
    logo_size = header_h - 3.0 * mm
    logo_pad = 3.0 * mm
    logo_path = branding.get("logo_path")
    if logo_path and os.path.exists(logo_path):
        try:
            c.drawImage(
                logo_path,
                x + logo_pad,
                box_bottom + banner_h + 1.5 * mm,
                width=logo_size,
                height=logo_size,
                preserveAspectRatio=True,
                anchor="c",
                mask="auto",
            )
        except Exception:
            pass

    sec_logo = branding.get("secondary_logo_path")
    if sec_logo and os.path.exists(sec_logo):
        try:
            c.drawImage(
                sec_logo,
                x + width - logo_pad - logo_size,
                box_bottom + banner_h + 1.5 * mm,
                width=logo_size,
                height=logo_size,
                preserveAspectRatio=True,
                anchor="c",
                mask="auto",
            )
        except Exception:
            pass

    # School Name & Subtitle
    center_x = x + width / 2.0
    school_name = (branding.get("name") or "MODEL PUBLIC HIGH SCHOOL").upper()
    name_font_size = 11.5 if compact else 13.0
    if len(school_name) > 42:
        name_font_size -= 1.5
    c.setFillColor(accent)
    c.setFont("Helvetica-Bold", name_font_size)
    c.drawCentredString(center_x, top_y - (6.8 * mm if compact else 7.8 * mm), school_name)

    sub_parts = []
    if branding.get("subtitle"):
        sub_parts.append(branding["subtitle"])
    if branding.get("address") and not compact:
        sub_parts.append(branding["address"])
    sub_line = " | ".join(sub_parts)
    if len(sub_line) > 95:
        sub_line = sub_line[:92] + "..."
    c.setFillColor(colors.HexColor("#475569"))
    c.setFont("Helvetica", 7.2 if compact else 7.8)
    c.drawCentredString(center_x, top_y - (11.5 * mm if compact else 13.2 * mm), sub_line)

    if not compact and branding.get("contact"):
        c.setFont("Helvetica", 6.8)
        c.setFillColor(colors.HexColor("#64748b"))
        c.drawCentredString(center_x, box_bottom + banner_h + 1.6 * mm, f"Contact: {branding['contact']}")

    # Banner text
    c.setFillColor(colors.white)
    c.setFont("Helvetica-Bold", 7.8 if compact else 8.6)
    c.drawCentredString(center_x, box_bottom + (2.0 * mm if compact else 2.4 * mm), banner_text[:110])
    c.restoreState()
    return box_bottom


def _bubble_labels_for_mode(mode):
    mapping = {
        "4": ["A", "B", "C", "D"],
        "5": ["A", "B", "C", "D", "E"],
        "6": ["A", "B", "C", "D", "N", "All"],
        "tf": ["T", "F"],
    }
    return mapping.get(str(mode), ["A", "B", "C", "D"])


def _bubble_key_legend(mode):
    if str(mode) == "6":
        return "KEY: A, B, C, D | N = None of them | All = All of them"
    if str(mode) == "5":
        return "KEY: A, B, C, D, E (Fill one bubble completely)"
    if str(mode) == "tf":
        return "KEY: T = True | F = False"
    return "KEY: A, B, C, D (Fill one bubble completely)"


def _draw_omr_page(c, page_w, page_h, omr_cfg, branding, candidate=None, answer_key=None):
    """
    Draws a single crisp OMR Bubble Answer Sheet page on canvas `c`.
    Matches `OMR and Paper/bubble sheet setting.png` and supports candidate auto-fill,
    answer key shading, roll number bubble grid, booklet code bubbles, and QR code.
    """
    accent_hex = branding.get("accent_color", "#142d4c")
    accent = _hex_color(accent_hex)
    light_border = colors.HexColor("#94a3b8")
    subtle_bg = colors.HexColor("#f1f5f9")
    text_dark = colors.HexColor("#0f172a")

    _draw_watermark(c, page_w, page_h, branding.get("watermark_text", ""))
    _draw_fiducial_markers(c, page_w, page_h, margin=6.5 * mm, size=3.4 * mm)

    margin_x = 12 * mm
    content_w = page_w - 2 * margin_x
    top_y = page_h - 11.5 * mm

    title = (omr_cfg.get("title") or "OMR OBJECTIVE ANSWER SHEET").upper()
    subject_label = omr_cfg.get("subject_label") or "General Science"
    paper_set = (candidate.get("paper_set") if candidate else None) or omr_cfg.get("paper_set") or "Set A"
    total_marks = omr_cfg.get("total_marks") or omr_cfg.get("num_questions", 100)
    num_q = max(5, min(200, int(omr_cfg.get("num_questions", 100))))
    bubble_mode = str(omr_cfg.get("bubble_option_mode", "6"))
    bubbles = _bubble_labels_for_mode(bubble_mode)
    roll_digits = max(4, min(8, int(omr_cfg.get("roll_grid_digits", 6))))
    class_field_mode = omr_cfg.get("class_field_mode", "auto")
    class_label = (candidate.get("class_label") if candidate else None) or omr_cfg.get("class_label") or ""
    if not candidate and class_field_mode == "blank":
        class_label = ""
    exam_date_str = omr_cfg.get("exam_date_str") or ""
    show_signatures = bool(omr_cfg.get("show_signatures", True))
    show_qr = bool(omr_cfg.get("show_qr_code", True))
    pre_shade_roll = bool(omr_cfg.get("pre_shade_roll_bubbles", False))

    banner_suffix = " [MASTER ANSWER KEY]" if answer_key else ""
    banner_text = f"{title}  •  Subject: {subject_label}  •  {paper_set}  •  Marks: {total_marks}{banner_suffix}"
    cursor_y = _draw_school_header_box(c, margin_x, top_y, content_w, branding, banner_text, accent_hex=accent_hex, compact=True)
    cursor_y -= 3.2 * mm

    # --- CANDIDATE DETAILS (Left) + ROLL NUMBER OMR GRID (Right) ---
    roll_col_w = max(36 * mm, min(56 * mm, (roll_digits * 5.6 + 10) * mm))
    gap_mid = 3.0 * mm
    cand_box_w = content_w - roll_col_w - gap_mid
    meta_h = 52 * mm if num_q <= 120 else 46 * mm
    meta_bottom = cursor_y - meta_h

    # Left Candidate Details Box
    c.saveState()
    c.setStrokeColor(accent)
    c.setLineWidth(0.8)
    c.setFillColor(colors.white)
    c.rect(margin_x, meta_bottom, cand_box_w, meta_h, stroke=1, fill=1)

    hdr_bar_h = 5.4 * mm
    c.setFillColor(accent)
    c.rect(margin_x, cursor_y - hdr_bar_h, cand_box_w, hdr_bar_h, stroke=0, fill=1)
    c.setFillColor(colors.white)
    c.setFont("Helvetica-Bold", 7.3)
    c.drawString(margin_x + 2.5 * mm, cursor_y - hdr_bar_h + 1.6 * mm, "CANDIDATE DETAILS (WRITE IN CAPITAL LETTERS)")

    # Candidate fields inside left box
    field_x = margin_x + 2.5 * mm
    inner_w = cand_box_w - 5.0 * mm
    # Reserve space on right side of candidate box for QR code if candidate is provided
    qr_space = 0
    if show_qr and candidate:
        qr_space = 19 * mm
        inner_w -= qr_space

    row_y = cursor_y - hdr_bar_h - 6.2 * mm
    row_step = 7.4 * mm if meta_h >= 50 * mm else 6.4 * mm

    def _draw_field(fx, fy, label, value, box_w, label_w=23 * mm):
        c.setFillColor(text_dark)
        c.setFont("Helvetica-Bold", 7.4)
        c.drawString(fx, fy + 1.2 * mm, label)
        bx = fx + label_w
        bw = max(12 * mm, box_w - label_w)
        c.setStrokeColor(light_border)
        c.setLineWidth(0.55)
        c.setFillColor(colors.HexColor("#f8fafc") if value else colors.white)
        c.rect(bx, fy - 0.5 * mm, bw, 5.2 * mm, stroke=1, fill=1)
        if value:
            c.setFillColor(colors.HexColor("#0f172a"))
            c.setFont("Helvetica-Bold", 8.0)
            c.drawString(bx + 1.8 * mm, fy + 1.0 * mm, str(value)[:42])

    cand_name = candidate.get("full_name", "") if candidate else ""
    cand_father = candidate.get("father_name", "") if candidate else ""
    cand_roll = candidate.get("roll_number", "") if candidate else ""
    cand_hall = ""
    if candidate:
        parts = [p for p in [candidate.get("room_hall"), candidate.get("seat_no")] if p]
        cand_hall = " / Seat ".join(parts) if len(parts) == 2 else (parts[0] if parts else "")

    _draw_field(field_x, row_y, "Student Name:", cand_name, inner_w)
    row_y -= row_step
    _draw_field(field_x, row_y, "Father's Name:", cand_father, inner_w)
    row_y -= row_step

    half_w = (inner_w - 2.5 * mm) / 2.0
    _draw_field(field_x, row_y, "Roll No:", cand_roll, half_w, label_w=16 * mm)
    _draw_field(field_x + half_w + 2.5 * mm, row_y, "Class:", class_label, half_w, label_w=13 * mm)
    row_y -= row_step

    _draw_field(field_x, row_y, "Subject:", subject_label[:26], half_w, label_w=16 * mm)
    right_lbl = "Hall/Seat:" if cand_hall else "Date:"
    right_val = cand_hall if cand_hall else exam_date_str
    _draw_field(field_x + half_w + 2.5 * mm, row_y, right_lbl, right_val, half_w, label_w=15 * mm)

    # QR code inside candidate box (when candidate is present)
    if show_qr and candidate:
        qr_payload = (
            f"ROLL:{cand_roll}|NAME:{cand_name}|FATHER:{cand_father}|"
            f"CLASS:{class_label}|SET:{paper_set}|HALL:{cand_hall}"
        )
        try:
            qr_img = _make_qr_reader(qr_payload)
            qr_s = 16.5 * mm
            c.drawImage(
                qr_img,
                margin_x + cand_box_w - qr_s - 2.2 * mm,
                cursor_y - hdr_bar_h - qr_s - 3.5 * mm,
                width=qr_s,
                height=qr_s,
            )
            c.setFont("Helvetica", 5.5)
            c.setFillColor(colors.HexColor("#475569"))
            c.drawCentredString(
                margin_x + cand_box_w - qr_s / 2.0 - 2.2 * mm,
                cursor_y - hdr_bar_h - qr_s - 6.0 * mm,
                "SCAN VERIFY",
            )
        except Exception:
            pass

    # Marking instruction box at bottom of Candidate Details
    inst_h = 8.6 * mm
    inst_y = meta_bottom + 2.0 * mm
    c.setFillColor(subtle_bg)
    c.setStrokeColor(colors.HexColor("#cbd5e1"))
    c.setLineWidth(0.45)
    c.rect(field_x, inst_y, cand_box_w - 5.0 * mm, inst_h, stroke=1, fill=1)

    # Draw visual correct/wrong bubble demo on right side of instruction strip
    c.setFillColor(text_dark)
    c.setFont("Helvetica-Bold", 6.3)
    c.drawString(field_x + 2 * mm, inst_y + 5.2 * mm, "MARKING INSTRUCTIONS:")
    c.setFont("Helvetica", 6.1)
    c.setFillColor(colors.HexColor("#334155"))
    c.drawString(field_x + 2 * mm, inst_y + 2.0 * mm, "Fill bubble completely with black/blue ballpoint pen. Do NOT tick or cross.")

    demo_x = margin_x + cand_box_w - 30 * mm
    c.setFont("Helvetica-Bold", 6.0)
    c.setFillColor(colors.HexColor("#15803d"))
    c.drawString(demo_x, inst_y + 4.8 * mm, "RIGHT:")
    c.setFillColor(colors.black)
    c.circle(demo_x + 12.5 * mm, inst_y + 5.6 * mm, 1.5 * mm, stroke=1, fill=1)
    c.setFillColor(colors.HexColor("#b91c1c"))
    c.drawString(demo_x, inst_y + 1.5 * mm, "WRONG:")
    c.setStrokeColor(colors.black)
    c.setLineWidth(0.5)
    c.circle(demo_x + 12.5 * mm, inst_y + 2.3 * mm, 1.5 * mm, stroke=1, fill=0)
    c.line(demo_x + 11.4 * mm, inst_y + 1.3 * mm, demo_x + 13.6 * mm, inst_y + 3.3 * mm)
    c.line(demo_x + 11.4 * mm, inst_y + 3.3 * mm, demo_x + 13.6 * mm, inst_y + 1.3 * mm)
    c.circle(demo_x + 17.0 * mm, inst_y + 2.3 * mm, 1.5 * mm, stroke=1, fill=0)
    c.circle(demo_x + 17.0 * mm, inst_y + 2.3 * mm, 0.6 * mm, stroke=0, fill=1)
    c.restoreState()

    # Right Roll Number OMR Bubble Grid Box
    roll_x = margin_x + cand_box_w + gap_mid
    c.saveState()
    c.setStrokeColor(accent)
    c.setLineWidth(0.8)
    c.setFillColor(colors.white)
    c.rect(roll_x, meta_bottom, roll_col_w, meta_h, stroke=1, fill=1)

    c.setFillColor(accent)
    c.rect(roll_x, cursor_y - hdr_bar_h, roll_col_w, hdr_bar_h, stroke=0, fill=1)
    c.setFillColor(colors.white)
    c.setFont("Helvetica-Bold", 7.3)
    c.drawCentredString(roll_x + roll_col_w / 2.0, cursor_y - hdr_bar_h + 1.6 * mm, "ROLL NUMBER (OMR)")

    # Digit boxes + 0..9 bubbles
    pad_lr = 3.0 * mm
    avail_w = roll_col_w - 2 * pad_lr
    col_step = avail_w / float(roll_digits)
    box_w = min(col_step - 0.9 * mm, 5.2 * mm)
    box_h = 5.0 * mm
    digit_box_y = cursor_y - hdr_bar_h - 6.8 * mm

    raw_digits = ""
    if candidate:
        raw_digits = "".join(ch for ch in str(candidate.get("roll_number", "")) if ch.isdigit())
        if raw_digits:
            raw_digits = raw_digits[-roll_digits:].rjust(roll_digits, "0") if len(raw_digits) >= roll_digits else raw_digits.rjust(roll_digits, " ")

    bubble_top_y = digit_box_y - 2.6 * mm
    bubble_avail_h = (bubble_top_y - meta_bottom) - 1.8 * mm
    digit_row_step = bubble_avail_h / 10.0
    r_roll = min(1.55 * mm, digit_row_step * 0.42, col_step * 0.38)

    for d_idx in range(roll_digits):
        cx = roll_x + pad_lr + (d_idx + 0.5) * col_step
        c.setStrokeColor(accent)
        c.setLineWidth(0.65)
        c.setFillColor(colors.HexColor("#f8fafc"))
        c.rect(cx - box_w / 2.0, digit_box_y, box_w, box_h, stroke=1, fill=1)

        ch_digit = raw_digits[d_idx] if (raw_digits and d_idx < len(raw_digits)) else ""
        if ch_digit and ch_digit != " ":
            c.setFillColor(colors.black)
            c.setFont("Helvetica-Bold", 8.5)
            c.drawCentredString(cx, digit_box_y + 1.2 * mm, ch_digit)

        for num_val in range(10):
            cy = bubble_top_y - (num_val + 0.5) * digit_row_step
            is_filled = bool(pre_shade_roll and ch_digit == str(num_val))
            c.setStrokeColor(colors.HexColor("#334155"))
            c.setLineWidth(0.5)
            if is_filled:
                c.setFillColor(colors.black)
                c.circle(cx, cy, r_roll, stroke=1, fill=1)
            else:
                c.setFillColor(colors.white)
                c.circle(cx, cy, r_roll, stroke=1, fill=1)
                c.setFillColor(colors.HexColor("#334155"))
                c.setFont("Helvetica", max(4.6, r_roll * 1.45))
                c.drawCentredString(cx, cy - r_roll * 0.36, str(num_val))
    c.restoreState()

    cursor_y = meta_bottom - 2.8 * mm

    # --- SUMMARY STRIP (Total Questions | Key Legend) ---
    strip_h = 5.6 * mm
    strip_y = cursor_y - strip_h
    c.saveState()
    c.setFillColor(subtle_bg)
    c.setStrokeColor(colors.HexColor("#cbd5e1"))
    c.setLineWidth(0.6)
    c.rect(margin_x, strip_y, content_w, strip_h, stroke=1, fill=1)
    c.setFillColor(accent)
    c.setFont("Helvetica-Bold", 7.3)
    c.drawString(margin_x + 2.5 * mm, strip_y + 1.8 * mm, f"TOTAL QUESTIONS: {num_q}")
    c.setFillColor(colors.HexColor("#334155"))
    c.setFont("Helvetica-Bold", 7.0)
    c.drawRightString(margin_x + content_w - 2.5 * mm, strip_y + 1.8 * mm, _bubble_key_legend(bubble_mode))
    c.restoreState()
    cursor_y = strip_y - 2.6 * mm

    # --- MULTI-COLUMN OMR BUBBLE GRID ---
    footer_h = 15 * mm if show_signatures else 7 * mm
    grid_bottom = 11.5 * mm + footer_h
    grid_h = cursor_y - grid_bottom

    # Smart column count
    if num_q <= 25:
        n_cols = 2
    elif num_q <= 60:
        n_cols = 3
    elif num_q <= 120:
        n_cols = 4
    elif num_q <= 160:
        n_cols = 4 if len(bubbles) >= 5 else 5
    else:
        n_cols = 5 if len(bubbles) <= 5 else 4

    rows_per_col = math.ceil(num_q / float(n_cols))
    col_gap = 2.4 * mm
    col_w = (content_w - (n_cols - 1) * col_gap) / float(n_cols)
    col_hdr_h = 5.4 * mm
    avail_rows_h = grid_h - col_hdr_h - 1.5 * mm
    row_h = min(6.8 * mm, avail_rows_h / float(rows_per_col))
    actual_grid_h = col_hdr_h + rows_per_col * row_h + 1.2 * mm

    # Compute bubble radius so circles never overlap horizontally or vertically
    qnum_w = 7.4 * mm if num_q >= 100 else 6.4 * mm
    bubbles_area_w = col_w - qnum_w - 1.8 * mm
    b_step = bubbles_area_w / float(len(bubbles))
    b_radius = min(row_h * 0.39, b_step * 0.40, 2.25 * mm)
    b_font_size = max(4.3, min(6.8, b_radius * 1.42))

    # Optional portion range map for subtle badge on starting question of a portion
    portion_starts = {}
    for pr in (omr_cfg.get("portion_ranges") or []):
        try:
            st = int(pr.get("start", 0))
            if st >= 1:
                portion_starts[st] = str(pr.get("name", ""))[:16]
        except Exception:
            pass

    for col_idx in range(n_cols):
        start_q = col_idx * rows_per_col + 1
        end_q = min(num_q, (col_idx + 1) * rows_per_col)
        if start_q > num_q:
            break

        cx0 = margin_x + col_idx * (col_w + col_gap)
        c.saveState()
        # Column outer box
        c.setStrokeColor(accent)
        c.setLineWidth(0.65)
        c.setFillColor(colors.white)
        c.rect(cx0, cursor_y - actual_grid_h, col_w, actual_grid_h, stroke=1, fill=1)

        # Column header bar
        c.setFillColor(accent)
        c.rect(cx0, cursor_y - col_hdr_h, col_w, col_hdr_h, stroke=0, fill=1)
        c.setFillColor(colors.white)
        c.setFont("Helvetica-Bold", max(5.8, min(7.2, b_font_size + 0.6)))
        c.drawCentredString(cx0 + qnum_w / 2.0 + 0.5 * mm, cursor_y - col_hdr_h + 1.7 * mm, "Q#")
        for bi, blbl in enumerate(bubbles):
            bx = cx0 + qnum_w + 0.9 * mm + (bi + 0.5) * b_step
            c.drawCentredString(bx, cursor_y - col_hdr_h + 1.7 * mm, blbl)

        # Rows
        for r_idx, q_num in enumerate(range(start_q, end_q + 1)):
            ry_top = cursor_y - col_hdr_h - r_idx * row_h - 0.6 * mm
            ry_mid = ry_top - row_h / 2.0

            # Alternating soft tint
            if r_idx % 2 == 1:
                c.setFillColor(colors.HexColor("#f8fafc"))
                c.rect(cx0 + 0.4, ry_top - row_h, col_w - 0.8, row_h, stroke=0, fill=1)

            # Subtle divider every 5 questions for human eye alignment
            if q_num % 5 == 0 and q_num != end_q:
                c.setStrokeColor(colors.HexColor("#cbd5e1"))
                c.setLineWidth(0.35)
                c.line(cx0 + 0.8, ry_top - row_h, cx0 + col_w - 0.8, ry_top - row_h)

            # Question number
            c.setFillColor(text_dark)
            c.setFont("Helvetica-Bold", max(5.6, min(7.2, row_h * 0.42 + 2.8)))
            c.drawRightString(cx0 + qnum_w - 0.6 * mm, ry_mid - b_radius * 0.42, f"{q_num}.")

            ans_val = str(answer_key.get(q_num, "")).strip().upper() if answer_key else ""
            for bi, blbl in enumerate(bubbles):
                bx = cx0 + qnum_w + 0.9 * mm + (bi + 0.5) * b_step
                is_ans = bool(ans_val and (ans_val == blbl.upper() or (ans_val == "ALL" and blbl == "All")))
                c.setStrokeColor(colors.HexColor("#1e293b"))
                c.setLineWidth(0.55)
                if is_ans:
                    c.setFillColor(colors.HexColor("#b91c1c"))
                    c.circle(bx, ry_mid, b_radius, stroke=1, fill=1)
                    c.setFillColor(colors.white)
                else:
                    c.setFillColor(colors.white)
                    c.circle(bx, ry_mid, b_radius, stroke=1, fill=1)
                    c.setFillColor(colors.HexColor("#334155"))

                lbl_font = b_font_size - (0.9 if len(blbl) > 1 else 0)
                c.setFont("Helvetica-Bold" if is_ans else "Helvetica", max(3.8, lbl_font))
                c.drawCentredString(bx, ry_mid - lbl_font * 0.34, blbl)

        c.restoreState()

    # --- FOOTER / SIGNATURES ---
    foot_y = 11.5 * mm
    if show_signatures:
        c.saveState()
        sig_y = foot_y + 3.2 * mm
        sig_w = 42 * mm
        c.setStrokeColor(colors.HexColor("#475569"))
        c.setLineWidth(0.6)
        c.setFont("Helvetica-Bold", 7.2)
        c.setFillColor(text_dark)

        # Left: Candidate Signature
        c.line(margin_x, sig_y + 4 * mm, margin_x + sig_w, sig_y + 4 * mm)
        c.drawCentredString(margin_x + sig_w / 2.0, sig_y, "Candidate Signature")

        # Center: Invigilator Signature
        mid_x = page_w / 2.0 - sig_w / 2.0
        c.line(mid_x, sig_y + 4 * mm, mid_x + sig_w, sig_y + 4 * mm)
        c.drawCentredString(page_w / 2.0, sig_y, "Invigilator Signature")

        # Right: Controller / Stamp
        right_x = page_w - margin_x - sig_w
        c.line(right_x, sig_y + 4 * mm, right_x + sig_w, sig_y + 4 * mm)
        c.drawCentredString(right_x + sig_w / 2.0, sig_y, branding.get("controller_title", "Controller of Examinations")[:28])
        c.restoreState()

    # Subtle bottom barcode/footer tag
    c.saveState()
    c.setFont("Helvetica", 6.2)
    c.setFillColor(colors.HexColor("#64748b"))
    c.drawCentredString(
        page_w / 2.0,
        7.3 * mm,
        f"{branding.get('name', 'School')}  •  OMR Sheet ({num_q} Qs, {len(bubbles)} Bubbles, {omr_cfg.get('paper_size', 'A4')})  •  Do Not Fold or Staple",
    )
    c.restoreState()


def build_omr_sheet_pdf(omr_cfg, branding, candidates=None, answer_key=None):
    """
    Generates a crisp vector OMR Bubble Sheet PDF.
    If `candidates` is a non-empty list of dicts, generates 1 personalized OMR page per candidate.
    Otherwise generates 1 blank (or class-filled) OMR sheet.
    """
    pagesize = _get_pagesize(omr_cfg.get("paper_size", "A4"))
    page_w, page_h = pagesize
    buf = io.BytesIO()
    c = canvas.Canvas(buf, pagesize=pagesize)
    c.setTitle(omr_cfg.get("title") or "OMR Objective Answer Sheet")

    if candidates:
        for idx, cand in enumerate(candidates):
            if idx > 0:
                c.showPage()
            _draw_omr_page(c, page_w, page_h, omr_cfg, branding, candidate=cand, answer_key=answer_key)
    else:
        _draw_omr_page(c, page_w, page_h, omr_cfg, branding, candidate=None, answer_key=answer_key)

    c.save()
    buf.seek(0)
    return buf


# ==============================================================================
# AUTO-FIT QUESTION PAPER PDF & COMBINED PAPER + OMR PDF
# ==============================================================================

def _build_question_blocks(paper, questions, portions_map):
    """
    Groups ordered questions along with optional Portion Header markers so both
    Auto-Fit calculation and PDF/DOCX rendering share the exact same structure.
    """
    blocks = []
    seen_portions = set()
    for idx, q in enumerate(questions, 1):
        pid = q.portion_id
        if pid and pid not in seen_portions and pid in portions_map:
            seen_portions.add(pid)
            p = portions_map[pid]
            blocks.append({
                "kind": "portion",
                "title": p.title,
                "instructions": p.instructions,
            })
        blocks.append({
            "kind": "question",
            "number": idx,
            "q": q,
        })
    return blocks


def compute_paper_autofit(paper, questions=None):
    """
    Determines optimal columns (1 or 2), font size (8.4pt - 10.4pt), and estimated page count
    (Front Only vs Front & Back / Multi-Page) for both the Live UI Badge and PDF layout.
    """
    if questions is None:
        questions = list(paper.questions.select_related("portion").order_by("order", "id"))
    q_count = len(questions)
    pref_cols = int(paper.columns or 0)

    if pref_cols in (1, 2):
        cols = pref_cols
    else:
        cols = 2 if q_count >= 12 else 1

    # Estimate total weighted lines
    avg_len = 0
    if q_count:
        total_chars = sum(
            len(q.statement or "") + sum(len(t) for _, t in q.get_options_list())
            for q in questions
        )
        avg_len = total_chars / float(q_count)

    # Pick ideal font size to fit neatly on 1 page (front only) or 2 pages (both sides)
    if cols == 2:
        if q_count <= 24 and avg_len <= 130:
            font_pt = 10.2
            est_pages = 1
        elif q_count <= 34 and avg_len <= 140:
            font_pt = 9.4
            est_pages = 1
        elif q_count <= 44 and avg_len <= 145:
            font_pt = 8.6
            est_pages = 1
        elif q_count <= 72:
            font_pt = 9.2
            est_pages = 2
        elif q_count <= 105:
            font_pt = 8.5
            est_pages = 2
        else:
            font_pt = 8.5
            est_pages = max(3, math.ceil(q_count / 48.0))
    else:
        if q_count <= 12:
            font_pt = 10.5
            est_pages = 1
        elif q_count <= 18:
            font_pt = 9.5
            est_pages = 1
        elif q_count <= 36:
            font_pt = 9.5
            est_pages = 2
        else:
            font_pt = 9.0
            est_pages = max(2, math.ceil(q_count / 18.0))

    if est_pages == 1:
        side_label = "1 Page (Front Only)"
    elif est_pages == 2:
        side_label = "2 Pages (Front & Back)"
    else:
        side_label = f"{est_pages} Pages"

    return {
        "columns": cols,
        "font_pt": font_pt,
        "est_pages": est_pages,
        "side_label": side_label,
        "badge_text": f"Auto-Fit OK: {side_label} • Font {font_pt}pt • {cols} Col",
    }


def _format_question_html(num, q, include_answers=False):
    stmt = xml_escape((q.statement or "").strip()).replace("\n", "<br/>")
    marks_txt = ""
    if q.marks and q.marks != Decimal("1.0"):
        m_val = int(q.marks) if q.marks == int(q.marks) else float(q.marks)
        marks_txt = f" <font color='#475569'><i>[{m_val}m]</i></font>"

    opts = q.get_options_list()
    ans_tag = ""
    if include_answers and q.correct_answer:
        ans_tag = f" &nbsp;<font color='#15803d'><b>[Ans: {xml_escape(q.correct_answer)}]</b></font>"

    lines = [f"<b>Q{num}. {stmt}</b>{marks_txt}{ans_tag}"]
    if opts:
        max_opt = max((len(t) for _, t in opts), default=0)
        if max_opt <= 14 and len(opts) <= 4:
            # Compact single-row options like paper settings.png
            inline = "&nbsp;&nbsp;&nbsp;".join(f"<b>({lbl})</b> {xml_escape(txt)}" for lbl, txt in opts)
            lines.append(f"<font color='#1e293b'>{inline}</font>")
        elif max_opt <= 32:
            # 2 options per row
            for i in range(0, len(opts), 2):
                pair = opts[i : i + 2]
                row_txt = "&nbsp;&nbsp;&nbsp;&nbsp;".join(f"<b>({lbl})</b> {xml_escape(txt)}" for lbl, txt in pair)
                lines.append(f"<font color='#1e293b'>{row_txt}</font>")
        else:
            for lbl, txt in opts:
                lines.append(f"<font color='#1e293b'><b>({lbl})</b> {xml_escape(txt)}</font>")
    elif q.question_type == "short":
        lines.append("<font color='#94a3b8'>________________________________________________</font>")
        lines.append("<font color='#94a3b8'>________________________________________________</font>")
    return "<br/>".join(lines)


def _draw_paper_pages(c, page_w, page_h, paper, branding, include_answers=False):
    """
    Renders a QuestionPaper onto canvas `c` using smart 1-col or 2-col auto-fit layout.
    Returns total pages drawn for the paper.
    """
    questions = list(paper.questions.select_related("portion").order_by("order", "id"))
    portions_map = {p.id: p for p in paper.portions.all().order_by("order", "id")}
    blocks = _build_question_blocks(paper, questions, portions_map)
    fit = compute_paper_autofit(paper, questions)

    cols = fit["columns"]
    font_pt = fit["font_pt"]
    accent_hex = branding.get("accent_color", "#142d4c")
    accent = _hex_color(accent_hex)

    margin_x = 12 * mm
    margin_bottom = 13 * mm
    content_w = page_w - 2 * margin_x
    col_gap = 6 * mm if cols == 2 else 0
    col_w = (content_w - (cols - 1) * col_gap) / float(cols)

    q_style = ParagraphStyle(
        "PaperQ",
        fontName="Helvetica",
        fontSize=font_pt,
        leading=font_pt * 1.32,
        textColor=colors.HexColor("#0f172a"),
        spaceAfter=2.2 * mm,
    )
    portion_style = ParagraphStyle(
        "PortionHdr",
        fontName="Helvetica-Bold",
        fontSize=font_pt + 0.4,
        leading=(font_pt + 0.4) * 1.3,
        textColor=colors.white,
    )

    # Pre-measure flow items so we know exact total pages for "Page X of Y"
    measured = []
    for blk in blocks:
        if blk["kind"] == "portion":
            p_obj = Paragraph(xml_escape(blk["title"].upper()), portion_style)
            pw, ph = p_obj.wrap(col_w - 4 * mm, 100 * mm)
            measured.append(("portion", blk, p_obj, ph + 4.0 * mm))
        else:
            html = _format_question_html(blk["number"], blk["q"], include_answers=include_answers)
            p_obj = Paragraph(html, q_style)
            pw, ph = p_obj.wrap(col_w, 200 * mm)
            measured.append(("question", blk, p_obj, ph + 2.6 * mm))

    # First page header height vs subsequent pages
    first_page_top = page_h - 12 * mm
    header_total_h = 37 * mm if paper.header_mode != "compact" else 31 * mm
    first_page_start_y = first_page_top - header_total_h
    next_page_start_y = page_h - 18 * mm

    # Paginate items into pages -> columns
    pages_plan = []
    cur_page = [[] for _ in range(cols)]
    cur_col = 0
    cur_y = first_page_start_y
    is_first_page = True

    for item in measured:
        item_h = item[3]
        if cur_y - item_h < margin_bottom:
            if cur_col + 1 < cols:
                cur_col += 1
                cur_y = first_page_start_y if is_first_page else next_page_start_y
            else:
                pages_plan.append(cur_page)
                cur_page = [[] for _ in range(cols)]
                cur_col = 0
                is_first_page = False
                cur_y = next_page_start_y
        cur_page[cur_col].append((cur_y, item))
        cur_y -= item_h

    pages_plan.append(cur_page)
    total_pages = len(pages_plan)

    class_lbl = paper.class_label if paper.class_header_mode == "auto" else "________"
    banner = f"{paper.title}  •  {class_lbl}  •  {paper.subject_label}  •  {paper.paper_set}"
    if include_answers:
        banner += "  [ANSWER KEY]"

    for p_idx, col_lists in enumerate(pages_plan):
        if p_idx > 0:
            c.showPage()
        _draw_watermark(c, page_w, page_h, branding.get("watermark_text", ""))

        if p_idx == 0:
            hy = _draw_school_header_box(c, margin_x, first_page_top, content_w, branding, banner, accent_hex=accent_hex, compact=True)
            # Candidate fillable bar below banner
            bar_h = 8.2 * mm
            bar_y = hy - bar_h
            c.saveState()
            c.setStrokeColor(accent)
            c.setLineWidth(0.75)
            c.setFillColor(colors.white)
            c.rect(margin_x, bar_y, content_w, bar_h, stroke=1, fill=1)
            c.setFillColor(colors.HexColor("#0f172a"))
            c.setFont("Helvetica-Bold", 7.8)
            if paper.header_mode == "entry_test":
                c.drawString(margin_x + 2.5 * mm, bar_y + 2.6 * mm, "Name: _______________________")
                c.drawString(margin_x + 56 * mm, bar_y + 2.6 * mm, "Roll No: ______________")
                c.drawString(margin_x + 102 * mm, bar_y + 2.6 * mm, f"Time: {paper.time_allowed}")
                c.drawRightString(margin_x + content_w - 2.5 * mm, bar_y + 2.6 * mm, f"Total Marks: {paper.total_marks_computed}")
            else:
                c.drawString(margin_x + 2.5 * mm, bar_y + 2.6 * mm, "Name: _______________________")
                c.drawString(margin_x + 62 * mm, bar_y + 2.6 * mm, "Father: _______________________")
                c.drawRightString(margin_x + content_w - 2.5 * mm, bar_y + 2.6 * mm, f"Roll No: _________   Marks: {paper.total_marks_computed}")
            c.restoreState()

            # Instructions line
            if paper.instructions:
                c.saveState()
                c.setFont("Helvetica-Oblique", 7.0)
                c.setFillColor(colors.HexColor("#475569"))
                c.drawString(margin_x, bar_y - 4.0 * mm, f"Note: {paper.instructions[:135]}")
                c.restoreState()
            start_col_y = first_page_start_y
        else:
            # Compact continuation header on Page 2+
            c.saveState()
            c.setStrokeColor(accent)
            c.setLineWidth(0.7)
            c.line(margin_x, page_h - 14 * mm, page_w - margin_x, page_h - 14 * mm)
            c.setFillColor(accent)
            c.setFont("Helvetica-Bold", 8.0)
            c.drawString(margin_x, page_h - 12.2 * mm, f"{branding.get('name', '').upper()}  •  {paper.title} ({paper.paper_set})")
            c.drawRightString(page_w - margin_x, page_h - 12.2 * mm, f"{class_lbl}  •  {paper.subject_label}")
            c.restoreState()
            start_col_y = next_page_start_y

        # Draw vertical divider between 2 columns
        if cols == 2:
            c.saveState()
            c.setStrokeColor(colors.HexColor("#cbd5e1"))
            c.setLineWidth(0.5)
            div_x = margin_x + col_w + col_gap / 2.0
            c.line(div_x, start_col_y, div_x, margin_bottom + 2 * mm)
            c.restoreState()

        # Draw column items
        for c_idx, items in enumerate(col_lists):
            x0 = margin_x + c_idx * (col_w + col_gap)
            for y_top, (kind, blk, p_obj, total_h) in items:
                if kind == "portion":
                    bar_h = total_h - 1.5 * mm
                    c.saveState()
                    c.setFillColor(accent)
                    c.roundRect(x0, y_top - bar_h, col_w, bar_h, 2, stroke=0, fill=1)
                    p_obj.drawOn(c, x0 + 2 * mm, y_top - bar_h + 1.2 * mm)
                    c.restoreState()
                else:
                    p_h = total_h - 2.6 * mm
                    p_obj.drawOn(c, x0, y_top - p_h)

        # Page footer
        c.saveState()
        c.setStrokeColor(colors.HexColor("#e2e8f0"))
        c.setLineWidth(0.5)
        c.line(margin_x, 10.5 * mm, page_w - margin_x, 10.5 * mm)
        c.setFont("Helvetica", 7.2)
        c.setFillColor(colors.HexColor("#64748b"))
        c.drawString(margin_x, 7.2 * mm, f"{branding.get('name', '')}  •  {paper.paper_set}")
        c.drawRightString(page_w - margin_x, 7.2 * mm, f"Page {p_idx + 1} of {total_pages}  •  {cols} Col • {font_pt}pt")
        c.restoreState()

    return total_pages


def build_question_paper_pdf(paper, branding, include_answers=False, append_omr=False):
    """
    Generates Question Paper PDF, optionally with Answers highlighted or with
    a matching OMR Bubble Answer Sheet appended at the end (Combined Paper + OMR PDF).
    """
    pagesize = _get_pagesize(paper.paper_size)
    page_w, page_h = pagesize
    buf = io.BytesIO()
    c = canvas.Canvas(buf, pagesize=pagesize)
    c.setTitle(f"{paper.title} - {paper.paper_set}")

    _draw_paper_pages(c, page_w, page_h, paper, branding, include_answers=include_answers)

    if append_omr:
        c.showPage()
        questions = list(paper.questions.order_by("order", "id"))
        q_count = max(10, len(questions))
        omr_cfg = {
            "title": f"OMR ANSWER SHEET — {paper.title}",
            "class_label": paper.class_label,
            "subject_label": paper.subject_label,
            "paper_set": paper.paper_set,
            "total_marks": paper.total_marks_computed or q_count,
            "num_questions": q_count,
            "bubble_option_mode": paper.bubble_option_mode or "4",
            "roll_grid_digits": paper.roll_grid_digits or 6,
            "class_field_mode": paper.class_header_mode or "auto",
            "paper_size": paper.paper_size or "A4",
            "exam_date_str": paper.exam_date.strftime("%d %b %Y") if paper.exam_date else "",
            "show_signatures": True,
            "show_qr_code": False,
        }
        ans_key = None
        if include_answers:
            ans_key = {idx: q.correct_answer for idx, q in enumerate(questions, 1) if q.correct_answer}
        _draw_omr_page(c, page_w, page_h, omr_cfg, branding, candidate=None, answer_key=ans_key)

    c.save()
    buf.seek(0)
    return buf


def build_answer_key_pdf(paper, branding):
    """Generates a clean Printable Master Answer Key PDF (tabular + visual OMR Key overlay)."""
    pagesize = _get_pagesize(paper.paper_size)
    page_w, page_h = pagesize
    buf = io.BytesIO()
    c = canvas.Canvas(buf, pagesize=pagesize)
    c.setTitle(f"Answer Key - {paper.title} ({paper.paper_set})")

    questions = list(paper.questions.order_by("order", "id"))
    ans_key = {idx: q.correct_answer for idx, q in enumerate(questions, 1) if q.correct_answer}
    omr_cfg = {
        "title": f"OFFICIAL MASTER ANSWER KEY — {paper.title}",
        "class_label": paper.class_label,
        "subject_label": paper.subject_label,
        "paper_set": paper.paper_set,
        "total_marks": paper.total_marks_computed or len(questions),
        "num_questions": max(10, len(questions)),
        "bubble_option_mode": paper.bubble_option_mode or "4",
        "roll_grid_digits": paper.roll_grid_digits or 6,
        "class_field_mode": "auto",
        "paper_size": paper.paper_size or "A4",
        "exam_date_str": paper.exam_date.strftime("%d %b %Y") if paper.exam_date else "",
        "show_signatures": True,
        "show_qr_code": False,
    }
    _draw_omr_page(c, page_w, page_h, omr_cfg, branding, candidate=None, answer_key=ans_key)
    c.save()
    buf.seek(0)
    return buf


def build_paper_students_pack_pdf(paper, candidate_dicts, branding, include_paper_each=False, pre_shade_roll=False):
    """
    Generates Personalized OMR Sheets (or Combined Paper + Personalized OMR) for a list of
    Existing School Students or Entry Test Candidates directly from a QuestionPaper.
    """
    pagesize = _get_pagesize(paper.paper_size)
    page_w, page_h = pagesize
    buf = io.BytesIO()
    c = canvas.Canvas(buf, pagesize=pagesize)
    c.setTitle(f"{paper.title} - Student OMR Pack")

    q_count = max(5, paper.question_count or 100)
    omr_cfg = {
        "title": f"OMR ANSWER SHEET — {paper.title}",
        "class_label": paper.class_label,
        "subject_label": paper.subject_label,
        "paper_set": paper.paper_set,
        "total_marks": paper.total_marks_computed or q_count,
        "num_questions": q_count,
        "bubble_option_mode": paper.bubble_option_mode or "4",
        "roll_grid_digits": paper.roll_grid_digits or 6,
        "class_field_mode": "auto",
        "paper_size": paper.paper_size or "A4",
        "exam_date_str": paper.exam_date.strftime("%d %b %Y") if paper.exam_date else "",
        "show_signatures": True,
        "show_qr_code": True,
        "pre_shade_roll_bubbles": pre_shade_roll,
    }

    for idx, cand in enumerate(candidate_dicts):
        if idx > 0:
            c.showPage()
        if include_paper_each:
            _draw_paper_pages(c, page_w, page_h, paper, branding, include_answers=False)
            c.showPage()
        _draw_omr_page(c, page_w, page_h, omr_cfg, branding, candidate=cand)

    c.save()
    buf.seek(0)
    return buf


# ==============================================================================
# TESTING-AGENCY GRADE ENTRY TEST ROLL NUMBER SLIPS (ADMIT CARDS) PDF
# ==============================================================================

def _draw_single_roll_slip(c, x, top_y, width, height, batch, cand, branding, portion_summary):
    """
    Draws one razor-sharp Testing-Agency style Entry Test Roll Number Slip (Admit Card)
    inside bounding box (x, top_y - height, width, height).
    """
    accent_hex = branding.get("accent_color", "#142d4c")
    accent = _hex_color(accent_hex)
    gold = colors.HexColor("#b45309")
    border_soft = colors.HexColor("#cbd5e1")
    text_dark = colors.HexColor("#0f172a")
    compact = height < 155 * mm

    bottom_y = top_y - height

    c.saveState()
    # Outer slip card border
    c.setFillColor(colors.white)
    c.setStrokeColor(accent)
    c.setLineWidth(1.3)
    c.roundRect(x, bottom_y, width, height, 3, stroke=1, fill=1)

    # Inner double hairline
    c.setStrokeColor(colors.HexColor("#94a3b8"))
    c.setLineWidth(0.4)
    c.roundRect(x + 1.4 * mm, bottom_y + 1.4 * mm, width - 2.8 * mm, height - 2.8 * mm, 2, stroke=1, fill=0)

    inner_x = x + 4.0 * mm
    inner_w = width - 8.0 * mm
    cur_y = top_y - 3.6 * mm

    # Slip banner adjusts cleanly for Monthly/School Tests vs Entry Tests
    if getattr(batch, "batch_type", "entry_test") in ("monthly_test", "term_exam"):
        slip_kind_label = "EXAMINATION / MONTHLY TEST ROLL NUMBER SLIP"
    elif getattr(batch, "batch_type", "entry_test") == "scholarship":
        slip_kind_label = "SCHOLARSHIP / COMPETITION TEST ADMIT CARD"
    else:
        slip_kind_label = "ENTRY TEST ROLL NUMBER SLIP / ADMIT CARD"
    banner_txt = f"{slip_kind_label}  •  {batch.name.upper()}"
    cur_y = _draw_school_header_box(c, inner_x, cur_y, inner_w, branding, banner_txt, accent_hex=accent_hex, compact=compact)
    cur_y -= 2.8 * mm

    # --- TOP HIGHLIGHT STRIP: ROLL NUMBER + BOOKLET SET + TEST DATE/TIME ---
    roll_bar_h = 11.5 * mm if compact else 14 * mm
    roll_bar_y = cur_y - roll_bar_h
    c.setFillColor(colors.HexColor("#eff6ff"))
    c.setStrokeColor(accent)
    c.setLineWidth(0.8)
    c.rect(inner_x, roll_bar_y, inner_w, roll_bar_h, stroke=1, fill=1)

    # Roll Number prominent pill
    c.setFillColor(accent)
    c.rect(inner_x, roll_bar_y, 52 * mm, roll_bar_h, stroke=0, fill=1)
    c.setFillColor(colors.HexColor("#bfdbfe"))
    c.setFont("Helvetica-Bold", 6.5)
    c.drawString(inner_x + 2.5 * mm, roll_bar_y + roll_bar_h - 3.6 * mm, "OFFICIAL ROLL NUMBER")
    c.setFillColor(colors.white)
    c.setFont("Helvetica-Bold", 13.5 if compact else 15.0)
    c.drawString(inner_x + 2.5 * mm, roll_bar_y + 2.2 * mm, cand.roll_number or "PENDING")

    # Middle info inside strip
    date_str = batch.test_date.strftime("%d %b %Y (%a)") if batch.test_date else "To Be Announced"
    c.setFillColor(text_dark)
    c.setFont("Helvetica-Bold", 7.3)
    c.drawString(inner_x + 55 * mm, roll_bar_y + roll_bar_h - 4.2 * mm, f"TEST DATE: {date_str}")
    c.setFont("Helvetica", 7.2)
    c.drawString(inner_x + 55 * mm, roll_bar_y + 2.2 * mm, f"Reporting: {batch.reporting_time}   |   Test: {batch.test_time}")

    # Paper Set badge on right
    set_w = 28 * mm
    c.setFillColor(gold)
    c.rect(inner_x + inner_w - set_w, roll_bar_y, set_w, roll_bar_h, stroke=0, fill=1)
    c.setFillColor(colors.HexColor("#fef3c7"))
    c.setFont("Helvetica-Bold", 6.0)
    c.drawCentredString(inner_x + inner_w - set_w / 2.0, roll_bar_y + roll_bar_h - 3.6 * mm, "BOOKLET SET")
    c.setFillColor(colors.white)
    c.setFont("Helvetica-Bold", 10.5)
    c.drawCentredString(inner_x + inner_w - set_w / 2.0, roll_bar_y + 2.4 * mm, cand.paper_set or "Set A")

    cur_y = roll_bar_y - 2.6 * mm

    # --- CANDIDATE INFO TABLE (Left) + PHOTO & QR CODE (Right) ---
    right_panel_w = 46 * mm if compact else 50 * mm
    info_w = inner_w - right_panel_w - 3 * mm
    info_h = 33 * mm if compact else 42 * mm
    info_bottom = cur_y - info_h

    # Candidate fields grid
    rows_data = [
        ("Candidate Name", cand.full_name.upper(), "Applying Class", cand.class_label),
        ("Father's Name", cand.father_name.upper(), "Gender", cand.gender or "-"),
        ("B-Form / CNIC", cand.b_form_cnic or "-", "Contact / Mobile", cand.phone or "-"),
        ("Exam Hall / Room", f"{cand.room_hall or 'Hall 01'}  (Seat: {cand.seat_no or '-'})", "Previous School", (cand.previous_school or "-")[:22]),
        ("Test Center / Venue", (batch.test_venue or "Main Campus")[:46], "", ""),
    ]
    r_h = info_h / float(len(rows_data))
    for r_i, (k1, v1, k2, v2) in enumerate(rows_data):
        ry = cur_y - (r_i + 1) * r_h
        c.setStrokeColor(border_soft)
        c.setLineWidth(0.5)
        c.setFillColor(colors.HexColor("#f8fafc") if r_i % 2 == 0 else colors.white)
        c.rect(inner_x, ry, info_w, r_h, stroke=1, fill=1)

        c.setFont("Helvetica-Bold", 6.8 if compact else 7.4)
        c.setFillColor(colors.HexColor("#475569"))
        c.drawString(inner_x + 1.8 * mm, ry + r_h * 0.30, f"{k1}:")
        c.setFont("Helvetica-Bold", 7.4 if compact else 8.2)
        c.setFillColor(text_dark)
        if k2:
            c.drawString(inner_x + 25 * mm, ry + r_h * 0.30, str(v1)[:24])
            mid_x = inner_x + info_w * 0.57
            c.setStrokeColor(border_soft)
            c.line(mid_x, ry, mid_x, ry + r_h)
            c.setFont("Helvetica-Bold", 6.8 if compact else 7.4)
            c.setFillColor(colors.HexColor("#475569"))
            c.drawString(mid_x + 1.6 * mm, ry + r_h * 0.30, f"{k2}:")
            c.setFont("Helvetica-Bold", 7.4 if compact else 8.0)
            c.setFillColor(text_dark)
            c.drawString(mid_x + 22 * mm, ry + r_h * 0.30, str(v2)[:18])
        else:
            c.drawString(inner_x + 27 * mm, ry + r_h * 0.30, str(v1)[:60])

    # Right panel: Photo Box + QR Code side by side
    rp_x = inner_x + info_w + 3 * mm
    photo_w = 22 * mm if compact else 24 * mm
    photo_h = min(info_h, 29 * mm if compact else 33 * mm)
    photo_y = cur_y - photo_h
    c.setStrokeColor(accent)
    c.setLineWidth(0.7)
    c.setFillColor(colors.HexColor("#f8fafc"))
    c.rect(rp_x, photo_y, photo_w, photo_h, stroke=1, fill=1)

    drew_photo = False
    photo_field = cand.photo if (cand.photo and getattr(cand.photo, "name", "")) else (
        cand.enrolled_student.profile_picture
        if (getattr(cand, "enrolled_student", None) and cand.enrolled_student.profile_picture and getattr(cand.enrolled_student.profile_picture, "name", ""))
        else None
    )
    if photo_field:
        try:
            if os.path.exists(photo_field.path):
                c.drawImage(photo_field.path, rp_x + 0.8 * mm, photo_y + 0.8 * mm, width=photo_w - 1.6 * mm, height=photo_h - 1.6 * mm, preserveAspectRatio=True, anchor="c")
                drew_photo = True
        except Exception:
            pass
    if not drew_photo:
        c.setFont("Helvetica", 6.2)
        c.setFillColor(colors.HexColor("#64748b"))
        c.drawCentredString(rp_x + photo_w / 2.0, photo_y + photo_h / 2.0 + 1.8 * mm, "Paste Recent")
        c.drawCentredString(rp_x + photo_w / 2.0, photo_y + photo_h / 2.0 - 1.8 * mm, "Passport Photo")

    # QR Code next to photo
    qr_w = right_panel_w - photo_w - 2 * mm
    qr_s = min(qr_w, photo_h - 4 * mm)
    qr_x = rp_x + photo_w + 2 * mm
    qr_y = cur_y - qr_s
    qr_data = (
        f"ENTRYTEST|ROLL:{cand.roll_number}|NAME:{cand.full_name}|"
        f"CLASS:{cand.class_label}|HALL:{cand.room_hall}|SEAT:{cand.seat_no}|SET:{cand.paper_set}"
    )
    try:
        c.drawImage(_make_qr_reader(qr_data), qr_x, qr_y, width=qr_s, height=qr_s)
        c.setFont("Helvetica-Bold", 5.8)
        c.setFillColor(accent)
        c.drawCentredString(qr_x + qr_s / 2.0, qr_y - 3.2 * mm, "VERIFIED QR")
    except Exception:
        pass

    cur_y = info_bottom - 2.4 * mm

    # --- OPTIONAL PORTION / SYLLABUS BREAKDOWN TABLE (If paper is linked) ---
    if portion_summary:
        p_hdr_h = 4.8 * mm
        p_row_h = 4.6 * mm
        cols_p = min(4, len(portion_summary))
        cell_w = inner_w / float(cols_p)
        c.setFillColor(accent)
        c.rect(inner_x, cur_y - p_hdr_h, inner_w, p_hdr_h, stroke=0, fill=1)
        c.setFillColor(colors.white)
        c.setFont("Helvetica-Bold", 6.6)
        total_qs = sum(p["count"] for p in portion_summary)
        total_ms = sum(p["marks"] for p in portion_summary)
        c.drawString(inner_x + 2 * mm, cur_y - p_hdr_h + 1.4 * mm, f"TEST PORTIONS / SUBJECT WEIGHTAGE  (Total: {total_qs} Qs | {total_ms} Marks)")

        cur_y -= p_hdr_h
        for i in range(0, len(portion_summary), cols_p):
            chunk = portion_summary[i : i + cols_p]
            ry = cur_y - p_row_h
            for ci, item in enumerate(chunk):
                cx = inner_x + ci * cell_w
                c.setStrokeColor(border_soft)
                c.setLineWidth(0.5)
                c.setFillColor(colors.HexColor("#f8fafc"))
                c.rect(cx, ry, cell_w, p_row_h, stroke=1, fill=1)
                c.setFillColor(text_dark)
                c.setFont("Helvetica-Bold", 6.4)
                c.drawCentredString(cx + cell_w / 2.0, ry + 1.4 * mm, f"{item['subject'][:14]}: {item['count']} Qs ({item['marks']}M)")
            cur_y = ry
        cur_y -= 2.2 * mm

    # --- INSTRUCTIONS BOX ---
    sig_space = 13.5 * mm if compact else 20 * mm
    inst_bottom = bottom_y + sig_space
    inst_h = max(14 * mm, cur_y - inst_bottom)
    c.setFillColor(colors.HexColor("#fffbeb"))
    c.setStrokeColor(colors.HexColor("#f59e0b"))
    c.setLineWidth(0.55)
    c.rect(inner_x, inst_bottom, inner_w, inst_h, stroke=1, fill=1)

    c.setFillColor(colors.HexColor("#92400e"))
    c.setFont("Helvetica-Bold", 6.8 if compact else 7.6)
    c.drawString(inner_x + 2 * mm, cur_y - 3.6 * mm, "IMPORTANT INSTRUCTIONS FOR CANDIDATES:")

    raw_lines = [ln.strip() for ln in (branding.get("slip_instructions") or "").splitlines() if ln.strip()]
    max_lines = 4 if compact else 7
    line_y = cur_y - 7.0 * mm
    line_step = 3.2 * mm if compact else 4.2 * mm
    c.setFillColor(colors.HexColor("#334155"))
    c.setFont("Helvetica", 6.1 if compact else 7.2)
    for ln in raw_lines[:max_lines]:
        if line_y < inst_bottom + 1.2 * mm:
            break
        c.drawString(inner_x + 2 * mm, line_y, ln[:125])
        line_y -= line_step

    # --- SIGNATURES AT BOTTOM OF SLIP ---
    sig_y = bottom_y + 4.0 * mm
    sig_line_y = sig_y + 3.6 * mm
    sig_w = 42 * mm
    c.setStrokeColor(colors.HexColor("#334155"))
    c.setLineWidth(0.6)
    c.setFont("Helvetica-Bold", 6.8 if compact else 7.6)
    c.setFillColor(text_dark)

    c.line(inner_x + 4 * mm, sig_line_y, inner_x + 4 * mm + sig_w, sig_line_y)
    c.drawCentredString(inner_x + 4 * mm + sig_w / 2.0, sig_y, "Candidate Signature")

    mid_sx = inner_x + inner_w / 2.0 - sig_w / 2.0
    c.line(mid_sx, sig_line_y, mid_sx + sig_w, sig_line_y)
    c.drawCentredString(inner_x + inner_w / 2.0, sig_y, "Test Coordinator / Invigilator")

    right_sx = inner_x + inner_w - 4 * mm - sig_w
    c.line(right_sx, sig_line_y, right_sx + sig_w, sig_line_y)
    c.drawCentredString(right_sx + sig_w / 2.0, sig_y, branding.get("controller_title", "Controller of Examinations")[:28])

    c.restoreState()


def build_entry_test_roll_slips_pdf(batch, candidates, branding, slips_per_page=2):
    """
    Generates Testing-Agency quality Entry Test Roll Number Slips PDF (2 per A4 page or 1 full page).
    """
    pagesize = A4
    page_w, page_h = pagesize
    buf = io.BytesIO()
    c = canvas.Canvas(buf, pagesize=pagesize)
    c.setTitle(f"Roll Number Slips - {batch.name}")

    portion_summary = batch.linked_paper.get_portion_summary() if batch.linked_paper else []
    margin_x = 10 * mm
    margin_y = 8 * mm
    slip_w = page_w - 2 * margin_x

    if slips_per_page == 1:
        slip_h = page_h - 2 * margin_y
        for idx, cand in enumerate(candidates):
            if idx > 0:
                c.showPage()
            _draw_watermark(c, page_w, page_h, branding.get("watermark_text", ""))
            _draw_single_roll_slip(c, margin_x, page_h - margin_y, slip_w, slip_h, batch, cand, branding, portion_summary)
    else:
        gap_y = 7 * mm
        slip_h = (page_h - 2 * margin_y - gap_y) / 2.0
        for idx, cand in enumerate(candidates):
            slot = idx % 2
            if idx > 0 and slot == 0:
                c.showPage()
            if slot == 0:
                _draw_watermark(c, page_w, page_h, branding.get("watermark_text", ""))
                top_y = page_h - margin_y
                _draw_single_roll_slip(c, margin_x, top_y, slip_w, slip_h, batch, cand, branding, portion_summary)
                # Dashed scissor cut line in middle
                cut_y = margin_y + slip_h + gap_y / 2.0
                c.saveState()
                c.setDash(4, 3)
                c.setStrokeColor(colors.HexColor("#94a3b8"))
                c.setLineWidth(0.7)
                c.line(margin_x, cut_y, page_w - margin_x, cut_y)
                c.setDash()
                c.setFillColor(colors.white)
                c.rect(page_w / 2.0 - 16 * mm, cut_y - 2 * mm, 32 * mm, 4 * mm, stroke=0, fill=1)
                c.setFillColor(colors.HexColor("#64748b"))
                c.setFont("Helvetica", 6.5)
                c.drawCentredString(page_w / 2.0, cut_y - 1.1 * mm, "CUT ALONG THIS LINE")
                c.restoreState()
            else:
                top_y = margin_y + slip_h
                _draw_single_roll_slip(c, margin_x, top_y, slip_w, slip_h, batch, cand, branding, portion_summary)

    c.save()
    buf.seek(0)
    return buf


def build_candidate_combined_pack_pdf(batch, candidates, branding, pre_shade_roll=False):
    """
    For each Entry Test Candidate, generates:
      Page 1: Official Full-Page Entry Test Roll Number Slip (Admit Card)
      Page 2: Personalized Pre-Filled OMR Bubble Answer Sheet with Roll Grid & QR Code
    """
    pagesize = A4
    page_w, page_h = pagesize
    buf = io.BytesIO()
    c = canvas.Canvas(buf, pagesize=pagesize)
    c.setTitle(f"Candidate Roll Slips + OMR Pack - {batch.name}")

    portion_summary = batch.linked_paper.get_portion_summary() if batch.linked_paper else []
    margin_x = 10 * mm
    margin_y = 10 * mm
    slip_w = page_w - 2 * margin_x
    slip_h = page_h - 2 * margin_y

    omr_num_q = batch.linked_paper.question_count if (batch.linked_paper and batch.linked_paper.question_count >= 5) else batch.omr_num_questions
    omr_subject = batch.linked_paper.subject_label if batch.linked_paper else f"{batch.name}"

    for idx, cand in enumerate(candidates):
        if idx > 0:
            c.showPage()
        # Page A: Roll Slip
        _draw_watermark(c, page_w, page_h, branding.get("watermark_text", ""))
        _draw_single_roll_slip(c, margin_x, page_h - margin_y, slip_w, slip_h, batch, cand, branding, portion_summary)

        # Page B: Personalized OMR Sheet
        c.showPage()
        omr_cfg = {
            "title": f"ENTRY TEST OMR ANSWER SHEET — {batch.name}",
            "class_label": cand.class_label,
            "subject_label": omr_subject,
            "paper_set": cand.paper_set or "Set A",
            "total_marks": batch.linked_paper.total_marks_computed if batch.linked_paper else omr_num_q,
            "num_questions": max(5, omr_num_q or 100),
            "bubble_option_mode": batch.omr_bubble_mode or "4",
            "roll_grid_digits": batch.roll_digit_length or 6,
            "class_field_mode": "auto",
            "paper_size": "A4",
            "exam_date_str": batch.test_date.strftime("%d %b %Y") if batch.test_date else "",
            "show_signatures": True,
            "show_qr_code": True,
            "pre_shade_roll_bubbles": pre_shade_roll,
        }
        cand_dict = {
            "full_name": cand.full_name,
            "father_name": cand.father_name,
            "roll_number": cand.roll_number,
            "class_label": cand.class_label,
            "paper_set": cand.paper_set,
            "room_hall": cand.room_hall,
            "seat_no": cand.seat_no,
        }
        _draw_omr_page(c, page_w, page_h, omr_cfg, branding, candidate=cand_dict)

    c.save()
    buf.seek(0)
    return buf


# ==============================================================================
# HALL-WISE ATTENDANCE & SEATING PLAN PDF
# ==============================================================================

def build_entry_test_attendance_pdf(batch, candidates, branding):
    """
    Generates a clean Hall/Room-wise Attendance & Seating Plan PDF for Invigilators.
    """
    pagesize = A4
    page_w, page_h = pagesize
    buf = io.BytesIO()
    c = canvas.Canvas(buf, pagesize=pagesize)
    c.setTitle(f"Attendance & Seating Plan - {batch.name}")

    accent_hex = branding.get("accent_color", "#142d4c")
    accent = _hex_color(accent_hex)
    margin_x = 12 * mm
    content_w = page_w - 2 * margin_x

    # Group candidates by Hall / Room
    halls = {}
    for cand in candidates:
        h = cand.room_hall or "Hall 01"
        halls.setdefault(h, []).append(cand)

    cols = [
        ("Sr", 9 * mm),
        ("Roll Number", 25 * mm),
        ("Seat", 13 * mm),
        ("Candidate Name", 40 * mm),
        ("Father's Name", 36 * mm),
        ("Class", 20 * mm),
        ("Set", 14 * mm),
        ("Candidate Signature", 29 * mm),
    ]
    row_h = 7.4 * mm

    first_page = True
    for hall_name, hall_cands in sorted(halls.items()):
        rows_per_page = 27
        for start in range(0, len(hall_cands), rows_per_page):
            if not first_page:
                c.showPage()
            first_page = False
            chunk = hall_cands[start : start + rows_per_page]
            top_y = page_h - 12 * mm
            date_str = batch.test_date.strftime("%d %b %Y") if batch.test_date else "TBA"
            banner = f"ATTENDANCE & SEATING SHEET  •  {batch.name}  •  {hall_name}  •  Date: {date_str}"
            cur_y = _draw_school_header_box(c, margin_x, top_y, content_w, branding, banner, accent_hex=accent_hex, compact=True)
            cur_y -= 4 * mm

            # Table header
            hdr_h = 7.2 * mm
            c.saveState()
            c.setFillColor(accent)
            c.rect(margin_x, cur_y - hdr_h, content_w, hdr_h, stroke=0, fill=1)
            c.setFillColor(colors.white)
            c.setFont("Helvetica-Bold", 7.6)
            cx = margin_x
            for lbl, cw in cols:
                c.drawCentredString(cx + cw / 2.0, cur_y - hdr_h + 2.2 * mm, lbl)
                cx += cw
            cur_y -= hdr_h

            for idx_in_chunk, cand in enumerate(chunk, start + 1):
                ry = cur_y - row_h
                c.setFillColor(colors.HexColor("#f8fafc") if idx_in_chunk % 2 == 0 else colors.white)
                c.rect(margin_x, ry, content_w, row_h, stroke=0, fill=1)
                c.setStrokeColor(colors.HexColor("#cbd5e1"))
                c.setLineWidth(0.5)
                cx = margin_x
                vals = [
                    str(idx_in_chunk),
                    cand.roll_number or "-",
                    cand.seat_no or "-",
                    cand.full_name[:26],
                    cand.father_name[:24],
                    cand.class_label[:14],
                    cand.paper_set or "-",
                    "",
                ]
                for ci, ((_, cw), val) in enumerate(zip(cols, vals)):
                    c.rect(cx, ry, cw, row_h, stroke=1, fill=0)
                    c.setFillColor(colors.HexColor("#0f172a"))
                    c.setFont("Helvetica-Bold" if ci in (1, 3) else "Helvetica", 7.5)
                    if ci in (0, 1, 2, 5, 6):
                        c.drawCentredString(cx + cw / 2.0, ry + 2.3 * mm, val)
                    else:
                        c.drawString(cx + 1.5 * mm, ry + 2.3 * mm, val)
                    cx += cw
                cur_y = ry

            # Summary & Invigilator Sign at bottom
            foot_y = 14 * mm
            c.setFillColor(colors.HexColor("#0f172a"))
            c.setFont("Helvetica-Bold", 7.8)
            c.drawString(margin_x, foot_y + 4 * mm, f"Hall Total: {len(hall_cands)}   |   Present: ______   |   Absent: ______")
            c.drawRightString(page_w - margin_x, foot_y + 4 * mm, "Invigilator Name & Signature: ___________________________")
            c.restoreState()

    c.save()
    buf.seek(0)
    return buf


# ==============================================================================
# QUESTION DATA BANK PDF BOOKLET
# ==============================================================================

def build_question_bank_pdf(items, branding, title="Master Question Data Bank", include_answers=True):
    """Generates a clean printable PDF booklet from filtered QuestionBankItem records."""
    pagesize = A4
    page_w, page_h = pagesize
    buf = io.BytesIO()
    c = canvas.Canvas(buf, pagesize=pagesize)
    c.setTitle(title)

    accent_hex = branding.get("accent_color", "#142d4c")
    accent = _hex_color(accent_hex)
    margin_x = 12 * mm
    margin_bottom = 14 * mm
    content_w = page_w - 2 * margin_x

    q_style = ParagraphStyle(
        "BankQ",
        fontName="Helvetica",
        fontSize=9.2,
        leading=12.2,
        textColor=colors.HexColor("#0f172a"),
    )

    top_y = page_h - 12 * mm
    banner = f"{title.upper()}  •  Total Questions: {len(items)}"
    cur_y = _draw_school_header_box(c, margin_x, top_y, content_w, branding, banner, accent_hex=accent_hex, compact=True)
    cur_y -= 5 * mm
    page_num = 1

    last_group = None
    for idx, item in enumerate(items, 1):
        group_key = f"{item.subject_label}  |  {item.class_label}" + (f"  —  {item.portion_topic}" if item.portion_topic else "")
        if group_key != last_group:
            if cur_y - 14 * mm < margin_bottom:
                c.showPage()
                page_num += 1
                cur_y = page_h - 16 * mm
            c.saveState()
            c.setFillColor(accent)
            c.roundRect(margin_x, cur_y - 6.2 * mm, content_w, 6.2 * mm, 2, stroke=0, fill=1)
            c.setFillColor(colors.white)
            c.setFont("Helvetica-Bold", 8.2)
            c.drawString(margin_x + 2.5 * mm, cur_y - 4.5 * mm, group_key[:105])
            c.restoreState()
            cur_y -= 8.0 * mm
            last_group = group_key

        html = _format_question_html(idx, item, include_answers=include_answers)
        p = Paragraph(html, q_style)
        _, ph = p.wrap(content_w, 160 * mm)
        if cur_y - ph < margin_bottom:
            c.saveState()
            c.setFont("Helvetica", 7.2)
            c.setFillColor(colors.HexColor("#64748b"))
            c.drawRightString(page_w - margin_x, 8 * mm, f"Page {page_num}")
            c.restoreState()
            c.showPage()
            page_num += 1
            cur_y = page_h - 16 * mm
        p.drawOn(c, margin_x, cur_y - ph)
        cur_y -= ph + 3.0 * mm

    c.saveState()
    c.setFont("Helvetica", 7.2)
    c.setFillColor(colors.HexColor("#64748b"))
    c.drawRightString(page_w - margin_x, 8 * mm, f"Page {page_num}")
    c.restoreState()

    c.save()
    buf.seek(0)
    return buf
