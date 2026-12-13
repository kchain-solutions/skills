#!/usr/bin/env python3
from __future__ import annotations

import argparse
import re
import sys
from dataclasses import dataclass, field
from pathlib import Path
from typing import Optional

INTENT_FILE = "intent.md"
SPEC_FILE = "spec.md"
QA_FILE = "qa.md"

STAGES = ("draft", "validated", "reported")
CLASSES = ("Ship", "Show", "Ask")
OBLIGATION_LEVELS = ("MUST NOT", "MUST", "SHOULD NOT", "SHOULD", "MAY")
EARS_KEYWORDS = ("When", "While", "Where", "If")

INTENT_FIELDS = ("Problem", "Outcome", "Out of scope", "Proposed class", "Links")
SPEC_HEADER_KEYS = ("Intent", "Class", "Author", "Reviewer", "Status")
QA_HEADER_KEYS = ("Spec", "Class")
CONTEXT_FIELDS = ("Entry points", "Pattern to follow", "Decisions not visible in the repo")
SPEC_SECTIONS = (
    "Context",
    "Reference data",
    "Requirements",
    "Acceptance cases",
    "Verification",
    "Constraints",
    "Out of scope",
    "Open questions",
    "Validation",
)
OPTIONAL_SPEC_SECTIONS = frozenset({"Reference data"})
QA_SECTIONS = ("Manual checks", "QA report", "Reviewer checklist")
VERIFICATION_COLUMNS = ("Requirement", "Check", "Type", "Command or procedure")
EVIDENCE_COLUMNS = ("Requirement", "Evidence", "Result")
REPORT_FIELDS = (
    "What changed",
    "Start reading from",
    "Deviations from the spec",
    "Not covered",
    "Post-merge verification (Ask only)",
)
POST_MERGE_FIELD = "Post-merge verification (Ask only)"
MANUAL_CHECK_FIELDS = ("Performed by", "When", "Steps", "Expected")
CHECKLIST = (
    "Every requirement has evidence, and the evidence is a command output, not a statement.",
    "The tests would fail on a wrong implementation: break one acceptance case on purpose and confirm that a test fails.",
    "The diff contains nothing outside the scope of the spec.",
    "The design is sound and no more complex than the requirements need.",
    "Every line of non-generated code is understood.",
    "Each deviation from the spec is justified, or the spec is updated.",
)

VALIDATION_UNFILLED = "Validated by <reviewer> on <date>. Class confirmed: <Ship | Show | Ask>."
OUTCOME_UNFILLED = "Outcome: <approve | request changes | escalate to Ask>"
FORM_LINES = frozenset({VALIDATION_UNFILLED, OUTCOME_UNFILLED})
UNASSIGNED = "unassigned"
AFTER_BUILD = "[after build]"
PENDING = "pending"
RESULTS = ("pass", "fail")
NONE = "None"
LONG_DASH = "\N{EM DASH}"
FIELD_BREAK = " \N{MIDDLE DOT} "

# A requirement states its obligation with "shall". A second modal verb leaves open whether the behaviour is required.
OBLIGATION_WORDS = ("should", "may", "might", "could", "must")
# Words that leave the reader to decide what satisfies the requirement.
VAGUE_TERMS = (
    "etc.",
    "and/or",
    "tbd",
    "todo",
    "as appropriate",
    "if possible",
    "as needed",
    "user-friendly",
    "fast",
    "quickly",
    "efficient",
    "robust",
    "appropriate",
    "reasonable",
    "properly",
    "correctly",
)
# The intent has to fit five lines of a pull request description.
INTENT_FIELD_MAX = 240

TITLE = re.compile(r"^# (?P<kind>[^:]+): (?P<title>\S.*)$")
HEADING = re.compile(r"^## (?P<title>\S.*?)\s*$")
BOLD_FIELD = re.compile(r"^- \*\*(?P<name>.+?)\.\*\* ?(?P<value>.*)$")
PLAIN_FIELD = re.compile(r"^- (?P<name>[^:]+):\s*(?P<value>.*)$")
LINK = re.compile(r"\[[^\]]*\]\((?P<target>[^)#\s]+)(?:#[^)\s]*)?\)")
CODE_SPAN = re.compile(r"`[^`]*`")
COMMAND = re.compile(r"`[^`]+`")
PLACEHOLDER = re.compile(r"<[A-Za-z][^<>]*>")
AUTOLINK = re.compile(r"^<(?:https?://|mailto:)")
REQUIREMENT = re.compile(r"^- (?P<id>R\d+)\. (?P<rest>.+)$")
SOURCE_NOTE = re.compile(r"^(?P<text>.*\S) \((?P<source>[^()]+)\)$")
CASE = re.compile(r"^- (?P<id>A\d+) \((?P<refs>[^)]*)\)\. (?P<text>.+)$")
CASE_TEXT = re.compile(r"^Given .+ When .+ Then .+\.$")
CONSTRAINT = re.compile(r"^- (?P<id>C\d+)\. (?P<level>MUST NOT|MUST|SHOULD NOT|SHOULD|MAY) (?P<text>\S.*)$")
OWNER = re.compile(r"\(owner: [^()]+\)$")
VALIDATED = re.compile(
    r"^Validated by (?P<reviewer>[^<>]+?) on (?P<date>\d{4}-\d{2}-\d{2})\. Class confirmed: (?P<klass>Ship|Show|Ask)\.$"
)
MANUAL_HEADING = re.compile(r"^### (?P<id>M\d+) \((?P<refs>[^)]*)\): (?P<title>\S.*)$")
MANUAL_ID = re.compile(r"\bM\d+\b")
TRACE_ID = re.compile(r"^[RC]\d+$")
REQUIREMENT_ID = re.compile(r"^R\d+$")
CHECKBOX = re.compile(r"^- \[(?P<mark>[ xX])\] (?P<text>.+)$")
SEPARATOR_ROW = re.compile(r"^\|?\s*:?-{3,}")
CELL_BREAK = re.compile(r"(?<!\\)\|")
SHALL = re.compile(r"\bshall\b")


@dataclass(frozen=True)
class Finding:
    file: str
    line: int
    severity: str
    message: str


class Findings:
    def __init__(self) -> None:
        self.items: list[Finding] = []

    def error(self, file: str, line: int, message: str) -> None:
        self.items.append(Finding(file, line, "error", message))

    def warning(self, file: str, line: int, message: str) -> None:
        self.items.append(Finding(file, line, "warning", message))

    def count(self, severity: str) -> int:
        return sum(1 for item in self.items if item.severity == severity)


@dataclass(frozen=True)
class Line:
    number: int
    text: str


@dataclass
class Section:
    title: str
    heading: int
    body: list[Line] = field(default_factory=list)

    def content(self) -> list[Line]:
        return [line for line in self.body if line.text.strip()]

    def items(self) -> list[Line]:
        return [line for line in self.body if line.text.startswith("- ")]


@dataclass
class Document:
    name: str
    lines: list[Line]
    fenced: frozenset[int]

    def prose(self) -> list[Line]:
        return [line for line in self.lines if line.number not in self.fenced]


@dataclass(frozen=True)
class Requirement:
    id: str
    text: str
    source: str
    line: int


@dataclass(frozen=True)
class Constraint:
    id: str
    level: str
    text: str
    line: int


@dataclass(frozen=True)
class VerificationRow:
    ids: tuple[str, ...]
    kind: str
    how: str
    line: int


@dataclass
class Spec:
    klass: Optional[str] = None
    status: Optional[str] = None
    reviewer: Optional[str] = None
    requirements: dict[str, Requirement] = field(default_factory=dict)
    constraints: dict[str, Constraint] = field(default_factory=dict)
    cases: int = 0
    rows: list[VerificationRow] = field(default_factory=list)
    open_questions: int = 0

    def traced_ids(self) -> list[str]:
        ordered: list[str] = []
        for row in self.rows:
            for identifier in row.ids:
                if identifier not in ordered:
                    ordered.append(identifier)
        return ordered

    def kinds_of(self, identifier: str) -> set[str]:
        return {row.kind for row in self.rows if identifier in row.ids}

    def manual_ids(self) -> set[str]:
        found: set[str] = set()
        for row in self.rows:
            if row.kind == "manual":
                found.update(MANUAL_ID.findall(row.how))
        return found


def load(folder: Path, name: str, findings: Findings) -> Optional[Document]:
    path = folder / name
    if not path.is_file():
        findings.error(name, 0, "the file is missing")
        return None
    try:
        raw = path.read_text(encoding="utf-8")
    except (OSError, UnicodeDecodeError) as failure:
        findings.error(name, 0, f"the file cannot be read as UTF-8 text: {failure}")
        return None
    lines = [Line(number, text.rstrip("\r")) for number, text in enumerate(raw.split("\n"), start=1)]
    fenced: set[int] = set()
    inside = False
    for line in lines:
        if line.text.lstrip().startswith("```"):
            fenced.add(line.number)
            inside = not inside
        elif inside:
            fenced.add(line.number)
    return Document(name, lines, frozenset(fenced))


def without_code(text: str) -> str:
    return CODE_SPAN.sub("", text)


def check_prose(document: Document, findings: Findings) -> None:
    for line in document.prose():
        if line.text.strip() in FORM_LINES:
            continue
        visible = without_code(line.text)
        for match in PLACEHOLDER.finditer(visible):
            if AUTOLINK.match(match.group(0)):
                continue
            findings.error(document.name, line.number, f"a template placeholder was left in place: {match.group(0)}")
        if LONG_DASH in visible:
            findings.warning(document.name, line.number, "a long dash is used as punctuation: use a period, a comma or a colon")


def check_title(document: Document, kind: str, findings: Findings) -> None:
    first = document.lines[0].text if document.lines else ""
    match = TITLE.match(first)
    if not match or match.group("kind") != kind:
        findings.error(document.name, 1, f"the first line must be '# {kind}: <title>'")


def split_sections(document: Document) -> tuple[list[Line], list[Section]]:
    preamble: list[Line] = []
    sections: list[Section] = []
    for line in document.lines[1:]:
        match = None if line.number in document.fenced else HEADING.match(line.text)
        if match:
            sections.append(Section(match.group("title"), line.number))
        elif sections:
            sections[-1].body.append(line)
        else:
            preamble.append(line)
    return preamble, sections


def check_header(document: Document, preamble: list[Line], keys: tuple[str, ...], findings: Findings) -> dict[str, str]:
    shape = FIELD_BREAK.join(f"{key}: ..." for key in keys)
    content = [line for line in preamble if line.text.strip()]
    if not content:
        findings.error(document.name, 2, f"the header line is missing: {shape}")
        return {}
    header = content[0]
    values: dict[str, str] = {}
    for part in header.text.split(FIELD_BREAK):
        key, separator, value = part.partition(": ")
        if separator:
            values[key.strip()] = value.strip()
    if tuple(values) != keys:
        findings.error(document.name, header.number, f"the header line must hold these fields in this order: {shape}")
    for key in keys:
        if key in values and not values[key]:
            findings.error(document.name, header.number, f"the header field '{key}' is empty")
    for extra in content[1:]:
        findings.warning(document.name, extra.number, "text between the header line and the first section is not part of the template")
    return values


def check_link(document: Document, line: int, value: str, target: str, folder: Path, label: str, findings: Findings) -> None:
    match = LINK.search(value)
    if not match or match.group("target") != target:
        findings.error(document.name, line, f"'{label}' must be a relative link to {target}")
    elif not (folder / target).is_file():
        findings.error(document.name, line, f"'{label}' links to {target}, which is missing")


def check_class(document: Document, line: int, value: Optional[str], findings: Findings) -> Optional[str]:
    if value is None:
        return None
    if value not in CLASSES:
        findings.error(document.name, line, f"the class must be one of {', '.join(CLASSES)}, found '{value}'")
        return None
    return value


def check_order(
    document: Document,
    sections: list[Section],
    expected: tuple[str, ...],
    optional: frozenset[str],
    findings: Findings,
) -> dict[str, Section]:
    found: dict[str, Section] = {}
    for section in sections:
        if section.title not in expected:
            findings.warning(document.name, section.heading, f"the section '{section.title}' is not part of the template")
        elif section.title in found:
            findings.error(document.name, section.heading, f"the section '{section.title}' appears twice")
        else:
            found[section.title] = section
    for title in expected:
        if title not in found and title not in optional:
            findings.error(document.name, 1, f"the section '{title}' is missing")
    positions = [expected.index(title) for title in found]
    if positions != sorted(positions):
        present = ", ".join(title for title in expected if title in found)
        findings.error(document.name, 1, f"the sections must follow the order of the template: {present}")
    return found


def split_row(text: str) -> list[str]:
    inner = text.strip()
    if inner.startswith("|"):
        inner = inner[1:]
    if inner.endswith("|") and not inner.endswith("\\|"):
        inner = inner[:-1]
    return [cell.strip().replace("\\|", "|") for cell in CELL_BREAK.split(inner)]


def table_rows(document: Document, section: Section, columns: tuple[str, ...], findings: Findings) -> list[tuple[int, list[str]]]:
    rows = [line for line in section.body if line.text.lstrip().startswith("|")]
    shape = "| " + " | ".join(columns) + " |"
    if not rows:
        findings.error(document.name, section.heading, f"the section '{section.title}' needs the table {shape}")
        return []
    if tuple(split_row(rows[0].text)) != columns:
        findings.error(document.name, rows[0].number, f"the table header must be {shape}")
        return []
    if len(rows) < 2 or not SEPARATOR_ROW.match(rows[1].text.strip()):
        findings.error(document.name, rows[0].number, "the table header must be followed by a separator row")
        return []
    data: list[tuple[int, list[str]]] = []
    for row in rows[2:]:
        cells = split_row(row.text)
        if len(cells) != len(columns):
            findings.error(document.name, row.number, f"the row has {len(cells)} cells, the table has {len(columns)} columns")
            continue
        data.append((row.number, cells))
    return data


def is_none(section: Section) -> bool:
    return any(line.text.strip().startswith(NONE) for line in section.content())


def continues(section: Section, item: Line) -> bool:
    following = [line for line in section.body if line.number == item.number + 1]
    return bool(following) and following[0].text[:1] in (" ", "\t") and bool(following[0].text.strip())


def ears_problems(text: str) -> list[str]:
    problems: list[str] = []
    occurrences = len(SHALL.findall(text))
    if occurrences == 0:
        return ["it has no 'shall': an EARS requirement reads '<clause>, the <system> shall <response>.'"]
    if occurrences > 1:
        problems.append("it has more than one 'shall': write one behaviour for each requirement")
    if not text.endswith("."):
        problems.append("the sentence must end with a period")
    opening = text.split(" ", 1)[0]
    before_shall = SHALL.split(text, maxsplit=1)[0]
    if opening == "If":
        if ", then " not in before_shall:
            problems.append("an 'If' requirement reads 'If <unwanted condition>, then the <system> shall <response>.'")
    elif opening in EARS_KEYWORDS:
        if "," not in before_shall:
            problems.append(f"the '{opening}' clause must end with a comma before the system that shall respond")
    elif opening.lower() in {keyword.lower() for keyword in EARS_KEYWORDS}:
        problems.append(f"write the EARS keyword with a capital letter: '{opening.capitalize()}'")
    elif "," in before_shall:
        problems.append("it opens with a clause that is not an EARS keyword: use When, While, Where or If/then")
    return problems


def weak_words(text: str) -> list[str]:
    lowered = without_code(text).lower()
    found = [word for word in OBLIGATION_WORDS if re.search(rf"\b{word}\b", lowered)]
    for term in VAGUE_TERMS:
        pattern = re.escape(term)
        if term[0].isalnum():
            pattern = r"\b" + pattern
        if term[-1].isalnum():
            pattern = pattern + r"\b"
        if re.search(pattern, lowered):
            found.append(term)
    return found


def check_context(document: Document, section: Section, findings: Findings) -> None:
    names: list[str] = []
    for item in section.items():
        match = PLAIN_FIELD.match(item.text)
        if not match or match.group("name") not in CONTEXT_FIELDS:
            findings.error(document.name, item.number, f"a Context line starts with one of: {', '.join(CONTEXT_FIELDS)}")
            continue
        names.append(match.group("name"))
        if not match.group("value") and not continues(section, item):
            findings.error(document.name, item.number, f"'{match.group('name')}' is empty: write the value, or 'None.'")
    if tuple(names) != CONTEXT_FIELDS:
        findings.error(document.name, section.heading, f"Context holds these lines in this order: {', '.join(CONTEXT_FIELDS)}")


def check_requirements(document: Document, section: Section, spec: Spec, findings: Findings) -> None:
    for item in section.items():
        match = REQUIREMENT.match(item.text)
        if not match:
            findings.error(document.name, item.number, "a requirement reads '- R<n>. <EARS sentence>. (<source>)'")
            continue
        identifier = match.group("id")
        if identifier in spec.requirements:
            findings.error(document.name, item.number, f"{identifier} is used twice: an ID names one requirement and is never reused")
            continue
        noted = SOURCE_NOTE.match(match.group("rest"))
        text = noted.group("text") if noted else match.group("rest")
        if not noted:
            findings.error(document.name, item.number, f"{identifier} has no source note: end the line with '(<where the requirement comes from>)'")
        spec.requirements[identifier] = Requirement(identifier, text, noted.group("source") if noted else "", item.number)
        for problem in ears_problems(text):
            findings.error(document.name, item.number, f"{identifier} is not in EARS syntax: {problem}")
        weak = weak_words(text)
        if weak:
            findings.warning(document.name, item.number, f"{identifier} uses wording that leaves room for interpretation: {', '.join(weak)}")
        if continues(section, item):
            findings.error(document.name, item.number, f"{identifier} continues on a second line: one behaviour, one line")
    if not spec.requirements:
        findings.error(document.name, section.heading, "the spec has no requirement")


def check_cases(document: Document, section: Section, spec: Spec, findings: Findings) -> None:
    seen: set[str] = set()
    covered: set[str] = set()
    for item in section.items():
        match = CASE.match(item.text)
        if not match:
            findings.error(document.name, item.number, "an acceptance case reads '- A<n> (R<n>). Given <context>, When <action>, Then <observable outcome>.'")
            continue
        identifier = match.group("id")
        if identifier in seen:
            findings.error(document.name, item.number, f"{identifier} is used twice")
        seen.add(identifier)
        references = [reference.strip() for reference in match.group("refs").split(",")]
        for reference in references:
            if not REQUIREMENT_ID.match(reference):
                findings.error(document.name, item.number, f"{identifier} must name the requirements it proves, as in '(R1)' or '(R1, R2)'")
            elif reference not in spec.requirements:
                findings.error(document.name, item.number, f"{identifier} refers to {reference}, which is not a requirement of the spec")
            else:
                covered.add(reference)
        if not CASE_TEXT.match(match.group("text")):
            findings.error(document.name, item.number, f"{identifier} must read 'Given <context>, When <action>, Then <observable outcome>.'")
    spec.cases = len(seen)
    for requirement in spec.requirements.values():
        if requirement.id not in covered:
            findings.error(document.name, requirement.line, f"{requirement.id} has no acceptance case")


def check_constraints(document: Document, section: Section, spec: Spec, findings: Findings) -> None:
    items = section.items()
    for item in items:
        match = CONSTRAINT.match(item.text)
        if not match:
            findings.error(document.name, item.number, f"a constraint reads '- C<n>. <{' | '.join(OBLIGATION_LEVELS)}> <text>'")
            continue
        if match.group("id") in spec.constraints:
            findings.error(document.name, item.number, f"{match.group('id')} is used twice")
            continue
        spec.constraints[match.group("id")] = Constraint(match.group("id"), match.group("level"), match.group("text"), item.number)
    if not items and not is_none(section):
        findings.error(document.name, section.heading, "Constraints is empty: list the constraints, or write 'None.'")


def check_verification(document: Document, section: Section, spec: Spec, findings: Findings) -> None:
    known = set(spec.requirements) | set(spec.constraints)
    for number, cells in table_rows(document, section, VERIFICATION_COLUMNS, findings):
        identifiers = tuple(cell.strip() for cell in cells[0].split(","))
        valid = True
        for identifier in identifiers:
            if not TRACE_ID.match(identifier):
                findings.error(document.name, number, f"the first cell names requirement or constraint IDs, found '{identifier}'")
                valid = False
            elif identifier not in known:
                findings.error(document.name, number, f"{identifier} is not a requirement or a constraint of the spec")
                valid = False
        check, kind, how = cells[1], cells[2], cells[3]
        if not check:
            findings.error(document.name, number, "the Check cell is empty")
        if kind not in ("automatic", "manual"):
            findings.error(document.name, number, f"Type is 'automatic' or 'manual', found '{kind}'")
            continue
        if kind == "automatic" and not COMMAND.search(how):
            findings.error(document.name, number, "an automatic check names its command in backticks")
        if kind == "manual" and not MANUAL_ID.search(how):
            findings.error(document.name, number, f"a manual check names its procedure in {QA_FILE}, as in 'M1'")
        if valid:
            spec.rows.append(VerificationRow(identifiers, kind, how, number))
    traced = set(spec.traced_ids())
    for requirement in spec.requirements.values():
        if requirement.id not in traced:
            findings.error(document.name, requirement.line, f"{requirement.id} has no row in the Verification table")


def check_open_questions(document: Document, section: Section, spec: Spec, stage: str, findings: Findings) -> None:
    items = section.items()
    spec.open_questions = len(items)
    for item in items:
        if not OWNER.search(item.text.rstrip()):
            findings.error(document.name, item.number, "an open question ends with '(owner: <name>)'")
        if stage != "draft":
            findings.error(document.name, item.number, "an open question is left: the spec cannot be validated until the section is empty")
    if not items and not is_none(section):
        findings.error(document.name, section.heading, "Open questions is empty: list the questions, or write 'None.'")


def check_validation(document: Document, section: Section, spec: Spec, stage: str, findings: Findings) -> None:
    content = section.content()
    if len(content) != 1:
        findings.error(document.name, section.heading, "Validation holds one line")
        return
    line = content[0]
    text = line.text.strip()
    if stage == "draft":
        if text != VALIDATION_UNFILLED:
            findings.error(document.name, line.number, f"a draft leaves the Validation line as the template has it: {VALIDATION_UNFILLED}")
        return
    match = VALIDATED.match(text)
    if not match:
        findings.error(document.name, line.number, "the spec is not validated: a person fills 'Validated by <reviewer> on <YYYY-MM-DD>. Class confirmed: <class>.'")
        return
    if spec.klass and match.group("klass") != spec.klass:
        findings.error(document.name, line.number, f"the class confirmed is {match.group('klass')}, the header says {spec.klass}")
    if spec.reviewer and match.group("reviewer").strip() != spec.reviewer:
        findings.warning(document.name, line.number, f"validated by {match.group('reviewer').strip()}, the header names {spec.reviewer} as reviewer")


def check_spec(folder: Path, stage: str, findings: Findings) -> Optional[Spec]:
    document = load(folder, SPEC_FILE, findings)
    if document is None:
        return None
    spec = Spec()
    check_prose(document, findings)
    check_title(document, "Spec", findings)
    preamble, sections = split_sections(document)
    header = check_header(document, preamble, SPEC_HEADER_KEYS, findings)
    header_line = next((line.number for line in preamble if line.text.strip()), 2)
    if "Intent" in header:
        check_link(document, header_line, header["Intent"], INTENT_FILE, folder, "Intent", findings)
    spec.klass = check_class(document, header_line, header.get("Class"), findings)
    spec.status = header.get("Status")
    spec.reviewer = header.get("Reviewer")
    expected_status = "draft" if stage == "draft" else "validated"
    if spec.status is not None and spec.status != expected_status:
        reason = "the skill writes drafts, and only a person validates" if stage == "draft" else "a person has to validate the spec before the build"
        findings.error(document.name, header_line, f"Status is '{spec.status}', expected '{expected_status}': {reason}")
    if stage != "draft" and spec.reviewer == UNASSIGNED:
        findings.error(document.name, header_line, "a validated spec names its reviewer")
    found = check_order(document, sections, SPEC_SECTIONS, OPTIONAL_SPEC_SECTIONS, findings)
    if "Context" in found:
        check_context(document, found["Context"], findings)
    if "Requirements" in found:
        check_requirements(document, found["Requirements"], spec, findings)
    if "Acceptance cases" in found:
        check_cases(document, found["Acceptance cases"], spec, findings)
    if "Constraints" in found:
        check_constraints(document, found["Constraints"], spec, findings)
    if "Verification" in found:
        check_verification(document, found["Verification"], spec, findings)
    if "Out of scope" in found and not found["Out of scope"].items() and not is_none(found["Out of scope"]):
        findings.error(document.name, found["Out of scope"].heading, "Out of scope is empty: list what the build must leave untouched, or write 'None.'")
    if "Open questions" in found:
        check_open_questions(document, found["Open questions"], spec, stage, findings)
    if "Validation" in found:
        check_validation(document, found["Validation"], spec, stage, findings)
    return spec


def check_intent(folder: Path, findings: Findings) -> Optional[str]:
    document = load(folder, INTENT_FILE, findings)
    if document is None:
        return None
    check_prose(document, findings)
    check_title(document, "Intent", findings)
    names: list[str] = []
    proposed: Optional[str] = None
    for line in document.lines[1:]:
        if not line.text.strip():
            continue
        match = BOLD_FIELD.match(line.text)
        if not match or match.group("name") not in INTENT_FIELDS:
            findings.error(document.name, line.number, f"the intent holds five lines and nothing else: {', '.join(INTENT_FIELDS)}")
            continue
        name, value = match.group("name"), match.group("value").strip()
        names.append(name)
        if not value:
            findings.error(document.name, line.number, f"'{name}' is empty")
        elif len(value) > INTENT_FIELD_MAX:
            findings.warning(document.name, line.number, f"'{name}' is {len(value)} characters long: the intent has to fit five lines")
        if name == "Proposed class":
            klass, separator, criterion = value.partition(":")
            if klass not in CLASSES or not separator or not criterion.strip():
                findings.error(document.name, line.number, f"'Proposed class' reads '<{' | '.join(CLASSES)}>: <the criterion that applies>'")
            else:
                proposed = klass
    if tuple(names) != INTENT_FIELDS:
        findings.error(document.name, 1, f"the intent holds these lines in this order: {', '.join(INTENT_FIELDS)}")
    return proposed


def check_manual_checks(document: Document, section: Section, spec: Optional[Spec], findings: Findings) -> int:
    defined: dict[str, int] = {}
    current: Optional[tuple[str, int, set[str]]] = None

    def close(block: Optional[tuple[str, int, set[str]]]) -> None:
        if block is None:
            return
        identifier, line, fields = block
        for name in MANUAL_CHECK_FIELDS:
            if name not in fields:
                findings.error(document.name, line, f"{identifier} lacks the line '- {name}:'")

    for line in section.body:
        if line.number in document.fenced:
            continue
        if line.text.startswith("### "):
            close(current)
            current = None
            match = MANUAL_HEADING.match(line.text)
            if not match:
                findings.error(document.name, line.number, "a manual check is headed '### M<n> (R<n>): <what a person verifies>'")
                continue
            identifier = match.group("id")
            if identifier in defined:
                findings.error(document.name, line.number, f"{identifier} is used twice")
            defined[identifier] = line.number
            current = (identifier, line.number, set())
            for reference in (reference.strip() for reference in match.group("refs").split(",")):
                if not TRACE_ID.match(reference):
                    findings.error(document.name, line.number, f"{identifier} must name the requirements it verifies, as in '(R4)'")
                elif spec is not None and reference not in spec.requirements and reference not in spec.constraints:
                    findings.error(document.name, line.number, f"{identifier} refers to {reference}, which is not in the spec")
        elif current is not None:
            match = PLAIN_FIELD.match(line.text)
            if match:
                current[2].add(match.group("name"))
    close(current)
    if not defined and not is_none(section):
        findings.error(document.name, section.heading, "Manual checks is empty: write the procedures, or 'None: every requirement has an automatic check.'")
    if spec is not None:
        referenced = spec.manual_ids()
        for identifier in sorted(referenced - set(defined)):
            findings.error(document.name, section.heading, f"the spec's Verification table names {identifier}, which has no procedure here")
        for identifier in sorted(set(defined) - referenced):
            findings.error(document.name, defined[identifier], f"{identifier} is not named by any manual row of the spec's Verification table")
    return len(defined)


def check_report(document: Document, section: Section, spec: Optional[Spec], stage: str, findings: Findings) -> None:
    names: list[str] = []
    for item in section.items():
        match = BOLD_FIELD.match(item.text)
        if not match or match.group("name") not in REPORT_FIELDS:
            findings.error(document.name, item.number, f"a QA report line starts with one of: {', '.join(REPORT_FIELDS)}")
            continue
        name, value = match.group("name"), match.group("value").strip()
        names.append(name)
        marked = value.startswith(AFTER_BUILD)
        if stage != "reported" and not marked:
            findings.error(document.name, item.number, f"'{name}' is filled after the build: before it, the line starts with {AFTER_BUILD}")
        if stage == "reported" and name != POST_MERGE_FIELD and (AFTER_BUILD in value or not value):
            findings.error(document.name, item.number, f"'{name}' is still to fill from the final diff")
    if tuple(names) != REPORT_FIELDS:
        findings.error(document.name, section.heading, f"the QA report holds these lines in this order: {', '.join(REPORT_FIELDS)}")
    seen: set[str] = set()
    for number, cells in table_rows(document, section, EVIDENCE_COLUMNS, findings):
        identifier, evidence, result = cells
        if not TRACE_ID.match(identifier):
            findings.error(document.name, number, f"the first cell is one requirement or constraint ID, found '{identifier}'")
            continue
        if identifier in seen:
            findings.error(document.name, number, f"{identifier} has two evidence rows")
        seen.add(identifier)
        waiting = evidence.startswith(AFTER_BUILD) and result == PENDING
        filled = AFTER_BUILD not in evidence and bool(evidence) and result in RESULTS
        if stage != "reported":
            if not waiting:
                findings.error(document.name, number, f"before the build the evidence of {identifier} starts with {AFTER_BUILD} and its result is '{PENDING}'")
        elif spec is not None and "automatic" in spec.kinds_of(identifier):
            if not filled:
                findings.error(document.name, number, f"{identifier} has an automatic check: report the command run with its output, and '{RESULTS[0]}' or '{RESULTS[1]}'")
        elif not waiting and not filled:
            findings.error(document.name, number, f"{identifier}: either leave the row as planned, or fill both the evidence and the result")
    if spec is not None:
        traced = spec.traced_ids()
        for identifier in traced:
            if identifier not in seen:
                findings.error(document.name, section.heading, f"{identifier} has a row in the spec's Verification table and no evidence row here")
        for identifier in sorted(seen - set(traced)):
            findings.error(document.name, section.heading, f"{identifier} has an evidence row and no row in the spec's Verification table")


def check_checklist(document: Document, section: Section, stage: str, findings: Findings) -> None:
    boxes: list[tuple[Line, str, str]] = []
    for item in section.items():
        match = CHECKBOX.match(item.text)
        if match:
            boxes.append((item, match.group("mark"), match.group("text").strip()))
    if tuple(text for _, _, text in boxes) != CHECKLIST:
        findings.error(document.name, section.heading, "the reviewer checklist holds the six items of the template, word for word and in order")
    if stage == "draft":
        for item, mark, _ in boxes:
            if mark != " ":
                findings.error(document.name, item.number, "the reviewer ticks the checklist, not the draft")
    outcome = [line for line in section.content() if line.text.startswith("Outcome:")]
    if len(outcome) != 1:
        findings.error(document.name, section.heading, f"the checklist ends with the line '{OUTCOME_UNFILLED}'")
    elif stage == "draft" and outcome[0].text.strip() != OUTCOME_UNFILLED:
        findings.error(document.name, outcome[0].number, "the reviewer writes the outcome, not the draft")


def check_qa(folder: Path, spec: Optional[Spec], stage: str, findings: Findings) -> tuple[Optional[str], int]:
    document = load(folder, QA_FILE, findings)
    if document is None:
        return None, 0
    check_prose(document, findings)
    check_title(document, "QA guide", findings)
    preamble, sections = split_sections(document)
    header = check_header(document, preamble, QA_HEADER_KEYS, findings)
    header_line = next((line.number for line in preamble if line.text.strip()), 2)
    if "Spec" in header:
        check_link(document, header_line, header["Spec"], SPEC_FILE, folder, "Spec", findings)
    klass = check_class(document, header_line, header.get("Class"), findings)
    found = check_order(document, sections, QA_SECTIONS, frozenset(), findings)
    manual = 0
    if "Manual checks" in found:
        manual = check_manual_checks(document, found["Manual checks"], spec, findings)
    if "QA report" in found:
        check_report(document, found["QA report"], spec, stage, findings)
    if "Reviewer checklist" in found:
        check_checklist(document, found["Reviewer checklist"], stage, findings)
    return klass, manual


def check_folder(folder: Path, stage: str) -> tuple[Findings, Optional[Spec], int]:
    findings = Findings()
    proposed = check_intent(folder, findings)
    spec = check_spec(folder, stage, findings)
    qa_class, manual = check_qa(folder, spec, stage, findings)
    if spec is not None and spec.klass:
        if stage == "draft" and proposed and proposed != spec.klass:
            findings.error(SPEC_FILE, 3, f"the spec says class {spec.klass}, the intent proposes {proposed}")
        if qa_class and qa_class != spec.klass:
            findings.error(QA_FILE, 3, f"the QA guide says class {qa_class}, the spec says {spec.klass}")
    return findings, spec, manual


def cell(text: str) -> str:
    return text.replace("|", "\\|")


def brief_table(spec: Spec) -> str:
    rows = ["| ID | Requirement | Source |", "| --- | --- | --- |"]
    for requirement in spec.requirements.values():
        origin = f"{SPEC_FILE} {requirement.id}"
        if requirement.source:
            origin = f"{origin}, from {requirement.source}"
        rows.append(f"| {requirement.id} | {cell(requirement.text)} | {cell(origin)} |")
    for constraint in spec.constraints.values():
        rows.append(f"| {constraint.id} | {cell(constraint.level + ' ' + constraint.text)} | {SPEC_FILE} {constraint.id} |")
    return "\n".join(rows)


def parse_arguments(arguments: list[str]) -> argparse.Namespace:
    parser = argparse.ArgumentParser(
        prog="check_documents.py",
        description=(
            "Check the intent, the spec and the QA guide of one change against the rules that can be verified "
            "mechanically: structure, IDs, EARS syntax, one acceptance case and one check for each requirement, "
            "and what each stage allows."
        ),
        epilog=(
            "Stages. draft: the documents as plan-feature writes them, never validated. "
            "validated: a person validated the spec and no open question is left, so the build can start. "
            "reported: the QA report was filled from the final diff. "
            "Exit status: 0 no error, 1 at least one error, 2 wrong usage."
        ),
    )
    parser.add_argument("folder", type=Path, metavar="FOLDER", help=f"the folder that holds {INTENT_FILE}, {SPEC_FILE} and {QA_FILE}")
    parser.add_argument("--stage", choices=STAGES, default="draft", help="what the documents are checked for (default: draft)")
    parser.add_argument(
        "--brief-table",
        action="store_true",
        help="print the requirements and the constraints as the Requirements table of a develop-feature brief, with the same IDs",
    )
    return parser.parse_args(arguments)


def main(arguments: list[str]) -> int:
    options = parse_arguments(arguments)
    if not options.folder.is_dir():
        print(f"not a folder: {options.folder}", file=sys.stderr)
        return 2
    findings, spec, manual = check_folder(options.folder, options.stage)
    errors = findings.count("error")
    report = sys.stderr if options.brief_table else sys.stdout
    for item in sorted(findings.items, key=lambda entry: (entry.file, entry.line)):
        print(f"{item.file}:{item.line}: {item.severity}: {item.message}", file=report)
    if spec is not None:
        print(
            f"Checked {options.folder} at stage '{options.stage}': class {spec.klass or 'unknown'}, "
            f"requirements {len(spec.requirements)}, acceptance cases {spec.cases}, constraints {len(spec.constraints)}, "
            f"manual checks {manual}, open questions {spec.open_questions}.",
            file=report,
        )
    print(f"Result: {errors} errors, {findings.count('warning')} warnings.", file=report)
    if options.brief_table and spec is not None and errors == 0:
        print(brief_table(spec))
    return 1 if errors else 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
