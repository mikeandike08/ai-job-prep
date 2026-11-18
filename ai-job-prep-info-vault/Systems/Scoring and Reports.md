# Scoring and Reports

Back to [[00 - Project Home]] · Part of [[Architecture Overview]]

## Principle
Scores are only useful for tracking progress if they're **consistent**. So: a fixed, versioned rubric; grading done by a **separate** LLM call ([[ADR-006 LLM Provider Layer]]; `provider` + `model` stored on each report) (not the interviewer persona) that reads the full transcript; output forced into a JSON schema (structured outputs).

## Draft rubric (1–5 per dimension; v1)
**Behavioral**
- Structure (STAR: situation, task, action, result)
- Specificity & impact (numbers, ownership, "I" vs "we")
- Relevance to the role / company values
- Communication clarity & conciseness
- Self-awareness (failures, lessons learned)

**Technical (v1: spoken questions, no coding — see [[Interview Flow]])**
- Technical depth: understands the *why* behind their choices
- Trade-off reasoning: alternatives, costs, scaling, failure modes
- Accuracy of technical concepts for the role's stack
- Design thinking: breaking a problem down (light system design)
- Clear technical explanation for the listener's level

*Added when the code editor ships (rubric v2):* code correctness, complexity analysis, edge cases & testing, communicating while coding.

Difficulty (easy/medium/hard) changes the questions asked, **not** the grading bar. A 4/5 means the same thing at every difficulty, and the report shows difficulty next to the score.

**Resume-based**
- Depth of knowledge about own projects
- Consistency with the resume

Overall score = weighted average → shown as 0–100.

## Report contents
- Overall score + per-dimension scores
- 2–3 strengths, each with a quote from the transcript
- 2–3 improvements, each with a quote and a concrete "try saying it like this" rewrite
- Per-question notes
- Suggested focus for the next session

## Progress tracking
- Line chart of overall score over time; per-dimension radar or bars.
- Filter by interview type and by job/company.
- Only compare reports with the same `rubric_version`. → [[Data Model]]
