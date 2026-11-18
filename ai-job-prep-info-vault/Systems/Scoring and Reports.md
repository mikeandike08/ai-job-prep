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

## As built (M2, 2026-11-18)
- The rubric is in `backend/src/jobprep/grading/rubric.py` (`RUBRIC_VERSION = "v1"`), with 12 dimensions in three groups. **Technical depth and trade-offs are weighted 1.5×.** The dimensions used depend on interview type: behavioral covers behavioral + resume, technical covers technical + resume, and both covers all three.
- Overall score is the weighted mean of the dimensions that were assessed (1–5), mapped onto 0–100. A dimension the interview never covered is scored `null` and left out of the mean.
- The grader (`grading/grader.py`) is a separate structured-output call on the `grade_report` task with effort `high`. The transcript is speaker-labelled, and app clock notes are excluded. Unknown dimensions are dropped and scores are clamped to 1–5.
- **Partial** = ended before 60% of the planned time. The report shows a warning, and progress hides partial interviews by default.
- Grading needs at least **2 candidate answers**; otherwise you get "too short to grade". Reports are idempotent; `?regenerate=true` makes a new one.
- UI: a report page (score, summary, strengths with quotes, improvements with "try saying it like this", scores by area, next focus, per-question notes, transcript, regenerate) and a progress page (line chart with hover, hollow dots for partial interviews, table view, type filter, average by area as bars, and a warning when grader models or rubric versions differ).

## Progress tracking
- Line chart of overall score over time; per-dimension radar or bars.
- Filter by interview type and by job/company.
- Only compare reports with the same `rubric_version`. → [[Data Model]]
