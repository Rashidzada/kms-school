"""
Editable Microsoft Word (.docx) Generator for:
- Question Papers (with School Logo, Institutional Header, 1 or 2 columns, Portions, Options)
- OMR Bubble Answer Sheets (with Candidate Details, Roll Number Grid, and Multi-Column Bubbles)
- Question Data Bank Booklets (grouped by Subject & Portion, with optional Answer Key)
"""
import io
import math
import os
from decimal import Decimal

from docx import Document
from docx.enum.section import WD_ORIENT
from docx.enum.table import WD_ALIGN_VERTICAL, WD_TABLE_ALIGNMENT
from docx.enum.text import WD_ALIGN_PARAGRAPH
from docx.oxml import OxmlElement, parse_xml
from docx.oxml.ns import nsdecls, qn
from docx.shared import Inches, Mm, Pt, RGBColor

from .pdf_generator import _bubble_key_legend, _bubble_labels_for_mode, compute_paper_autofit


def _rgb_from_hex(hex_str, fallback=(20, 45, 76)):
    try:
        h = (hex_str or "").lstrip("#")
        if len(h) == 6:
            return RGBColor(int(h[0:2], 16), int(h[2:4], 16), int(h[4:6], 16))
    except Exception:
        pass
    return RGBColor(*fallback)


def _shade_cell(cell, fill_hex):
    fill_clean = (fill_hex or "142d4c").lstrip("#")
    tcPr = cell._tc.get_or_add_tcPr()
    shd = parse_xml(f'<w:shd {nsdecls("w")} w:fill="{fill_clean}"/>')
    tcPr.append(shd)


def _set_cell_margins(cell, top=40, bottom=40, left=80, right=80):
    tcPr = cell._tc.get_or_add_tcPr()
    tcMar = OxmlElement("w:tcMar")
    for side, val in (("top", top), ("bottom", bottom), ("left", left), ("right", right)):
        node = OxmlElement(f"w:{side}")
        node.set(qn("w:w"), str(val))
        node.set(qn("w:type"), "dxa")
        tcMar.append(node)
    tcPr.append(tcMar)


def _set_table_borders(table, color="94A3B8", sz="4"):
    tblPr = table._tbl.tblPr
    borders = parse_xml(
        f'<w:tblBorders {nsdecls("w")}>'
        f'<w:top w:val="single" w:sz="{sz}" w:space="0" w:color="{color}"/>'
        f'<w:left w:val="single" w:sz="{sz}" w:space="0" w:color="{color}"/>'
        f'<w:bottom w:val="single" w:sz="{sz}" w:space="0" w:color="{color}"/>'
        f'<w:right w:val="single" w:sz="{sz}" w:space="0" w:color="{color}"/>'
        f'<w:insideH w:val="single" w:sz="{sz}" w:space="0" w:color="{color}"/>'
        f'<w:insideV w:val="single" w:sz="{sz}" w:space="0" w:color="{color}"/>'
        f"</w:tblBorders>"
    )
    tblPr.append(borders)


def _configure_page_size(section, paper_size="A4", margin_mm=12):
    ps = (paper_size or "A4").strip().upper()
    if ps == "LEGAL":
        section.page_width = Mm(216)
        section.page_height = Mm(356)
    elif ps == "LETTER":
        section.page_width = Mm(216)
        section.page_height = Mm(279)
    else:
        section.page_width = Mm(210)
        section.page_height = Mm(297)
    section.orientation = WD_ORIENT.PORTRAIT
    section.top_margin = Mm(margin_mm)
    section.bottom_margin = Mm(margin_mm)
    section.left_margin = Mm(margin_mm)
    section.right_margin = Mm(margin_mm)


def _add_institutional_header(doc, branding, banner_text):
    accent_hex = (branding.get("accent_color") or "#142d4c").lstrip("#")
    accent_rgb = _rgb_from_hex(accent_hex)

    tbl = doc.add_table(rows=2, cols=3)
    tbl.alignment = WD_TABLE_ALIGNMENT.CENTER
    tbl.autofit = False
    _set_table_borders(tbl, color=accent_hex, sz="8")

    # Row 0: Left Logo | School Name & Subtitle | Optional Secondary Logo
    c_left, c_mid, c_right = tbl.rows[0].cells
    c_left.width = Inches(0.85)
    c_mid.width = Inches(5.6)
    c_right.width = Inches(0.85)
    for cell in (c_left, c_mid, c_right):
        _shade_cell(cell, "F8FAFC")
        _set_cell_margins(cell, top=50, bottom=50, left=60, right=60)
        cell.vertical_alignment = WD_ALIGN_VERTICAL.CENTER

    logo_path = branding.get("logo_path")
    if logo_path and os.path.exists(logo_path):
        try:
            p = c_left.paragraphs[0]
            p.alignment = WD_ALIGN_PARAGRAPH.CENTER
            p.paragraph_format.space_before = Pt(0)
            p.paragraph_format.space_after = Pt(0)
            p.add_run().add_picture(logo_path, width=Inches(0.62))
        except Exception:
            pass

    p_mid = c_mid.paragraphs[0]
    p_mid.alignment = WD_ALIGN_PARAGRAPH.CENTER
    p_mid.paragraph_format.space_before = Pt(0)
    p_mid.paragraph_format.space_after = Pt(2)
    r_name = p_mid.add_run((branding.get("name") or "MODEL PUBLIC HIGH SCHOOL").upper())
    r_name.bold = True
    r_name.font.size = Pt(13.5)
    r_name.font.color.rgb = accent_rgb

    sub_parts = [p for p in [branding.get("subtitle"), branding.get("address")] if p]
    if sub_parts:
        p_sub = c_mid.add_paragraph()
        p_sub.alignment = WD_ALIGN_PARAGRAPH.CENTER
        p_sub.paragraph_format.space_before = Pt(0)
        p_sub.paragraph_format.space_after = Pt(0)
        r_sub = p_sub.add_run(" | ".join(sub_parts))
        r_sub.font.size = Pt(8)
        r_sub.font.color.rgb = RGBColor(71, 85, 105)

    sec_logo = branding.get("secondary_logo_path")
    if sec_logo and os.path.exists(sec_logo):
        try:
            p = c_right.paragraphs[0]
            p.alignment = WD_ALIGN_PARAGRAPH.CENTER
            p.paragraph_format.space_before = Pt(0)
            p.paragraph_format.space_after = Pt(0)
            p.add_run().add_picture(sec_logo, width=Inches(0.62))
        except Exception:
            pass

    # Row 1: Merged Dark Navy Banner
    banner_cell = tbl.rows[1].cells[0].merge(tbl.rows[1].cells[2])
    _shade_cell(banner_cell, accent_hex)
    _set_cell_margins(banner_cell, top=55, bottom=55, left=80, right=80)
    p_ban = banner_cell.paragraphs[0]
    p_ban.alignment = WD_ALIGN_PARAGRAPH.CENTER
    p_ban.paragraph_format.space_before = Pt(0)
    p_ban.paragraph_format.space_after = Pt(0)
    r_ban = p_ban.add_run(banner_text)
    r_ban.bold = True
    r_ban.font.size = Pt(9.5)
    r_ban.font.color.rgb = RGBColor(255, 255, 255)


def build_question_paper_docx(paper, branding, include_answers=False):
    """
    Generates an editable Word (.docx) Question Paper matching the Auto-Fit Paper Studio layout.
    """
    doc = Document()
    _configure_page_size(doc.sections[0], paper.paper_size, margin_mm=12)

    normal_style = doc.styles["Normal"]
    normal_style.font.name = "Calibri"
    normal_style.font.size = Pt(10)

    questions = list(paper.questions.select_related("portion").order_by("order", "id"))
    portions_map = {p.id: p for p in paper.portions.all().order_by("order", "id")}
    fit = compute_paper_autofit(paper, questions)
    accent_hex = (branding.get("accent_color") or "#142d4c").lstrip("#")

    class_lbl = paper.class_label if paper.class_header_mode == "auto" else "________"
    banner = f"{paper.title}  •  {class_lbl}  •  {paper.subject_label}  •  {paper.paper_set}"
    if include_answers:
        banner += "  [ANSWER KEY]"
    _add_institutional_header(doc, branding, banner)

    # Candidate Header Bar
    hdr_tbl = doc.add_table(rows=1, cols=3)
    hdr_tbl.alignment = WD_TABLE_ALIGNMENT.CENTER
    _set_table_borders(hdr_tbl, color="CBD5E1", sz="4")
    c0, c1, c2 = hdr_tbl.rows[0].cells
    for cell, txt in (
        (c0, "Name: _______________________"),
        (c1, "Father's Name: _____________________"),
        (c2, f"Roll No: _________   Marks: {paper.total_marks_computed}   Time: {paper.time_allowed}"),
    ):
        _set_cell_margins(cell, top=45, bottom=45, left=70, right=70)
        p = cell.paragraphs[0]
        p.paragraph_format.space_before = Pt(0)
        p.paragraph_format.space_after = Pt(0)
        r = p.add_run(txt)
        r.bold = True
        r.font.size = Pt(8.8)

    if paper.instructions:
        p_ins = doc.add_paragraph()
        p_ins.paragraph_format.space_before = Pt(4)
        p_ins.paragraph_format.space_after = Pt(4)
        r_i = p_ins.add_run(f"Instructions: {paper.instructions}")
        r_i.italic = True
        r_i.font.size = Pt(8.5)
        r_i.font.color.rgb = RGBColor(71, 85, 105)

    # Switch to 2 columns via continuous section break if fit['columns'] == 2
    if fit["columns"] == 2:
        sec2 = doc.add_section(0)  # WD_SECTION.CONTINUOUS = 0
        _configure_page_size(sec2, paper.paper_size, margin_mm=12)
        sectPr = sec2._sectPr
        cols_el = sectPr.xpath("./w:cols")
        cols_node = cols_el[0] if cols_el else OxmlElement("w:cols")
        if not cols_el:
            sectPr.append(cols_node)
        cols_node.set(qn("w:num"), "2")
        cols_node.set(qn("w:space"), "340")
        cols_node.set(qn("w:sep"), "1")

    seen_portions = set()
    q_font_pt = max(8.5, min(10.5, fit["font_pt"]))

    for idx, q in enumerate(questions, 1):
        if q.portion_id and q.portion_id not in seen_portions and q.portion_id in portions_map:
            seen_portions.add(q.portion_id)
            portion = portions_map[q.portion_id]
            p_tbl = doc.add_table(rows=1, cols=1)
            cell = p_tbl.rows[0].cells[0]
            _shade_cell(cell, accent_hex)
            _set_cell_margins(cell, top=35, bottom=35, left=70, right=70)
            pp = cell.paragraphs[0]
            pp.paragraph_format.space_before = Pt(0)
            pp.paragraph_format.space_after = Pt(0)
            pr = pp.add_run(portion.title.upper())
            pr.bold = True
            pr.font.size = Pt(q_font_pt)
            pr.font.color.rgb = RGBColor(255, 255, 255)

        p_q = doc.add_paragraph()
        p_q.paragraph_format.space_before = Pt(4)
        p_q.paragraph_format.space_after = Pt(1.5)
        p_q.paragraph_format.keep_with_next = True
        r_q = p_q.add_run(f"Q{idx}. {(q.statement or '').strip()}")
        r_q.bold = True
        r_q.font.size = Pt(q_font_pt)
        if q.marks and q.marks != Decimal("1.0"):
            mv = int(q.marks) if q.marks == int(q.marks) else float(q.marks)
            r_m = p_q.add_run(f"  [{mv} Marks]")
            r_m.italic = True
            r_m.font.size = Pt(q_font_pt - 0.8)
            r_m.font.color.rgb = RGBColor(100, 116, 139)
        if include_answers and q.correct_answer:
            r_a = p_q.add_run(f"  [Ans: {q.correct_answer}]")
            r_a.bold = True
            r_a.font.size = Pt(q_font_pt - 0.5)
            r_a.font.color.rgb = RGBColor(21, 128, 61)

        opts = q.get_options_list()
        if opts:
            max_len = max((len(t) for _, t in opts), default=0)
            if max_len <= 16 and len(opts) <= 4:
                p_o = doc.add_paragraph()
                p_o.paragraph_format.left_indent = Inches(0.15)
                p_o.paragraph_format.space_before = Pt(0)
                p_o.paragraph_format.space_after = Pt(3)
                for oi, (lbl, txt) in enumerate(opts):
                    if oi > 0:
                        p_o.add_run("    ")
                    rl = p_o.add_run(f"({lbl}) ")
                    rl.bold = True
                    rl.font.size = Pt(q_font_pt - 0.5)
                    rt = p_o.add_run(txt)
                    rt.font.size = Pt(q_font_pt - 0.5)
            else:
                for i in range(0, len(opts), 2):
                    pair = opts[i : i + 2]
                    p_o = doc.add_paragraph()
                    p_o.paragraph_format.left_indent = Inches(0.15)
                    p_o.paragraph_format.space_before = Pt(0)
                    p_o.paragraph_format.space_after = Pt(2)
                    for oi, (lbl, txt) in enumerate(pair):
                        if oi > 0:
                            p_o.add_run("      ")
                        rl = p_o.add_run(f"({lbl}) ")
                        rl.bold = True
                        rl.font.size = Pt(q_font_pt - 0.5)
                        rt = p_o.add_run(txt)
                        rt.font.size = Pt(q_font_pt - 0.5)
        elif q.question_type == "short":
            p_line = doc.add_paragraph("______________________________________________________")
            p_line.paragraph_format.space_after = Pt(4)

    buf = io.BytesIO()
    doc.save(buf)
    buf.seek(0)
    return buf


def build_omr_sheet_docx(omr_cfg, branding):
    """
    Generates an editable Word (.docx) OMR Bubble Answer Sheet with Candidate Details,
    Roll Number Box Grid, and Multi-Column OMR Bubble Table.
    """
    doc = Document()
    _configure_page_size(doc.sections[0], omr_cfg.get("paper_size", "A4"), margin_mm=10)
    accent_hex = (branding.get("accent_color") or "#142d4c").lstrip("#")

    title = (omr_cfg.get("title") or "OMR OBJECTIVE ANSWER SHEET").upper()
    subject_label = omr_cfg.get("subject_label") or "General Science"
    paper_set = omr_cfg.get("paper_set") or "Set A"
    total_marks = omr_cfg.get("total_marks") or omr_cfg.get("num_questions", 100)
    num_q = max(5, min(200, int(omr_cfg.get("num_questions", 100))))
    bubble_mode = str(omr_cfg.get("bubble_option_mode", "6"))
    bubbles = _bubble_labels_for_mode(bubble_mode)
    class_label = omr_cfg.get("class_label") or ""
    if omr_cfg.get("class_field_mode") == "blank":
        class_label = ""
    roll_digits = max(4, min(8, int(omr_cfg.get("roll_grid_digits", 6))))

    banner = f"{title}  •  Subject: {subject_label}  •  {paper_set}  •  Marks: {total_marks}"
    _add_institutional_header(doc, branding, banner)

    # Candidate details table
    p_sp = doc.add_paragraph()
    p_sp.paragraph_format.space_before = Pt(3)
    p_sp.paragraph_format.space_after = Pt(2)

    cand_tbl = doc.add_table(rows=4, cols=4)
    cand_tbl.alignment = WD_TABLE_ALIGNMENT.CENTER
    _set_table_borders(cand_tbl, color="94A3B8", sz="4")
    fields = [
        ("Student Name:", "", "Roll No (Boxes):", " [ ] " * roll_digits),
        ("Father's Name:", "", "Class:", class_label),
        ("Subject:", subject_label, "Paper Set:", paper_set),
        ("Exam Date:", omr_cfg.get("exam_date_str") or "", "Total Questions:", str(num_q)),
    ]
    for r_i, (k1, v1, k2, v2) in enumerate(fields):
        row = cand_tbl.rows[r_i]
        for ci, txt in enumerate((k1, v1, k2, v2)):
            cell = row.cells[ci]
            _set_cell_margins(cell, top=35, bottom=35, left=60, right=60)
            if ci in (0, 2):
                _shade_cell(cell, "F1F5F9")
            p = cell.paragraphs[0]
            p.paragraph_format.space_before = Pt(0)
            p.paragraph_format.space_after = Pt(0)
            run = p.add_run(txt)
            run.bold = ci in (0, 2)
            run.font.size = Pt(8.5)

    p_leg = doc.add_paragraph()
    p_leg.paragraph_format.space_before = Pt(4)
    p_leg.paragraph_format.space_after = Pt(4)
    r_l = p_leg.add_run(f"TOTAL QUESTIONS: {num_q}   |   {_bubble_key_legend(bubble_mode)}   |   Use Black/Blue Ballpoint Pen Only")
    r_l.bold = True
    r_l.font.size = Pt(8)
    r_l.font.color.rgb = _rgb_from_hex(accent_hex)

    # Multi-column OMR bubble table
    n_cols = 2 if num_q <= 25 else (3 if num_q <= 60 else 4)
    rows_per_col = math.ceil(num_q / float(n_cols))

    grid_tbl = doc.add_table(rows=rows_per_col + 1, cols=n_cols * 2)
    grid_tbl.alignment = WD_TABLE_ALIGNMENT.CENTER
    _set_table_borders(grid_tbl, color="CBD5E1", sz="4")

    # Header row
    hdr_row = grid_tbl.rows[0]
    bubble_hdr_txt = "  ".join(bubbles)
    for col_i in range(n_cols):
        c_q = hdr_row.cells[col_i * 2]
        c_b = hdr_row.cells[col_i * 2 + 1]
        for cell, txt in ((c_q, "Q#"), (c_b, bubble_hdr_txt)):
            _shade_cell(cell, accent_hex)
            _set_cell_margins(cell, top=25, bottom=25, left=35, right=35)
            p = cell.paragraphs[0]
            p.alignment = WD_ALIGN_PARAGRAPH.CENTER
            p.paragraph_format.space_before = Pt(0)
            p.paragraph_format.space_after = Pt(0)
            r = p.add_run(txt)
            r.bold = True
            r.font.size = Pt(7.5)
            r.font.color.rgb = RGBColor(255, 255, 255)

    bubble_row_txt = " ".join(f"({b})" for b in bubbles)
    for r_i in range(rows_per_col):
        row = grid_tbl.rows[r_i + 1]
        for col_i in range(n_cols):
            q_num = col_i * rows_per_col + r_i + 1
            c_q = row.cells[col_i * 2]
            c_b = row.cells[col_i * 2 + 1]
            if r_i % 2 == 1:
                _shade_cell(c_q, "F8FAFC")
                _shade_cell(c_b, "F8FAFC")
            _set_cell_margins(c_q, top=18, bottom=18, left=30, right=30)
            _set_cell_margins(c_b, top=18, bottom=18, left=30, right=30)
            pq = c_q.paragraphs[0]
            pq.alignment = WD_ALIGN_PARAGRAPH.CENTER
            pq.paragraph_format.space_before = Pt(0)
            pq.paragraph_format.space_after = Pt(0)
            pb = c_b.paragraphs[0]
            pb.alignment = WD_ALIGN_PARAGRAPH.CENTER
            pb.paragraph_format.space_before = Pt(0)
            pb.paragraph_format.space_after = Pt(0)
            if q_num <= num_q:
                rq = pq.add_run(f"{q_num}.")
                rq.bold = True
                rq.font.size = Pt(7.4)
                rb = pb.add_run(bubble_row_txt)
                rb.font.size = Pt(7.0)

    # Signature footer
    p_sig = doc.add_paragraph()
    p_sig.paragraph_format.space_before = Pt(14)
    p_sig.alignment = WD_ALIGN_PARAGRAPH.CENTER
    r_s = p_sig.add_run(
        f"Candidate Signature: ______________________      Invigilator Signature: ______________________      {branding.get('controller_title', 'Controller of Examinations')}: ____________________"
    )
    r_s.bold = True
    r_s.font.size = Pt(8)

    buf = io.BytesIO()
    doc.save(buf)
    buf.seek(0)
    return buf


def build_question_bank_docx(items, branding, title="Master Question Data Bank", include_answers=True):
    """Generates an editable Word (.docx) Question Data Bank booklet."""
    doc = Document()
    _configure_page_size(doc.sections[0], "A4", margin_mm=14)
    accent_hex = (branding.get("accent_color") or "#142d4c").lstrip("#")

    _add_institutional_header(doc, branding, f"{title.upper()}  •  Total Questions: {len(items)}")

    last_group = None
    for idx, item in enumerate(items, 1):
        group_key = f"{item.subject_label} | {item.class_label}" + (f" — {item.portion_topic}" if item.portion_topic else "")
        if group_key != last_group:
            p_g = doc.add_paragraph()
            p_g.paragraph_format.space_before = Pt(8)
            p_g.paragraph_format.space_after = Pt(3)
            rg = p_g.add_run(group_key.upper())
            rg.bold = True
            rg.font.size = Pt(10.5)
            rg.font.color.rgb = _rgb_from_hex(accent_hex)
            last_group = group_key

        p_q = doc.add_paragraph()
        p_q.paragraph_format.space_before = Pt(3)
        p_q.paragraph_format.space_after = Pt(1)
        rq = p_q.add_run(f"Q{idx}. {item.statement}")
        rq.bold = True
        rq.font.size = Pt(9.5)
        if include_answers and item.correct_answer:
            ra = p_q.add_run(f"   [Ans: {item.correct_answer}]")
            ra.bold = True
            ra.font.size = Pt(9.0)
            ra.font.color.rgb = RGBColor(21, 128, 61)

        opts = item.get_options_list()
        if opts:
            p_o = doc.add_paragraph()
            p_o.paragraph_format.left_indent = Inches(0.2)
            p_o.paragraph_format.space_before = Pt(0)
            p_o.paragraph_format.space_after = Pt(3)
            for oi, (lbl, txt) in enumerate(opts):
                if oi > 0:
                    p_o.add_run("     ")
                rl = p_o.add_run(f"({lbl}) ")
                rl.bold = True
                rl.font.size = Pt(9.0)
                rt = p_o.add_run(txt)
                rt.font.size = Pt(9.0)

    buf = io.BytesIO()
    doc.save(buf)
    buf.seek(0)
    return buf
