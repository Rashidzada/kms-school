"""
Printable PDF & Editable Word (.docx) generator for KG & Nursery Exam Papers.
Supports both Blank papers (without student names) and Bulk Student papers
(pre-filled with each student's Name, Father's Name, and Roll Number — 1 page per student).
"""

import base64
import io
import math
import mimetypes
import os
import subprocess
import tempfile

from django.conf import settings
from docx import Document
from docx.enum.table import WD_ALIGN_VERTICAL, WD_TABLE_ALIGNMENT
from docx.enum.text import WD_ALIGN_PARAGRAPH, WD_TAB_ALIGNMENT
from docx.oxml import OxmlElement, parse_xml
from docx.oxml.ns import nsdecls, qn
from docx.shared import Inches, Mm, Pt, RGBColor
from PIL import Image, ImageDraw

from .junior_paper_defaults import CLIPART_SVG_MAP


# ==============================================================================
# HELPER: RESOLVE LOCAL IMAGE PATHS & RENDER CRISP B&W CLIPART PNGs FOR DOCX
# ==============================================================================

def _resolve_media_or_static_path(url_path):
    """Maps a /media/... or /static/... URL to an existing local filesystem path."""
    if not url_path:
        return None
    clean = str(url_path).strip().split("?")[0]
    if os.path.isabs(clean) and os.path.exists(clean):
        return clean

    media_url = getattr(settings, "MEDIA_URL", "/media/") or "/media/"
    static_url = getattr(settings, "STATIC_URL", "/static/") or "/static/"

    if clean.startswith(media_url):
        rel = clean[len(media_url):].lstrip("/\\")
        cand = os.path.join(settings.MEDIA_ROOT, rel)
        if os.path.exists(cand):
            return cand

    if clean.startswith(static_url):
        rel = clean[len(static_url):].lstrip("/\\")
        for base in [
            os.path.join(settings.BASE_DIR, "static"),
            getattr(settings, "STATIC_ROOT", "") or "",
        ]:
            if base:
                cand = os.path.join(base, rel)
                if os.path.exists(cand):
                    return cand
    return None


def _file_to_data_uri(filepath):
    """Converts a local image file to a base64 data URI for reliable offline headless PDF rendering."""
    if not filepath or not os.path.exists(filepath):
        return ""
    mime, _ = mimetypes.guess_type(filepath)
    if not mime:
        mime = "image/png"
    with open(filepath, "rb") as f:
        b64 = base64.b64encode(f.read()).decode("ascii")
    return f"data:{mime};base64,{b64}"


def _render_clipart_png_bytes(key, size_px=128):
    """
    Draws a crisp, high-contrast black-and-white/grayscale PNG icon using Pillow
    so Word (.docx) files embed real raster pictures for built-in clipart keys.
    """
    s = size_px
    img = Image.new("RGBA", (s, s), (255, 255, 255, 0))
    d = ImageDraw.Draw(img)
    ink = (25, 35, 50, 255)
    fill_light = (226, 232, 240, 255)
    fill_mid = (160, 174, 192, 255)
    fill_dark = (71, 85, 105, 255)
    w = max(2, s // 28)

    def sc(v):
        return int(round(v * s / 64.0))

    if key == "umbrella":
        d.pieslice([sc(6), sc(8), sc(58), sc(54)], 180, 360, fill=fill_light, outline=ink, width=w)
        d.line([sc(6), sc(31), sc(58), sc(31)], fill=ink, width=w)
        d.line([sc(32), sc(5), sc(32), sc(52)], fill=ink, width=w + 1)
        d.arc([sc(23), sc(46), sc(32), sc(57)], 0, 180, fill=ink, width=w + 1)
        d.arc([sc(18), sc(8), sc(46), sc(54)], 180, 360, fill=ink, width=max(1, w - 1))
    elif key == "fan":
        d.ellipse([sc(12), sc(6), sc(52), sc(46)], fill=(248, 250, 252, 255), outline=ink, width=w)
        d.ellipse([sc(27), sc(9), sc(37), sc(26)], fill=fill_mid, outline=ink, width=max(1, w - 1))
        d.ellipse([sc(32), sc(22), sc(49), sc(33)], fill=fill_mid, outline=ink, width=max(1, w - 1))
        d.ellipse([sc(15), sc(22), sc(32), sc(33)], fill=fill_mid, outline=ink, width=max(1, w - 1))
        d.ellipse([sc(28), sc(22), sc(36), sc(30)], fill=fill_dark)
        d.polygon([(sc(29), sc(46)), (sc(35), sc(46)), (sc(38), sc(56)), (sc(26), sc(56))], fill=fill_light, outline=ink)
        d.rounded_rectangle([sc(18), sc(54), sc(46), sc(60)], radius=sc(2), fill=fill_mid, outline=ink, width=w)
    elif key == "rose":
        d.line([sc(14), sc(56), sc(42), sc(26)], fill=ink, width=w + 1)
        d.ellipse([sc(18), sc(34), sc(30), sc(43)], fill=fill_mid, outline=ink, width=max(1, w - 1))
        d.ellipse([sc(30), sc(38), sc(42), sc(47)], fill=fill_mid, outline=ink, width=max(1, w - 1))
        d.ellipse([sc(30), sc(8), sc(56), sc(34)], fill=fill_dark, outline=ink, width=w)
        d.arc([sc(35), sc(13), sc(51), sc(29)], 0, 300, fill=(255, 255, 255, 255), width=max(2, w - 1))
    elif key == "star":
        pts = []
        cx, cy = s / 2.0, s / 2.0
        r_out, r_in = s * 0.42, s * 0.18
        for i in range(10):
            ang = math.radians(-90 + i * 36)
            r = r_out if i % 2 == 0 else r_in
            pts.append((cx + r * math.cos(ang), cy + r * math.sin(ang)))
        d.polygon(pts, fill=(255, 255, 255, 255), outline=ink)
        for i in range(10):
            d.line([pts[i], pts[(i + 1) % 10]], fill=ink, width=w)
    elif key == "apple":
        d.ellipse([sc(12), sc(18), sc(38), sc(54)], fill=fill_light, outline=ink, width=w)
        d.ellipse([sc(26), sc(18), sc(52), sc(54)], fill=fill_light, outline=ink, width=w)
        d.ellipse([sc(16), sc(20), sc(48), sc(52)], fill=fill_light)
        d.line([sc(32), sc(18), sc(37), sc(7)], fill=ink, width=w + 1)
        d.ellipse([sc(34), sc(9), sc(47), sc(17)], fill=fill_mid, outline=ink, width=max(1, w - 1))
    elif key == "ball":
        d.ellipse([sc(9), sc(9), sc(55), sc(55)], fill=(248, 250, 252, 255), outline=ink, width=w)
        d.arc([sc(16), sc(9), sc(48), sc(55)], 270, 90, fill=ink, width=max(1, w - 1))
        d.arc([sc(16), sc(9), sc(48), sc(55)], 90, 270, fill=ink, width=max(1, w - 1))
        d.line([sc(11), sc(25), sc(53), sc(25)], fill=ink, width=max(1, w - 1))
        d.line([sc(11), sc(39), sc(53), sc(39)], fill=ink, width=max(1, w - 1))
    elif key == "pencil":
        d.polygon([(sc(12), sc(52)), (sc(17), sc(38)), (sc(45), sc(10)), (sc(54), sc(19)), (sc(26), sc(47))], fill=fill_light, outline=ink)
        d.line([sc(40), sc(15), sc(49), sc(24)], fill=ink, width=w)
        d.polygon([(sc(12), sc(52)), (sc(15), sc(43)), (sc(21), sc(49))], fill=ink)
    elif key == "book":
        d.rectangle([sc(8), sc(14), sc(32), sc(52)], fill=(248, 250, 252, 255), outline=ink, width=w)
        d.rectangle([sc(32), sc(14), sc(56), sc(52)], fill=(248, 250, 252, 255), outline=ink, width=w)
        for y in (24, 32, 40):
            d.line([sc(13), sc(y), sc(27), sc(y)], fill=fill_dark, width=max(1, w - 1))
            d.line([sc(37), sc(y), sc(51), sc(y)], fill=fill_dark, width=max(1, w - 1))
    elif key == "cup":
        d.rectangle([sc(12), sc(20), sc(44), sc(51)], fill=fill_light, outline=ink, width=w)
        d.arc([sc(36), sc(24), sc(55), sc(42)], 270, 90, fill=ink, width=w + 1)
        d.line([sc(8), sc(55), sc(48), sc(55)], fill=ink, width=w + 1)
    elif key == "butterfly":
        d.ellipse([sc(8), sc(14), sc(32), sc(34)], fill=fill_mid, outline=ink, width=w)
        d.ellipse([sc(32), sc(14), sc(56), sc(34)], fill=fill_mid, outline=ink, width=w)
        d.ellipse([sc(13), sc(32), sc(31), sc(48)], fill=fill_light, outline=ink, width=w)
        d.ellipse([sc(33), sc(32), sc(51), sc(48)], fill=fill_light, outline=ink, width=w)
        d.rounded_rectangle([sc(29), sc(18), sc(35), sc(48)], radius=sc(3), fill=ink)
    elif key == "fish":
        d.ellipse([sc(10), sc(18), sc(48), sc(46)], fill=fill_light, outline=ink, width=w)
        d.polygon([(sc(45), sc(32)), (sc(58), sc(19)), (sc(58), sc(45))], fill=fill_mid, outline=ink)
        d.ellipse([sc(19), sc(26), sc(24), sc(31)], fill=ink)
    elif key == "tree":
        d.rectangle([sc(27), sc(38), sc(37), sc(58)], fill=fill_mid, outline=ink, width=w)
        d.ellipse([sc(18), sc(10), sc(46), sc(36)], fill=fill_light, outline=ink, width=w)
        d.ellipse([sc(11), sc(20), sc(31), sc(40)], fill=fill_light, outline=ink, width=w)
        d.ellipse([sc(33), sc(20), sc(53), sc(40)], fill=fill_light, outline=ink, width=w)
    elif key == "car":
        d.rectangle([sc(8), sc(34), sc(56), sc(46)], fill=fill_light, outline=ink, width=w)
        d.polygon([(sc(15), sc(34)), (sc(21), sc(22)), (sc(43), sc(22)), (sc(50), sc(34))], fill=fill_light, outline=ink)
        d.ellipse([sc(14), sc(40), sc(26), sc(52)], fill=fill_dark, outline=ink, width=w)
        d.ellipse([sc(38), sc(40), sc(50), sc(52)], fill=fill_dark, outline=ink, width=w)
    elif key == "sun":
        d.ellipse([sc(19), sc(19), sc(45), sc(45)], fill=(248, 250, 252, 255), outline=ink, width=w)
        for deg in range(0, 360, 45):
            a = math.radians(deg)
            x1, y1 = s / 2 + s * 0.25 * math.cos(a), s / 2 + s * 0.25 * math.sin(a)
            x2, y2 = s / 2 + s * 0.42 * math.cos(a), s / 2 + s * 0.42 * math.sin(a)
            d.line([x1, y1, x2, y2], fill=ink, width=w)
    elif key == "balloon":
        d.ellipse([sc(17), sc(6), sc(47), sc(42)], fill=fill_light, outline=ink, width=w)
        d.polygon([(sc(32), sc(42)), (sc(28), sc(46)), (sc(36), sc(46))], fill=ink)
        d.line([sc(32), sc(46), sc(32), sc(59)], fill=ink, width=max(2, w - 1))
    else:
        # mango / default fruit
        d.ellipse([sc(16), sc(14), sc(48), sc(54)], fill=fill_light, outline=ink, width=w)
        d.line([sc(33), sc(14), sc(40), sc(6)], fill=ink, width=w)
        d.ellipse([sc(35), sc(9), sc(47), sc(16)], fill=fill_mid, outline=ink, width=max(1, w - 1))

    buf = io.BytesIO()
    img.save(buf, format="PNG")
    buf.seek(0)
    return buf


def _get_image_stream_for_docx(image_type, clipart_key, image_url):
    """Returns a BytesIO image stream suitable for python-docx run.add_picture()."""
    if image_type == "upload" and image_url:
        local_path = _resolve_media_or_static_path(image_url)
        if local_path and os.path.exists(local_path):
            try:
                im = Image.open(local_path)
                if im.mode not in ("RGB", "RGBA"):
                    im = im.convert("RGBA")
                buf = io.BytesIO()
                im.save(buf, format="PNG")
                buf.seek(0)
                return buf
            except Exception:
                pass
    return _render_clipart_png_bytes(clipart_key or "star", size_px=128)


# ==============================================================================
# DOCX HELPER FUNCTIONS (BORDERS, RTL BIDI, CLEAN CELL STYLING)
# ==============================================================================

def _set_paragraph_rtl(p, is_rtl):
    if not is_rtl:
        return
    pPr = p._p.get_or_add_pPr()
    bidi = OxmlElement("w:bidi")
    bidi.set(qn("w:val"), "1")
    pPr.append(bidi)
    p.alignment = WD_ALIGN_PARAGRAPH.RIGHT


def _set_run_font(run, font_name, size_pt, bold=False, underline=False, color_rgb=(0, 0, 0), is_rtl=False):
    run.font.name = font_name
    run.font.size = Pt(size_pt)
    run.bold = bold
    run.underline = underline
    run.font.color.rgb = RGBColor(*color_rgb)
    rPr = run._r.get_or_add_rPr()
    rFonts = rPr.find(qn("w:rFonts"))
    if rFonts is None:
        rFonts = OxmlElement("w:rFonts")
        rPr.append(rFonts)
    rFonts.set(qn("w:ascii"), font_name)
    rFonts.set(qn("w:hAnsi"), font_name)
    rFonts.set(qn("w:cs"), font_name)
    if is_rtl:
        rtl_el = OxmlElement("w:rtl")
        rtl_el.set(qn("w:val"), "1")
        rPr.append(rtl_el)


def _set_table_no_borders(table):
    tblPr = table._tbl.tblPr
    borders = parse_xml(
        f'<w:tblBorders {nsdecls("w")}>'
        '<w:top w:val="none"/><w:left w:val="none"/><w:bottom w:val="none"/>'
        '<w:right w:val="none"/><w:insideH w:val="none"/><w:insideV w:val="none"/>'
        '</w:tblBorders>'
    )
    tblPr.append(borders)


def _set_cell_borders(cell, top="none", bottom="none", left="none", right="none", sz="6", color="000000"):
    tcPr = cell._tc.get_or_add_tcPr()
    tcBorders = parse_xml(
        f'<w:tcBorders {nsdecls("w")}>'
        f'<w:top w:val="{top}" w:sz="{sz}" w:space="0" w:color="{color}"/>'
        f'<w:bottom w:val="{bottom}" w:sz="{sz}" w:space="0" w:color="{color}"/>'
        f'<w:left w:val="{left}" w:sz="{sz}" w:space="0" w:color="{color}"/>'
        f'<w:right w:val="{right}" w:sz="{sz}" w:space="0" w:color="{color}"/>'
        '</w:tcBorders>'
    )
    tcPr.append(tcBorders)


def _set_cell_margins(cell, top=30, bottom=30, left=60, right=60):
    tcPr = cell._tc.get_or_add_tcPr()
    tcMar = parse_xml(
        f'<w:tcMar {nsdecls("w")}>'
        f'<w:top w:w="{top}" w:type="dxa"/>'
        f'<w:bottom w:w="{bottom}" w:type="dxa"/>'
        f'<w:left w:w="{left}" w:type="dxa"/>'
        f'<w:right w:w="{right}" w:type="dxa"/>'
        '</w:tcMar>'
    )
    tcPr.append(tcMar)


def _set_table_rtl(table, is_rtl):
    if not is_rtl:
        return
    tblPr = table._tbl.tblPr
    bidi = OxmlElement("w:bidiVisual")
    tblPr.append(bidi)


def _mm_to_dxa(mm_val):
    """Converts millimeters to Word twips (1 inch = 25.4 mm = 1440 dxa)."""
    return int(round(mm_val * 1440.0 / 25.4))


def _configure_fixed_table(table, col_widths_mm, is_rtl=False, borders=False):
    """
    Strictly locks an MS Word table to exact A4-safe millimeter widths using
    <w:tblW>, <w:tblLayout w:type="fixed"/>, <w:tblInd w:w="0"/>, <w:tblGrid>,
    and per-cell <w:tcW> so MS Word NEVER overflows left or right margins.
    """
    table.alignment = WD_TABLE_ALIGNMENT.LEFT
    table.autofit = False

    col_dxas = [_mm_to_dxa(w) for w in col_widths_mm]
    total_dxa = sum(col_dxas)

    tbl = table._tbl
    tblPr = tbl.tblPr

    # Remove any existing width/layout/indent/borders elements to avoid duplicates
    for tag in ("w:tblW", "w:tblLayout", "w:tblInd", "w:tblBorders", "w:bidiVisual"):
        el = tblPr.find(qn(tag))
        if el is not None:
            tblPr.remove(el)

    tblW = OxmlElement("w:tblW")
    tblW.set(qn("w:w"), str(total_dxa))
    tblW.set(qn("w:type"), "dxa")
    tblPr.append(tblW)

    tblInd = OxmlElement("w:tblInd")
    tblInd.set(qn("w:w"), "0")
    tblInd.set(qn("w:type"), "dxa")
    tblPr.append(tblInd)

    tblLayout = OxmlElement("w:tblLayout")
    tblLayout.set(qn("w:type"), "fixed")
    tblPr.append(tblLayout)

    if is_rtl:
        tblPr.append(OxmlElement("w:bidiVisual"))

    if not borders:
        tblBorders = parse_xml(
            f'<w:tblBorders {nsdecls("w")}>'
            '<w:top w:val="none"/><w:left w:val="none"/><w:bottom w:val="none"/>'
            '<w:right w:val="none"/><w:insideH w:val="none"/><w:insideV w:val="none"/>'
            '</w:tblBorders>'
        )
        tblPr.append(tblBorders)

    # Rebuild <w:tblGrid> with exact column dxa widths
    old_grid = tbl.find(qn("w:tblGrid"))
    if old_grid is not None:
        tbl.remove(old_grid)
    new_grid = OxmlElement("w:tblGrid")
    for w_dxa in col_dxas:
        gc = OxmlElement("w:gridCol")
        gc.set(qn("w:w"), str(w_dxa))
        new_grid.append(gc)
    tblPr.addnext(new_grid)

    # Set exact <w:tcW> on every cell in every row
    for row in table.rows:
        for ci, cell in enumerate(row.cells):
            if ci < len(col_dxas):
                tcPr = cell._tc.get_or_add_tcPr()
                old_tcW = tcPr.find(qn("w:tcW"))
                if old_tcW is not None:
                    tcPr.remove(old_tcW)
                tcW = OxmlElement("w:tcW")
                tcW.set(qn("w:w"), str(col_dxas[ci]))
                tcW.set(qn("w:type"), "dxa")
                tcPr.append(tcW)


def _set_paragraph_bottom_border(p, sz="10", color="000000"):
    pPr = p._p.get_or_add_pPr()
    pBdr = parse_xml(
        f'<w:pBdr {nsdecls("w")}>'
        f'<w:bottom w:val="single" w:sz="{sz}" w:space="2" w:color="{color}"/>'
        '</w:pBdr>'
    )
    pPr.append(pBdr)


# ==============================================================================
# BUILD EDITABLE WORD (.DOCX) FOR BLANK OR BULK STUDENT PAPERS
# ==============================================================================

def build_junior_papers_docx(page_entries, logo_url=""):
    """
    Generates a crisp, MS-Word-accurate A4 single-page-per-paper editable Word (.docx) document
    for one or more KG/Nursery exam papers (Blank or Bulk With Student Names & Roll Numbers).
    """
    doc = Document()

    # Reset Normal style so Word's default 8pt spacing never pushes content onto page 2
    normal_style = doc.styles["Normal"]
    normal_style.font.name = "Calibri"
    normal_style.font.size = Pt(10)
    normal_style.paragraph_format.space_before = Pt(0)
    normal_style.paragraph_format.space_after = Pt(0)
    normal_style.paragraph_format.line_spacing = 1.08

    # Exact A4 portrait (210mm x 297mm) with 12mm side margins => 186mm usable content width
    CONTENT_W_MM = 186.0
    section = doc.sections[0]
    section.page_width = Mm(210)
    section.page_height = Mm(297)
    section.top_margin = Mm(8)
    section.bottom_margin = Mm(7)
    section.left_margin = Mm(12)
    section.right_margin = Mm(12)
    section.header_distance = Mm(4)
    section.footer_distance = Mm(4)

    logo_path = _resolve_media_or_static_path(logo_url)

    for entry_idx, entry in enumerate(page_entries):
        if entry_idx > 0:
            doc.add_page_break()

        paper = entry["paper"]
        student = entry.get("student")
        is_rtl = (paper.get("direction") == "rtl")
        font_name = "Jameel Noori Nastaleeq" if is_rtl else "Calibri"
        base_pt = 12 if is_rtl else 10

        # 1. Header Table (Fixed 186mm width: Logo 19mm + School Title 167mm)
        has_logo = bool(paper.get("show_logo", True) and logo_path)
        if has_logo:
            hdr_tbl = doc.add_table(rows=1, cols=2)
            _configure_fixed_table(hdr_tbl, [19.0, CONTENT_W_MM - 19.0], is_rtl=is_rtl, borders=False)
            c_logo, c_text = hdr_tbl.rows[0].cells[0], hdr_tbl.rows[0].cells[1]
            c_logo.vertical_alignment = WD_ALIGN_VERTICAL.CENTER
            c_text.vertical_alignment = WD_ALIGN_VERTICAL.CENTER
            _set_cell_margins(c_logo, 0, 0, 0, 20)
            _set_cell_margins(c_text, 0, 0, 10, 10)
            lp = c_logo.paragraphs[0]
            lp.alignment = WD_ALIGN_PARAGRAPH.CENTER
            lp.paragraph_format.space_before = Pt(0)
            lp.paragraph_format.space_after = Pt(0)
            try:
                lp.add_run().add_picture(logo_path, width=Mm(15.5))
            except Exception:
                pass
        else:
            hdr_tbl = doc.add_table(rows=1, cols=1)
            _configure_fixed_table(hdr_tbl, [CONTENT_W_MM], is_rtl=is_rtl, borders=False)
            c_text = hdr_tbl.rows[0].cells[0]
            _set_cell_margins(c_text, 0, 0, 0, 0)

        tp = c_text.paragraphs[0]
        tp.alignment = WD_ALIGN_PARAGRAPH.CENTER
        tp.paragraph_format.space_before = Pt(0)
        tp.paragraph_format.space_after = Pt(1)
        if is_rtl:
            _set_paragraph_rtl(tp, True)
            tp.alignment = WD_ALIGN_PARAGRAPH.CENTER
        r_school = tp.add_run(paper.get("school_header", ""))
        _set_run_font(r_school, font_name, 16 if is_rtl else 12.5, bold=True, is_rtl=is_rtl)

        if paper.get("paper_subtitle"):
            sp = c_text.add_paragraph()
            sp.alignment = WD_ALIGN_PARAGRAPH.CENTER
            sp.paragraph_format.space_before = Pt(0)
            sp.paragraph_format.space_after = Pt(1)
            if is_rtl:
                _set_paragraph_rtl(sp, True)
                sp.alignment = WD_ALIGN_PARAGRAPH.CENTER
            r_sub = sp.add_run(paper["paper_subtitle"])
            _set_run_font(r_sub, font_name, 13 if is_rtl else 10.5, bold=True, underline=(not is_rtl), is_rtl=is_rtl)

        # Student & Meta values
        s_name = (student.get("full_name", "").upper() if student else "")
        s_father = (student.get("father_name", "").upper() if student else "")
        s_roll = (student.get("roll_no", "") if student else "")

        def _add_student_bar():
            st_tbl = doc.add_table(rows=1, cols=3)
            _configure_fixed_table(st_tbl, [72.0, 74.0, 40.0], is_rtl=is_rtl, borders=False)
            if is_rtl:
                labels = [
                    ("نام: ", s_name or "_________________"),
                    ("ولدیت: ", s_father or "_________________"),
                    ("رول نمبر: ", s_roll or "________"),
                ]
            else:
                labels = [
                    ("Name: ", s_name or "______________________"),
                    ("Father Name: ", s_father or "__________________"),
                    ("Roll No: ", s_roll or "__________"),
                ]
            for i, (lbl, val) in enumerate(labels):
                cell = st_tbl.rows[0].cells[i]
                _set_cell_margins(cell, 35, 35, 10, 10)
                if not is_rtl:
                    _set_cell_borders(cell, bottom="single", sz="8", color="000000")
                p = cell.paragraphs[0]
                p.paragraph_format.space_before = Pt(1)
                p.paragraph_format.space_after = Pt(1)
                if is_rtl:
                    _set_paragraph_rtl(p, True)
                elif i == 2:
                    p.alignment = WD_ALIGN_PARAGRAPH.RIGHT
                r1 = p.add_run(lbl)
                _set_run_font(r1, font_name, 11.5 if is_rtl else 9.5, bold=True, is_rtl=is_rtl)
                r2 = p.add_run(val)
                val_font = "Calibri" if (student and is_rtl) else font_name
                _set_run_font(
                    r2,
                    val_font,
                    9.5 if (student and is_rtl) else (11 if is_rtl else 9.5),
                    bold=bool(student),
                    underline=bool(student),
                    is_rtl=(is_rtl and not student),
                )

        def _add_meta_bar():
            if is_rtl:
                m_tbl = doc.add_table(rows=1, cols=2)
                _configure_fixed_table(m_tbl, [CONTENT_W_MM / 2.0, CONTENT_W_MM / 2.0], is_rtl=True, borders=False)
                c0, c1 = m_tbl.rows[0].cells[0], m_tbl.rows[0].cells[1]
                _set_cell_margins(c0, 15, 25, 10, 10)
                _set_cell_margins(c1, 15, 25, 10, 10)
                p0, p1 = c0.paragraphs[0], c1.paragraphs[0]
                _set_paragraph_rtl(p0, True)
                _set_paragraph_rtl(p1, True)
                p1.alignment = WD_ALIGN_PARAGRAPH.LEFT
                r0 = p0.add_run(f"کل نمبرات: {paper.get('total_marks', 100)}")
                r1 = p1.add_run(f"وقت: {paper.get('time_allowed', '1 گھنٹہ')}")
                _set_run_font(r0, font_name, 11.5, bold=True, is_rtl=True)
                _set_run_font(r1, font_name, 11.5, bold=True, is_rtl=True)
            else:
                mp = doc.add_paragraph()
                mp.paragraph_format.space_before = Pt(2)
                mp.paragraph_format.space_after = Pt(4)
                mp.paragraph_format.tab_stops.add_tab_stop(Mm(CONTENT_W_MM), WD_TAB_ALIGNMENT.RIGHT)
                r0 = mp.add_run(f"Time: {paper.get('time_allowed', '1 Hours')}")
                _set_run_font(r0, font_name, 10, bold=True)
                mp.add_run("\t")
                r1 = mp.add_run(f"Total Marks: {paper.get('total_marks', 100)}")
                _set_run_font(r1, font_name, 10, bold=True)

        if is_rtl:
            _add_meta_bar()
            _add_student_bar()
        else:
            _add_student_bar()
            _add_meta_bar()

        # 2. Render Question Blocks (Compact, single-page A4 spacing)
        questions = paper.get("questions") or []
        for q_idx, q in enumerate(questions):
            q_head_text = f"{q.get('label', '')} {q.get('prompt', '')}".strip()
            marks_val = q.get("marks", "")
            if is_rtl:
                qh_tbl = doc.add_table(rows=1, cols=2)
                _configure_fixed_table(qh_tbl, [CONTENT_W_MM - 26.0, 26.0], is_rtl=True, borders=False)
                qc0, qc1 = qh_tbl.rows[0].cells[0], qh_tbl.rows[0].cells[1]
                _set_cell_margins(qc0, 45 if q_idx > 0 else 20, 15, 10, 10)
                _set_cell_margins(qc1, 45 if q_idx > 0 else 20, 15, 10, 10)
                qp0, qp1 = qc0.paragraphs[0], qc1.paragraphs[0]
                _set_paragraph_rtl(qp0, True)
                qp1.alignment = WD_ALIGN_PARAGRAPH.LEFT
                rq0 = qp0.add_run(q_head_text)
                _set_run_font(rq0, font_name, 12.5, bold=True, is_rtl=True)
                if marks_val != "" and marks_val is not None:
                    rq1 = qp1.add_run(f"({marks_val})")
                    _set_run_font(rq1, "Calibri", 10, bold=True)
            else:
                # Question Heading using native tab stop at exact right margin (186mm) — never overflows!
                qp = doc.add_paragraph()
                qp.paragraph_format.space_before = Pt(5 if q_idx > 0 else 2)
                qp.paragraph_format.space_after = Pt(2)
                qp.paragraph_format.keep_with_next = True
                qp.paragraph_format.tab_stops.add_tab_stop(Mm(CONTENT_W_MM), WD_TAB_ALIGNMENT.RIGHT)
                rq0 = qp.add_run(q_head_text)
                _set_run_font(rq0, font_name, 10, bold=True)
                if marks_val != "" and marks_val is not None:
                    qp.add_run("\t")
                    rq1 = qp.add_run(f"({marks_val})")
                    _set_run_font(rq1, "Calibri", 10, bold=True)

            qtype = q.get("type", "text")

            if qtype == "grid":
                cols = max(2, min(15, int(q.get("cols") or 10)))
                total_cells = max(1, min(100, int(q.get("total_cells") or 20)))
                row_h_px = max(20, min(48, int(q.get("row_height") or 30)))
                prefill = q.get("prefill") or {}
                num_rows = math.ceil(total_cells / cols)

                gtbl = doc.add_table(rows=num_rows, cols=cols)
                col_w_mm = round(CONTENT_W_MM / cols, 3)
                _configure_fixed_table(gtbl, [col_w_mm] * cols, is_rtl=False, borders=False)
                idx = 0
                for r_i in range(num_rows):
                    row = gtbl.rows[r_i]
                    trPr = row._tr.get_or_add_trPr()
                    trHeight = OxmlElement("w:trHeight")
                    trHeight.set(qn("w:val"), str(int(row_h_px * 13)))
                    trHeight.set(qn("w:hRule"), "atLeast")
                    trPr.append(trHeight)
                    for c_i in range(cols):
                        cell = row.cells[c_i]
                        _set_cell_margins(cell, 20, 20, 40, 40)
                        p = cell.paragraphs[0]
                        p.paragraph_format.space_before = Pt(0)
                        p.paragraph_format.space_after = Pt(0)
                        if idx < total_cells:
                            _set_cell_borders(cell, top="single", bottom="single", left="single", right="single", sz="6")
                            val = prefill.get(str(idx), "")
                            if val:
                                rv = p.add_run(str(val))
                                _set_run_font(rv, font_name, 9.5, bold=True)
                        idx += 1

            elif qtype == "urdu_lines":
                u_cols = max(2, min(10, int(q.get("cols") or 6)))
                u_rows = max(1, min(12, int(q.get("rows") or 6)))
                if q.get("start_text"):
                    sp = doc.add_paragraph()
                    sp.paragraph_format.space_before = Pt(0)
                    sp.paragraph_format.space_after = Pt(1)
                    _set_paragraph_rtl(sp, True)
                    rs = sp.add_run(q["start_text"])
                    _set_run_font(rs, font_name, 12, bold=True, is_rtl=True)

                utbl = doc.add_table(rows=u_rows, cols=u_cols)
                col_w_mm = round(CONTENT_W_MM / u_cols, 3)
                _configure_fixed_table(utbl, [col_w_mm] * u_cols, is_rtl=True, borders=False)
                for r_i in range(u_rows):
                    row = utbl.rows[r_i]
                    trPr = row._tr.get_or_add_trPr()
                    trHeight = OxmlElement("w:trHeight")
                    trHeight.set(qn("w:val"), "340")
                    trHeight.set(qn("w:hRule"), "atLeast")
                    trPr.append(trHeight)
                    for c_i in range(u_cols):
                        cell = row.cells[c_i]
                        _set_cell_margins(cell, 30, 15, 50, 50)
                        p = cell.paragraphs[0]
                        p.paragraph_format.space_before = Pt(0)
                        p.paragraph_format.space_after = Pt(0)
                        r_line = p.add_run("________")
                        _set_run_font(r_line, "Calibri", 9.5)

                if q.get("end_text"):
                    ep = doc.add_paragraph()
                    ep.paragraph_format.space_before = Pt(1)
                    ep.paragraph_format.space_after = Pt(1)
                    _set_paragraph_rtl(ep, True)
                    re_run = ep.add_run(q["end_text"])
                    _set_run_font(re_run, font_name, 12, bold=True, is_rtl=True)

            elif qtype == "picture_math":
                img_px = max(24, min(64, int(q.get("img_size") or 42)))
                img_mm = max(7.0, min(14.5, img_px * 0.23))
                items = q.get("items") or []
                for pi, it in enumerate(items, start=1):
                    cnt = max(1, min(12, int(it.get("count") or 3)))
                    op = it.get("operator", "+")
                    p = doc.add_paragraph()
                    p.paragraph_format.space_before = Pt(2)
                    p.paragraph_format.space_after = Pt(2)
                    p.paragraph_format.left_indent = Mm(2)
                    rn = p.add_run(f"{pi}.  ")
                    _set_run_font(rn, "Calibri", 10, bold=True)
                    # Auto-shrink icon slightly if many pictures on one row so it stays on 1 line
                    row_img_mm = min(img_mm, max(6.5, (CONTENT_W_MM - 52.0) / max(1, cnt) - 6.0))
                    for k in range(cnt):
                        stream = _get_image_stream_for_docx(it.get("image_type"), it.get("clipart"), it.get("image_url"))
                        try:
                            p.add_run().add_picture(stream, width=Mm(row_img_mm))
                        except Exception:
                            pass
                        if op and k < cnt - 1:
                            rop = p.add_run(f" {op} ")
                            _set_run_font(rop, "Calibri", 10.5, bold=True)
                        else:
                            p.add_run(" ")
                    if it.get("show_equals", True):
                        req = p.add_run(" = ____________.")
                        _set_run_font(req, "Calibri", 10, bold=True)

            elif qtype == "image_block":
                h_px = max(40, min(260, int(q.get("image_height") or 110)))
                h_mm = max(12.0, min(60.0, h_px * 0.22))
                p = doc.add_paragraph()
                p.paragraph_format.space_before = Pt(2)
                p.paragraph_format.space_after = Pt(2)
                align = q.get("align", "center")
                p.alignment = {
                    "left": WD_ALIGN_PARAGRAPH.LEFT,
                    "right": WD_ALIGN_PARAGRAPH.RIGHT,
                }.get(align, WD_ALIGN_PARAGRAPH.CENTER)
                stream = _get_image_stream_for_docx(q.get("image_type"), q.get("clipart"), q.get("image_url"))
                try:
                    p.add_run().add_picture(stream, height=Mm(h_mm))
                except Exception:
                    pass
                if q.get("caption"):
                    cp = doc.add_paragraph()
                    cp.alignment = p.alignment
                    cp.paragraph_format.space_before = Pt(1)
                    cp.paragraph_format.space_after = Pt(2)
                    rc = cp.add_run(q["caption"])
                    _set_run_font(rc, font_name, base_pt, bold=True, is_rtl=is_rtl)
                for _ in range(max(0, min(8, int(q.get("answer_lines") or 0)))):
                    lp = doc.add_paragraph()
                    lp.paragraph_format.space_before = Pt(3)
                    lp.paragraph_format.space_after = Pt(3)
                    rl = lp.add_run("_" * 82)
                    _set_run_font(rl, "Calibri", 9.5)

            else:
                body = q.get("body", "") or ""
                fsize_key = q.get("font_size", "normal")
                pt_sz = (
                    (13.5 if is_rtl else 11) if fsize_key == "large"
                    else (10.5 if is_rtl else 9) if fsize_key == "compact"
                    else base_pt
                )
                if int(q.get("columns") or 1) == 2:
                    lines = [ln for ln in body.splitlines() if ln.strip()]
                    rows_cnt = max(1, math.ceil(len(lines) / 2))
                    t2 = doc.add_table(rows=rows_cnt, cols=2)
                    _configure_fixed_table(t2, [CONTENT_W_MM / 2.0, CONTENT_W_MM / 2.0], is_rtl=is_rtl, borders=False)
                    for idx_ln, ln in enumerate(lines):
                        r_i = idx_ln // 2
                        c_i = idx_ln % 2
                        cell = t2.rows[r_i].cells[c_i]
                        _set_cell_margins(cell, 15, 15, 25, 25)
                        p = cell.paragraphs[0]
                        p.paragraph_format.space_before = Pt(1)
                        p.paragraph_format.space_after = Pt(1)
                        if is_rtl:
                            _set_paragraph_rtl(p, True)
                        rr = p.add_run(ln)
                        _set_run_font(rr, font_name, pt_sz, is_rtl=is_rtl)
                else:
                    raw_lines = body.splitlines()
                    for ln in raw_lines:
                        if ln.strip() == "":
                            # Small vertical gap instead of a full empty paragraph height
                            sp = doc.add_paragraph()
                            sp.paragraph_format.space_before = Pt(0)
                            sp.paragraph_format.space_after = Pt(2)
                            sp.paragraph_format.line_spacing = 0.5
                            continue
                        p = doc.add_paragraph()
                        p.paragraph_format.space_before = Pt(1)
                        p.paragraph_format.space_after = Pt(1.5)
                        if not is_rtl:
                            p.paragraph_format.left_indent = Mm(4)
                        else:
                            _set_paragraph_rtl(p, True)
                        rr = p.add_run(ln)
                        _set_run_font(rr, font_name, pt_sz, is_rtl=is_rtl)

        # 3. Footer
        if paper.get("footer_text"):
            fp = doc.add_paragraph()
            fp.alignment = WD_ALIGN_PARAGRAPH.CENTER
            fp.paragraph_format.space_before = Pt(8)
            fp.paragraph_format.space_after = Pt(0)
            rf = fp.add_run(paper["footer_text"])
            _set_run_font(rf, font_name, 11.5, bold=True, is_rtl=is_rtl)

    out = io.BytesIO()
    doc.save(out)
    out.seek(0)
    return out


# ==============================================================================
# BUILD PIXEL-PERFECT PRINTABLE PDF (HEADLESS EDGE/CHROME WITH DATA-URI ASSETS)
# ==============================================================================

def _find_headless_browser():
    candidates = [
        r"C:\Program Files (x86)\Microsoft\Edge\Application\msedge.exe",
        r"C:\Program Files\Microsoft\Edge\Application\msedge.exe",
        r"C:\Program Files\Google\Chrome\Application\chrome.exe",
        r"C:\Program Files (x86)\Google\Chrome\Application\chrome.exe",
    ]
    for path in candidates:
        if os.path.exists(path):
            return path
    return None


def _inline_paper_images(paper):
    """Deep-copies a serialized paper and replaces uploaded image URLs with base64 data URIs."""
    import copy
    p = copy.deepcopy(paper)
    for q in p.get("questions") or []:
        if q.get("type") == "picture_math":
            for it in q.get("items") or []:
                if it.get("image_type") == "upload" and it.get("image_url"):
                    local_path = _resolve_media_or_static_path(it["image_url"])
                    if local_path:
                        it["image_url"] = _file_to_data_uri(local_path)
        elif q.get("type") == "image_block":
            if q.get("image_type") == "upload" and q.get("image_url"):
                local_path = _resolve_media_or_static_path(q["image_url"])
                if local_path:
                    q["image_url"] = _file_to_data_uri(local_path)
    return p


def build_junior_papers_pdf(rendered_html):
    """
    Converts standalone rendered HTML (using the exact same A4 single-page worksheet CSS,
    embedded base64 logo/images, SVGs, and Nastaliq Urdu fonts) into a real printable PDF
    via local headless Edge/Chrome. Returns PDF bytes.
    """
    browser_exe = _find_headless_browser()
    if not browser_exe:
        raise RuntimeError("No headless browser (Edge or Chrome) found for PDF export.")

    with tempfile.TemporaryDirectory(prefix="kms_jpaper_") as tmpdir:
        html_path = os.path.join(tmpdir, "papers.html")
        pdf_path = os.path.join(tmpdir, "papers.pdf")
        user_data_dir = os.path.join(tmpdir, "profile")

        with open(html_path, "w", encoding="utf-8") as f:
            f.write(rendered_html)

        file_url = "file:///" + html_path.replace("\\", "/")
        cmd = [
            browser_exe,
            "--headless=new",
            "--disable-gpu",
            "--no-sandbox",
            "--disable-extensions",
            "--no-pdf-header-footer",
            f"--user-data-dir={user_data_dir}",
            f"--print-to-pdf={pdf_path}",
            file_url,
        ]
        res = subprocess.run(cmd, capture_output=True, text=True, timeout=60)
        if not os.path.exists(pdf_path) or os.path.getsize(pdf_path) == 0:
            # Fallback flag for older Chromium/Edge builds
            cmd[1] = "--headless"
            subprocess.run(cmd, capture_output=True, text=True, timeout=60)

        if not os.path.exists(pdf_path) or os.path.getsize(pdf_path) == 0:
            raise RuntimeError(f"PDF generation failed: {res.stderr[:300]}")

        with open(pdf_path, "rb") as f:
            return f.read()


def prepare_inline_entries_for_pdf(page_entries, logo_url=""):
    """Prepares logo data URI and inlined page entries for standalone PDF HTML rendering."""
    logo_path = _resolve_media_or_static_path(logo_url)
    logo_data_uri = _file_to_data_uri(logo_path) if logo_path else ""
    inlined = []
    cache = {}
    for entry in page_entries:
        p = entry["paper"]
        pid = p.get("id")
        if pid not in cache:
            cache[pid] = _inline_paper_images(p)
        inlined.append({
            "paper": cache[pid],
            "student": entry.get("student"),
        })
    return logo_data_uri, inlined
