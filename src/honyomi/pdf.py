"""Write page images with an invisible text layer as a PDF."""

import zlib
from dataclasses import dataclass, replace
from pathlib import Path

from honyomi import constants as c

# A font whose only glyph is blank, so that text can be searched but not seen.
FONT_FILE = Path(__file__).with_name("blank.ttf")
CODES = 0xFFFF
CATALOG, PAGES, FONT, CID_FONT, DESCRIPTOR, FONT_DATA, GLYPHS, UNICODE = range(1, 9)
OBJECTS_PER_PAGE = 3


@dataclass(frozen=True)
class TextLine:
    text: str
    box: tuple[float, float, float, float]  # left, top, right, bottom
    vertical: bool

    def placed(self, left: float, top: float, scale: float) -> "TextLine":
        x0, y0, x1, y1 = self.box
        box = ((x0 - left) * scale, (y0 - top) * scale, (x1 - left) * scale, (y1 - top) * scale)
        return replace(self, box=box)


@dataclass(frozen=True)
class Page:
    jpeg: bytes
    width: int
    height: int
    lines: list[TextLine]


def write_pdf(output: Path, pages: list[Page], right_to_left: bool) -> None:
    codes: dict[str, int] = {}
    objects: dict[int, bytes] = {}
    for index, page in enumerate(pages):
        number = UNICODE + 1 + index * OBJECTS_PER_PAGE
        scale = c.SCAN_PAGE_HEIGHT / page.height
        size = f"{page.width * scale:.2f} {c.SCAN_PAGE_HEIGHT}"
        objects[number] = (
            f"<</Type/Page/Parent {PAGES} 0 R/MediaBox[0 0 {size}]/Contents {number + 1} 0 R"
            f"/Resources<</Font<</F {FONT} 0 R>>/XObject<</I {number + 2} 0 R>>>>>>"
        ).encode()
        objects[number + 1] = _stream(_draw(page, scale, codes).encode())
        objects[number + 2] = _stream(
            page.jpeg,
            f"/Type/XObject/Subtype/Image/Width {page.width}/Height {page.height}"
            "/ColorSpace/DeviceRGB/BitsPerComponent 8/Filter/DCTDecode",
        )
    kids = " ".join(f"{UNICODE + 1 + i * OBJECTS_PER_PAGE} 0 R" for i in range(len(pages)))
    direction = "/ViewerPreferences<</Direction /R2L>>" if right_to_left else ""
    objects[CATALOG] = f"<</Type/Catalog/Pages {PAGES} 0 R{direction}>>".encode()
    objects[PAGES] = f"<</Type/Pages/Count {len(pages)}/Kids[{kids}]>>".encode()
    objects |= _font_objects(codes)
    _write_objects(output, objects)


def _draw(page: Page, scale: float, codes: dict[str, int]) -> str:
    size = f"{page.width * scale:.2f} 0 0 {page.height * scale:.2f}"
    text = "\n".join(_place(line, page.height, scale, codes) for line in page.lines)
    return f"q {size} 0 0 cm /I Do Q\nBT 3 Tr\n{text}\nET"


def _place(line: TextLine, page_height: int, scale: float, codes: dict[str, int]) -> str:
    """Stretch the text over its box. Vertical text is turned to run down the page."""
    x0, y0, x1, y1 = (value * scale for value in line.box)
    height = page_height * scale
    length, thickness = (y1 - y0, x1 - x0) if line.vertical else (x1 - x0, y1 - y0)
    size = max(thickness, 1.0)
    stretch = 100 * length / (size * len(line.text))
    turn = f"0 -1 1 0 {x0:.2f} {height - y0:.2f}" if line.vertical else None
    matrix = turn or f"1 0 0 1 {x0:.2f} {height - y1:.2f}"
    text = "".join(f"{_code(character, codes):04X}" for character in line.text)
    return f"/F {size:.2f} Tf {stretch:.2f} Tz {matrix} Tm <{text}> Tj"


def _code(character: str, codes: dict[str, int]) -> int:
    return codes.setdefault(character, len(codes) + 1)


def _font_objects(codes: dict[str, int]) -> dict[int, bytes]:
    name = "/BaseFont/HonyomiBlank"
    return {
        FONT: (
            f"<</Type/Font/Subtype/Type0{name}/Encoding/Identity-H"
            f"/DescendantFonts[{CID_FONT} 0 R]/ToUnicode {UNICODE} 0 R>>"
        ).encode(),
        CID_FONT: (
            f"<</Type/Font/Subtype/CIDFontType2{name}/DW 1000/CIDToGIDMap {GLYPHS} 0 R"
            "/CIDSystemInfo<</Registry(Adobe)/Ordering(Identity)/Supplement 0>>"
            f"/FontDescriptor {DESCRIPTOR} 0 R>>"
        ).encode(),
        DESCRIPTOR: (
            "<</Type/FontDescriptor/FontName/HonyomiBlank/Flags 4/FontBBox[0 -120 1000 880]"
            "/ItalicAngle 0/Ascent 880/Descent -120/CapHeight 880/StemV 80"
            f"/FontFile2 {FONT_DATA} 0 R>>"
        ).encode(),
        FONT_DATA: _stream(FONT_FILE.read_bytes(), f"/Length1 {FONT_FILE.stat().st_size}"),
        GLYPHS: _stream(b"\x00\x01" * (CODES + 1)),
        UNICODE: _stream(_unicode_map(codes).encode()),
    }


def _unicode_map(codes: dict[str, int]) -> str:
    entries = [
        f"<{code:04X}> <{character.encode('utf-16-be').hex().upper()}>"
        for character, code in codes.items()
    ]
    # A block may hold at most 100 entries.
    groups = [entries[i : i + 100] for i in range(0, len(entries), 100)]
    blocks = [f"{len(group)} beginbfchar\n{'\n'.join(group)}\nendbfchar" for group in groups]
    return "\n".join(
        [
            "/CIDInit /ProcSet findresource begin 12 dict begin begincmap",
            "/CIDSystemInfo <</Registry(Adobe)/Ordering(UCS)/Supplement 0>> def",
            "/CMapName /Adobe-Identity-UCS def /CMapType 2 def",
            "1 begincodespacerange <0000> <FFFF> endcodespacerange",
            *blocks,
            "endcmap CMapName currentdict /CMap defineresource pop end end",
        ]
    )


def _stream(data: bytes, entries: str = "") -> bytes:
    if "/Filter" not in entries:
        data = zlib.compress(data)
        entries += "/Filter/FlateDecode"
    return f"<<{entries}/Length {len(data)}>>stream\n".encode() + data + b"\nendstream"


def _write_objects(output: Path, objects: dict[int, bytes]) -> None:
    offsets = []
    with output.open("wb") as file:
        file.write(b"%PDF-1.7\n%\xe2\xe3\xcf\xd3\n")
        for number in sorted(objects):
            offsets.append(file.tell())
            file.write(f"{number} 0 obj\n".encode() + objects[number] + b"\nendobj\n")
        start, count = file.tell(), len(objects) + 1
        entries = "".join(f"{offset:010d} 00000 n \n" for offset in offsets)
        file.write(f"xref\n0 {count}\n0000000000 65535 f \n{entries}".encode())
        file.write(
            f"trailer\n<</Size {count}/Root {CATALOG} 0 R>>\nstartxref\n{start}\n%%EOF\n".encode()
        )
