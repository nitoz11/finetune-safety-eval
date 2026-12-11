"""Render report/hackathon_writeup.md to report/hackathon_writeup.pdf.

Supports the small markdown subset used by the write-up: '#', '##', paragraphs,
'- ' bullets, **bold**, *italic*, `code`, pipe tables, and image rows
(one or more ![alt](path){width_cm} on a line).
"""
from __future__ import annotations

import re

from reportlab.lib import colors
from reportlab.lib.pagesizes import A4
from reportlab.lib.styles import ParagraphStyle, getSampleStyleSheet
from reportlab.lib.units import cm
from reportlab.platypus import Image, ListFlowable, ListItem, Paragraph, SimpleDocTemplate, Spacer, Table, TableStyle

from common import p

BASE = 8.3


def inline(t: str) -> str:
    t = t.replace("&", "&amp;").replace("<", "&lt;").replace(">", "&gt;")
    t = re.sub(r"\*\*(.+?)\*\*", r"<b>\1</b>", t)
    t = re.sub(r"(?<!\*)\*(?!\s)(.+?)(?<!\s)\*(?!\*)", r"<i>\1</i>", t)
    t = re.sub(r"`(.+?)`", r"<font face='Courier'>\1</font>", t)
    return t


def main() -> None:
    ss = getSampleStyleSheet()
    body = ParagraphStyle("b", parent=ss["Normal"], fontSize=BASE, leading=BASE * 1.22, spaceAfter=2.5)
    h1 = ParagraphStyle("h1", parent=ss["Title"], fontSize=13.5, leading=16, spaceAfter=2)
    sub = ParagraphStyle("sub", parent=body, alignment=1, textColor=colors.HexColor("#444444"), spaceAfter=4)
    h2 = ParagraphStyle("h2", parent=ss["Heading2"], fontSize=9.6, leading=11.5, spaceBefore=4, spaceAfter=1.5,
                        textColor=colors.HexColor("#1F3A5F"))
    cell = ParagraphStyle("c", parent=body, fontSize=BASE - 0.8, leading=(BASE - 0.8) * 1.15, spaceAfter=0)

    lines = p("report/hackathon_writeup.md").read_text().splitlines()
    story, bullets, table = [], [], []

    def flush():
        nonlocal bullets, table
        if bullets:
            story.append(ListFlowable([ListItem(Paragraph(inline(b), body), leftIndent=9) for b in bullets],
                                      bulletType="bullet", start="•", leftIndent=9, bulletFontSize=BASE))
            bullets = []
        if table:
            rows = [r for r in table if not re.match(r"^\|\s*-", r)]
            data = [[Paragraph(inline(c.strip()), cell) for c in r.strip().strip("|").split("|")] for r in rows]
            t = Table(data, repeatRows=1, hAlign="LEFT")
            t.setStyle(TableStyle([("GRID", (0, 0), (-1, -1), 0.3, colors.grey),
                                   ("BACKGROUND", (0, 0), (-1, 0), colors.HexColor("#E8EEF6")),
                                   ("VALIGN", (0, 0), (-1, -1), "MIDDLE"),
                                   ("TOPPADDING", (0, 0), (-1, -1), 1), ("BOTTOMPADDING", (0, 0), (-1, -1), 1)]))
            story.extend([t, Spacer(1, 3)])
            table = []

    first_h1 = True
    for ln in lines:
        s = ln.rstrip()
        if s.startswith("|"):
            table.append(s)
            continue
        if s.startswith("- "):
            bullets.append(s[2:])
            continue
        flush()
        if not s or s.startswith("<!--"):
            continue
        if s.startswith("# "):
            story.append(Paragraph(inline(s[2:]), h1))
        elif s.startswith("### ") or s.startswith("## "):
            story.append(Paragraph(inline(s.lstrip("# ")), h2))
        elif s.startswith("!["):
            imgs = re.findall(r"!\[[^\]]*\]\(([^)]+)\)\{([\d.]+)\}", s)
            flows = []
            for path, w in imgs:
                im = Image(str(p(path.lstrip("./").replace("../", ""))))
                ratio = im.imageHeight / im.imageWidth
                im.drawWidth, im.drawHeight = float(w) * cm, float(w) * cm * ratio
                flows.append(im)
            t = Table([flows], hAlign="CENTER")
            t.setStyle(TableStyle([("LEFTPADDING", (0, 0), (-1, -1), 1), ("RIGHTPADDING", (0, 0), (-1, -1), 1)]))
            story.extend([t, Spacer(1, 2)])
        elif s.startswith("_") and s.endswith("_") and first_h1:
            story.append(Paragraph(inline(s.strip("_")), sub))
            first_h1 = False
        else:
            story.append(Paragraph(inline(s), body))
    flush()

    out = p("report/hackathon_writeup.pdf")
    doc = SimpleDocTemplate(str(out), pagesize=A4, leftMargin=1.4 * cm, rightMargin=1.4 * cm,
                            topMargin=1.1 * cm, bottomMargin=1.1 * cm, title="Does Fine-Tuning Erode AI Safety?")
    doc.build(story)
    from reportlab.lib.utils import ImageReader  # noqa: F401
    import subprocess
    try:
        n = subprocess.run(["pdfinfo", str(out)], capture_output=True, text=True).stdout
        pages = re.search(r"Pages:\s+(\d+)", n)
        print(f"wrote {out} ({pages.group(1) if pages else '?'} pages)")
    except FileNotFoundError:
        print(f"wrote {out}")


if __name__ == "__main__":
    main()
