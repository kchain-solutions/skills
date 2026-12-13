#!/usr/bin/env python3
from __future__ import annotations

import contextlib
import importlib.util
import io
import shutil
import sys
import tempfile
import unittest
from pathlib import Path

SKILL = Path(__file__).resolve().parent.parent
EXAMPLE = SKILL / "references" / "example"
SCRIPT = SKILL / "scripts" / "check_documents.py"

specification = importlib.util.spec_from_file_location("check_documents", SCRIPT)
assert specification is not None and specification.loader is not None
check = importlib.util.module_from_spec(specification)
sys.modules["check_documents"] = check
specification.loader.exec_module(check)

INTENT, SPEC, QA = check.INTENT_FILE, check.SPEC_FILE, check.QA_FILE
VALIDATED_LINE = "Validated by Luca Bianchi on 2026-12-13. Class confirmed: Ask."
OPEN_QUESTION = (
    "- Does a message without a provider message ID stop the import, or is it imported without the duplicate check? "
    "Proposed: stop the import and log the message. (owner: Luca Bianchi)"
)
R1_ROW = "| R1 | A1 as an automated test with two workers started together | automatic | `make test-integration` |"
R4_ROW = (
    "| R4 | The operator sees one import after a repeated delivery | manual | "
    "[M1](qa.md#m1-r4-one-import-in-the-operator-console), performed by QA after the merge |"
)
PLANNED = "[after build] Output of `make test-integration`, or the link to the CI job | pending |"
REPORTED = "`make test-integration`: 214 passed, 0 failed | pass |"


class Documents:
    def __init__(self, folder: Path) -> None:
        self.folder = folder
        for name in (INTENT, SPEC, QA):
            shutil.copy(EXAMPLE / name, folder / name)

    def read(self, name: str) -> str:
        return (self.folder / name).read_text(encoding="utf-8")

    def write(self, name: str, text: str) -> None:
        (self.folder / name).write_text(text, encoding="utf-8")

    def replace(self, name: str, old: str, new: str, count: int = 1) -> None:
        text = self.read(name)
        if old not in text:
            raise AssertionError(f"the fixture {name} no longer holds: {old}")
        self.write(name, text.replace(old, new, count))

    def drop_line(self, name: str, start: str) -> None:
        lines = self.read(name).split("\n")
        kept = [line for line in lines if not line.startswith(start)]
        if len(kept) == len(lines):
            raise AssertionError(f"the fixture {name} has no line starting with: {start}")
        self.write(name, "\n".join(kept))

    def validate(self) -> None:
        self.replace(SPEC, "Status: draft", "Status: validated")
        self.replace(SPEC, OPEN_QUESTION, "None.")
        self.replace(SPEC, check.VALIDATION_UNFILLED, VALIDATED_LINE)

    def report(self) -> None:
        self.validate()
        self.replace(QA, "[after build] Summary based on the final diff.", "The worker claims the message before it creates the document.")
        self.replace(QA, "[after build] The file to read first, then the next ones.", "`workers/import_worker.py`, then `storage/documents.py`.")
        self.replace(QA, "[after build] None, or each deviation with its reason.", "None.")
        self.replace(QA, "[after build] Requirements without evidence, if any.", "R4, verified after the merge.")
        self.replace(QA, PLANNED, REPORTED, count=3)

    def messages(self, severity: str, stage: str = "draft") -> list[str]:
        findings, _, _ = check.check_folder(self.folder, stage)
        return [f"{item.file}:{item.line}: {item.message}" for item in findings.items if item.severity == severity]

    def errors(self, stage: str = "draft") -> list[str]:
        return self.messages("error", stage)

    def warnings(self, stage: str = "draft") -> list[str]:
        return self.messages("warning", stage)


class DocumentsCase(unittest.TestCase):
    def setUp(self) -> None:
        self.temporary = tempfile.TemporaryDirectory()
        self.addCleanup(self.temporary.cleanup)
        self.documents = Documents(Path(self.temporary.name))

    def assert_error(self, fragment: str, stage: str = "draft") -> None:
        errors = self.documents.errors(stage)
        self.assertTrue(any(fragment in error for error in errors), f"no error holds '{fragment}' among: {errors}")

    def assert_clean(self, stage: str = "draft") -> None:
        self.assertEqual(self.documents.errors(stage), [])
        self.assertEqual(self.documents.warnings(stage), [])


class ExampleTest(DocumentsCase):
    def test_the_bundled_example_is_a_clean_draft(self) -> None:
        self.assert_clean()

    def test_the_bundled_example_is_not_validated(self) -> None:
        self.assert_error("Status is 'draft', expected 'validated'", "validated")
        self.assert_error("an open question is left", "validated")
        self.assert_error("the spec is not validated", "validated")


class RequirementsTest(DocumentsCase):
    def test_requirement_without_acceptance_case(self) -> None:
        self.documents.drop_line(SPEC, "- A3 (R3).")
        self.assert_error("R3 has no acceptance case")

    def test_requirement_id_used_twice(self) -> None:
        self.documents.replace(SPEC, "- R2. If", "- R1. If")
        self.assert_error("R1 is used twice")

    def test_opening_clause_that_is_not_an_ears_keyword(self) -> None:
        self.documents.replace(SPEC, "- R1. When two workers", "- R1. After two workers")
        self.assert_error("R1 is not in EARS syntax: it opens with a clause that is not an EARS keyword")

    def test_requirement_without_shall(self) -> None:
        self.documents.replace(SPEC, "the import worker shall create exactly one document", "the import worker creates exactly one document")
        self.assert_error("R1 is not in EARS syntax: it has no 'shall'")

    def test_two_behaviours_in_one_requirement(self) -> None:
        self.documents.replace(SPEC, "shall create exactly one document.", "shall create exactly one document and shall log the duplicate.")
        self.assert_error("R1 is not in EARS syntax: it has more than one 'shall'")

    def test_if_without_then(self) -> None:
        self.documents.replace(SPEC, "is created, then the import worker", "is created, the import worker")
        self.assert_error("R2 is not in EARS syntax: an 'If' requirement reads")

    def test_keyword_clause_without_comma(self) -> None:
        self.documents.replace(SPEC, "at the same time, the import worker shall", "at the same time the import worker shall")
        self.assert_error("R1 is not in EARS syntax: the 'When' clause must end with a comma")

    def test_keyword_in_lower_case(self) -> None:
        self.documents.replace(SPEC, "- R1. When two workers", "- R1. when two workers")
        self.assert_error("write the EARS keyword with a capital letter: 'When'")

    def test_ubiquitous_requirement_is_accepted(self) -> None:
        self.documents.replace(
            SPEC,
            "- R4. While an import is marked complete, the operator console shall list one import for its email.",
            "- R4. The operator console shall list one import for each imported email.",
        )
        self.assert_clean()

    def test_state_and_event_combined_are_accepted(self) -> None:
        self.documents.replace(
            SPEC,
            "- R1. When two workers process the same message at the same time, the import worker shall",
            "- R1. While the import queue is paused, when two workers process the same message at the same time, the import worker shall",
        )
        self.assert_clean()

    def test_requirement_without_source_note(self) -> None:
        self.documents.replace(SPEC, 'exactly one document. (PRD, "Duplicate handling")', "exactly one document.")
        self.assert_error("R1 has no source note")

    def test_requirement_on_two_lines(self) -> None:
        self.documents.replace(SPEC, "- R2. If", "  and it logs the duplicate.\n- R2. If")
        self.assert_error("R1 continues on a second line")

    def test_malformed_requirement_line(self) -> None:
        self.documents.replace(SPEC, "- R3. When a message", "- When a message")
        self.assert_error("a requirement reads '- R<n>. <EARS sentence>. (<source>)'")

    def test_vague_wording_is_a_warning(self) -> None:
        self.documents.replace(SPEC, "shall leave the stored document unchanged", "shall properly leave the stored document unchanged")
        self.assertEqual(self.documents.errors(), [])
        self.assertTrue(any("R3 uses wording that leaves room for interpretation: properly" in warning for warning in self.documents.warnings()))

    def test_second_modal_verb_is_a_warning(self) -> None:
        self.documents.replace(SPEC, "shall leave the stored document unchanged", "shall leave unchanged the document that may exist")
        self.assertTrue(any("R3 uses wording that leaves room for interpretation: may" in warning for warning in self.documents.warnings()))

    def test_words_inside_code_are_not_vague_wording(self) -> None:
        self.documents.replace(SPEC, "shall leave the stored document unchanged", "shall leave the stored document unchanged in `fast_lane`")
        self.assert_clean()


class AcceptanceCasesTest(DocumentsCase):
    def test_case_for_an_unknown_requirement(self) -> None:
        self.documents.replace(SPEC, "- A4 (R4).", "- A4 (R9).")
        self.assert_error("A4 refers to R9, which is not a requirement of the spec")
        self.assert_error("R4 has no acceptance case")

    def test_case_without_requirement(self) -> None:
        self.documents.replace(SPEC, "- A4 (R4).", "- A4.")
        self.assert_error("an acceptance case reads")

    def test_case_that_is_not_given_when_then(self) -> None:
        self.documents.replace(SPEC, "When both workers finish, Then exactly", "after both workers finish, exactly")
        self.assert_error("A1 must read 'Given <context>, When <action>, Then <observable outcome>.'")

    def test_case_id_used_twice(self) -> None:
        self.documents.replace(SPEC, "- A2 (R2).", "- A1 (R2).")
        self.assert_error("A1 is used twice")

    def test_one_case_for_two_requirements(self) -> None:
        self.documents.replace(SPEC, "- A1 (R1).", "- A1 (R1, R3).")
        self.documents.drop_line(SPEC, "- A3 (R3).")
        self.assert_clean()


class VerificationTest(DocumentsCase):
    def test_requirement_without_verification_row(self) -> None:
        self.documents.drop_line(SPEC, "| R2 |")
        self.assert_error("R2 has no row in the Verification table")
        self.assert_error("R2 has an evidence row and no row in the spec's Verification table")

    def test_unknown_type(self) -> None:
        self.documents.replace(SPEC, R1_ROW, R1_ROW.replace("| automatic |", "| automated |"))
        self.assert_error("Type is 'automatic' or 'manual', found 'automated'")

    def test_automatic_check_without_command(self) -> None:
        self.documents.replace(SPEC, R1_ROW, R1_ROW.replace("`make test-integration`", "the integration suite"))
        self.assert_error("an automatic check names its command in backticks")

    def test_manual_check_without_procedure(self) -> None:
        self.documents.replace(SPEC, R4_ROW, "| R4 | The operator sees one import | manual | performed by QA after the merge |")
        self.assert_error("a manual check names its procedure in qa.md")
        self.assert_error("M1 is not named by any manual row of the spec's Verification table")

    def test_row_for_an_unknown_id(self) -> None:
        self.documents.replace(SPEC, R1_ROW, R1_ROW.replace("| R1 |", "| R7 |"))
        self.assert_error("R7 is not a requirement or a constraint of the spec")

    def test_row_with_a_missing_cell(self) -> None:
        self.documents.replace(SPEC, R1_ROW, "| R1 | A1 as an automated test | automatic |")
        self.assert_error("the row has 3 cells, the table has 4 columns")

    def test_wrong_table_header(self) -> None:
        self.documents.replace(SPEC, "| Requirement | Check | Type | Command or procedure |", "| Requirement | Test | Type | Command |")
        self.assert_error("the table header must be | Requirement | Check | Type | Command or procedure |")

    def test_one_row_for_two_requirements(self) -> None:
        self.documents.replace(SPEC, R1_ROW, R1_ROW.replace("| R1 |", "| R1, R2 |"))
        self.documents.drop_line(SPEC, "| R2 | A2")
        self.assert_clean()

    def test_constraint_with_a_check(self) -> None:
        self.documents.replace(SPEC, R4_ROW, R4_ROW + "\n| C1 | The diff leaves `provider/` untouched | automatic | `git diff --quiet develop -- provider/` |")
        self.documents.replace(QA, "| R4 | [after build] M1: who, what, when | pending |", "| R4 | [after build] M1: who, what, when | pending |\n| C1 | [after build] Output of the command | pending |")
        self.assert_clean()

    def test_escaped_pipe_inside_a_command(self) -> None:
        self.assertEqual(
            check.split_row("| R1 | A1 | automatic | `make test \\| tee log` |"),
            ["R1", "A1", "automatic", "`make test | tee log`"],
        )


class ConstraintsAndSectionsTest(DocumentsCase):
    def test_constraint_without_obligation_level(self) -> None:
        self.documents.replace(SPEC, "- C1. MUST NOT change", "- C1. Do not change")
        self.assert_error("a constraint reads '- C<n>. <MUST NOT | MUST | SHOULD NOT | SHOULD | MAY> <text>'")

    def test_constraint_without_id(self) -> None:
        self.documents.replace(SPEC, "- C1. MUST NOT change", "- MUST NOT change")
        self.assert_error("a constraint reads")

    def test_constraint_id_used_twice(self) -> None:
        self.documents.replace(SPEC, "- C2. MUST NOT", "- C1. MUST NOT")
        self.assert_error("C1 is used twice")

    def test_no_constraints(self) -> None:
        for start in ("- C1.", "- C2.", "- C3."):
            self.documents.drop_line(SPEC, start)
        self.assert_error("Constraints is empty")
        self.documents.replace(SPEC, "## Constraints\n", "## Constraints\nNone.\n")
        self.assert_clean()

    def test_empty_out_of_scope(self) -> None:
        self.documents.drop_line(SPEC, "- Cleanup of the duplicates")
        self.documents.drop_line(SPEC, "- Deliveries of the same email")
        self.assert_error("Out of scope is empty")

    def test_open_question_without_owner(self) -> None:
        self.documents.replace(SPEC, " (owner: Luca Bianchi)", "")
        self.assert_error("an open question ends with '(owner: <name>)'")

    def test_open_questions_left_empty(self) -> None:
        self.documents.drop_line(SPEC, "- Does a message without")
        self.assert_error("Open questions is empty")
        self.documents.replace(SPEC, "Must be empty before validation.\n", "Must be empty before validation.\nNone.\n")
        self.assert_clean()

    def test_missing_section(self) -> None:
        self.documents.replace(SPEC, "## Out of scope\n", "")
        self.assert_error("the section 'Out of scope' is missing")

    def test_sections_out_of_order(self) -> None:
        text = self.documents.read(SPEC)
        start, end = text.index("## Constraints"), text.index("## Out of scope")
        stop = text.index("## Open questions")
        self.documents.write(SPEC, text[:start] + text[end:stop] + text[start:end] + text[stop:])
        self.assert_error("the sections must follow the order of the template")

    def test_section_outside_the_template_is_a_warning(self) -> None:
        self.documents.replace(SPEC, "## Open questions", "## Risks\nNone.\n\n## Open questions")
        self.assertEqual(self.documents.errors(), [])
        self.assertTrue(any("the section 'Risks' is not part of the template" in warning for warning in self.documents.warnings()))

    def test_reference_data_is_optional_and_fenced_text_is_not_parsed(self) -> None:
        self.documents.replace(SPEC, "## Requirements", "## Reference data\n```\n## not a section\n<tier> <rate>\n```\n\n## Requirements")
        self.assert_clean()

    def test_context_line_missing(self) -> None:
        self.documents.drop_line(SPEC, "- Pattern to follow:")
        self.assert_error("Context holds these lines in this order")

    def test_context_value_on_sub_items(self) -> None:
        self.documents.replace(
            SPEC,
            "- Entry points: `workers/import_worker.py` (`ImportWorker.handle`) and `storage/documents.py` (`DocumentStore.create`).",
            "- Entry points:\n  - `workers/import_worker.py` (`ImportWorker.handle`)\n  - `storage/documents.py` (`DocumentStore.create`)",
        )
        self.assert_clean()

    def test_placeholder_left_in_place(self) -> None:
        self.documents.replace(SPEC, "the operator console shall list", "the <system> shall list")
        self.assert_error("a template placeholder was left in place: <system>")

    def test_placeholder_inside_code_is_not_reported(self) -> None:
        self.documents.replace(SPEC, "- C1. MUST NOT change the provider client.", "- C1. MUST NOT change the route `GET /imports/<id>`.")
        self.assert_clean()

    def test_long_dash_is_a_warning(self) -> None:
        self.documents.replace(SPEC, "- Cleanup of the duplicates created before this change.", f"- Cleanup of the duplicates {check.LONG_DASH} a later change.")
        self.assertEqual(self.documents.errors(), [])
        self.assertTrue(any("a long dash is used as punctuation" in warning for warning in self.documents.warnings()))


class HeaderTest(DocumentsCase):
    def test_spec_marked_validated_in_a_draft(self) -> None:
        self.documents.replace(SPEC, "Status: draft", "Status: validated")
        self.assert_error("Status is 'validated', expected 'draft'")

    def test_validation_line_filled_in_a_draft(self) -> None:
        self.documents.replace(SPEC, check.VALIDATION_UNFILLED, VALIDATED_LINE)
        self.assert_error("a draft leaves the Validation line as the template has it")

    def test_class_differs_between_the_documents(self) -> None:
        self.documents.replace(SPEC, "Class: Ask", "Class: Show")
        self.assert_error("the spec says class Show, the intent proposes Ask")
        self.assert_error("the QA guide says class Ask, the spec says Show")

    def test_unknown_class(self) -> None:
        self.documents.replace(SPEC, "Class: Ask", "Class: Urgent")
        self.assert_error("the class must be one of Ship, Show, Ask, found 'Urgent'")

    def test_header_field_missing(self) -> None:
        self.documents.replace(SPEC, f"{check.FIELD_BREAK}Reviewer: Luca Bianchi", "")
        self.assert_error("the header line must hold these fields in this order")

    def test_intent_is_not_a_link(self) -> None:
        self.documents.replace(SPEC, "[intent.md](intent.md)", "intent.md")
        self.assert_error("'Intent' must be a relative link to intent.md")

    def test_spec_link_of_the_qa_guide(self) -> None:
        self.documents.replace(QA, "[spec.md](spec.md)", "[the spec](../spec.md)")
        self.assert_error("'Spec' must be a relative link to spec.md")

    def test_wrong_title(self) -> None:
        self.documents.replace(SPEC, "# Spec: idempotent", "# Specification: idempotent")
        self.assert_error("the first line must be '# Spec: <title>'")

    def test_unassigned_reviewer_is_allowed_in_a_draft(self) -> None:
        self.documents.replace(SPEC, "Reviewer: Luca Bianchi", "Reviewer: unassigned")
        self.assert_clean()

    def test_missing_file(self) -> None:
        (self.documents.folder / QA).unlink()
        self.assert_error("qa.md:0: the file is missing")


class IntentTest(DocumentsCase):
    def test_missing_line(self) -> None:
        self.documents.drop_line(INTENT, "- **Links.**")
        self.assert_error("the intent holds these lines in this order")

    def test_text_beyond_the_five_lines(self) -> None:
        self.documents.write(INTENT, self.documents.read(INTENT) + "\nThe worker also needs a new index.\n")
        self.assert_error("the intent holds five lines and nothing else")

    def test_class_without_criterion(self) -> None:
        self.documents.replace(
            INTENT,
            "Ask: the change touches the import worker and persistence, and one requirement can only be verified by hand.",
            "Ask",
        )
        self.assert_error("'Proposed class' reads '<Ship | Show | Ask>: <the criterion that applies>'")

    def test_wrong_title(self) -> None:
        self.documents.replace(INTENT, "# Intent:", "# Goal:")
        self.assert_error("the first line must be '# Intent: <title>'")

    def test_long_line_is_a_warning(self) -> None:
        self.documents.replace(INTENT, "Operators delete the duplicates by hand.", "Operators delete the duplicates by hand. " + "They lose time. " * 20)
        self.assertEqual(self.documents.errors(), [])
        self.assertTrue(any("the intent has to fit five lines" in warning for warning in self.documents.warnings()))


class QaGuideTest(DocumentsCase):
    def test_report_line_filled_before_the_build(self) -> None:
        self.documents.replace(QA, "[after build] Summary based on the final diff.", "The worker claims the message first.")
        self.assert_error("'What changed' is filled after the build")

    def test_report_line_missing(self) -> None:
        self.documents.drop_line(QA, "- **Not covered.**")
        self.assert_error("the QA report holds these lines in this order")

    def test_requirement_without_evidence_row(self) -> None:
        self.documents.drop_line(QA, "| R3 |")
        self.assert_error("R3 has a row in the spec's Verification table and no evidence row here")

    def test_evidence_row_for_an_unknown_requirement(self) -> None:
        self.documents.replace(QA, "| R4 | [after build] M1", "| R9 | [after build] an extra row | pending |\n| R4 | [after build] M1")
        self.assert_error("R9 has an evidence row and no row in the spec's Verification table")

    def test_two_evidence_rows_for_one_requirement(self) -> None:
        self.documents.replace(QA, "| R2 | [after build]", "| R1 | [after build]")
        self.assert_error("R1 has two evidence rows")

    def test_result_before_the_build(self) -> None:
        self.documents.replace(QA, PLANNED, PLANNED.replace("| pending |", "| pass |"))
        self.assert_error("before the build the evidence of R1 starts with [after build] and its result is 'pending'")

    def test_checklist_reworded(self) -> None:
        self.documents.replace(QA, "Every line of non-generated code is understood.", "Every line is understood.")
        self.assert_error("the reviewer checklist holds the six items of the template, word for word and in order")

    def test_checklist_ticked_in_a_draft(self) -> None:
        self.documents.replace(QA, "- [ ] Every requirement has evidence", "- [x] Every requirement has evidence")
        self.assert_error("the reviewer ticks the checklist, not the draft")

    def test_outcome_filled_in_a_draft(self) -> None:
        self.documents.replace(QA, check.OUTCOME_UNFILLED, "Outcome: approve")
        self.assert_error("the reviewer writes the outcome, not the draft")

    def test_outcome_line_missing(self) -> None:
        self.documents.replace(QA, check.OUTCOME_UNFILLED, "")
        self.assert_error("the checklist ends with the line")

    def test_manual_check_without_expected_result(self) -> None:
        self.documents.drop_line(QA, "- Expected:")
        self.assert_error("M1 lacks the line '- Expected:'")

    def test_malformed_manual_check_heading(self) -> None:
        self.documents.replace(QA, "### M1 (R4): one import", "### Check 1: one import")
        self.assert_error("a manual check is headed '### M<n> (R<n>): <what a person verifies>'")
        self.assert_error("the spec's Verification table names M1, which has no procedure here")

    def test_manual_check_nobody_refers_to(self) -> None:
        extra = "### M2 (R1): two workers by hand\n- Performed by: QA\n- When: before the merge\n- Steps:\n  1. Start two workers.\n- Expected: one document.\n\n## QA report"
        self.documents.replace(QA, "## QA report", extra)
        self.assert_error("M2 is not named by any manual row of the spec's Verification table")

    def test_manual_check_for_an_unknown_requirement(self) -> None:
        self.documents.replace(QA, "### M1 (R4):", "### M1 (R8):")
        self.assert_error("M1 refers to R8, which is not in the spec")

    def test_no_manual_checks(self) -> None:
        self.documents.replace(SPEC, R4_ROW, "| R4 | A4 as an automated test | automatic | `make test-e2e` |")
        text = self.documents.read(QA)
        start, end = text.index("### M1"), text.index("## QA report")
        self.documents.write(QA, text[:start] + text[end:])
        self.assert_error("Manual checks is empty")
        self.documents.replace(QA, "Written before the build.\n", "Written before the build.\n\nNone: every requirement has an automatic check.\n")
        self.assert_clean()


class ValidatedStageTest(DocumentsCase):
    def test_validated_documents_pass(self) -> None:
        self.documents.validate()
        self.assert_clean("validated")

    def test_validated_documents_are_no_longer_a_draft(self) -> None:
        self.documents.validate()
        self.assert_error("Status is 'validated', expected 'draft'", "draft")

    def test_reviewer_still_unassigned(self) -> None:
        self.documents.validate()
        self.documents.replace(SPEC, "Reviewer: Luca Bianchi", "Reviewer: unassigned")
        self.assert_error("a validated spec names its reviewer", "validated")

    def test_confirmed_class_differs_from_the_header(self) -> None:
        self.documents.validate()
        self.documents.replace(SPEC, "Class confirmed: Ask.", "Class confirmed: Show.")
        self.assert_error("the class confirmed is Show, the header says Ask", "validated")

    def test_open_question_left(self) -> None:
        self.documents.validate()
        self.documents.replace(SPEC, "Must be empty before validation.\nNone.", "Must be empty before validation.\n" + OPEN_QUESTION)
        self.assert_error("an open question is left", "validated")

    def test_validation_line_without_date(self) -> None:
        self.documents.validate()
        self.documents.replace(SPEC, VALIDATED_LINE, "Validated by Luca Bianchi. Class confirmed: Ask.")
        self.assert_error("the spec is not validated", "validated")

    def test_another_validator_is_a_warning(self) -> None:
        self.documents.validate()
        self.documents.replace(SPEC, "Validated by Luca Bianchi", "Validated by Marta Verdi")
        self.assertEqual(self.documents.errors("validated"), [])
        self.assertTrue(any("validated by Marta Verdi, the header names Luca Bianchi" in warning for warning in self.documents.warnings("validated")))

    def test_the_reviewer_may_confirm_another_class_than_the_intent_proposed(self) -> None:
        self.documents.validate()
        self.documents.replace(SPEC, "Class: Ask", "Class: Show")
        self.documents.replace(SPEC, "Class confirmed: Ask.", "Class confirmed: Show.")
        self.documents.replace(QA, "Class: Ask", "Class: Show")
        self.assert_clean("validated")


class ReportedStageTest(DocumentsCase):
    def test_reported_documents_pass_with_the_manual_check_still_planned(self) -> None:
        self.documents.report()
        self.assert_clean("reported")

    def test_automatic_evidence_still_planned(self) -> None:
        self.documents.report()
        self.documents.replace(QA, "| R1 | " + REPORTED, "| R1 | " + PLANNED)
        self.assert_error("R1 has an automatic check: report the command run with its output", "reported")

    def test_report_line_still_planned(self) -> None:
        self.documents.report()
        self.documents.replace(QA, "The worker claims the message before it creates the document.", "[after build] Summary based on the final diff.")
        self.assert_error("'What changed' is still to fill from the final diff", "reported")

    def test_manual_evidence_half_filled(self) -> None:
        self.documents.report()
        self.documents.replace(QA, "| R4 | [after build] M1: who, what, when | pending |", "| R4 | M1 run by QA on 2026-12-20 | pending |")
        self.assert_error("R4: either leave the row as planned, or fill both the evidence and the result", "reported")

    def test_manual_evidence_filled(self) -> None:
        self.documents.report()
        self.documents.replace(QA, "| R4 | [after build] M1: who, what, when | pending |", "| R4 | M1 run by QA on 2026-12-20: one import listed | pass |")
        self.assert_clean("reported")

    def test_a_report_needs_a_validated_spec(self) -> None:
        self.documents.report()
        self.documents.replace(SPEC, "Status: validated", "Status: draft")
        self.assert_error("Status is 'draft', expected 'validated'", "reported")


class CommandLineTest(DocumentsCase):
    def run_script(self, *arguments: str) -> tuple[int, str, str]:
        output, problems = io.StringIO(), io.StringIO()
        with contextlib.redirect_stdout(output), contextlib.redirect_stderr(problems):
            status = check.main([*arguments, str(self.documents.folder)])
        return status, output.getvalue(), problems.getvalue()

    def test_clean_draft_exits_with_zero(self) -> None:
        status, output, _ = self.run_script()
        self.assertEqual(status, 0)
        self.assertIn("requirements 4, acceptance cases 4, constraints 3, manual checks 1, open questions 1", output)
        self.assertIn("Result: 0 errors, 0 warnings.", output)

    def test_errors_exit_with_one_and_name_file_and_line(self) -> None:
        self.documents.drop_line(SPEC, "- A3 (R3).")
        status, output, _ = self.run_script()
        self.assertEqual(status, 1)
        self.assertIn("spec.md:14: error: R3 has no acceptance case", output)

    def test_warnings_alone_exit_with_zero(self) -> None:
        self.documents.replace(SPEC, "shall leave the stored document unchanged", "shall properly leave the stored document unchanged")
        status, output, _ = self.run_script()
        self.assertEqual(status, 0)
        self.assertIn("Result: 0 errors, 1 warnings.", output)

    def test_folder_that_does_not_exist(self) -> None:
        with contextlib.redirect_stderr(io.StringIO()):
            self.assertEqual(check.main([str(self.documents.folder / "missing")]), 2)

    def test_brief_table_keeps_ids_texts_and_sources(self) -> None:
        status, output, problems = self.run_script("--brief-table")
        self.assertEqual(status, 0)
        lines = output.strip().split("\n")
        self.assertEqual(lines[0], "| ID | Requirement | Source |")
        self.assertEqual(
            lines[2],
            "| R1 | When two workers process the same message at the same time, the import worker shall create exactly one document. "
            '| spec.md R1, from PRD, "Duplicate handling" |',
        )
        self.assertEqual(lines[-1], "| C3 | SHOULD enforce uniqueness in the database, not with a lookup before the insert. | spec.md C3 |")
        self.assertEqual(len(lines), 2 + 4 + 3)
        self.assertIn("Result: 0 errors, 0 warnings.", problems)

    def test_brief_table_is_withheld_when_the_documents_have_errors(self) -> None:
        self.documents.drop_line(SPEC, "- A3 (R3).")
        status, output, problems = self.run_script("--brief-table")
        self.assertEqual(status, 1)
        self.assertEqual(output, "")
        self.assertIn("R3 has no acceptance case", problems)


class TemplatesTest(unittest.TestCase):
    def test_the_templates_hold_every_fixed_text_the_script_checks(self) -> None:
        templates = (SKILL / "references" / "templates.md").read_text(encoding="utf-8")
        fixed = [check.VALIDATION_UNFILLED, check.OUTCOME_UNFILLED, check.AFTER_BUILD]
        fixed += [f"- [ ] {item}" for item in check.CHECKLIST]
        fixed += [f"## {title}" for title in (*check.SPEC_SECTIONS, *check.QA_SECTIONS)]
        fixed += [f"- **{name}.**" for name in (*check.INTENT_FIELDS, *check.REPORT_FIELDS)]
        fixed += [f"- {name}:" for name in (*check.CONTEXT_FIELDS, *check.MANUAL_CHECK_FIELDS)]
        fixed += ["| " + " | ".join(columns) + " |" for columns in (check.VERIFICATION_COLUMNS, check.EVIDENCE_COLUMNS)]
        fixed += [check.FIELD_BREAK + "Status: draft", check.FIELD_BREAK + "Class: <Ship | Show | Ask>"]
        for text in fixed:
            self.assertIn(text, templates)

    def test_the_templates_name_every_obligation_level_and_class(self) -> None:
        templates = (SKILL / "references" / "templates.md").read_text(encoding="utf-8")
        for word in (*check.OBLIGATION_LEVELS, *check.CLASSES, check.UNASSIGNED, check.PENDING):
            self.assertIn(word, templates)


class FilledTemplatesTest(unittest.TestCase):
    TITLES = {"# Intent:": INTENT, "# Spec:": SPEC, "# QA guide:": QA}

    def blocks(self) -> dict[str, str]:
        found: dict[str, str] = {}
        fence, body = "", []
        for line in (SKILL / "references" / "templates.md").read_text(encoding="utf-8").split("\n"):
            if not fence and line.startswith("```"):
                fence, body = line[: len(line) - len(line.lstrip("`"))], []
            elif fence and line.strip() == fence:
                for title, name in self.TITLES.items():
                    if body and body[0].startswith(title):
                        found[name] = "\n".join(body) + "\n"
                fence = ""
            elif fence:
                body.append(line)
        return found

    def fill(self, text: str) -> str:
        lines = []
        for line in text.split("\n"):
            if line.strip() not in check.FORM_LINES:
                line = line.replace("<Ship | Show | Ask>", "Ask").replace("<anchor of M1>", "m1")
                line = check.PLACEHOLDER.sub("text", line)
            lines.append(line)
        return "\n".join(lines)

    def test_the_templates_filled_in_are_documents_the_script_accepts(self) -> None:
        blocks = self.blocks()
        self.assertEqual(sorted(blocks), sorted(self.TITLES.values()))
        with tempfile.TemporaryDirectory() as temporary:
            for name, text in blocks.items():
                (Path(temporary) / name).write_text(self.fill(text), encoding="utf-8")
            findings, _, _ = check.check_folder(Path(temporary), "draft")
        errors = sorted(item.message for item in findings.items if item.severity == "error")
        self.assertEqual(
            errors,
            ["R2 has no acceptance case", "R2 has no row in the Verification table", "R3 has no acceptance case"],
            "the templates show one acceptance case and two verification rows, so only these three gaps are expected",
        )


if __name__ == "__main__":
    unittest.main()
