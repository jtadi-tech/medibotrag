"""Phase 1 fixture store. Not imported outside app.api."""

from app.schemas.chat import ChatConversation, ChatMessage, ChatSource, ChatUser

CURRENT_USER = ChatUser(
    name="Doctor User",
    email="doctor@medibot.local",
    role="doctor",
    department="Clinical",
    initials="DR",
)

CONVERSATIONS: tuple[ChatConversation, ...] = (
    ChatConversation(
        id="conv-hypertension",
        title="Hypertension follow-up",
        preview="Outpatient BP targets and medication review",
        updated="Today",
        messages=(
            ChatMessage(
                role="user",
                content="What is the follow-up protocol after starting a new antihypertensive?",
            ),
            ChatMessage(
                role="assistant",
                content=(
                    "Reassess blood pressure within 2–4 weeks of starting or changing "
                    "therapy. Confirm adherence, review adverse effects, and document "
                    "home readings when available. Escalate sooner if the patient has "
                    "symptoms of hypotension or hypertensive urgency."
                ),
                sources=(
                    ChatSource("Clinical Protocol CP-12: Hypertension", "pp. 4–6"),
                    ChatSource("Outpatient Cardiology Pathway", "section 3.1"),
                ),
            ),
        ),
    ),
    ChatConversation(
        id="conv-mri",
        title="MRI contrast guidance",
        preview="eGFR thresholds before gadolinium",
        updated="Yesterday",
        messages=(
            ChatMessage(
                role="user",
                content="When should we hold gadolinium-based contrast?",
            ),
            ChatMessage(
                role="assistant",
                content=(
                    "Screen renal function before group I agents. Use caution when eGFR "
                    "is below 30 mL/min/1.73m², discuss alternatives with radiology, and "
                    "document shared decision-making for patients on dialysis."
                ),
                sources=(
                    ChatSource("Imaging Safety Manual", "chapter 7"),
                    ChatSource("Nephrology Contrast Advisory", "2024 update"),
                ),
            ),
        ),
    ),
    ChatConversation(
        id="conv-auth",
        title="Insurance pre-authorization",
        preview="Required documents for elective imaging",
        updated="Mon",
        messages=(
            ChatMessage(
                role="user",
                content="Which documents are typically needed for elective MRI pre-authorization?",
            ),
            ChatMessage(
                role="assistant",
                content=(
                    "Most payers request the order, relevant clinic notes, prior imaging "
                    "results, and a statement of medical necessity. Include laterality, "
                    "suspected diagnosis, and why a lower-cost study is insufficient."
                ),
                sources=(ChatSource("Billing Playbook: Imaging Auth", "checklist A"),),
            ),
        ),
    ),
)

NEW_CONVERSATION = ChatConversation(
    id="conv-new",
    title="New conversation",
    preview="Start asking about authorized documents",
    updated="Now",
    messages=(),
)

NAV_ITEMS: tuple[tuple[str, str, str, str], ...] = (
    ("message-square", "Conversations", "/chat", "active"),
    ("files", "Documents", "/chat", ""),
    ("book-open", "Guidelines", "/chat", ""),
    ("clipboard-list", "Protocols", "/chat", ""),
)