"""Convert Data Warehouse PDF slide decks into clean Markdown files."""

from __future__ import annotations

import re
from pathlib import Path
from urllib.parse import quote

import pymupdf

ROOT_DIR = Path(__file__).resolve().parent.parent
PDF_DIR = ROOT_DIR / "docs" / "slides" / "pdf"
MD_DIR = ROOT_DIR / "docs" / "slides" / "md"
ORIGINAL_SOURCE_DIR = r"C:\Users\chipt\OneDrive\Máy tính\data-warehouse"

SLIDE_DECKS = [
    {
        "pdf": "DW 1- Data WareHouse Concepts.pdf",
        "md": "01-data-warehouse-concepts.md",
        "title": "Chapter 1: Data Warehouse Concepts",
    },
    {
        "pdf": "DW 2- Conceptual Data WareHouse Design.pdf",
        "md": "02-conceptual-data-warehouse-design.md",
        "title": "Chapter 2: Conceptual Data Warehouse Design",
    },
    {
        "pdf": "DW 3- Logical Data WareHouse Design.pdf",
        "md": "03-logical-data-warehouse-design.md",
        "title": "Chapter 3: Logical Data Warehouse Design",
    },
    {
        "pdf": "DW 4- Querying Data Warehouses.pdf",
        "md": "04-querying-data-warehouses.md",
        "title": "Chapter 4: Querying Data Warehouses",
    },
    {
        "pdf": "DW 5- Physical Data WareHouse Design.pdf",
        "md": "05-physical-data-warehouse-design.md",
        "title": "Chapter 5: Physical Data Warehouse Design",
    },
    {
        "pdf": "DW 6_Extraction, Transformation, and Loading (1).pdf",
        "md": "06-extraction-transformation-and-loading.md",
        "title": "Chapter 6: Extraction, Transformation, and Loading (ETL)",
    },
]

MOTTO_RE = re.compile(
    r"^Nhân\s+bản\s*[–—-]\s*Phụng\s+sự\s*[–—-]\s*Khai\s+phóng$",
    re.IGNORECASE,
)
BULLET_RE = re.compile(r"^([•◆▪➢❖◦●○□■➔→]|[-–—](?=\s))\s*")
PAGE_NUM_RE = re.compile(r"^\d{1,4}$")


def encode_pdf_link(filename: str) -> str:
    """URL-encode PDF filename (including spaces and parentheses) for Markdown links."""
    return quote(filename, safe="").replace("(", "%28").replace(")", "%29")


def has_meaningful_visuals(page: pymupdf.Page) -> bool:
    """Detect diagrams/large images while ignoring small slide-template logos."""
    for info in page.get_image_info(xrefs=True):
        bbox = info.get("bbox")
        if bbox and len(bbox) == 4:
            width = bbox[2] - bbox[0]
            height = bbox[3] - bbox[1]
            if width > 180 and height > 120:
                return True
    if len(page.get_drawings()) > 20:
        return True
    return False


def extract_page_lines(page: pymupdf.Page, page_num: int) -> list[dict]:
    """Extract sorted text lines with font size and position metadata."""
    page_height = page.rect.height
    blocks = page.get_text("dict").get("blocks", [])
    text_blocks = [b for b in blocks if b.get("type") == 0]
    text_blocks.sort(key=lambda b: (round(b["bbox"][1], 1), round(b["bbox"][0], 1)))

    lines_out: list[dict] = []
    for block_idx, block in enumerate(text_blocks):
        for line in block.get("lines", []):
            spans = line.get("spans", [])
            raw_text = "".join(s.get("text", "") for s in spans)
            text = re.sub(r"\s+", " ", raw_text).strip()
            if not text:
                continue

            max_size = max((s.get("size", 0.0) for s in spans), default=0.0)
            y0 = line.get("bbox", block["bbox"])[1]

            if page_num > 1 and MOTTO_RE.match(text):
                continue
            if PAGE_NUM_RE.match(text) and max_size <= 14.0 and y0 >= page_height * 0.75:
                continue

            lines_out.append(
                {
                    "text": text,
                    "size": max_size,
                    "y0": y0,
                    "block_idx": block_idx,
                }
            )
    return lines_out


def normalize_line(text: str) -> tuple[str, bool]:
    """Normalize bullet markers to Markdown list syntax and indicate whether it is a bullet."""
    match = BULLET_RE.match(text)
    if match:
        cleaned = text[match.end() :].strip()
        if cleaned:
            return f"- {cleaned}", True
        return "", True
    return text, False


def format_slide(page: pymupdf.Page, page_num: int, pdf_name: str) -> str:
    """Convert a single PDF slide page into a Markdown section."""
    lines = extract_page_lines(page, page_num)
    heading_title: str | None = None
    body_lines: list[str] = []

    if lines:
        max_font = max(item["size"] for item in lines)
        first = lines[0]
        first_is_bullet = bool(BULLET_RE.match(first["text"]))

        # Use the first line as the slide heading if it is non-bullet and reasonably short,
        # or find a distinctly larger non-bullet title near the top.
        heading_idx: int | None = None
        if not first_is_bullet and len(first["text"]) <= 120:
            heading_idx = 0
        else:
            for idx, item in enumerate(lines[:3]):
                if (
                    not BULLET_RE.match(item["text"])
                    and len(item["text"]) <= 100
                    and item["size"] > first["size"] + 1.0
                    and item["size"] >= max_font - 1.0
                    and max_font >= 20.0
                ):
                    heading_idx = idx
                    break

        if heading_idx is not None:
            heading_title = lines[heading_idx]["text"]

        prev_block_idx: int | None = None
        for idx, item in enumerate(lines):
            if idx == heading_idx:
                continue
            normalized, is_bullet = normalize_line(item["text"])
            if not normalized:
                continue
            same_block = prev_block_idx == item["block_idx"]
            if body_lines and not is_bullet and same_block and body_lines[-1].startswith("- "):
                body_lines[-1] = f"{body_lines[-1]} {normalized}"
            else:
                if body_lines and not is_bullet and body_lines[-1].startswith("- "):
                    body_lines.append("")
                body_lines.append(normalized)
            prev_block_idx = item["block_idx"]

    parts: list[str] = []
    if heading_title:
        parts.append(f"## Slide {page_num}: {heading_title}")
    else:
        parts.append(f"## Slide {page_num}")

    if body_lines:
        parts.append("")
        parts.extend(body_lines)

    if has_meaningful_visuals(page):
        encoded_pdf = encode_pdf_link(pdf_name)
        parts.append("")
        parts.append(
            f"> *Lưu ý: Slide này có hình ảnh / sơ đồ minh họa. Xem file PDF gốc tại "
            f"[PDF trang {page_num}](../pdf/{encoded_pdf}#page={page_num}) nếu cần chi tiết trực quan.*"
        )

    return "\n".join(parts)


def convert_deck(deck: dict[str, str]) -> int:
    """Convert one PDF deck to a Markdown file and return page count."""
    pdf_path = PDF_DIR / deck["pdf"]
    md_path = MD_DIR / deck["md"]
    if not pdf_path.exists():
        raise FileNotFoundError(f"Missing PDF file: {pdf_path}")

    doc = pymupdf.open(pdf_path)
    total_pages = len(doc)
    encoded_pdf = encode_pdf_link(deck["pdf"])
    source_orig = f"{ORIGINAL_SOURCE_DIR}\\{deck['pdf']}"

    sections = [
        f"# {deck['title']}",
        "",
        f"- **File PDF trong dự án:** [{deck['pdf']}](../pdf/{encoded_pdf})",
        f"- **Nguồn gốc:** `{source_orig}`",
        f"- **Tổng số slide:** {total_pages}",
        "",
        "---",
    ]

    for idx in range(total_pages):
        page = doc[idx]
        slide_md = format_slide(page, idx + 1, deck["pdf"])
        sections.append("")
        sections.append(slide_md)
        if idx < total_pages - 1:
            sections.append("")
            sections.append("---")

    sections.append("")
    md_path.write_text("\n".join(sections), encoding="utf-8")
    return total_pages


def main() -> None:
    MD_DIR.mkdir(parents=True, exist_ok=True)
    for deck in SLIDE_DECKS:
        pages = convert_deck(deck)
        print(f"Converted {deck['pdf']} -> {deck['md']} ({pages} slides)")


if __name__ == "__main__":
    main()
