# QA guide: idempotent email import

Spec: [spec.md](spec.md) · Class: Ask

## Manual checks
Procedures for the manual rows of the spec's Verification table. Written before the build.

### M1 (R4): one import in the operator console
- Performed by: QA
- When: after the merge, on the integrated build
- Setup: a test mailbox connected to the staging environment, with no import for the test email.
- Steps:
  1. Send one email to the test mailbox and wait until its import is marked complete.
  2. Ask the provider to deliver the same message two more times.
  3. Open the import list of the mailbox in the operator console.
- Expected: the list shows one import for the email, and the document count of the mailbox grew by one.

## QA report
Filled after the build, on the final diff. A field that starts with `[after build]` is still to fill.

- **What changed.** [after build] Summary based on the final diff.
- **Start reading from.** [after build] The file to read first, then the next ones.
- **Deviations from the spec.** [after build] None, or each deviation with its reason.
- **Not covered.** [after build] Requirements without evidence, if any.
- **Post-merge verification (Ask only).** [after build] M1 on the integrated build: who, when, result.

| Requirement | Evidence | Result |
| --- | --- | --- |
| R1 | [after build] Output of `make test-integration`, or the link to the CI job | pending |
| R2 | [after build] Output of `make test-integration`, or the link to the CI job | pending |
| R3 | [after build] Output of `make test-integration`, or the link to the CI job | pending |
| R4 | [after build] M1: who, what, when | pending |

## Reviewer checklist

- [ ] Every requirement has evidence, and the evidence is a command output, not a statement.
- [ ] The tests would fail on a wrong implementation: break one acceptance case on purpose and confirm that a test fails.
- [ ] The diff contains nothing outside the scope of the spec.
- [ ] The design is sound and no more complex than the requirements need.
- [ ] Every line of non-generated code is understood.
- [ ] Each deviation from the spec is justified, or the spec is updated.

Outcome: <approve | request changes | escalate to Ask>
