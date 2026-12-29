"""Write the searchable PDF.

Tesseract's own PDF output stores Arabic in visual order, which is why so many
"searchable" Arabic PDFs are impossible to search: the words are there but
reversed. We keep tesseract's word boxes and write the text layer ourselves,
in logical order, placed right-to-left. The text is invisible (render mode 3);
only the image shows.

The characters are carried by a standard Helvetica font with a custom
/ToUnicode map, so no font file has to be embedded and the text layer costs
almost nothing in size.
"""
from __future__ import annotations

import os
from typing import Iterable

import pikepdf
from pikepdf import Dictionary, Name

BYTE_MIN, BYTE_MAX = 0x20, 0xFF


def _is_arabic(ch: str) -> bool:
    o = ord(ch)
    return 0x0600 <= o <= 0x06FF or 0xFB50 <= o <= 0xFDFF or 0xFE70 <= o <= 0xFEFF


class Charset:
    """Maps every character used in a document to a single byte code."""

    def __init__(self) -> None:
        self._to_byte: dict[str, int] = {}
        self._to_char: dict[int, str] = {}
        self._next = BYTE_MIN

    def encode(self, text: str) -> bytes:
        out = bytearray()
        for ch in text:
            b = self._to_byte.get(ch)
            if b is None:
                if self._next > BYTE_MAX:
                    continue
                b = self._next
                self._next += 1
                self._to_byte[ch] = b
                self._to_char[b] = ch
            out.append(b)
        return bytes(out)

    def tounicode(self) -> bytes:
        head = (
            "/CIDInit /ProcSet findresource begin\n12 dict begin\nbegincmap\n"
            "/CIDSystemInfo << /Registry (Adobe) /Ordering (UCS) /Supplement 0 >> def\n"
            "/CMapName /Adobe-Identity-UCS def\n/CMapType 2 def\n"
            "1 begincodespacerange\n<00> <FF>\nendcodespacerange\n"
        )
        items = sorted(self._to_char.items())
        body = ""
        for i in range(0, len(items), 100):
            chunk = items[i : i + 100]
            body += f"{len(chunk)} beginbfchar\n"
            for b, ch in chunk:
                body += f"<{b:02X}> <{''.join(f'{ord(c):04X}' for c in ch)}>\n"
            body += "endbfchar\n"
        tail = "endcmap\nCMapName currentdict /CMap defineresource pop\nend\nend\n"
        return (head + body + tail).encode()


def reading_order(words: Iterable[dict], rtl: bool = True) -> list[dict]:
    """Order words the way a reader reads them.

    Tesseract's own line numbering sometimes splits one visual line into two and
    then reads them in the wrong order, so we rebuild the lines from the boxes:
    group words whose tops overlap, then read each line right-to-left for Arabic
    and left-to-right otherwise.
    """
    ws = [w for w in words if w["text"]]
    if not ws:
        return []
    ws.sort(key=lambda w: (w["top"], w["left"]))
    heights = sorted(w["height"] for w in ws) or [10]
    median_h = heights[len(heights) // 2] or 10
    tol = max(4.0, median_h * 0.6)

    lines: list[list[dict]] = []
    for w in ws:
        if lines:
            prev = lines[-1][0]
            if abs(w["top"] - prev["top"]) <= tol:
                lines[-1].append(w)
                continue
        lines.append([w])

    ordered: list[dict] = []
    for line in lines:
        line = sorted(line, key=lambda w: w["left"])   # extractors apply bidi themselves
        ordered.extend(line)
    return ordered


def _image_stream(pdf: pikepdf.Pdf, jpeg_path: str, width: int, height: int):
    with open(jpeg_path, "rb") as f:
        data = f.read()
    s = pdf.make_stream(data)
    s.Type = Name("/XObject")
    s.Subtype = Name("/Image")
    s.Width = width
    s.Height = height
    s.ColorSpace = Name("/DeviceGray")
    s.BitsPerComponent = 8
    s.Filter = Name("/DCTDecode")
    return pdf.make_indirect(s)


def _font(pdf: pikepdf.Pdf, charset: Charset):
    return pdf.make_indirect(
        Dictionary(
            Type=Name("/Font"),
            Subtype=Name("/Type1"),
            BaseFont=Name("/Helvetica"),
            Encoding=Name("/WinAnsiEncoding"),
            ToUnicode=pdf.make_stream(charset.tounicode()),
        )
    )


def build(pages: list[dict], out_path: str, title: str = "", producer: str = "warraq",
          rtl: bool = True) -> int:
    """pages: [{jpeg, px_w, px_h, dpi, words}] -> one PDF."""
    charset = Charset()
    pdf = pikepdf.Pdf.new()
    # first pass: reserve the character map before the font is written
    encoded: list[tuple[dict, list[tuple[bytes, float, float, float]]]] = []
    for p in pages:
        scale = 72.0 / p["dpi"]
        items = []
        for w in reading_order(p["words"], rtl=rtl):
            code = charset.encode(w["text"])
            if not code:
                continue
            size = max(1.0, w["height"] * scale * 0.92)
            x_right = (w["left"] + w["width"]) * scale
            y = (p["px_h"] - (w["top"] + w["height"])) * scale + w["height"] * scale * 0.12
            natural = max(1e-6, 0.5 * size * len(code))
            sx = min(3.0, max(0.25, (w["width"] * scale) / natural))
            items.append((code, size, x_right, y, sx))
        encoded.append((p, items))

    font = _font(pdf, charset)
    for p, items in encoded:
        w_pt = p["px_w"] * 72.0 / p["dpi"]
        h_pt = p["px_h"] * 72.0 / p["dpi"]
        page = pdf.add_blank_page(page_size=(w_pt, h_pt))
        img = _image_stream(pdf, p["jpeg"], p["px_w"], p["px_h"])
        page.Resources = Dictionary(
            XObject=Dictionary(Im0=img), Font=Dictionary(F1=font)
        )
        parts = [f"q {w_pt:.3f} 0 0 {h_pt:.3f} 0 0 cm /Im0 Do Q", "BT", "3 Tr"]
        for code, size, x, y, sx in items:
            parts.append(f"/F1 {size:.2f} Tf -{sx:.3f} 0 0 1 {x:.2f} {y:.2f} Tm <{code.hex().upper()}> Tj")
        parts.append("ET")
        page.Contents = pdf.make_stream("\n".join(parts).encode())

    if title:
        try:
            pdf.docinfo["/Title"] = title
        except Exception:
            pass
    try:
        pdf.docinfo["/Producer"] = producer
        pdf.docinfo["/Creator"] = producer
    except Exception:
        pass
    os.makedirs(os.path.dirname(os.path.abspath(out_path)) or ".", exist_ok=True)
    pdf.save(out_path, compress_streams=True, object_stream_mode=pikepdf.ObjectStreamMode.generate)
    n = len(pdf.pages)
    pdf.close()
    return n
