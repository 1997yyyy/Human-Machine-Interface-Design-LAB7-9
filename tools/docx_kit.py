# -*- coding: utf-8 -*-
"""Мини-библиотека для сборки отчёта по ЛР5 (python-docx)."""
from docx import Document
from docx.enum.section import WD_SECTION
from docx.enum.table import WD_ALIGN_VERTICAL, WD_TABLE_ALIGNMENT
from docx.enum.text import WD_ALIGN_PARAGRAPH, WD_LINE_SPACING
from docx.oxml import OxmlElement
from docx.oxml.ns import qn
from docx.shared import Cm, Pt, RGBColor

BODY_FONT = "Times New Roman"
INK = RGBColor(0x1A, 0x1A, 0x1A)
ACCENT = RGBColor(0x1D, 0x4F, 0xB8)
GREY = RGBColor(0x55, 0x5B, 0x66)


def _clear_theme(style, name):
    rpr = style.element.get_or_add_rPr()
    rfonts = rpr.find(qn("w:rFonts"))
    if rfonts is None:
        rfonts = OxmlElement("w:rFonts")
        rpr.append(rfonts)
    for attr in ("asciiTheme", "hAnsiTheme", "cstheme", "eastAsiaTheme"):
        if rfonts.get(qn("w:" + attr)) is not None:
            del rfonts.attrib[qn("w:" + attr)]
    for attr in ("ascii", "hAnsi", "cs", "eastAsia"):
        rfonts.set(qn("w:" + attr), name)


def set_font(run, name=BODY_FONT, size=None, bold=None, italic=None, color=None):
    run.font.name = name
    rpr = run._element.get_or_add_rPr()
    rfonts = rpr.find(qn("w:rFonts"))
    if rfonts is None:
        rfonts = OxmlElement("w:rFonts")
        rpr.append(rfonts)
    for attr in ("ascii", "hAnsi", "cs", "eastAsia"):
        rfonts.set(qn("w:" + attr), name)
    if size is not None:
        run.font.size = Pt(size)
    if bold is not None:
        run.font.bold = bold
    if italic is not None:
        run.font.italic = italic
    if color is not None:
        run.font.color.rgb = color


def new_doc(body_size=13, line=1.25):
    doc = Document()
    st = doc.styles["Normal"]
    _clear_theme(st, BODY_FONT)
    st.font.size = Pt(body_size)
    st.font.color.rgb = INK
    pf = st.paragraph_format
    pf.line_spacing = line
    pf.space_before = Pt(0)
    pf.space_after = Pt(0)
    pf.alignment = WD_ALIGN_PARAGRAPH.JUSTIFY
    pf.first_line_indent = Cm(1.25)

    for name, size, before, after, caps in (
        ("Heading 1", 15, 16, 8, True),
        ("Heading 2", 13.5, 12, 6, False),
        ("Heading 3", 12.5, 10, 4, False),
    ):
        hs = doc.styles[name]
        _clear_theme(hs, BODY_FONT)
        hs.font.size = Pt(size)
        hs.font.bold = True
        hs.font.italic = False
        hs.font.color.rgb = INK
        hs.font.all_caps = caps
        hs.paragraph_format.space_before = Pt(before)
        hs.paragraph_format.space_after = Pt(after)
        hs.paragraph_format.line_spacing = 1.0
        hs.paragraph_format.first_line_indent = Cm(0)
        hs.paragraph_format.keep_with_next = True
        hs.paragraph_format.alignment = WD_ALIGN_PARAGRAPH.LEFT

    sec = doc.sections[0]
    sec.page_width, sec.page_height = Cm(21), Cm(29.7)
    sec.left_margin, sec.right_margin = Cm(3.0), Cm(1.5)
    sec.top_margin, sec.bottom_margin = Cm(2.0), Cm(2.0)
    sec.footer_distance = Cm(1.0)
    return doc


def text_width_cm(doc):
    s = doc.sections[-1]
    return (s.page_width - s.left_margin - s.right_margin) / 360000.0


def h(doc, text, level=1, new_page=False):
    par = doc.add_heading(text, level=level)
    if new_page:
        par.paragraph_format.page_break_before = True
    return par


def p(doc, text="", size=None, bold=False, italic=False, align="just",
      indent=1.25, before=0, after=0, color=None, keep=False, line=None):
    par = doc.add_paragraph()
    pf = par.paragraph_format
    pf.first_line_indent = Cm(indent)
    pf.space_before = Pt(before)
    pf.space_after = Pt(after)
    pf.keep_with_next = keep
    if line:
        pf.line_spacing = line
    pf.alignment = {"just": WD_ALIGN_PARAGRAPH.JUSTIFY,
                    "left": WD_ALIGN_PARAGRAPH.LEFT,
                    "center": WD_ALIGN_PARAGRAPH.CENTER,
                    "right": WD_ALIGN_PARAGRAPH.RIGHT}[align]
    if text:
        set_font(par.add_run(text), size=size, bold=bold, italic=italic, color=color)
    return par


def rich(doc, chunks, size=None, indent=1.25, align="just", before=0, after=0, line=None):
    """chunks: список (text, bold) или (text, bold, italic)."""
    par = doc.add_paragraph()
    pf = par.paragraph_format
    pf.first_line_indent = Cm(indent)
    pf.space_before = Pt(before)
    pf.space_after = Pt(after)
    if line:
        pf.line_spacing = line
    pf.alignment = {"just": WD_ALIGN_PARAGRAPH.JUSTIFY,
                    "left": WD_ALIGN_PARAGRAPH.LEFT,
                    "center": WD_ALIGN_PARAGRAPH.CENTER}[align]
    for ch in chunks:
        t = ch[0]
        b = ch[1] if len(ch) > 1 else False
        i = ch[2] if len(ch) > 2 else False
        set_font(par.add_run(t), size=size, bold=b, italic=i)
    return par


def bullet(doc, text, size=None, indent=1.25, mark="—"):
    par = doc.add_paragraph()
    pf = par.paragraph_format
    pf.left_indent = Cm(indent + 0.6)
    pf.first_line_indent = Cm(-0.6)
    pf.space_after = Pt(2)
    pf.alignment = WD_ALIGN_PARAGRAPH.JUSTIFY
    set_font(par.add_run(mark + " "), size=size)
    set_font(par.add_run(text), size=size)
    return par


def fig_caption(doc, num, text):
    par = doc.add_paragraph()
    pf = par.paragraph_format
    pf.alignment = WD_ALIGN_PARAGRAPH.CENTER
    pf.first_line_indent = Cm(0)
    pf.space_before = Pt(4)
    pf.space_after = Pt(10)
    set_font(par.add_run(f"Рисунок {num} — {text}"), size=11, color=GREY)
    return par


def figure(doc, path, width_cm, num, text, gap_before=6):
    par = doc.add_paragraph()
    pf = par.paragraph_format
    pf.alignment = WD_ALIGN_PARAGRAPH.CENTER
    pf.first_line_indent = Cm(0)
    pf.space_before = Pt(gap_before)
    pf.space_after = Pt(2)
    pf.keep_with_next = True
    par.add_run().add_picture(str(path), width=Cm(width_cm))
    fig_caption(doc, num, text)


def tb_caption(doc, num, text):
    par = doc.add_paragraph()
    pf = par.paragraph_format
    pf.first_line_indent = Cm(0)
    pf.space_before = Pt(8)
    pf.space_after = Pt(3)
    pf.keep_with_next = True
    pf.alignment = WD_ALIGN_PARAGRAPH.LEFT
    set_font(par.add_run(f"Таблица {num} — {text}"), size=11, color=GREY)
    return par


def _shade(cell, hex_fill):
    tcpr = cell._tc.get_or_add_tcPr()
    shd = OxmlElement("w:shd")
    shd.set(qn("w:val"), "clear")
    shd.set(qn("w:color"), "auto")
    shd.set(qn("w:fill"), hex_fill)
    tcpr.append(shd)


def _cell_margins(table, left=70, right=70, top=30, bottom=30):
    tblpr = table._tbl.tblPr
    mar = OxmlElement("w:tblCellMar")
    for side, val in (("left", left), ("right", right), ("top", top), ("bottom", bottom)):
        el = OxmlElement("w:" + side)
        el.set(qn("w:w"), str(val))
        el.set(qn("w:type"), "dxa")
        mar.append(el)
    tblpr.append(mar)


def _fix_layout(table, widths):
    """Жёстко фиксирует ширины столбцов: tblLayout + tblW + tblGrid."""
    tblpr = table._tbl.tblPr
    for tag in ("w:tblLayout", "w:tblW"):
        for el in tblpr.findall(qn(tag)):
            tblpr.remove(el)
    layout = OxmlElement("w:tblLayout")
    layout.set(qn("w:type"), "fixed")
    tblpr.append(layout)
    tw = OxmlElement("w:tblW")
    tw.set(qn("w:type"), "dxa")
    tw.set(qn("w:w"), str(int(sum(widths) * 567)))
    tblpr.append(tw)
    grid = table._tbl.tblGrid
    for gc, w in zip(grid.gridCol_lst, widths):
        gc.set(qn("w:w"), str(int(w * 567)))


def no_split(row):
    trpr = row._tr.get_or_add_trPr()
    el = OxmlElement("w:cantSplit")
    el.set(qn("w:val"), "true")
    trpr.append(el)


def _repeat_header(row):
    trpr = row._tr.get_or_add_trPr()
    el = OxmlElement("w:tblHeader")
    el.set(qn("w:val"), "true")
    trpr.append(el)


def table(doc, headers, rows, widths, num=None, caption=None, size=9.5,
          align=None, header_fill="E7EEFB", zebra="F7F9FD", bold_col0=False):
    if caption:
        tb_caption(doc, num, caption)
    t = doc.add_table(rows=1, cols=len(headers))
    t.style = "Table Grid"
    t.alignment = WD_TABLE_ALIGNMENT.CENTER
    t.autofit = False
    _cell_margins(t)
    _fix_layout(t, widths)
    align = align or ["left"] * len(headers)

    hdr = t.rows[0]
    for i, (cell, title) in enumerate(zip(hdr.cells, headers)):
        cell.width = Cm(widths[i])
        cell.text = ""
        par = cell.paragraphs[0]
        par.paragraph_format.first_line_indent = Cm(0)
        par.paragraph_format.space_before = Pt(1)
        par.paragraph_format.space_after = Pt(1)
        par.paragraph_format.line_spacing = 1.0
        par.alignment = {"left": WD_ALIGN_PARAGRAPH.LEFT,
                         "center": WD_ALIGN_PARAGRAPH.CENTER}[align[i]]
        set_font(par.add_run(title), size=size, bold=True)
        _shade(cell, header_fill)
    _repeat_header(hdr)
    no_split(hdr)

    for r_idx, row in enumerate(rows):
        new_row = t.add_row()
        no_split(new_row)
        cells = new_row.cells
        for i, val in enumerate(row):
            cells[i].width = Cm(widths[i])
            cells[i].text = ""
            par = cells[i].paragraphs[0]
            par.paragraph_format.first_line_indent = Cm(0)
            par.paragraph_format.space_before = Pt(1)
            par.paragraph_format.space_after = Pt(1)
            par.paragraph_format.line_spacing = 1.0
            par.alignment = {"left": WD_ALIGN_PARAGRAPH.LEFT,
                             "center": WD_ALIGN_PARAGRAPH.CENTER,
                             "right": WD_ALIGN_PARAGRAPH.RIGHT}[align[i]]
            txt = str(val)
            bold = (i == 0 and bold_col0) or txt.startswith("**")
            set_font(par.add_run(txt.replace("**", "")), size=size, bold=bold)
        if zebra and r_idx % 2 == 1:
            for c in cells:
                _shade(c, zebra)

    for r_idx, row in enumerate(t.rows):
        val = (WD_ALIGN_VERTICAL.CENTER if r_idx == 0
               else WD_ALIGN_VERTICAL.TOP)
        for c in row.cells:
            c.vertical_alignment = val

    p(doc, "", indent=0, after=0).paragraph_format.space_after = Pt(4)
    return t


def add_page_field(par):
    run = par.add_run()
    fld = OxmlElement("w:fldChar")
    fld.set(qn("w:fldCharType"), "begin")
    run._r.append(fld)
    run2 = par.add_run()
    instr = OxmlElement("w:instrText")
    instr.set(qn("xml:space"), "preserve")
    instr.text = " PAGE "
    run2._r.append(instr)
    run3 = par.add_run()
    fld2 = OxmlElement("w:fldChar")
    fld2.set(qn("w:fldCharType"), "end")
    run3._r.append(fld2)
    for r in (run, run2, run3):
        set_font(r, size=11, color=GREY)


def footer_page_numbers(doc, section):
    section.footer.is_linked_to_previous = False
    par = section.footer.paragraphs[0]
    par.alignment = WD_ALIGN_PARAGRAPH.CENTER
    par.paragraph_format.first_line_indent = Cm(0)
    add_page_field(par)


def toc(doc):
    par = doc.add_paragraph()
    par.paragraph_format.first_line_indent = Cm(0)
    par.paragraph_format.space_after = Pt(6)
    r = par.add_run()
    fld = OxmlElement("w:fldChar")
    fld.set(qn("w:fldCharType"), "begin")
    fld.set(qn("w:dirty"), "true")
    r._r.append(fld)
    r2 = par.add_run()
    instr = OxmlElement("w:instrText")
    instr.set(qn("xml:space"), "preserve")
    instr.text = ' TOC \\o "1-2" \\h \\z \\u '
    r2._r.append(instr)
    r3 = par.add_run()
    sep = OxmlElement("w:fldChar")
    sep.set(qn("w:fldCharType"), "separate")
    r3._r.append(sep)
    r4 = par.add_run("Оглавление обновляется при открытии файла (F9).")
    set_font(r4, size=11, color=GREY)
    r5 = par.add_run()
    end = OxmlElement("w:fldChar")
    end.set(qn("w:fldCharType"), "end")
    r5._r.append(end)


def page_break(doc):
    from docx.enum.text import WD_BREAK
    par = doc.add_paragraph()
    par.paragraph_format.space_after = Pt(0)
    par.add_run().add_break(WD_BREAK.PAGE)
