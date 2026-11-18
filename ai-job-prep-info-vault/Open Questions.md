# Open Questions (for the owner)

Back to [[00 - Project Home]]

Status legend: ❓ open · ✅ answered (the answer is moved into the relevant note and recorded in [[Log]])

## Open
- ✅ **Team-plan credits:** **No.** The Team plan is provided to the owner, who doesn't own it and can't get an API key from it. → [[Cost and Free Model Options]] § Owner's situation
- ✅ **Development model access:** free mode moved into **M1** (#26, #27). **M0 still builds with Claude**, and the owner will get their own access. ⚠️ A Claude *subscription* (Pro) doesn't include API access, so it needs a Console account with prepaid credits (or Max, which includes $100/month). → [[Cost and Free Model Options]]
- ✅ **Docker optional:** yes. The services run natively → [[ADR-007 Local Voice Services]]

## Code editor (2026-11-18) → [[Code Editor]]
- ✅ Run Python + JS/TS sandboxed in the browser; other languages are editor + review
- ✅ Problems: tailored by Claude and validated, with a curated bank as fallback
- ✅ Languages: Python, JS/TS, Java, C++, Go
- ✅ Format: a coding option on technical/both, plus a new "Coding" type

## Answered 2026-11-17
1. ✅ API key, not subscription login. → [[ADR-002 Claude Auth Model]]
2. ✅ No MCP needed to call Claude.
3. ✅ Local Whisper for STT. → [[ADR-004 Speech to Text]]
4. ✅ Local web app first, Tauri later. → [[ADR-003 App Shell]]
5. ✅ **SQLite** instead of Postgres. → [[ADR-005 SQLite]]
6. ✅ TypeScript frontend, Python backend. → [[Architecture Overview]]
7. ✅ Single user for now, accounts maybe later. → [[Data Model]]
8. ✅ v1 technical = spoken technical questions about their work, with no editor. The editor comes later. → [[Interview Flow]]
9. ✅ Claude may search the web for company research. → [[Interviewer Personas]]
10. ✅ Personas are editable, but the user isn't prompted. → [[Interviewer Personas]]
11. ✅ Audio recording is an opt-in option. → [[Data Model]]
12. ✅ The user picks length and difficulty. → [[Interview Flow]]
13. ✅ macOS and Windows. → [[ADR-003 App Shell]]
14. ✅ Create GitHub issues and milestones. → [[Roadmap]]
15. ✅ Owner has a **Team** plan. Linking is explained in [[Cost and Free Model Options]].
16. ✅ Build the provider layer, with a free local mode later. → [[ADR-006 LLM Provider Layer]]

## Asked 2026-11-18 (accounts and hosting)
See [[Accounts and Hosting]] § Questions for the owner: audience (A/B/C), hosting budget, auth provider, holding PII (recordings), domain, and repo or release visibility (which also unblocks auto-updates).
