"""Placeholder user and conversation data for Phase 1 UI development."""

from dataclasses import dataclass


@dataclass(frozen=True)
class MockUser:
    name: str
    email: str
    role: str
    department: str
    initials: str


@dataclass(frozen=True)
class MockSource:
    title: str
    location: str


@dataclass(frozen=True)
class MockMessage:
    role: str
    content: str
    sources: tuple[MockSource, ...] = ()


@dataclass(frozen=True)
class MockConversation:
    id: str
    title: str
    preview: str
    updated: str
    messages: tuple[MockMessage, ...] = ()


MOCK_USER = MockUser(
    name="Dr. Maya Chen",
    email="maya.chen@medibot.local",
    role="doctor",
    department="Clinical",
    initials="MC",
)

MOCK_CONVERSATIONS: tuple[MockConversation, ...] = (
    MockConversation(
        id="conv-hypertension",
        title="Hypertension follow-up",
        preview="Outpatient BP targets and medication review",
        updated="Today",
        messages=(
            MockMessage(
                role="user",
                content="What is the follow-up protocol after starting a new antihypertensive?",
            ),
            MockMessage(
                role="assistant",
                content=(
                    "Reassess blood pressure within 2–4 weeks of starting or changing "
                    "therapy. Confirm adherence, review adverse effects, and document "
                    "home readings when available. Escalate sooner if the patient has "
                    "symptoms of hypotension or hypertensive urgency."
                ),
                sources=(
                    MockSource("Clinical Protocol CP-12: Hypertension", "pp. 4–6"),
                    MockSource("Outpatient Cardiology Pathway", "section 3.1"),
                ),
            ),
        ),
    ),
    MockConversation(
        id="conv-mri",
        title="MRI contrast guidance",
        preview="eGFR thresholds before gadolinium",
        updated="Yesterday",
        messages=(
            MockMessage(
                role="user",
                content="When should we hold gadolinium-based contrast?",
            ),
            MockMessage(
                role="assistant",
                content=(
                    "Screen renal function before group I agents. Use caution when eGFR "
                    "is below 30 mL/min/1.73m², discuss alternatives with radiology, and "
                    "document shared decision-making for patients on dialysis."
                ),
                sources=(
                    MockSource("Imaging Safety Manual", "chapter 7"),
                    MockSource("Nephrology Contrast Advisory", "2024 update"),
                ),
            ),
        ),
    ),
    MockConversation(
        id="conv-auth",
        title="Insurance pre-authorization",
        preview="Required documents for elective imaging",
        updated="Mon",
        messages=(
            MockMessage(
                role="user",
                content="Which documents are typically needed for elective MRI pre-authorization?",
            ),
            MockMessage(
                role="assistant",
                content=(
                    "Most payers request the order, relevant clinic notes, prior imaging "
                    "results, and a statement of medical necessity. Include laterality, "
                    "suspected diagnosis, and why a lower-cost study is insufficient."
                ),
                sources=(
                    MockSource("Billing Playbook: Imaging Auth", "checklist A"),
                ),
            ),
        ),
    ),
)

NEW_CONVERSATION = MockConversation(
    id="conv-new",
    title="New conversation",
    preview="Start asking about authorized documents",
    updated="Now",
    messages=(),
)

NAV_ITEMS: tuple[tuple[str, str, str], ...] = (
    ("message-square", "Conversations", "active"),
    ("files", "Documents", ""),
    ("book-open", "Guidelines", ""),
    ("clipboard-list", "Protocols", ""),
)
