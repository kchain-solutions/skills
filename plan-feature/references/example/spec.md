# Spec: idempotent email import

Intent: [intent.md](intent.md) · Class: Ask · Author: Ada Rossi · Reviewer: Luca Bianchi · Status: draft

## Context
- Entry points: `workers/import_worker.py` (`ImportWorker.handle`) and `storage/documents.py` (`DocumentStore.create`).
- Pattern to follow: `AttachmentStore.create` in `storage/attachments.py`, which treats a conflict on its unique key as the row already stored.
- Decisions not visible in the repo: two deliveries are the same email when their mailbox and their provider message ID are equal. The prototype of 2026-12-02 showed that the provider sends the same message ID again on a redelivery.

## Requirements
One behaviour per line, EARS syntax, stable IDs.
- R1. When two workers process the same message at the same time, the import worker shall create exactly one document. (PRD, "Duplicate handling")
- R2. If the first attempt fails before the document is created, then the import worker shall complete the import on retry. (PRD, "Duplicate handling")
- R3. When a message is delivered again after its import completed, the import worker shall leave the stored document unchanged. (author, 2026-12-10)
- R4. While an import is marked complete, the operator console shall list one import for its email. (PRD, "Operator view")

## Acceptance cases
At least one per requirement. The outcome must be observable.
- A1 (R1). Given one message delivered twice at the same time, When both workers finish, Then exactly one document exists for that message.
- A2 (R2). Given an import interrupted before document creation, When the message is retried, Then one document exists and the import is marked complete.
- A3 (R3). Given a message whose import completed, When the same message is delivered again, Then the document keeps its ID and its creation time.
- A4 (R4). Given a mailbox that received the same email three times, When the operator opens the import list, Then the list shows one import for that email.

## Verification
| Requirement | Check | Type | Command or procedure |
| --- | --- | --- | --- |
| R1 | A1 as an automated test with two workers started together | automatic | `make test-integration` |
| R2 | A2 as an automated test | automatic | `make test-integration` |
| R3 | A3 as an automated test | automatic | `make test-integration` |
| R4 | The operator sees one import after a repeated delivery | manual | [M1](qa.md#m1-r4-one-import-in-the-operator-console), performed by QA after the merge |

## Constraints
- C1. MUST NOT change the provider client.
- C2. MUST NOT delete or merge documents that already exist.
- C3. SHOULD enforce uniqueness in the database, not with a lookup before the insert.

## Out of scope
- Cleanup of the duplicates created before this change.
- Deliveries of the same email to two different mailboxes.

## Open questions
Must be empty before validation.
- Does a message without a provider message ID stop the import, or is it imported without the duplicate check? Proposed: stop the import and log the message. (owner: Luca Bianchi)

## Validation
Validated by <reviewer> on <date>. Class confirmed: <Ship | Show | Ask>.
