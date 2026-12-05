"""View models returned by the Chat API to the presentation layer."""

from dataclasses import dataclass


@dataclass(frozen=True)
class ChatUser:
    name: str
    email: str
    role: str
    department: str
    initials: str


@dataclass(frozen=True)
class ChatSource:
    title: str
    location: str


@dataclass(frozen=True)
class ChatMessage:
    role: str
    content: str
    sources: tuple[ChatSource, ...] = ()


@dataclass(frozen=True)
class ChatConversation:
    id: str
    title: str
    preview: str
    updated: str
    messages: tuple[ChatMessage, ...] = ()