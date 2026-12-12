# Scoring findings

Every finding gets two levels: how likely its trigger is in real use, and what happens when it triggers. The levels give a score, the score gives a priority, and the priority orders the findings and, together with origin and certainty, decides which ones block the merge.

The levels are judgments. The method keeps them comparable from one finding and one review to the next, it does not make them precise. Each level therefore comes with a reason the reader can check.

Only findings are scored. Explanations of sound choices are not, and neither is a note of the user until the review checks it and turns it into a finding.

## Contents

1. Likelihood
2. Impact
3. Score and priority
4. Rules that keep scores honest
5. Showing the score

## 1. Likelihood

How likely the trigger is in real use, given that the defect exists.

| Level | Value | The trigger is | Expected |
| --- | --- | --- | --- |
| Always | 4 | the ordinary path: every call or run, every start of the service, the default configuration, any input of the kind the change is built to accept | whenever the code runs |
| Frequent | 3 | a condition real use produces regularly: a common input variation (empty, null, duplicate, large, non-ASCII), a retry or redelivery, a restart or redeploy while work is in flight, two instances or two concurrent requests at normal load, a timeout under ordinary latency, a date or time-zone boundary | within weeks of ordinary use |
| Occasional | 2 | an uncommon but realistic condition: a crash or kill between two writes, an outage of a dependency, a rare input that real data contains, a race that needs narrow timing, a specific operator action, load well above today's | a few times a year |
| Rare | 1 | several independent unlikely conditions together, a configuration the deployment does not use, or a caller that does not exist and that the change is not meant to serve | possibly never in the life of the code |

- Judge against the use the change is built for and the deployment it targets. An input the feature exists to accept is ordinary use even if no caller sends it yet. A worst case that nobody runs is not.
- Volume counts. The same race is Rare on an endpoint called once a day and Frequent on one called a thousand times a second. Say which volume the level assumes when it decides the level.
- When a person chooses the trigger on purpose, likelihood follows who can reach the path and how much effort it takes, not chance. Anyone who can reach it without special effort makes it Always, any authenticated caller makes it Frequent, a path that needs privileged access or a chain of other flaws makes it Occasional. If reaching the path already allows the same harm, there is no finding. If only trusted callers reach it, the trigger is their mistake, not an attack, and is judged like any other condition.

## 2. Impact

What happens when the trigger occurs, after the defenses that exist today: a constraint, an upstream validation, a retry, an alert someone reads. A defense that exists only in a plan does not count.

| Level | Value | What happens |
| --- | --- | --- |
| Severe | 8 | harm that leaves the system or cannot be undone: data lost or corrupted with no source to rebuild it from, data exposed to someone who must not see it or an action allowed to someone who must not perform it, a wrong result delivered as correct to a customer or to another system, the service unavailable to every user with no workaround |
| Major | 4 | a main function fails or gives a wrong result, and the damage can be repaired: inconsistent data that a person or a script can fix from a source that still exists, duplicate or lost work that can be redone, a deploy or migration that fails and has to be rolled back, a dependent service broken until the fix ships |
| Moderate | 2 | degraded behaviour that is visible and has a workaround: a request that fails with a clear error and succeeds on retry, a wrong status or error code, a performance regression within the limits that matter, a log or a message that misleads diagnosis, a missing check that a later stage catches |
| Minor | 1 | no effect on behaviour or data: naming, readability, duplication, dead code, a stale comment or document, style |

Between two levels, take the higher one when the failure is silent (nothing fails, logs or alerts), cannot be undone, or reaches every user or tenant. Take the lower one when it is loud, repairable and confined to one request or one record.

## 3. Score and priority

The score is the likelihood value times the impact value, from 1 to 32.

Impact doubles from one level to the next while likelihood grows by one, so a severe consequence outranks a frequent annoyance: a rare data loss scores 8, a cosmetic flaw on every call scores 4. The weighting also follows the evidence. The review reads the consequence in the code, while the likelihood depends on use and deployment that it often sees only in part.

| Likelihood \ Impact | Minor 1 | Moderate 2 | Major 4 | Severe 8 |
| --- | --- | --- | --- | --- |
| Always 4 | 4 Low | 8 Medium | 16 High | 32 Critical |
| Frequent 3 | 3 Low | 6 Medium | 12 High | 24 Critical |
| Occasional 2 | 2 Low | 4 Low | 8 Medium | 16 High |
| Rare 1 | 1 Low | 2 Low | 4 Low | 8 Medium |

| Priority | Score | Meaning |
| --- | --- | --- |
| Critical | 24 to 32 | Blocks the merge. When pre-existing, worth raising now on its own track, whatever happens to this change. |
| High | 12 to 16 | Blocks the merge. When pre-existing, a follow-up. |
| Medium | 6 to 8 | Does not block. Fixed in this change when the fix is small, otherwise a follow-up. |
| Low | 1 to 4 | Does not block. The author's call. |

A Minor finding is therefore always Low and a Moderate one at most Medium: frequency alone never makes a finding block. A Severe finding is never Low.

"Blocks the merge" applies only to a finding that is introduced or made worse by the change and established by reading or execution. A blocking finding stays blocking until it is fixed or the person who owns the decision accepts the risk explicitly. The review records that acceptance as a decision, it does not lower the score.

Order findings by score, highest first. On equal scores the higher impact comes first.

## 4. Rules that keep scores honest

- **A checkable reason for each level.** It is usually already in the finding: the trigger supports the likelihood, the consequence supports the impact. A level the text does not support is a guess. Fix the text or the level.
- **Likelihood is not certainty.** Score a suspected finding as if the defect were real and label it suspected. Do not lower its likelihood to express doubt. A suspected finding of High or Critical priority is the first thing to verify. If the review cannot verify it, the handover lists it as the first open check, not as a blocker.
- **Assumptions in the open.** When a level depends on a fact the review cannot see (the number of instances, traffic, who can reach an endpoint, the production configuration), state the assumption and score under it. If the other answer would move the finding to another priority, say which.
- **Before and after.** For a problem the change makes worse, give the levels before and after the change. It counts against the change when the priority rises, for example when a new caller turns a rare trigger into a frequent one.
- **Prerequisites.** An operational prerequisite is scored on what happens if the deploy goes out without it. A server that refuses to start is loud. A missing setting with a silent default is not.
- **No working backwards.** Never adjust a level to reach a priority already in mind. If the priority feels wrong, find the level that is wrong and its reason, or say that the scale does not fit this case and why.

## 5. Showing the score

In the finding, right after the title: priority, score and the two levels, then origin and certainty. For example: *High, score 16: occasional trigger, severe impact. Introduced by the change, established by reading.*

The first time a score appears in the conversation, and once near the top of the final report, explain the scale in two or three lines: the levels and their values, the product, the four priorities and which ones block. Without that, a reader who did not follow the review cannot tell what 16 means.

Translate the names of the levels and priorities into the review language once and use the same words throughout, the report included.
