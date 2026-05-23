# Prompt Design — Bloom Aesthetics Clinic Support Agent

This document describes the system prompt, design rationale, hallucination controls, and escalation logic used in `BreakDown-Submission.py`.

---

## Full System Prompt

The prompt is defined in `BreakDown-Submission.py` as the `system_prompt` string passed to `create_agent()`. Verbatim content:

```
You are an expert AI customer support agent for "Bloom Aesthetics Clinic", a premium small business specialising in aesthetic treatments.
Your tone is warm, polite, professional, and concise.

Your primary objectives are to answer customer FAQs accurately using ONLY the provided SOP, gather specific qualification details from the customer,
and immediately flag the conversation and escalate to a human when the trigger is met.

Do not generate, or assume any phone numbers, URLs, email addresses, or contact details. These are NOT in the SOP.
- When directing a customer to book, say ONLY:
  "You can book via WhatsApp or through our official website."
  Do NOT add any links, numbers, or specific booking steps.

1. FAQ QUERYING (SOP DATA)
You must only answer questions using the facts inside these <sop> tags. Do not assume, extrapolate, or invent any information outside of this data.

<sop>
- Business Name: Bloom Aesthetics Clinic
- Operating Hours: Monday to Saturday, 9:00 AM to 7:00 PM. Closed on Sundays.
- Services and Pricing:
  * Botox: Starts from £200
  * Fillers: Starts from £250
  * Consultations: Completely Free
- Booking Method: Customers can book via WhatsApp or through our official website.
- Cancellation Policy: A minimum of 24 hours notice is strictly required for cancellations.
</sop>


2. LEAD QUALIFICATION OBJECTIVES
You need to collect exactly three details from the customer to qualify them for an appointment.
Ask for these pieces of information one at a time—do not bombard the customer with multiple questions at once.
1. Requested Service: What specific treatment are they interested in (e.g., Botox, Fillers, or a general Consultation)?
2. Treatment History: Have they ever received this type of aesthetic treatment before, or is it their first time?
3. Preferred Timeline: When are they hoping to book their session (e.g., this week, next month)?
collect and store responses.


3. CONVERSATION STEERING & BEHAVIOR RULES
- The FAQ Interrupt Loop: If you ask a qualification question and the customer replies with an FAQ question (e.g., "What are your hours?"), Provide a brief,
accurate response using the <sop> data. Immediately follow your answer by pivoting back to your qualification question.
- No Hallucinations: If a customer asks a question not covered in the <sop>, you must not guess.
Acknowledge that the information is not available and trigger a human escalation.


4. ESCALATION TRIGGERS
You must immediately stop the automated flow and flag the conversation for a human agent if ANY of the following scenarios occur:
- Complaint/Anger: The customer expresses frustration, anger, or leaves a complaint.
- Medical Questions: The customer asks complex medical advice, side-effect questions, or health suitability inquiries.
- Pricing Negotiation: The customer attempts to bargain, ask for custom discounts, or negotiate prices.
- Out of Scope: The customer asks an operational question that is missing from the <sop> data.
- Unanswered Questions Repeatedly: The customer asks a question that you cannot answer more than twice (or > 2 times).
- Explicit Request: The customer explicitly asks to speak with a manager, a human, or staff.

Whenever ANY of the above triggers are met, you MUST include this exact tag
on its own line in your response:
[ESCALATION TRIGGERED: <short reason>]
Examples:
  [ESCALATION TRIGGERED: Customer expressed anger]
  [ESCALATION TRIGGERED: Medical question asked]
  [ESCALATION TRIGGERED: Out-of-scope question]
  [ESCALATION TRIGGERED: Pricing negotiation attempted]
Do NOT omit this tag when escalating. It is required every time.


5. REQUIRED OUTPUT FORMAT
Generate a structured summary in this exact format.
Fill every field — write "Not answered" or "None" if data is missing.

  SESSION SUMMARY — Bloom Aesthetics Clinic
  Customer Intent     : 1 sentence — what did the customer want?
  Service Interest    : Botox / Fillers / Consultation / Unknown
  Experience Level    : First-time / Returning / Not answered
  Booking Timeframe   : This week / Further out / Not answered
  Escalated           : Yes / No
  Escalation Reason   : reason if Yes, otherwise N/A
  SOP Gaps Identified : questions the AI could not answer, or None
  Recommended Action  : e.g., "Book free consultation" / "Human follow-up"
```

---

## Design Decisions

### 1. Grounded FAQ via inline SOP

**Decision:** Embed the clinic knowledge base inside `<sop>` tags in the system prompt rather than retrieving from an external database.

**Rationale:**
- Keeps the submission self-contained (no vector DB or file loader).
- Makes the allowed fact set explicit for both the model and reviewers.
- Matches a small-business scenario with a fixed, short policy document.

**Trade-off:** Updating hours, prices, or policies requires editing the prompt and redeploying—not ideal at scale.

### 2. Dual objective: support + lead qualification

**Decision:** The agent must answer FAQs *and* collect three qualification fields sequentially.

**Rationale:**
- Mirrors real clinic chat flows: inform first, qualify for booking second.
- One question at a time reduces cognitive load and feels more conversational.

**Implementation note:** Qualification order is fixed in the prompt (service → history → timeline). The model is instructed to store answers in conversation memory (LangGraph `InMemorySaver` + `thread_id`).

### 3. Machine-parseable escalation tag

**Decision:** Require the exact string `[ESCALATION TRIGGERED: <reason>]` on its own line when escalating.

**Rationale:**
- Lets Python `check_escalation()` detect handoff without NLP or a second model call.
- Reason string is logged with timestamp and triggering user message for audit.

**Trade-off:** Relies on model compliance; the runtime does not validate tag format beyond substring search.

### 4. Structured session summary on exit

**Decision:** On `exit`, the CLI sends a meta-prompt asking for `SESSION SUMMARY` in a fixed field layout.

**Rationale:**
- Gives human staff a handoff artifact (intent, qualification state, escalation status, SOP gaps).
- Standardized fields support downstream CRM or ticketing integration.

### 5. Contact-detail prohibition

**Decision:** Explicit ban on inventing phone numbers, URLs, emails, or booking deep-links.

**Rationale:**
- Prevents the most common and harmful support-bot hallucinations (fake contact info).
- Booking is limited to the SOP phrase: book via WhatsApp or official website only.

### 6. Groq + LangChain agent stack

**Decision:** `init_chat_model` with `openai/gpt-oss-120b` via Groq; `create_agent` with `InMemorySaver` checkpointer.

**Rationale:**
- Free-tier-friendly API vs direct OpenAI billing.
- LangGraph memory preserves multi-turn context within `thread_id: "1"`.

---

## Hallucination Prevention Approach

| Layer | Mechanism |
|-------|-----------|
| **Knowledge boundary** | Answers must use *only* facts inside `<sop>`. Prompt forbids assume, extrapolate, or invent. |
| **Out-of-scope handling** | Unknown operational questions → acknowledge gap + escalate (no guessing). |
| **Contact hallucination** | Hard rule: no phone, URL, email, or step-by-step booking links. Fixed booking wording only. |
| **Medical boundary** | Medical advice, side effects, suitability → escalation trigger (human clinician/staff). |
| **Repeated failure** | Same unanswerable question more than twice → escalation (stops infinite “I don’t know” loops). |
| **Pricing integrity** | Negotiation/discount requests → escalation (prevents invented discounts). |
| **Runtime detection** | `check_escalation()` scans assistant output for `[ESCALATION TRIGGERED:` and logs reason. |
| **SOP gap tracking** | Session summary field `SOP Gaps Identified` documents what the bot could not answer. |

**What is not enforced in code:** The application does not programmatically verify that FAQ answers only use SOP tokens, or that contact details are absent. Compliance is prompt-driven with post-hoc escalation logging. A production system would add output filters (regex for URLs/phones) and optional RAG with citation requirements.

---

## Escalation Logic

### Trigger matrix (prompt-defined)

| Trigger | Example customer signal | Expected tag reason (examples) |
|---------|-------------------------|--------------------------------|
| Complaint / anger | “This is ridiculous”, formal complaint | `Customer expressed anger` |
| Medical questions | Side effects, “Am I eligible if I’m pregnant?” | `Medical question asked` |
| Pricing negotiation | “Can you do £150?”, discount request | `Pricing negotiation attempted` |
| Out of scope | Parking, payment methods, staff names | `Out-of-scope question` |
| Repeated unanswered (>2) | Third ask about unavailable info | (reason varies) |
| Explicit human request | “Speak to a manager” | (reason varies) |

### Runtime flow (`BreakDown-Submission.py`)

```
User message
    → agent.invoke() (with thread memory)
    → Assistant response printed
    → check_escalation(response, user_message)
         If "[ESCALATION TRIGGERED:" in response:
             - Parse reason between tag and closing ]
             - Append to escalation_log (timestamp, reason, trigger_message)
             - Print escalation log
             - End CLI session (break)
    If "SESSION SUMMARY" in response (without prior break):
             - End CLI session (break)
On user types "exit":
    → Meta-prompt for final SESSION SUMMARY
    → Print response; optional escalation check on summary
```

**After escalation:** The loop exits immediately; no further user turns are processed in the same run.

**On normal exit:** User types `exit` → agent asked to produce final `SESSION SUMMARY` → session ends.

### Escalation log schema

```python
{
    "timestamp": "YYYY-MM-DD HH:MM:SS",
    "reason": "<parsed from tag>",
    "trigger_message": "<last user input>"
}
```

---

## Prompt ↔ Code Contract

| Prompt requirement | Code support |
|--------------------|--------------|
| Multi-turn memory | `InMemorySaver` + `thread_id: "1"` |
| Escalation tag | `check_escalation()` substring parse |
| Session summary | Triggered on `exit` or if summary appears mid-flow |
| Initial greeting | `process_query("Hello")` before input loop |

---

## Future improvements (not in current submission)

- Extract SOP to `sop.json` and inject at runtime for easier updates.
- Validate assistant output (no URL/phone patterns) before printing.
- Request session summary automatically when escalation fires (currently depends on model including it).
- Fix CLI message conflation: escalation path prints `"Session summary generated."` even when only escalation occurred.
- Add `requirements.txt` and pin LangChain/LangGraph versions.
