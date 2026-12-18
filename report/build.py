#!/usr/bin/env python3
"""Build the report PDFs (public and submission) and the filled cover sheet.

Usage:
    report/.venv/bin/python report/build.py                       # public report only
    report/.venv/bin/python report/build.py --submission DIR \
        --cover BLANK_COVER.pdf --team team.csv --owl ontology/lineage.owl

team.csv (kept outside the repository) holds one "student_id,arabic_name" row per member.
"""
import argparse, csv, html, io, os, shutil, subprocess, tempfile
from pathlib import Path

from PIL import Image
from pypdf import PdfReader, PdfWriter

HERE = Path(__file__).resolve().parent
ROOT = HERE.parent
SHOTS = ROOT / "docs" / "screenshots"
FIGS = HERE / "figures"
CHROME = os.environ.get("CHROME", "/Applications/Google Chrome.app/Contents/MacOS/Google Chrome")


def chrome_pdf(source_html: str, out: Path, base: Path) -> None:
    """Print an HTML string to PDF with headless Chrome (relative links resolve against base)."""
    with tempfile.NamedTemporaryFile("w", suffix=".html", dir=base, delete=False, encoding="utf-8") as f:
        f.write(source_html)
    try:
        with tempfile.TemporaryDirectory() as profile:
            subprocess.run([CHROME, "--headless=new", "--disable-gpu", f"--user-data-dir={profile}",
                            "--no-pdf-header-footer", f"--print-to-pdf={out}", Path(f.name).as_uri()],
                           check=True, capture_output=True, timeout=120)
    finally:
        os.unlink(f.name)


def save(writer: PdfWriter, out: Path, title: str) -> None:
    writer.metadata = {"/Title": title, "/Author": "Ali Ezz"}
    writer.compress_identical_objects()
    with open(out, "wb") as f:
        writer.write(f)


def fill_cover(blank: Path, team: list, out: Path) -> None:
    """Overlay typed text on the official cover sheet; the original page is left untouched."""
    cell = lambda x0, x1, top, h, text, extra="": (
        f'<div style="left:{x0}pt;width:{x1 - x0}pt;top:{top}pt;height:{h}pt;line-height:{h}pt;{extra}">'
        f"{html.escape(text)}</div>")
    boxes = [cell(36, 482, 118, 19, "Family Tree (Genealogy) Ontology", "font-size:12pt;font-weight:bold;")]
    for i, (sid, name) in enumerate(team):
        top = 218.3 + i * 23.82
        boxes.append(cell(55, 179, top, 23.8, sid, "font-size:12pt;"))
        boxes.append(cell(179, 338, top, 23.8, name, "font-size:13pt;direction:rtl;font-family:'Geeza Pro',Arial;"))
    page = ("<!doctype html><meta charset=utf-8><style>@page{size:595.32pt 841.92pt;margin:0}"
            "html,body{margin:0;width:595.32pt;height:840pt;overflow:hidden}"
            "div{position:absolute;text-align:center;white-space:nowrap;font-family:Calibri,Carlito,Arial}"
            "</style>" + "".join(boxes))
    with tempfile.TemporaryDirectory() as tmp:
        overlay = Path(tmp) / "overlay.pdf"
        chrome_pdf(page, overlay, Path(tmp))
        base = PdfReader(blank).pages[0]
        writer = PdfWriter()
        writer.add_page(base)
        writer.pages[0].merge_page(PdfReader(overlay).pages[0])
        save(writer, out, "DSC404 Cover Sheet - Team 1 - Family Tree (Genealogy) Ontology")


# name: (screenshot, [boxes]) in screenshot pixels; several boxes are joined side by side.
CROPS = {
    "classes": ("01-class-hierarchy", [(0, 268, 520, 1010)]),
    "objtree": ("03-object-properties", [(0, 268, 450, 790)]),
    "datatree": ("05-data-properties", [(0, 268, 450, 790)]),
    "transitive": ("03-object-properties", [(1140, 850, 1900, 1385)]),
    "symmetric": ("04a-symmetric", [(1140, 850, 1900, 1385)]),
    "functional": ("04b-functional", [(1140, 850, 1900, 1385)]),
    "individual": ("06-individuals", [(1975, 880, 2800, 1570)]),
    "defined": ("02-defined-class", [(912, 862, 2000, 1420)]),
    "inferred": ("07b-inferred-symmetric", [(916, 880, 1700, 1250), (1975, 880, 2650, 1545)]),
    "reasoner": ("08-reasoner-consistent", [(30, 245, 1420, 645)]),
    "dl-ancestors": ("09-dl-query-ancestors", [(915, 270, 1800, 860)]),
    "dl-parents": ("10-dl-query-parents-of-many", [(915, 270, 1800, 1045)]),
    "sparql-grand": ("11-sparql-grandchildren",
                     [(0, 430, 1215, 750), (1008, 970, 1420, 1220), (2008, 970, 2316, 1220)]),
    "sparql-born": ("12-sparql-born-before-1980",
                    [(0, 430, 850, 850), (1008, 970, 1420, 1430), (2008, 970, 2316, 1430)]),
    "sparql-count": ("12b-sparql-children-per-parent",
                     [(0, 430, 850, 850), (1008, 970, 1420, 1460), (2008, 970, 2150, 1460)]),
    "ontograf": ("13-ontograf", [(925, 420, 2320, 1720)]),
    "family": ("14-ontograf-family", [(960, 440, 2360, 1710)]),
    "app-why": ("app-why", [(195, 160, 770, 450)]),
}


# name: (box, ...) areas of the finished figure to blank out (truncated datatype IRIs).
BLANK = {"sparql-count": [(1325, 30, 1450, 600)]}


def crop_figures() -> None:
    FIGS.mkdir(exist_ok=True)
    for name, (shot, boxes) in CROPS.items():
        src = Image.open(SHOTS / f"{shot}.png").convert("RGB")
        parts = [src.crop(b) for b in boxes]
        out = Image.new("RGB", (sum(p.width for p in parts) + 30 * (len(parts) - 1),
                                max(p.height for p in parts)), "white")
        x = 0
        for p in parts:
            out.paste(p, (x, 0))
            x += p.width + 30
        for box in BLANK.get(name, []):
            out.paste("white", box)
        out.save(FIGS / f"{name}.png", optimize=True)


def build_report(out: Path, byline: str, team: list) -> None:
    """Render report.html to PDF; team (if given) is listed under the title."""
    members = ""
    if team:
        members = '<ul class="team">' + "".join(
            f'<li><span>{html.escape(sid)}</span><bdi dir="rtl">{html.escape(name)}</bdi></li>'
            for sid, name in team) + "</ul>"
    page = (HERE / "report.html").read_text(encoding="utf-8")
    page = page.replace("{{byline}}", html.escape(byline)).replace("{{team}}", members)
    with tempfile.TemporaryDirectory() as tmp:
        raw = Path(tmp) / "report.pdf"
        chrome_pdf(page, raw, HERE)
        writer = PdfWriter()
        writer.append(PdfReader(raw))
        save(writer, out, "Lineage: a Family Tree (Genealogy) Ontology - DSC404 Team 1")
    pages = len(PdfReader(out).pages)
    print(f"{out}: {pages} pages")
    if not 3 <= pages <= 5:
        raise SystemExit("report must be 3 to 5 pages")


def main() -> None:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--submission", type=Path, help="directory for the submission set (outside the repo)")
    ap.add_argument("--cover", type=Path, help="blank official cover sheet PDF")
    ap.add_argument("--team", type=Path, help="CSV of student_id,arabic_name")
    ap.add_argument("--owl", type=Path, default=ROOT / "ontology" / "lineage.owl")
    args = ap.parse_args()

    crop_figures()
    build_report(HERE / "lineage-report.pdf", "Ali Ezz and Team 1", [])
    if not args.submission:
        return
    if not (args.cover and args.team):
        ap.error("--submission needs --cover and --team")
    with open(args.team, encoding="utf-8") as f:
        team = sorted((row[0].strip(), row[1].strip()) for row in csv.reader(f) if row)
    sub = args.submission
    sub.mkdir(parents=True, exist_ok=True)
    cover = sub / "Team01_CoverSheet.pdf"
    fill_cover(args.cover, team, cover)
    with tempfile.TemporaryDirectory() as tmp:
        body = Path(tmp) / "body.pdf"
        build_report(body, "Team members, ordered by ID", team)
        writer = PdfWriter()
        writer.append(PdfReader(cover))
        writer.append(PdfReader(body))
        save(writer, sub / "Team01_FamilyTree_Report.pdf",
             "Family Tree (Genealogy) Ontology - DSC404 Team 1 - Fall 2026")
    shutil.copyfile(args.owl, sub / "Team01_FamilyTree.owl")


if __name__ == "__main__":
    main()
