from langchain.chat_models import init_chat_model
from langchain.agents import create_agent
from langgraph.checkpoint.memory import InMemorySaver
from pprint import pprint
import os
from dotenv import load_dotenv
import datetime
load_dotenv()
GROQ_API_KEY = os.getenv("GROQ_API_KEY")
#since OpenAI is not free of cost, I am using the OpenAI model through the Groq API
model = init_chat_model(
    model="openai/gpt-oss-120b",
    model_provider="groq",
    api_key=GROQ_API_KEY
)

system_prompt ='''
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
'''

Checkpointer = InMemorySaver()
agent = create_agent(
    model=model,
    system_prompt=system_prompt,
    checkpointer=Checkpointer,
)
config = {"configurable":{
    "thread_id":"1"
}}

escalation_log = []

def process_query(user_input):
    """
    Processes the user's query using the agent and returns the response.
    """
    try:
        current_response = agent.invoke(
            {"messages": [{"role": "user", "content": user_input}]},
            config=config
        )
        final_content = current_response["messages"][-1].content
        return final_content
    except Exception as e:
        return f"An error occurred while processing your request: {e}. Please try again later."

def check_escalation(response_text, user_message):
    """
    Scans agent response for [ESCALATION TRIGGERED: reason] tag.
    Logs the reason + timestamp if found. Returns True if escalated.
    """
    tag = "[ESCALATION TRIGGERED:"
    if tag in response_text:
        start  = response_text.find(tag) + len(tag)
        end    = response_text.find("]", start)
        reason = response_text[start:end].strip() if end != -1 else "Unknown reason"

        log_entry = {
            "timestamp"       : datetime.datetime.now().strftime("%Y-%m-%d %H:%M:%S"),
            "reason"          : reason,
            "trigger_message" : user_message,
        }
        escalation_log.append(log_entry)
        return True
    return False


def print_escalation_log():
    if escalation_log:
        print("\n")
        print("ESCALATION LOG")
        for i, entry in enumerate(escalation_log, 1):
            print(f"       Timestamp : {entry['timestamp']}")
            print(f"       Reason    : {entry['reason']}")
            print(f"       Message   : \"{entry['trigger_message']}\"")



initial_greeting = process_query("Hello")
print(f"Agent: {initial_greeting}")

while True:
    user_input = input("You: ")

    if user_input.lower() == 'exit':
        response = process_query("Please provide the final SESSION SUMMARY for this conversation.")
        print(f"Agent: {response}")
        if "SESSION SUMMARY" in response:
            print("Session summary generated.")
        else:
            print("Agent did not provide a session summary upon exit request.")
        escaltion = check_escalation(response, user_input)
        if escaltion:
          print_escalation_log()
        break

    response = process_query(user_input)
    print(f"Agent: {response}")
    escaltion = check_escalation(response, user_input)
    if escaltion:
      print("Session summary generated.")
      print_escalation_log()
      break
    if "SESSION SUMMARY" in response:
      print("Session summary generated.")
      break
