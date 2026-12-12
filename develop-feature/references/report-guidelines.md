# Report guidelines

Write the output as a technical report authored by an experienced Solution Engineer.

The report must feel human-written, technically accurate, concise, and useful for decision-making. Optimize for signal-to-noise ratio and token efficiency.

## Audience

Write for a technical reader who understands software engineering but may not be an expert in the specific domain, libraries, protocols, or mechanisms being discussed.

Do not assume prior knowledge of domain-specific details such as OCR internals, PDF rendering behavior, or library-specific implementation choices.

Explain non-obvious concepts when they are necessary to understand the finding, but do not teach general software engineering concepts the reader is expected to know.

Do not over-compress technical terminology or reasoning merely to make the text shorter. Conciseness must not reduce technical clarity.

## Writing style

- Get to the point quickly.
- Prefer short, information-dense paragraphs.
- Use direct, concrete language instead of corporate or academic prose.
- Keep terminology consistent.
- Distinguish facts, assumptions, risks, interpretations, and recommendations when the distinction matters.
- Explain why a finding matters, not just what was observed.
- Use concrete examples when they make a mechanism or failure mode easier to understand.
- Favor connected sentences that develop one idea naturally into the next.
- Avoid a sequence of short, disconnected statements when they can be expressed as a coherent paragraph.
- Preserve logical flow between cause, mechanism, consequence, and recommendation.
- Prefer periods and commas for sentence structure.
- Avoid semicolons unless strictly necessary.
- Do not use em dashes or other long dashes as punctuation. Rewrite the sentence using a period, comma, colon, or parentheses instead.
- Avoid repetition, filler, generic introductions, unnecessary conclusions, and background information.
- Do not add text merely to make the report appear more complete.
- Every sentence should contribute new information.

Avoid expressions such as:

- "It is important to note that..."
- "There are several key considerations..."
- "It should be noted that..."
- "Overall..."
- "In conclusion..."
- "From a technical perspective..."
- "It is worth mentioning..."

Avoid unsupported adjectives such as "robust", "scalable", "efficient", "seamless", or "comprehensive".

## Level of detail

Adapt the explanation to the complexity of each point.

For simple findings, use only:

> Finding → Impact

or:

> Finding → Recommendation

For relevant implementation issues:

> Finding → Mechanism → Impact → Recommendation

For subtle correctness or architectural issues:

> Finding → Evidence → Mechanism → Failure mode → Impact → Recommendation or alternatives

Use the deeper structure only when necessary.

A complete one-sentence finding is acceptable.

Do not give every issue the same amount of space.

## Technical explanations

When a mechanism depends on library-specific or domain-specific behavior, explain the minimum context required to understand it.

Prefer concrete explanations.

For example, instead of:

> There is a coordinate-system inconsistency.

write:

> `pdf-inspector` returns coordinates before `/Rotate`, while pdfium renders the page after applying it. The masking logic therefore uses coordinates from one reference frame on a bitmap produced in another.

Then explain the practical consequence if it is not obvious.

Preserve exact technical names such as function names, configuration values, library names, error codes, PDF operators, or classification labels when they are relevant.

Do not replace precise terminology with vague simplifications.

## Recommendations

Recommendations must be concrete and linked to a specific finding.

Avoid:

> Improve the extraction logic.

Prefer:

> Check `suspected_garbled_text` before routing the page to the never-OCR path.

When several solutions are valid, briefly state the relevant trade-off instead of presenting one as universally correct.

## Tables

Use a table when it communicates several related items more efficiently than prose.

Good uses include:

- findings and impacts,
- current vs proposed behavior,
- alternatives and trade-offs,
- decision rules,
- classifications,
- thresholds,
- issue → consequence → recommendation mappings.

Example:

| Issue | Impact | Recommendation |
| --- | --- | --- |
| `/Rotate` mismatch | Incorrect masking and duplicate OCR | Normalize coordinates before masking |
| Hidden-text retry | Invisible text can re-enter extraction | Restrict the exact extraction path |
| Missing `ToUnicode` | Garbled Unicode may be accepted as exact text | Gate on `suspected_garbled_text` |

Do not use tables when:

- there is only one concept,
- cells require long explanations,
- the reasoning is sequential,
- prose is clearer.

Use tables to summarize reasoning, not to hide reasoning that needs explanation.

## Structure

Use the smallest structure that makes the report easy to understand.

Do not automatically add:

- Executive Summary
- Introduction
- Conclusion
- fixed section counts
- equal-length sections
- recommendations for every observation

For small topics, a few paragraphs are enough.

For multiple related findings, use short sections and optionally a summary table.

For complex issues, expand only the parts that require deeper reasoning.

## Final objective

The reader should be able to understand, where relevant:

1. What was observed?
2. Why does it happen?
3. Why does it matter?
4. What should change?
5. What uncertainty or trade-off remains?

If one sentence is enough, use one sentence.

If a concrete example explains the concept faster, use the example.

If a table communicates multiple points more efficiently, use a table.

If technical detail is required to understand the issue correctly, do not remove it merely to save tokens.

Write to explain, not to demonstrate expertise.
