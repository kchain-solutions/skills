# Writing rules

The intent and the spec have two readers. A reviewer has to validate them quickly, before the build. An agent then has to implement them without interpreting. A sentence that serves only one of the two is a defect: a requirement the reviewer nods at and the agent has to guess, or a requirement precise enough to build and too long to validate.

Seven rules serve both readers. [templates.md](templates.md) gives the format they are written in.

Contents: the seven rules, then [What can go wrong](#what-can-go-wrong), [Questions for the author](#questions-for-the-author) and [Prose](#prose).

## 1. Write only what the repository does not say

The documents hold decisions, the perimeter of the change, constraints and the definition of done. The build agent reads everything else from the code, and reads it more accurately than a summary would tell it. Before writing a sentence, ask whether the agent would find it by reading the repository. If it would, leave it out, and where it helps point to the file.

Leave out the description of the existing architecture, the conventions the instruction files already state, how the repository runs its tests in general, and the list of files to edit.

> Not: "The service uses NestJS with zod schemas, and every route lives in a controller."
> But: "Pattern to follow: `sender-rules.controller.ts`, for a route, its schemas and its 404."

## 2. Say what and why, not how

A requirement describes behaviour at the boundary of the system: what a caller, a user, an operator or another system observes. How the code obtains it belongs to the plan and to the build. A spec that fixes the implementation takes the design away from the build and from its review, and hides the behaviour the reviewer has to approve.

A technical choice enters the spec only when the author already took it and the repository does not show it. It then goes under Context, as a decision the agent has to know, or under Constraints, when it restricts the solution. Do not make technical choices of your own.

> Not: "R3. When a message arrives, the worker shall insert its ID into `message_identity` with `ON CONFLICT DO NOTHING`."
> But: "R3. When a message is delivered again after its import completed, the import worker shall leave the stored document unchanged." and, if the author asked for it, "C3. SHOULD enforce uniqueness in the database, not with a lookup before the insert."

## 3. One behaviour for each requirement, in EARS syntax

EARS gives every requirement the same shape, so the reviewer finds the condition and the response in the same place every time and the agent cannot confuse them.

| Pattern | Use it for | Form |
| --- | --- | --- |
| Event | the response to something that happens | When `<trigger>`, the `<system>` shall `<response>`. |
| State | a behaviour that holds as long as a state lasts | While `<state>`, the `<system>` shall `<response>`. |
| Unwanted behaviour | errors, failures, invalid input, misuse | If `<unwanted condition>`, then the `<system>` shall `<response>`. |
| Optional feature | a behaviour that exists only in some configurations | Where `<feature is included>`, the `<system>` shall `<response>`. |
| Ubiquitous | a property that always holds | The `<system>` shall `<response>`. |
| Combined | a trigger that counts only in a given state | While `<state>`, when `<trigger>`, the `<system>` shall `<response>`. |

- **One `shall` for each requirement.** Two responses joined by "and" are two requirements, each with its own acceptance case. A requirement that can be half met cannot be validated or verified.
- **Name the system.** It is the component that shows the behaviour, called as the repository calls it, with the same name in every requirement. Two names for one component read as two components.
- **Use exact values.** Thresholds, limits, units, formats and time zones come from the sources as written, and a boundary says on which side it falls: "at least 100.00 EUR", "more than 5 attempts", "within 30 seconds". Long tables go under Reference data and the requirement refers to them.
- **Leave no word to interpret.** "Fast", "appropriate", "properly", "user-friendly" and "etc." hand the decision to the agent. Replace them with the measure or with the result someone can observe. A second modal verb does the same: the obligation is `shall`, and a preference is a constraint.
- **State only what a source states.** Your own reading of an unclear source is a question for the author, never a requirement. A reading dressed as a requirement is validated, built and tested as if someone had asked for it.

## 4. Every requirement has an observable outcome

Each requirement has at least one acceptance case, on one line: `Given <context>, When <action>, Then <observable outcome>.` The case is what the reviewer approves and what the tests of the build have to prove, so it uses concrete values and one outcome.

The outcome is something the system gives out: a response, a status code, a message, a record that a read path returns, a file, a line that operators read in a log. An internal state is not an outcome. "The flag is set", "the cache holds the entry" and "the function is called" cannot be checked without knowing the implementation, which does not exist yet.

- A boundary gets a case on each side when both sides matter.
- An unwanted-behaviour requirement gets its own case. It is the one most often left without.
- The cases are not the test plan. They fix the behaviour a person approves. Levels, locations, fixtures and further edge cases belong to the test planner of the build.

## 5. Every requirement has an executable check

The Verification table says how each requirement will be proven. The build agent runs the check at every iteration, and the reviewer later asks for its output as evidence.

- **Automatic is the default.** Name the acceptance cases that become automated tests, and the command of the repository that will run them and return pass or fail. Take the command from the repository (its instruction files, its manifest, its Makefile, its CI) and confirm that it exists. Choose the narrowest one the repository documents for that kind of test.
- **Manual only when a program cannot check the outcome here**, for example because it needs a person's judgment or an environment the tests cannot reach. Say what the person verifies and who performs it, and write the procedure in the QA guide.
- **Do not design the tests.** The spec decides what counts as proof. How to test it is the test planner's job.
- **Missing tooling is a question.** When a requirement needs a kind of check the repository has no tooling for, such as an end-to-end test without a framework, ask the author: adding the tooling is a decision on scope.

## 6. Obligation levels are explicit

Constraints restrict the solution, and each says how binding it is:

| Keyword | Meaning |
| --- | --- |
| `MUST`, `MUST NOT` | An absolute obligation or prohibition |
| `SHOULD`, `SHOULD NOT` | A recommendation the build may set aside, with a stated reason |
| `MAY` | A permission |

Use constraints for what must not change (public contracts, stored data, dependencies, files), for compatibility, and for a preference between valid approaches. Behaviour is a requirement, not a constraint. A rule that the repository's instructions already state is not repeated here.

## 7. No ambiguity enters the build

Whatever is not decided goes under Open questions, with the person who can decide it and, when you have one, the answer you propose. The spec cannot be validated until the section is empty, so an open question stops the build, which is the point. An ambiguity settled silently inside a requirement or an acceptance case does not stop anything. It is built.

## What can go wrong

The sources usually describe the path where everything works. Before the documents are finished, go through what they leave out:

- empty, invalid or oversized input,
- the same operation repeated, or delivered twice,
- two actors at the same time,
- a dependency that fails or answers late,
- a caller without permission,
- a failure between two writes,
- existing data that does not fit the new rule,
- the old and the new version running together during the rollout.

For each one that applies and that the sources do not settle, ask the author. Do not add a requirement on your own: what the system does when a dependency fails is a product decision.

## Questions for the author

A question is worth asking when the request, the sources and the repository do not answer it and the answer changes a requirement, an acceptance case, a check, a constraint or the class. A good question can be answered in a line:

- it names the decision and why the material does not settle it,
- it gives the answer you recommend, and the alternative when there is one,
- it says what in the documents depends on it.

> "A message without a provider message ID cannot be recognized as a duplicate (R1, R3). Stop its import and log it (recommended), or import it without the duplicate check?"

## Prose

Where the templates leave the style open (Problem, Context, the Check cells, the manual procedures, the questions), write as `references/report-guidelines.md` of the `develop-feature` skill describes. In short: direct and concrete, connected sentences, exact names of functions, files and values, no filler, no long dashes, few semicolons, no adjective without evidence.

A reviewer has to validate the spec quickly. When it runs long, look for sentences that restate the repository, cases that repeat each other, and scope that belongs to another change.
