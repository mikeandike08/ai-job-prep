# In-app Code Editor (built: PRs #44, #45, #46)

Back to [[00 - Project Home]] · Issue #32 · Related: [[Interview Flow]], [[Scoring and Reports]], [[Voice Pipeline]]

Researched 2026-11-18. Goal: real **coding interviews**. You talk through the problem (voice or text) and write code in an editor the interviewer can see, the way CoderPad or a shared doc works in a real loop.

## 1. Editor component
| | **CodeMirror 6** (recommended) | Monaco (VS Code's editor) |
|---|---|---|
| Size | ~1.3 MB unpacked across core packages; ~300 KB gzipped with a few languages | **~100 MB unpacked**; several MB of JS plus web workers |
| Desktop app (WKWebView / WebView2) | Plain DOM, no workers | Needs worker setup; known CSP/worker friction in Tauri |
| Phone / small screens | Works | Poor |
| Accessibility | Good (screen-reader support built in) | OK |
| Feel | Clean, fast, standard keybindings | Feels exactly like VS Code (IntelliSense) |
| License | MIT | MIT |

**Recommendation: CodeMirror 6** (`@uiw/react-codemirror`) with Python, JavaScript/TypeScript, Java, C++ and Go syntax modes. Real interview pads (CoderPad and similar) give little autocomplete, so Monaco's IntelliSense isn't a real advantage here, and it would bloat the installer.

## 2. Running code: options
| Option | Languages | Safety | Cost / size | Notes |
|---|---|---|---|---|
| **A. No execution** | any | n/a | none | The interviewer reads the code and asks you to "walk through it with an example". Matches many real interviews. |
| **B. In-browser sandbox** (recommended) | **Python** (Pyodide, WebAssembly), **JavaScript/TypeScript** (Web Worker) | Strong: no file or network access, killed on timeout | Pyodide ~14 MB, downloaded once on first use (the backend caches it in app data so it works offline after that) | Covers the two most common interview languages. |
| C. Local native runtimes | Java, C++, Go… | Weak: runs on your machine with your permissions | Needs the toolchains installed | Same risk as running your own code in an IDE, but **LLM-generated test harnesses would run unsandboxed too**. Not for v1. |
| D. Remote judge (Judge0, Piston…) | many | Their sandbox | Third-party service, cost, sends your code out | Conflicts with the local/private design. No. |

**Recommendation: A for every language, plus B for Python and JS/TS.** Other languages still get the editor; the interviewer just reviews them instead of running them.

## 3. Where problems come from
| Option | Pros | Cons |
|---|---|---|
| **LLM generates a tailored problem** per job + difficulty (statement, examples, signature per language, hidden tests, reference solution) | Fits the role (e.g. "rate limiter" for a backend payments job) | Tests can be wrong |
| **Curated bank** (~40 classic problems with tests, shipped in the repo) | Tests are known-good, scores are comparable over time | Generic; people may have memorised them |
| **Both** (recommended) | The LLM generates; we **validate by running its reference solution against its own tests in the sandbox before the interview**, and fall back to the bank if validation fails | More moving parts |

## 4. How it fits the interview
- New format option on technical/both interviews: **"Include a coding problem"** (one problem, ~20–25 min of a 45–60 min interview), or a new **"Coding"** type for a whole coding session.
- The plan gets a `coding` section. When the interviewer reaches it, the room opens a **split view: transcript + problem on the left, editor on the right**.
- **What the interviewer sees:** every candidate turn carries an editor snapshot (language + code; a diff once the code is long) and the latest run result (`[Run: 3/5 tests passed; failing: empty input]`). Snapshots go in the **user message**, not the system prompt, so prompt caching keeps working.
- **Voice while coding:** hands-free silence detection would cut you off mid-thought while you type, so in the coding phase the mic switches to click-to-talk with a **"Send update"** button that sends your speech plus the current code. Typing a note works too.
- **Base persona additions:** how to give hints without handing over the answer, asking for complexity, asking you to test with an edge case, and never dictating full solutions. Spoken output stays code-free; the interviewer refers to line numbers instead.
- **Data:** `interviews.problem` (JSON), `interview_turns.code_snapshot` + `code_language` + `run_result`, final code saved with the report.

## 5. Grading: rubric v2
Adds a **coding** group used only when a coding section happened: problem understanding & clarifying questions · approach & data structures · **correctness (tests passed, when runnable)** · complexity analysis · code quality & readability · testing & edge cases · communicating while coding. `RUBRIC_VERSION = "v2"`. The progress page already warns when rubric versions differ.

## 6. Suggested build order
1. **Editor + snapshots + interviewer integration + rubric v2, no execution** (option A). Useful on its own.
2. **Problem generation** (structured output) with the bank as fallback.
3. **Sandboxed runs**: Pyodide + JS worker, a test harness, and validation of generated problems.

Roughly 3 PRs. Nothing needs new installs on the dev machine; Pyodide downloads at runtime.

## As built: PR 1 (editor + interviewer integration, 2026-11-18)
- **Formats:** a new `coding` type (≥30 min) and `include_coding` on technical/both. The plan now returns an optional `coding_problem` (statement, examples, constraints, plus **private** hints and expected approach). The candidate only receives the public part (`interviews.problem`, sent over the WebSocket as `{"type":"problem"}`).
- **Editor:** CodeMirror 6 (`frontend/src/components/CodeEditor.tsx`), **lazy-loaded** (a ~260 kB gzipped chunk, only for coding interviews), light/dark aware, no autocomplete (like real pads). Six languages. The draft survives a reload (localStorage per interview).
- **Room:** a split view (problem + editor on the right; stacked under 900 px). "Send code update" sends the code without speech. **Every answer carries the editor contents only if they changed** since the last send, so tokens aren't wasted on repeats. The mic switches to click-to-talk during coding interviews.
- **Interviewer sees** code as `[Editor (lang), with line numbers]` in the candidate's message (not the system prompt, so caching keeps working) and refers to line numbers. Base persona is **v2**, with a Coding section: approach first, short turns while coding, hints mildest first, never dictate code.
- **Grading:** rubric **v2** = v1 + 7 coding dimensions (approach and correctness weighted 1.5×), used only when coding happened; v1 scores stay comparable. The grader gets the problem plus every snapshot and is told no tests were run. The report shows the **final code**.
- Migration `0005`: `interviews.include_coding`/`problem`, `interview_turns.code_snapshot`/`code_language`/`run_result` (the last one is for PR 3).
- **Next:** PR 2 (validated problems + bank), PR 3 (Pyodide/JS runs).

## As built: PR 2 (problems, 2026-11-18)
- **Problem spec** (`backend/src/jobprep/coding/spec.py`): a single function over 10 value types (`int`, `float`, `bool`, `string`, their lists, `int[][]`, `string[][]`) plus JSON tests (`args`, `expected`, `visible`), compared `exact`, `unordered` or `float`. **Starter stubs for all 6 languages are generated from the signature**, so the model never writes signatures and they can't disagree. Names become camelCase outside Python.
- **Generated problems:** the planner returns `args_json`/`expected_json` strings (robust under strict structured output). We parse them and validate structure: ≥5 tests, ≥2 visible, arg count and types, return type, `unordered` only for lists, and that the reference defines the function. If anything fails we **fall back to the bank**, and the reason is kept in the plan as `coding_problem_fallback`.
- **Curated bank** (`coding/bank/{easy,medium,hard}.py`): **24 problems**, 8 per difficulty, several work-flavoured (status-code counting, rate limiter, meeting rooms, LRU cache). Reference solutions are plain Python functions whose source becomes the reference. **CI runs every reference against every test.** The bank prefers problems this user hasn't had yet.
- **Privacy split:** the candidate gets `public_view` (statement, visible examples, signature, starters, source). The interviewer's plan gets that plus hints, expected approach and the reference solution. The **hidden tests live under `plan.problem_private` and never reach any model** (they're for PR 3's runner).
- **Not yet:** running the reference solution of a *generated* problem against its tests, which is PR 3 (the sandbox). Until then, generated problems are structurally valid but their expected outputs are unverified.
- Demo mode now deliberately returns no generated problem, so it exercises the bank fallback.

## As built: PR 3 (sandboxed runs, 2026-11-18)
- **Python:** Pyodide **314.0.7** in a module worker (`frontend/src/runner/pythonWorker.ts`). The backend downloads the core files once from jsDelivr (an allow-list: `pyodide.mjs`, `pyodide.asm.mjs/js/wasm`, `python_stdlib.zip`, `pyodide-lock.json`) into `<data>/runtime/pyodide/314.0.7/` (**13 MB**) and serves them, so it's offline after the first use.
- **JS/TS:** a worker (`jsWorker.ts`). TypeScript is stripped with **sucrase 3.35.1** (no type checking, like most pads). Solutions get a fake `console` whose output is captured.
- **Lockdown:** after the runtime loads, `fetch`, `XMLHttpRequest`, `WebSocket`, `EventSource`, `importScripts`, `Worker`, `indexedDB`, `caches` and friends are replaced with `undefined` (non-writable) on the worker and its prototypes. In Python, `js`/`pyodide.ffi`/`pyodide.http` are blocked in `sys.modules` as a first layer. **Tested in the browser:** `import js`, `run_js`, popping the `sys.modules` block and re-importing `js`, `js.eval("fetch(...)")`, and JS `fetch(...)` all failed, and **zero requests reached the backend**. Remaining gap: dynamic `import()` can still issue a GET, but code in the worker has no access to user data (only the problem's tests), so there's nothing to leak.
- **Timeouts:** 5 s per run (after the runtime loads; 180 s allowed for the first Python download). On timeout the worker is killed and recreated. An infinite loop showed "Timed out" after ~7 s.
- **Run tests UI:** a summary (`4/6 passed · examples · hidden`), every visible example plus the **first failing hidden test** (input, expected, got, or the error with its line number), and captured stdout. Java/C++/Go show a note that they're reviewed rather than run.
- **To the interviewer and grader:** the latest run is attached to the next answer **only if it ran exactly the code being sent**, as `[Test run (python): 4/6 tests passed. Failing input …: expected …, got …]` (stored as `interview_turns.run_result`, validated server-side). The grader weighs the latest run heavily for correctness.
- **Verifying generated problems:** on `start`, a client that can run code (`can_verify`) receives `verify` with the reference solution and tests. It runs them in the Python sandbox and replies `verify_result`. Any failure, timeout or sandbox error switches to a bank problem (the reason is recorded). Verified problems are marked `verified: true`. **Trade-off:** the reference solution passes through the candidate's browser (not displayed). Acceptable for a single-user practice tool; revisit if the app is ever hosted.
- **Bug caught in the browser:** Pyodide 314 loads `pyodide.asm.mjs`, which wasn't in the allow-list. Verification failed safely and fell back to the bank until it was added.

## LeetCode mix (owner request, 2026-11-18)
Owner: problems should mix existing LeetCode problems (companies often use them) with company-tailored ones.
- **Constraint:** LeetCode's problem text is copyrighted and its per-company frequency lists are a Premium feature, so we **don't copy or scrape LeetCode**. Our classic problems are the same well-known problems, **written in our own words**, each linked to the original.
- **Bank is now 36 problems** (12 easy / 13 medium / 11 hard): 34 map to a LeetCode problem (`leetcode: {number, slug, variant}`; `variant` = our I/O differs slightly, e.g. returns a new list). The 2 originals are status-code counting and the rate limiter. New: LC 704, 217, 125, 70, 15, 207, 33, 139, 198, 23, 52, 10. All references are verified in CI.
- **Problem style** per interview (`interviews.problem_style`, migration 0006):
  - **Mix** (default) alternates: after a classic comes a tailored problem and vice versa (first ever is classic).
  - **Classic**: the planner gets a catalog of unused LeetCode-mapped problems at the right difficulty and picks the one that best fits what the company is known to ask (`classic_problem_id`). An invalid pick falls back to a random unused classic.
  - **Tailored**: an original, generated problem resembling real work at the company (verified in the sandbox, bank fallback).
- **UI:** a "Coding problem" picker on New interview, and a **"LeetCode 56"** badge linking to the original (with "(variant)" where relevant).

## Decisions (owner, 2026-11-18)
- **Execution:** run **Python + JS/TS sandboxed in the browser**. Other languages are editor-only, and the interviewer reviews them.
- **Problems:** **both**. Claude tailors the problem to the job and it's validated against its own reference solution; the curated bank is the fallback.
- **Format:** **both**. An "Include a coding problem" option on technical/both, plus a new **"Coding"** interview type.
- **Launch languages:** **Python, JavaScript/TypeScript, Java, C++, Go.** Python and JS/TS are runnable; Java, C++ and Go are editor + review.

## Open questions (resolved above)
- Execution scope: A only, A + B (recommended), or also C?
- Problem source: LLM-tailored, bank, or both (recommended)?
- Languages to offer at launch?
- Coding as a section of technical/both, a separate "Coding" type, or both?
