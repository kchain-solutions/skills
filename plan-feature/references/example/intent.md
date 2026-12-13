# Intent: idempotent email import

- **Problem.** A retried import creates a second document for the same email. Operators delete the duplicates by hand.
- **Outcome.** A retry completes an interrupted import and never creates a second document.
- **Out of scope.** The provider client and the cleanup of the duplicates that already exist.
- **Proposed class.** Ask: the change touches the import worker and persistence, and one requirement can only be verified by hand.
- **Links.** PRD "Duplicate handling in email import", issue 412.
