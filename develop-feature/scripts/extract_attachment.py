#!/usr/bin/env python3
from __future__ import annotations

import argparse
import base64
import binascii
import dataclasses
import json
import posixpath
import re
import sys
import zipfile
from dataclasses import dataclass, field
from datetime import datetime, timedelta
from decimal import Decimal, InvalidOperation
from pathlib import Path
from typing import Iterator, Optional
from xml.etree import ElementTree as ET

WORD_EXTENSIONS = frozenset({".docx", ".docm", ".dotx", ".dotm"})
SHEET_EXTENSIONS = frozenset({".xlsx", ".xlsm", ".xltx", ".xltm"})
DRAWING_EXTENSIONS = frozenset({".excalidraw"})

BUILTIN_DATE_FORMATS = frozenset(
    {14, 15, 16, 17, 18, 19, 20, 21, 22, 27, 28, 29, 30, 31, 32, 33, 34, 35, 36, 45, 47, 50, 51, 52, 53, 54, 55, 56, 57, 58}
)
BUILTIN_DURATION_FORMATS = frozenset({46})
BUILTIN_PERCENT_FORMATS = frozenset({9, 10})
CURRENCY_SYMBOLS = "€$£¥₹"

SHAPE_KINDS = frozenset({"rectangle", "ellipse", "diamond", "frame", "magicframe", "image", "embeddable", "iframe"})
CONTAINER_KINDS = frozenset({"rectangle", "ellipse", "diamond", "frame", "magicframe"})
FRAME_KINDS = frozenset({"frame", "magicframe"})
IGNORED_DRAWING_KINDS = frozenset({"line", "freedraw"})
DEFAULT_STROKES = frozenset({"#1e1e1e", "#000000", "#000"})
ROW_TOLERANCE = 24.0
ATTACH_TOLERANCE = 24.0
SPARSE_SHEET_MIN_WIDTH = 8
SPARSE_SHEET_DENSITY = 0.15


class ExtractionError(Exception):
    pass


def local_name(qualified: str) -> str:
    return qualified.rsplit("}", 1)[-1]


def attribute_name(qualified: str) -> str:
    if not qualified.startswith("{"):
        return qualified
    namespace, name = qualified[1:].split("}", 1)
    if namespace.endswith("/relationships"):
        return f"r:{name}"
    return name


def parse_xml(data: bytes) -> ET.Element:
    root = ET.fromstring(data)
    for element in root.iter():
        if not isinstance(element.tag, str):
            continue
        element.tag = local_name(element.tag)
        if element.attrib:
            renamed = {attribute_name(key): value for key, value in element.attrib.items()}
            element.attrib.clear()
            element.attrib.update(renamed)
    return root


def read_part(archive: zipfile.ZipFile, name: str) -> Optional[ET.Element]:
    try:
        data = archive.read(name)
    except KeyError:
        return None
    return parse_xml(data)


@dataclass(frozen=True)
class Relationship:
    target: str
    kind: str
    external: bool


def part_relationships(archive: zipfile.ZipFile, part: str) -> dict[str, Relationship]:
    directory, file_name = posixpath.split(part)
    root = read_part(archive, posixpath.join(directory, "_rels", f"{file_name}.rels"))
    if root is None:
        return {}
    found: dict[str, Relationship] = {}
    for node in root.iter("Relationship"):
        target = node.get("Target", "")
        external = node.get("TargetMode") == "External"
        if not external:
            target = target.lstrip("/") if target.startswith("/") else posixpath.normpath(posixpath.join(directory, target))
        found[node.get("Id", "")] = Relationship(target, node.get("Type", ""), external)
    return found


def main_part(archive: zipfile.ZipFile, fallback: str) -> str:
    for relationship in part_relationships(archive, "").values():
        if relationship.kind.endswith("/officeDocument"):
            return relationship.target
    return fallback


def related_part(relationships: dict[str, Relationship], kind_suffix: str) -> Optional[str]:
    for relationship in relationships.values():
        if relationship.kind.endswith(kind_suffix) and not relationship.external:
            return relationship.target
    return None


def child_value(node: Optional[ET.Element], path: str, attribute: str = "val") -> Optional[str]:
    if node is None:
        return None
    found = node.find(path)
    if found is None:
        return None
    return found.get(attribute)


def to_int(value: Optional[str], default: int) -> int:
    if value is None:
        return default
    try:
        return int(value)
    except ValueError:
        return default


def is_on(properties: Optional[ET.Element], name: str) -> bool:
    if properties is None:
        return False
    flag = properties.find(name)
    if flag is None:
        return False
    return flag.get("val", "true") not in ("0", "false", "off", "none")


def walk(node: ET.Element, stop_below: frozenset[str] = frozenset()) -> Iterator[ET.Element]:
    for child in node:
        if child.tag == "Fallback":
            continue
        yield child
        if child.tag not in stop_below:
            yield from walk(child, stop_below)


def table_cell(text: str) -> str:
    return text.replace("\r", "").replace("|", "\\|").replace("\n", "<br>").strip()


def markdown_table(rows: list[list[str]]) -> str:
    width = max(len(row) for row in rows)
    padded = [row + [""] * (width - len(row)) for row in rows]
    lines = ["| " + " | ".join(padded[0]) + " |", "|" + " --- |" * width]
    lines.extend("| " + " | ".join(row) + " |" for row in padded[1:])
    return "\n".join(lines)


def join_blocks(blocks: list[tuple[str, str]]) -> str:
    pieces: list[str] = []
    previous_kind = ""
    for kind, text in blocks:
        if pieces:
            pieces.append("\n" if kind == "list" and previous_kind == "list" else "\n\n")
        pieces.append(text)
        previous_kind = kind
    return "".join(pieces)


@dataclass
class ListLevel:
    number_format: str = "decimal"
    text: str = ""
    start: int = 1
    style_id: Optional[str] = None


@dataclass
class Numbering:
    levels: dict[str, dict[int, ListLevel]] = field(default_factory=dict)
    abstract_of: dict[str, str] = field(default_factory=dict)
    start_overrides: dict[str, dict[int, int]] = field(default_factory=dict)
    counters: dict[tuple[str, int], int] = field(default_factory=dict)
    started: set[str] = field(default_factory=set)


@dataclass
class Style:
    name: str = ""
    parent: Optional[str] = None
    outline_level: Optional[int] = None
    num_id: Optional[str] = None
    list_level: Optional[int] = None


@dataclass
class WordContext:
    archive: zipfile.ZipFile
    styles: dict[str, Style]
    numbering: Numbering
    relationships: dict[str, Relationship]
    media_directory: Optional[Path]
    image_names: set[str] = field(default_factory=set)


def load_numbering(archive: zipfile.ZipFile, part: str) -> Numbering:
    numbering = Numbering()
    root = read_part(archive, part)
    if root is None:
        return numbering
    for abstract in root.findall("abstractNum"):
        levels: dict[int, ListLevel] = {}
        for level in abstract.findall("lvl"):
            levels[to_int(level.get("ilvl"), 0)] = ListLevel(
                number_format=child_value(level, "numFmt") or "decimal",
                text=child_value(level, "lvlText") or "",
                start=to_int(child_value(level, "start"), 1),
                style_id=child_value(level, "pStyle"),
            )
        numbering.levels[abstract.get("abstractNumId", "")] = levels
    for instance in root.findall("num"):
        num_id = instance.get("numId", "")
        numbering.abstract_of[num_id] = child_value(instance, "abstractNumId") or ""
        overrides: dict[int, int] = {}
        for override in instance.findall("lvlOverride"):
            start = child_value(override, "startOverride")
            if start is not None:
                overrides[to_int(override.get("ilvl"), 0)] = to_int(start, 1)
        numbering.start_overrides[num_id] = overrides
    return numbering


def load_styles(archive: zipfile.ZipFile, part: str) -> dict[str, Style]:
    root = read_part(archive, part)
    if root is None:
        return {}
    styles: dict[str, Style] = {}
    for node in root.findall("style"):
        outline = child_value(node, "pPr/outlineLvl")
        list_level = child_value(node, "pPr/numPr/ilvl")
        styles[node.get("styleId", "")] = Style(
            name=child_value(node, "name") or "",
            parent=child_value(node, "basedOn"),
            outline_level=to_int(outline, 0) if outline is not None else None,
            num_id=child_value(node, "pPr/numPr/numId"),
            list_level=to_int(list_level, 0) if list_level is not None else None,
        )
    return styles


def style_chain(styles: dict[str, Style], style_id: Optional[str]) -> Iterator[tuple[str, Style]]:
    seen: set[str] = set()
    while style_id and style_id in styles and style_id not in seen:
        seen.add(style_id)
        yield style_id, styles[style_id]
        style_id = styles[style_id].parent


def heading_level(styles: dict[str, Style], style_id: Optional[str], paragraph_outline: Optional[int]) -> Optional[int]:
    if paragraph_outline is not None and paragraph_outline < 9:
        return paragraph_outline + 1
    for _, style in style_chain(styles, style_id):
        name = style.name.lower()
        matched = re.fullmatch(r"heading (\d)", name)
        if matched:
            return int(matched.group(1))
        if name == "title":
            return 1
        if style.outline_level is not None and style.outline_level < 9:
            return style.outline_level + 1
    return None


def roman(value: int) -> str:
    numerals = (
        (1000, "m"), (900, "cm"), (500, "d"), (400, "cd"), (100, "c"), (90, "xc"),
        (50, "l"), (40, "xl"), (10, "x"), (9, "ix"), (5, "v"), (4, "iv"), (1, "i"),
    )
    remaining = value
    result = ""
    for amount, numeral in numerals:
        while remaining >= amount:
            result += numeral
            remaining -= amount
    return result


def letters(value: int) -> str:
    result = ""
    remaining = value
    while remaining > 0:
        remaining, digit = divmod(remaining - 1, 26)
        result = chr(ord("a") + digit) + result
    return result


def format_counter(value: int, number_format: str) -> str:
    if value < 1:
        return str(value)
    if number_format == "lowerLetter":
        return letters(value)
    if number_format == "upperLetter":
        return letters(value).upper()
    if number_format == "lowerRoman":
        return roman(value)
    if number_format == "upperRoman":
        return roman(value).upper()
    if number_format == "decimalZero":
        return f"{value:02d}"
    return str(value)


def next_label(numbering: Numbering, num_id: str, level_index: int) -> str:
    abstract_id = numbering.abstract_of.get(num_id)
    if abstract_id is None:
        return "-"
    levels = numbering.levels.get(abstract_id, {})
    level = levels.get(level_index)
    if level is None:
        return "-"
    if num_id not in numbering.started:
        numbering.started.add(num_id)
        for index, start in numbering.start_overrides.get(num_id, {}).items():
            numbering.counters[(abstract_id, index)] = start - 1
    current = numbering.counters.get((abstract_id, level_index), level.start - 1) + 1
    numbering.counters[(abstract_id, level_index)] = current
    deeper = [key for key in numbering.counters if key[0] == abstract_id and key[1] > level_index]
    for key in deeper:
        del numbering.counters[key]
    if level.number_format in ("bullet", "none"):
        return "-"

    def counter_text(matched: re.Match[str]) -> str:
        index = int(matched.group(1)) - 1
        referenced = levels.get(index, ListLevel())
        value = numbering.counters.get((abstract_id, index), referenced.start)
        return format_counter(value, referenced.number_format)

    label = re.sub(r"%(\d)", counter_text, level.text).strip()
    return label or f"{format_counter(current, level.number_format)}."


def level_for_style(numbering: Numbering, num_id: str, style_id: str) -> int:
    abstract_id = numbering.abstract_of.get(num_id, "")
    for index, level in numbering.levels.get(abstract_id, {}).items():
        if level.style_id == style_id:
            return index
    return 0


def paragraph_numbering(properties: Optional[ET.Element], context: WordContext) -> Optional[tuple[str, int]]:
    num_id = child_value(properties, "numPr/numId")
    level = child_value(properties, "numPr/ilvl")
    if num_id is not None:
        return None if num_id == "0" else (num_id, to_int(level, 0))
    for style_id, style in style_chain(context.styles, child_value(properties, "pStyle")):
        if style.num_id is None:
            continue
        if style.num_id == "0":
            return None
        if level is not None:
            return style.num_id, to_int(level, 0)
        if style.list_level is not None:
            return style.num_id, style.list_level
        return style.num_id, level_for_style(context.numbering, style.num_id, style_id)
    return None


def image_reference(target: str, description: str, context: WordContext) -> str:
    name = posixpath.basename(target)
    context.image_names.add(name)
    label = " ".join(description.split()) or name
    if context.media_directory is None:
        return f"[image: {label}]"
    try:
        data = context.archive.read(target)
    except KeyError:
        return f"[image: {label}]"
    context.media_directory.mkdir(parents=True, exist_ok=True)
    destination = context.media_directory / name
    destination.write_bytes(data)
    return f"![{label}]({destination})"


def drawing_markdown(drawing: ET.Element, context: WordContext) -> str:
    stop_below = frozenset({"txbxContent"})
    description = ""
    for node in walk(drawing, stop_below):
        if node.tag == "docPr":
            description = node.get("descr") or node.get("title") or ""
            break
    parts: list[str] = []
    for node in walk(drawing, stop_below):
        if node.tag in ("blip", "imagedata"):
            relationship = context.relationships.get(node.get("r:embed") or node.get("r:id") or "")
            if relationship is not None and not relationship.external:
                parts.append(image_reference(relationship.target, description, context))
        elif node.tag == "txbxContent":
            text = " / ".join(text for _, text in word_blocks(node, context))
            if text:
                parts.append(f"[text box: {text}]")
    return " ".join(parts)


def run_parts(container: ET.Element, context: WordContext) -> list[str]:
    parts: list[str] = []
    for child in container:
        tag = child.tag
        if tag == "t":
            parts.append(child.text or "")
        elif tag == "tab":
            parts.append("\t")
        elif tag in ("br", "cr"):
            parts.append("\n")
        elif tag == "noBreakHyphen":
            parts.append("-")
        elif tag in ("drawing", "pict", "object"):
            parts.append(drawing_markdown(child, context))
        elif tag == "footnoteReference":
            parts.append(f"[^{child.get('id', '')}]")
        elif tag == "endnoteReference":
            parts.append(f"[^e{child.get('id', '')}]")
        elif tag == "commentReference":
            parts.append(f"[comment {child.get('id', '')}]")
        elif tag == "AlternateContent":
            chosen = child.find("Choice")
            if chosen is None:
                chosen = child.find("Fallback")
            if chosen is not None:
                parts.extend(run_parts(chosen, context))
    return parts


def run_text(run: ET.Element, context: WordContext) -> str:
    text = "".join(run_parts(run, context))
    properties = run.find("rPr")
    struck = is_on(properties, "strike") or is_on(properties, "dstrike")
    if struck and text.strip():
        return f"~~{text}~~"
    return text


def inline_text(node: ET.Element, context: WordContext) -> str:
    parts: list[str] = []
    for child in node:
        tag = child.tag
        if tag == "r":
            parts.append(run_text(child, context))
        elif tag == "hyperlink":
            text = inline_text(child, context)
            relationship = context.relationships.get(child.get("r:id", ""))
            if relationship is not None and relationship.external and text.strip():
                parts.append(f"[{text}]({relationship.target})")
            else:
                parts.append(text)
        elif tag in ("ins", "moveTo", "smartTag", "sdt", "sdtContent", "fldSimple", "customXml"):
            parts.append(inline_text(child, context))
        elif tag == "AlternateContent":
            chosen = child.find("Choice")
            if chosen is None:
                chosen = child.find("Fallback")
            if chosen is not None:
                parts.append(inline_text(chosen, context))
    return "".join(parts)


def paragraph_block(paragraph: ET.Element, context: WordContext) -> Optional[tuple[str, str]]:
    properties = paragraph.find("pPr")
    numbered = paragraph_numbering(properties, context)
    label = next_label(context.numbering, numbered[0], numbered[1]) if numbered is not None else None
    text = inline_text(paragraph, context).replace("\t", " ").strip()
    if not text:
        return None
    outline = child_value(properties, "outlineLvl")
    level = heading_level(
        context.styles,
        child_value(properties, "pStyle"),
        to_int(outline, 0) if outline is not None else None,
    )
    if level is not None:
        prefix = f"{label} " if label and label != "-" else ""
        return "block", "#" * min(level, 6) + " " + prefix + " ".join(text.split())
    if label is not None and numbered is not None:
        indent = "  " * numbered[1]
        return "list", f"{indent}{label} " + text.replace("\n", f"\n{indent}  ")
    return "block", text


def word_table(table: ET.Element, context: WordContext) -> str:
    rows: list[list[str]] = []
    for row in table.findall("tr"):
        cells: list[str] = []
        for cell in row.findall("tc"):
            properties = cell.find("tcPr")
            merge = properties.find("vMerge") if properties is not None else None
            continued = merge is not None and merge.get("val", "continue") != "restart"
            text = "\n".join(text for _, text in word_blocks(cell, context))
            cells.append("" if continued else table_cell(text))
            cells.extend([""] * (to_int(child_value(properties, "gridSpan"), 1) - 1))
        if cells:
            rows.append(cells)
    if not rows:
        return ""
    return markdown_table(rows)


def word_blocks(container: ET.Element, context: WordContext) -> list[tuple[str, str]]:
    blocks: list[tuple[str, str]] = []
    for child in container:
        tag = child.tag
        if tag == "p":
            block = paragraph_block(child, context)
            if block is not None:
                blocks.append(block)
        elif tag == "tbl":
            table = word_table(child, context)
            if table:
                blocks.append(("block", table))
        elif tag == "sdt":
            content = child.find("sdtContent")
            if content is not None:
                blocks.extend(word_blocks(content, context))
        elif tag in ("ins", "moveTo", "customXml", "smartTag"):
            blocks.extend(word_blocks(child, context))
        elif tag == "AlternateContent":
            chosen = child.find("Choice")
            if chosen is None:
                chosen = child.find("Fallback")
            if chosen is not None:
                blocks.extend(word_blocks(chosen, context))
    return blocks


def word_notes(part: Optional[str], tag: str, context: WordContext) -> list[tuple[ET.Element, str]]:
    if part is None:
        return []
    root = read_part(context.archive, part)
    if root is None:
        return []
    scoped = dataclasses.replace(context, relationships=part_relationships(context.archive, part))
    notes: list[tuple[ET.Element, str]] = []
    for note in root.findall(tag):
        if note.get("type") in ("separator", "continuationSeparator", "continuationNotice"):
            continue
        text = " ".join(text for _, text in word_blocks(note, scoped)).strip()
        if text:
            notes.append((note, text))
    return notes


def word_markdown(path: Path, archive: zipfile.ZipFile, media_directory: Optional[Path]) -> str:
    document_part = main_part(archive, "word/document.xml")
    document = read_part(archive, document_part)
    if document is None:
        raise ExtractionError("the archive has no main document part")
    relationships = part_relationships(archive, document_part)
    context = WordContext(
        archive=archive,
        styles=load_styles(archive, related_part(relationships, "/styles") or "word/styles.xml"),
        numbering=load_numbering(archive, related_part(relationships, "/numbering") or "word/numbering.xml"),
        relationships=relationships,
        media_directory=media_directory,
    )
    body = document.find("body")
    sections = [f"# {path.name}"]
    content = join_blocks(word_blocks(body, context)) if body is not None else ""
    sections.append(content or "_The document has no text._")

    footnotes = word_notes(related_part(relationships, "/footnotes"), "footnote", context)
    endnotes = word_notes(related_part(relationships, "/endnotes"), "endnote", context)
    if footnotes or endnotes:
        lines = [f"[^{note.get('id', '')}]: {text}" for note, text in footnotes]
        lines.extend(f"[^e{note.get('id', '')}]: {text}" for note, text in endnotes)
        sections.append("## Footnotes\n\n" + "\n".join(lines))

    comments = word_notes(related_part(relationships, "/comments"), "comment", context)
    if comments:
        lines = []
        for note, text in comments:
            author = note.get("author", "unknown author")
            date = (note.get("date") or "")[:10]
            signature = f"{author}, {date}" if date else author
            lines.append(f"- [comment {note.get('id', '')}] {signature}: {text}")
        sections.append("## Review comments\n\n" + "\n".join(lines))

    if context.image_names and media_directory is None:
        sections.append(
            f"_{len(context.image_names)} embedded image(s) were not extracted. "
            "Run again with --out-dir to save them, then read them as images._"
        )
    return "\n\n".join(sections) + "\n"


@dataclass(frozen=True)
class NumberFormat:
    kind: str = "general"
    unit: str = ""


def format_unit(code: str) -> str:
    first_section = code.split(";", 1)[0]
    tokens = re.findall(r'\[\$([^\-\]]+)[^\]]*\]|"([^"]+)"', first_section)
    found = [(currency or literal).strip() for currency, literal in tokens]
    without_tokens = re.sub(r'\[[^\]]*\]|"[^"]*"', "", first_section)
    found.extend(symbol for symbol in CURRENCY_SYMBOLS if symbol in without_tokens)
    return " ".join(token for token in found if token)


def classify_format(format_id: int, code: Optional[str]) -> NumberFormat:
    lowered = (code or "").lower()
    if format_id in BUILTIN_DURATION_FORMATS or re.search(r"\[(h+|m+|s+)\]", lowered):
        return NumberFormat("duration")
    bare = re.sub(r'"[^"]*"|\[[^\]]*\]|\\.|_.|\*.', "", lowered).replace("general", "")
    if format_id in BUILTIN_DATE_FORMATS or any(letter in bare for letter in "ymdhs"):
        return NumberFormat("date")
    if format_id in BUILTIN_PERCENT_FORMATS or "%" in bare:
        return NumberFormat("percent")
    return NumberFormat("general", format_unit(code or ""))


def load_number_formats(archive: zipfile.ZipFile, part: str) -> list[NumberFormat]:
    root = read_part(archive, part)
    if root is None:
        return []
    custom = {to_int(node.get("numFmtId"), -1): node.get("formatCode", "") for node in root.findall("numFmts/numFmt")}
    formats: list[NumberFormat] = []
    for cell_format in root.findall("cellXfs/xf"):
        format_id = to_int(cell_format.get("numFmtId"), 0)
        formats.append(classify_format(format_id, custom.get(format_id)))
    return formats


def rich_text(node: Optional[ET.Element]) -> str:
    if node is None:
        return ""
    parts: list[str] = []
    for child in node:
        if child.tag == "t":
            parts.append(child.text or "")
        elif child.tag == "r":
            parts.extend(text.text or "" for text in child.findall("t"))
    return "".join(parts)


def load_shared_strings(archive: zipfile.ZipFile, part: str) -> list[str]:
    root = read_part(archive, part)
    if root is None:
        return []
    return [rich_text(item) for item in root.findall("si")]


def plain_number(number: Decimal) -> str:
    rounded = Decimal(format(float(number), ".15g"))
    text = format(rounded, "f")
    if "." in text:
        text = text.rstrip("0").rstrip(".")
    return text if text not in ("", "-0") else "0"


def serial_to_text(serial: Decimal, date_1904: bool) -> str:
    epoch = datetime(1904, 1, 1) if date_1904 else datetime(1899, 12, 30)
    moment = epoch + timedelta(seconds=round(float(serial) * 86400))
    if serial < 1:
        return moment.strftime("%H:%M:%S")
    if moment.hour == 0 and moment.minute == 0 and moment.second == 0:
        return moment.strftime("%Y-%m-%d")
    return moment.strftime("%Y-%m-%d %H:%M:%S")


def duration_to_text(days: Decimal) -> str:
    total_seconds = round(float(days) * 86400)
    hours, remainder = divmod(total_seconds, 3600)
    minutes, seconds = divmod(remainder, 60)
    return f"{hours}:{minutes:02d}:{seconds:02d}"


def number_text(raw: str, number_format: NumberFormat, date_1904: bool) -> str:
    try:
        number = Decimal(raw)
    except InvalidOperation:
        return raw
    try:
        if number_format.kind == "date" and number >= 0:
            return serial_to_text(number, date_1904)
        if number_format.kind == "duration" and number >= 0:
            return duration_to_text(number)
    except (OverflowError, ValueError):
        return plain_number(number)
    if number_format.kind == "percent":
        return f"{plain_number(number * 100)}%"
    text = plain_number(number)
    return f"{text} {number_format.unit}" if number_format.unit else text


@dataclass(frozen=True)
class SheetOptions:
    max_rows: int
    show_formulas: bool


def cell_text(
    cell: ET.Element,
    shared_strings: list[str],
    formats: list[NumberFormat],
    date_1904: bool,
    show_formulas: bool,
) -> str:
    kind = cell.get("t", "n")
    value = cell.find("v")
    raw = value.text if value is not None and value.text is not None else ""
    if kind == "s":
        index = to_int(raw, -1)
        text = shared_strings[index] if 0 <= index < len(shared_strings) else ""
    elif kind == "inlineStr":
        text = rich_text(cell.find("is"))
    elif kind == "b":
        text = ("TRUE" if raw == "1" else "FALSE") if raw else ""
    elif kind in ("str", "e", "d"):
        text = raw
    elif raw:
        style_index = to_int(cell.get("s"), 0)
        number_format = formats[style_index] if 0 <= style_index < len(formats) else NumberFormat()
        text = number_text(raw, number_format, date_1904)
    else:
        text = ""
    formula = cell.find("f")
    if formula is None or not show_formulas:
        return text
    expression = f"={formula.text}" if formula.text else "shared formula"
    return f"{text} ({expression})" if text else f"({expression})"


def column_index(column_letters: str) -> int:
    index = 0
    for letter in column_letters:
        index = index * 26 + (ord(letter) - ord("A") + 1)
    return index


def column_letters(index: int) -> str:
    return letters(index).upper()


def sheet_cells(
    sheet: ET.Element,
    shared_strings: list[str],
    formats: list[NumberFormat],
    date_1904: bool,
    show_formulas: bool,
) -> dict[tuple[int, int], str]:
    cells: dict[tuple[int, int], str] = {}
    data = sheet.find("sheetData")
    if data is None:
        return cells
    row_number = 0
    for row in data.findall("row"):
        row_number = to_int(row.get("r"), row_number + 1)
        column = 0
        for cell in row.findall("c"):
            matched = re.fullmatch(r"([A-Z]+)(\d+)", cell.get("r", ""))
            column = column_index(matched.group(1)) if matched else column + 1
            text = cell_text(cell, shared_strings, formats, date_1904, show_formulas)
            if text.strip():
                cells[(row_number, column)] = text
    return cells


def cells_markdown(cells: dict[tuple[int, int], str], max_rows: int) -> str:
    rows = sorted({row for row, _ in cells})
    shown = rows[:max_rows] if max_rows > 0 else rows
    first_column = min(column for _, column in cells)
    last_column = max(column for _, column in cells)
    width = last_column - first_column + 1
    density = len(cells) / (len(rows) * width)
    if width > SPARSE_SHEET_MIN_WIDTH and density < SPARSE_SHEET_DENSITY:
        visible = set(shown)
        lines = [
            f"- {column_letters(column)}{row}: {table_cell(text)}"
            for (row, column), text in sorted(cells.items())
            if row in visible
        ]
        body = "\n".join(lines)
    else:
        header = [""] + [column_letters(column) for column in range(first_column, last_column + 1)]
        table = [header]
        for row in shown:
            table.append(
                [str(row)]
                + [table_cell(cells.get((row, column), "")) for column in range(first_column, last_column + 1)]
            )
        body = markdown_table(table)
    if len(shown) < len(rows):
        body += f"\n\n_{len(rows) - len(shown)} more rows are not shown. Run again with --max-rows 0 to print every row._"
    return body


def sheet_extras(sheet: ET.Element, archive: zipfile.ZipFile, sheet_part: str) -> list[str]:
    extras: list[str] = []
    merged = [node.get("ref", "") for node in sheet.findall("mergeCells/mergeCell")]
    if merged:
        listed = ", ".join(merged[:40]) + (f" and {len(merged) - 40} more" if len(merged) > 40 else "")
        extras.append(f"Merged ranges (the value is in the top-left cell): {listed}")

    validations: list[str] = []
    for node in sheet.findall("dataValidations/dataValidation"):
        first = node.findtext("formula1") or ""
        second = node.findtext("formula2") or ""
        rule = " ".join(part for part in (node.get("type", "any"), node.get("operator", ""), first, second) if part)
        validations.append(f"- {node.get('sqref', '')}: {rule}")
    if validations:
        extras.append("Allowed values (data validation):\n" + "\n".join(validations))

    comments_part = related_part(part_relationships(archive, sheet_part), "/comments")
    comments = read_part(archive, comments_part) if comments_part else None
    if comments is not None:
        notes = [
            f"- {node.get('ref', '')}: {' '.join(rich_text(node.find('text')).split())}"
            for node in comments.findall("commentList/comment")
        ]
        if notes:
            extras.append("Cell notes:\n" + "\n".join(notes))
    return extras


def sheet_markdown(path: Path, archive: zipfile.ZipFile, options: SheetOptions) -> str:
    workbook_part = main_part(archive, "xl/workbook.xml")
    workbook = read_part(archive, workbook_part)
    if workbook is None:
        raise ExtractionError("the archive has no workbook part")
    relationships = part_relationships(archive, workbook_part)
    shared_strings = load_shared_strings(archive, related_part(relationships, "/sharedStrings") or "xl/sharedStrings.xml")
    formats = load_number_formats(archive, related_part(relationships, "/styles") or "xl/styles.xml")
    date_1904 = child_value(workbook, "workbookPr", "date1904") in ("1", "true")

    sections = [f"# {path.name}"]
    for entry in workbook.findall("sheets/sheet"):
        name = entry.get("name", "")
        hidden = " (hidden sheet)" if entry.get("state") in ("hidden", "veryHidden") else ""
        heading = f"## Sheet: {name}{hidden}"
        relationship = relationships.get(entry.get("r:id", ""))
        sheet = read_part(archive, relationship.target) if relationship is not None else None
        if relationship is None or sheet is None:
            sections.append(f"{heading}\n\n_Not a worksheet (chart or macro sheet), skipped._")
            continue
        cells = sheet_cells(sheet, shared_strings, formats, date_1904, options.show_formulas)
        body = cells_markdown(cells, options.max_rows) if cells else "_The sheet is empty._"
        extras = sheet_extras(sheet, archive, relationship.target)
        sections.append("\n\n".join([heading, body, *extras]))

    names = [
        f"- {node.get('name', '')}: {node.text or ''}"
        for node in workbook.findall("definedNames/definedName")
        if not node.get("name", "").startswith("_xlnm.")
    ]
    if names:
        sections.append("## Defined names\n\n" + "\n".join(names))
    return "\n\n".join(sections) + "\n"


@dataclass(eq=False, repr=False)
class DrawingNode:
    identifier: str
    kind: str
    label: str
    left: float
    top: float
    width: float
    height: float
    raw: dict[str, object]
    parent: Optional[DrawingNode] = None
    children: list[DrawingNode] = field(default_factory=list)

    @property
    def area(self) -> float:
        return self.width * self.height

    @property
    def center(self) -> tuple[float, float]:
        return self.left + self.width / 2, self.top + self.height / 2

    def covers(self, x: float, y: float, margin: float = 0.0) -> bool:
        return (
            self.left - margin <= x <= self.left + self.width + margin
            and self.top - margin <= y <= self.top + self.height + margin
        )


def number_of(value: object) -> float:
    return float(value) if isinstance(value, (int, float)) else 0.0


def text_of(element: dict[str, object]) -> str:
    for key in ("originalText", "text", "rawText"):
        value = element.get(key)
        if isinstance(value, str) and value.strip():
            return value
    return ""


def one_line(text: str) -> str:
    return " ⏎ ".join(line.strip() for line in text.splitlines() if line.strip())


def reading_order(nodes: list[DrawingNode]) -> list[DrawingNode]:
    rows: list[list[DrawingNode]] = []
    for node in sorted(nodes, key=lambda item: (item.top, item.left)):
        if rows and node.top - rows[-1][0].top <= ROW_TOLERANCE:
            rows[-1].append(node)
        else:
            rows.append([node])
    return [node for row in rows for node in sorted(row, key=lambda item: item.left)]


def is_ancestor(candidate: DrawingNode, node: DrawingNode) -> bool:
    current: Optional[DrawingNode] = node.parent
    while current is not None:
        if current is candidate:
            return True
        current = current.parent
    return False


def save_drawing_image(
    node: DrawingNode,
    files: dict[str, object],
    media_directory: Optional[Path],
) -> str:
    entry = files.get(str(node.raw.get("fileId", "")))
    if media_directory is None or not isinstance(entry, dict):
        return "embedded image"
    data_url = entry.get("dataURL")
    if not isinstance(data_url, str) or "," not in data_url:
        return "embedded image"
    header, payload = data_url.split(",", 1)
    matched = re.match(r"data:image/([a-zA-Z0-9.+-]+)", header)
    extension = matched.group(1).split("+")[0] if matched else "bin"
    try:
        content = base64.b64decode(payload)
    except (binascii.Error, ValueError):
        return "embedded image"
    media_directory.mkdir(parents=True, exist_ok=True)
    destination = media_directory / f"{node.identifier[:12]}.{extension}"
    destination.write_bytes(content)
    return str(destination)


def drawing_markdown_text(path: Path, media_directory: Optional[Path], show_geometry: bool) -> str:
    try:
        data = json.loads(path.read_text(encoding="utf-8"))
    except (json.JSONDecodeError, UnicodeDecodeError) as error:
        raise ExtractionError(f"not a JSON Excalidraw scene: {error}") from error
    if not isinstance(data, dict) or not isinstance(data.get("elements"), list):
        raise ExtractionError("the file has no Excalidraw elements")
    files = data.get("files") if isinstance(data.get("files"), dict) else {}
    elements = [item for item in data["elements"] if isinstance(item, dict) and not item.get("isDeleted")]
    by_id = {str(item.get("id")): item for item in elements}

    bound_labels: dict[str, list[str]] = {}
    for item in elements:
        container_id = item.get("containerId")
        if item.get("type") == "text" and isinstance(container_id, str) and container_id in by_id:
            bound_labels.setdefault(container_id, []).append(text_of(item))

    nodes: dict[str, DrawingNode] = {}
    for item in elements:
        identifier = str(item.get("id"))
        kind = str(item.get("type"))
        if kind in SHAPE_KINDS:
            label = " ".join(bound_labels.get(identifier, []))
            if not label and kind in FRAME_KINDS and isinstance(item.get("name"), str):
                label = str(item.get("name"))
        elif kind == "text" and item.get("containerId") not in by_id:
            label = text_of(item)
            if not label:
                continue
        else:
            continue
        x, y = number_of(item.get("x")), number_of(item.get("y"))
        width, height = number_of(item.get("width")), number_of(item.get("height"))
        nodes[identifier] = DrawingNode(
            identifier=identifier,
            kind=kind,
            label=label,
            left=min(x, x + width),
            top=min(y, y + height),
            width=abs(width),
            height=abs(height),
            raw=item,
        )

    containers = [node for node in nodes.values() if node.kind in CONTAINER_KINDS]
    for node in nodes.values():
        center_x, center_y = node.center
        enclosing = [
            candidate
            for candidate in containers
            if candidate is not node and candidate.area > node.area and candidate.covers(center_x, center_y)
        ]
        if enclosing:
            node.parent = min(enclosing, key=lambda candidate: candidate.area)
    for node in nodes.values():
        frame = nodes.get(str(node.raw.get("frameId")))
        if node.parent is None and frame is not None and frame is not node and not is_ancestor(node, frame):
            node.parent = frame
    for node in nodes.values():
        if node.parent is not None:
            node.parent.children.append(node)

    aliases: dict[str, DrawingNode] = {}
    for container in containers:
        if container.label or container.kind in FRAME_KINDS or len(container.children) != 1:
            continue
        only_child = container.children[0]
        if only_child.kind != "text":
            continue
        container.label = only_child.label
        container.children = []
        aliases[only_child.identifier] = container
    for identifier in aliases:
        del nodes[identifier]

    def base_name(node: DrawingNode) -> str:
        label = " ".join(node.label.split())
        if len(label) > 80:
            label = label[:77] + "..."
        return f'"{label}"' if label else f"{node.kind} #{node.identifier[:6]}"

    name_counts: dict[str, int] = {}
    for node in nodes.values():
        name_counts[base_name(node)] = name_counts.get(base_name(node), 0) + 1

    def name_of(node: Optional[DrawingNode]) -> str:
        if node is None:
            return "(unattached)"
        name = base_name(node)
        return f"{name} #{node.identifier[:6]}" if name_counts.get(name, 0) > 1 and node.label else name

    shape_styles = {
        (item.get("strokeColor"), item.get("backgroundColor")) for item in elements if item.get("type") in SHAPE_KINDS
    }
    colors_carry_meaning = len(shape_styles) > 1

    def details(node: DrawingNode) -> str:
        notes: list[str] = []
        if node.kind == "image":
            notes.append(save_drawing_image(node, files, media_directory))
        if colors_carry_meaning and node.kind != "text":
            fill = node.raw.get("backgroundColor")
            stroke = node.raw.get("strokeColor")
            if isinstance(fill, str) and fill != "transparent":
                notes.append(f"fill {fill}")
            if isinstance(stroke, str) and stroke not in DEFAULT_STROKES:
                notes.append(f"stroke {stroke}")
        if node.raw.get("strokeStyle") in ("dashed", "dotted") and node.kind != "text":
            notes.append(str(node.raw.get("strokeStyle")))
        link = node.raw.get("link")
        if isinstance(link, str) and link:
            notes.append(f"link {link}")
        if show_geometry:
            notes.append(f"at {round(node.left)},{round(node.top)} size {round(node.width)}x{round(node.height)}")
        return f" ({'; '.join(notes)})" if notes else ""

    outline: list[str] = []

    def describe(node: DrawingNode, depth: int) -> None:
        indent = "  " * depth
        if node.kind == "text":
            outline.append(f"{indent}- text: {one_line(node.label)}{details(node)}")
        else:
            outline.append(f"{indent}- [{node.kind}] {name_of(node)}{details(node)}")
        for child in reading_order(node.children):
            describe(child, depth + 1)

    for root in reading_order([node for node in nodes.values() if node.parent is None]):
        describe(root, 0)

    def resolve(identifier: object) -> Optional[DrawingNode]:
        if not isinstance(identifier, str):
            return None
        if identifier in nodes:
            return nodes[identifier]
        if identifier in aliases:
            return aliases[identifier]
        owner = by_id.get(identifier, {}).get("containerId")
        return nodes.get(owner) if isinstance(owner, str) else None

    def arrow_end(arrow: dict[str, object], binding_key: str, last_point: bool) -> tuple[Optional[DrawingNode], bool]:
        binding = arrow.get(binding_key)
        bound = resolve(binding.get("elementId")) if isinstance(binding, dict) else None
        if bound is not None:
            return bound, False
        points = arrow.get("points")
        if not isinstance(points, list) or not points:
            return None, False
        point = points[-1] if last_point else points[0]
        if not isinstance(point, list) or len(point) < 2:
            return None, False
        x = number_of(arrow.get("x")) + number_of(point[0])
        y = number_of(arrow.get("y")) + number_of(point[1])
        near = [
            node
            for node in nodes.values()
            if node.kind not in FRAME_KINDS and node.covers(x, y, ATTACH_TOLERANCE)
        ]
        if not near:
            return None, False
        return min(near, key=lambda node: node.area), True

    connections: list[tuple[float, float, str]] = []
    loose_arrows = 0
    for item in elements:
        if item.get("type") != "arrow":
            continue
        source, source_inferred = arrow_end(item, "startBinding", False)
        target, target_inferred = arrow_end(item, "endBinding", True)
        label = one_line(" ".join(bound_labels.get(str(item.get("id")), [])))
        if source is None and target is None and not label:
            loose_arrows += 1
            continue
        start_head, end_head = item.get("startArrowhead"), item.get("endArrowhead")
        symbol = "->"
        if start_head and end_head:
            symbol = "<->"
        elif start_head:
            source, target = target, source
        elif not end_head:
            symbol = "--"
        line = f"- {name_of(source)} {symbol} {name_of(target)}"
        if label:
            line += f": {label}"
        notes = []
        if item.get("strokeStyle") in ("dashed", "dotted"):
            notes.append(str(item.get("strokeStyle")))
        if source_inferred or target_inferred:
            notes.append("an end is not bound, attachment inferred from its position")
        if notes:
            line += f" ({'; '.join(notes)})"
        connections.append((number_of(item.get("y")), number_of(item.get("x")), line))

    shape_count = sum(1 for node in nodes.values() if node.kind != "text")
    text_count = sum(1 for node in nodes.values() if node.kind == "text")
    ignored = sum(1 for item in elements if item.get("type") in IGNORED_DRAWING_KINDS)
    summary = f"Shapes: {shape_count}. Free text blocks: {text_count}. Connections: {len(connections)}."
    if ignored:
        summary += f" Line or freehand elements not listed: {ignored}."
    if loose_arrows:
        summary += f" Arrows that touch no element, not listed: {loose_arrows}."

    sections = [f"# {path.name}", summary]
    if outline:
        sections.append(
            "## Elements\n\nNested by containment, in reading order (top to bottom, left to right).\n\n"
            + "\n".join(outline)
        )
    if connections:
        sections.append("## Connections\n\n" + "\n".join(line for _, _, line in sorted(connections)))
    if not show_geometry:
        sections.append(
            "_Positions are omitted. For a wireframe or a layout, run again with --geometry to print "
            "the position and the size of every element._"
        )
    return "\n\n".join(sections) + "\n"


def open_archive(path: Path) -> zipfile.ZipFile:
    try:
        return zipfile.ZipFile(path)
    except zipfile.BadZipFile as error:
        raise ExtractionError(
            "not an Office Open XML file: it is password-protected, corrupt, or a legacy format saved with a new extension"
        ) from error


def convert(path: Path, options: argparse.Namespace) -> str:
    if not path.is_file():
        raise ExtractionError("file not found")
    suffix = path.suffix.lower()
    media_directory = options.out_dir / f"{path.name}.media" if options.out_dir else None
    if suffix in WORD_EXTENSIONS:
        with open_archive(path) as archive:
            return word_markdown(path, archive, media_directory)
    if suffix in SHEET_EXTENSIONS:
        with open_archive(path) as archive:
            return sheet_markdown(path, archive, SheetOptions(options.max_rows, not options.no_formulas))
    if suffix in DRAWING_EXTENSIONS:
        return drawing_markdown_text(path, media_directory, options.geometry)
    raise ExtractionError(
        f"unsupported type '{suffix}'. Read .md, .txt, .csv, .pdf and image files directly, "
        "and convert legacy .doc and .xls files to .docx and .xlsx first"
    )


def parse_arguments(arguments: list[str]) -> argparse.Namespace:
    parser = argparse.ArgumentParser(
        description="Convert .docx, .xlsx and .excalidraw attachments to Markdown that an LLM can read.",
    )
    parser.add_argument("files", nargs="+", type=Path, metavar="FILE")
    parser.add_argument(
        "--out-dir",
        type=Path,
        help="write one Markdown file per attachment here, with embedded images, instead of printing to standard output",
    )
    parser.add_argument(
        "--max-rows",
        type=int,
        default=400,
        help="rows printed for each sheet, 0 for all (default: 400)",
    )
    parser.add_argument("--no-formulas", action="store_true", help="print cell values without their formulas")
    parser.add_argument(
        "--geometry",
        action="store_true",
        help="print the position and the size of every Excalidraw element, for wireframes and layouts",
    )
    return parser.parse_args(arguments)


def main(arguments: list[str]) -> int:
    options = parse_arguments(arguments)
    if options.out_dir:
        options.out_dir.mkdir(parents=True, exist_ok=True)
    written: set[Path] = set()
    failures = 0
    for path in options.files:
        try:
            markdown = convert(path, options)
        except ExtractionError as error:
            print(f"error: {path}: {error}", file=sys.stderr)
            failures += 1
            continue
        except (zipfile.BadZipFile, ET.ParseError, KeyError, OSError) as error:
            print(f"error: {path}: cannot be read ({error})", file=sys.stderr)
            failures += 1
            continue
        if not options.out_dir:
            print(markdown)
            continue
        destination = options.out_dir / f"{path.name}.md"
        suffix_number = 2
        while destination in written:
            destination = options.out_dir / f"{path.name}.{suffix_number}.md"
            suffix_number += 1
        destination.write_text(markdown, encoding="utf-8")
        written.add(destination)
        print(f"{path} -> {destination} ({markdown.count(chr(10))} lines)")
    return 1 if failures else 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
