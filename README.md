# Bloom Aesthetics Clinic — AI Support Agent

A command-line customer support agent for **Bloom Aesthetics Clinic**. It answers FAQs from a fixed Standard Operating Procedure (SOP), qualifies leads with three questions (one at a time), escalates to humans when triggers fire, and produces a structured session summary on exit.

Built with **LangChain**, **LangGraph** (in-memory checkpointing), and **Groq** (`openai/gpt-oss-120b`).

---

## Prerequisites

- **Python 3.10+** (recommended)
- A **Groq API key** — [https://console.groq.com](https://console.groq.com)

---

## Setup

1. **Clone or download** this folder.

2. **Create a virtual environment** (recommended):

   ```bash
   python -m venv .venv
   ```

   **Windows (PowerShell):**

   ```powershell
   .\.venv\Scripts\Activate.ps1
   ```

   **macOS / Linux:**

   ```bash
   source .venv/bin/activate
   ```

3. **Install dependencies:**

   ```bash
   pip install -r requirements.txt
   ```

   > Pin versions in production; LangChain APIs evolve quickly.

4. **Configure the API key**

   Create a `.env` file in the project root:

   ```env
   GROQ_API_KEY=your_groq_api_key_here
   ```

   Do **not** commit `.env` to version control.

---

## How to run

From the project directory:

```bash
python BreakDown-Submission.py
```

**Workflow:**

1. The agent sends an **initial greeting** (internal `"Hello"` turn).
2. Type messages at the `You:` prompt.
3. The agent replies using SOP-grounded FAQs and lead qualification.
4. Type **`exit`** to request the final **SESSION SUMMARY** and end the session.

**Escalation:** If the model includes `[ESCALATION TRIGGERED: <reason>]` in a reply, the app logs the event and **ends the session** immediately.

**Example session:**

```
Agent: <greeting>
You: What are your opening hours?
Agent: <hours from SOP> ... <may ask qualification question>
You: exit
Agent: SESSION SUMMARY — Bloom Aesthetics Clinic ...
```

---

## Project layout

| Path | Purpose |
|------|---------|
| `BreakDown-Submission.py` | Agent, CLI loop, escalation logging |
| `prompt_design.md` | Full system prompt, design notes, hallucination & escalation design |
| `test_transcripts/outputs/` | Live API test run logs (one file per scenario) |
| `.env` | `GROQ_API_KEY` (local only, not committed) |
| `requirements.txt` | Python dependencies |

---

## Expected behaviours

| Behaviour | Description |
|-----------|-------------|
| SOP-only FAQs | Hours, pricing bands, booking method, cancellation policy |
| Lead qualification | Service → treatment history → timeline (one question at a time) |
| FAQ interrupt loop | Answer FAQ, then return to pending qualification question |
| No contact hallucination | No invented phone, URL, or email; fixed booking phrase only |
| Escalation triggers | Anger, medical, negotiation, out-of-scope, repeated unknowns, human request |
| Escalation tag | `[ESCALATION TRIGGERED: reason]` parsed and logged |
| Session summary | Structured handoff block on `exit` (or when model emits it) |

See `test_transcripts/outputs/` for recorded test conversations (`*_output.txt` and `all_transcripts_output.txt`).

---

## Dependencies

| Package | Role |
|---------|------|
| `langchain` | `init_chat_model`, `create_agent` |
| `langgraph` | `InMemorySaver` checkpointer for multi-turn state |
| `python-dotenv` | Load `GROQ_API_KEY` from `.env` |
| Groq (via LangChain) | LLM inference for `openai/gpt-oss-120b` |

---

## Trade-offs and known limitations

### Architectural trade-offs

- **SOP in prompt** — Simple and reviewable, but policy changes require code/prompt edits, not a CMS.
- **In-memory only** — `InMemorySaver` does not persist conversations across process restarts or scale to multiple users without unique `thread_id` per session.
- **Single thread ID** — All CLI runs use `thread_id: "1"`; restarting the script without clearing memory can bleed context if the checkpointer were shared globally (fresh process clears this).
- **Tag-based escalation** — Depends on the model emitting the exact tag; no secondary classifier or guardrail model.

### Runtime limitations (current code)

1. **No output validation** — URLs, phone numbers, and non-SOP claims are not blocked programmatically; only prompt instructions apply.
2. **Escalation vs summary messaging** — On escalation, the CLI may print `"Session summary generated."` even when only the escalation tag appeared (misleading log line).
3. **Summary on escalation** — Escalation ends the loop immediately; a final `SESSION SUMMARY` is not always requested unless the model includes it in the same turn.
4. **Error handling** — API failures return a generic string; no retries or rate-limit handling.
5. **Model variability** — Groq/LangChain responses can differ between runs; logs in `test_transcripts/outputs/` reflect one captured run, not golden tests.

### Security

- Keep `GROQ_API_KEY` in `.env` only.
- Do not paste real customer PII into demo runs if logs are shared.

---

## Documentation

- **Prompt & escalation design:** [`prompt_design.md`](prompt_design.md)
- **Test conversation logs:** [`test_transcripts/outputs/`](test_transcripts/outputs/)

---

## License / submission context

This project was prepared as a breakdown submission demonstrating prompt design, grounded support automation, and human handoff patterns for a small aesthetic clinic use case.
