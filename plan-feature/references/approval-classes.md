# Approval classes

Every change belongs to one of three classes. The class decides when a person reviews the change and what the build does when it finishes. It does not change what this skill writes: the intent, the spec and the QA guide are written in full for every class.

The writer proposes the class in the intent, with the criterion that applies. The reviewer confirms it in the Validation line of the spec, or changes it. Nobody else confirms it.

| Class | Applies when | Review by a person |
| --- | --- | --- |
| Ship | The change does not alter behaviour: documentation, comments, formatting, mechanical renames | None before the merge. Sampled afterwards |
| Show | The change is low risk, follows a pattern already in the repository, and every acceptance case is covered by an automatic check | After the merge into `develop`, before the release |
| Ask | Everything else, and always when one of the conditions below holds | Before the merge, on the final diff. After the merge, the manual checks on the integrated build |

Ship and Show hold only when their criteria can be verified automatically, for example from the paths the change touches. When in doubt, the class is Ask: a change reviewed once more than needed costs an hour, and a change that skipped a review it needed costs what the review would have caught.

## Always Ask

- **Protected paths.** The change touches a path that the repository's `CODEOWNERS` assigns to an owner.
- **New dependency.** The change needs a package that the manifests do not list.
- **Size.** The change is expected to exceed 400 changed lines, generated files left out. Above that size a reviewer finds fewer of the defects that are there.
- **External obligations.** The repository is subject to rules that require a review of every change. Only Ask exists there.
- **Deviation from the spec.** It can only be found after the build. It is listed here so that whoever fills the QA report knows that a deviation moves the change to Ask.

## How to check each criterion

| Criterion | Where to look |
| --- | --- |
| Behaviour does not change (Ship) | No requirement describes a new or a changed response of the system, and no acceptance case would have a different outcome before and after the change |
| A pattern already present (Show) | The code named under Pattern to follow does the same kind of thing, and the change adds no new kind of entry point, of stored state, of concurrency or of migration |
| Low risk (Show) | You can say in one sentence why a defect here would be contained and visible. When you cannot, propose Ask |
| Every case automatic (Show) | The Verification table has no `manual` row |
| Protected paths | `.github/CODEOWNERS`, `CODEOWNERS` or `docs/CODEOWNERS`, compared with the entry points and with the files the change will touch. The last pattern that matches a path decides its owner |
| New dependency | The manifests and the lockfiles of the packages the change touches |
| Size | The estimate of the scope step, with files marked `linguist-generated` in `.gitattributes` and lockfiles left out. An estimate is a range: when the range crosses the threshold, the class is Ask |
| External obligations | The repository's instruction files, or the author |

## How to write it

The line of the intent names the class and the one criterion that decides it, with the fact behind it:

> `Ship: the change edits only the README and two code comments.`
> `Show: a second sender rule filter, built as the existing one in sender-rules.service.ts, with every case automated.`
> `Ask: the change touches storage/, which CODEOWNERS assigns to the platform team.`
> `Ask: the change alters the import worker, and one requirement can only be verified by hand, so it is neither Ship nor Show.`

When several conditions make the class Ask, name the one a reviewer would weigh most.

## Size and the author's limit

Two numbers concern the size of a change, and they answer different questions.

The **limit** is the author's. It says how large the pull request may be, as a number of changed lines, or that there is none. A feature estimated above the limit is planned as several changes, each under it. With no limit, the feature is one change whatever its size. The reference value to offer the author is 1,000 changed lines, not counting generated files, deleted files and automatic refactorings.

The **attention threshold** of 400 changed lines belongs to the classes. It never splits anything. It only makes the class Ask, also when the author set a higher limit or none.
