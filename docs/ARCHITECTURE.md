System Architecture
1. Overview

This document describes the application's architecture, its major components, their responsibilities, and the intended evolution of the system.

The application is being developed incrementally, with a preference for clear separation of concerns and minimal coupling between the UI, API, authentication and persistence layers.

The current implementation establishes the UI and Chat API foundation. Authentication and database persistence are planned for subsequent phases.

2. Architectural Goals

The architecture aims to achieve the following:

Keep UI, backend APIs, authentication and persistence responsibilities separate.
Introduce authentication without unnecessarily changing existing UI and Chat API functionality.
Use browser-managed cookies for session handling.
Keep authentication credentials inaccessible to client-side JavaScript.
Introduce PostgreSQL for persistent application and session data.
Keep the application modular and testable.
Support incremental development without prematurely introducing infrastructure that is not yet required.
3. High-Level Architecture
Target Architecture

The following represents the intended architecture, not the current implementation.

mermaid
flowchart TB
    Browser["Browser"]
    UI["UI Layer"]
    HTMX["HTMX"]
    API["Backend / Chat API"]
    Auth["Authentication Layer"]
    Session["Session Management"]
    Authz["Authorization Layer"]
    DB["PostgreSQL"]
    Chat["Chat / Business Logic"]

    Browser --> UI
    UI --> HTMX
    HTMX --> API
    API --> Auth
    Auth --> Session
    Session --> DB
    Auth --> Authz
    Authz --> Chat
    Chat --> DB

Architectural Layers
Layer	Responsibility
UI	User interaction and presentation
HTMX	Browser-to-server interaction and partial page updates
Chat API	Handles chat-related requests
Authentication	Establishes and verifies user identity
Session Management	Creates, validates, expires and revokes sessions
Authorization	Determines access to protected resources
Persistence	Stores application data in PostgreSQL
4. Component Responsibilities
4.1 UI Layer

The UI is responsible for rendering the application and collecting user input.

Responsibilities:

Display application pages and components.
Collect user input.
Display Chat API responses.
Handle loading and error states.
Initiate requests through the selected interaction mechanism.

The UI should not be responsible for determining whether a user is authenticated or authorized.

Those decisions belong to the backend.

4.1.1 UI Data Boundary (Locked Rule)

Status: Accepted

Templates, partials, static assets and client-side presentation scripts must not import or define application data sources.

The UI layer must not:

Import mock modules, seed data, database clients or ORM models.
Decide which user, role, department or conversation list is shown based on hard-coded fixtures in templates.
Call PostgreSQL or embed seed-user knowledge in Jinja.

The UI only renders context supplied by the request handler (for example user, conversations, messages, nav_items).

All data, including development placeholders and seeded users, is produced behind the Chat API / controller boundary (services, repositories or a dedicated view-data layer called from routes). Seed commands and migrations run in the backend only; they are never referenced from templates.

Phase 1 fixtures live in app.api._fixtures.phase1 and are exposed only through app.api.chat. Presentation routes import app.api.chat only.

4.1.2 Sidebar Navigation Placeholders

The sidebar lists four items. Only Conversations is functional in Phase 1.

Item	Phase 1 behavior	Intended later use
Conversations	Active chat workspace	Chat history and new conversations
Documents	Placeholder link	Future browse of authorized document libraries
Guidelines	Placeholder link	Future policy and clinical guideline corpora
Protocols	Placeholder link	Future department protocols and pathways

Role-based navigation (Phase 5+): the backend builds nav_items per authenticated user. For example, clinical roles may see Guidelines and Protocols; billing may emphasize Documents; some items may be omitted entirely. Templates keep a single loop over nav_items; only the list content changes. No role checks in Jinja.

4.2 HTMX Layer

HTMX provides HTML-driven HTTP interactions.

Responsibilities:

Initiate requests from HTML elements.
Send user input to backend endpoints.
Receive HTML or other supported responses.
Update relevant portions of the UI.
Reduce unnecessary client-side JavaScript.

HTMX is an interaction mechanism, not an authentication or persistence framework.

The backend remains responsible for security and business logic.

4.3 Chat API Layer

The Chat API handles chat-related requests and coordinates the relevant application logic.

In this codebase, Chat API responsibilities live in presentation route modules and future app/api endpoints: they accept HTTP requests, invoke services, and return HTML or JSON. They are the only layer that assemble view context for the UI.

Responsibilities:

Accept incoming chat and page requests.
Validate request payloads.
Resolve the current user, conversations, messages and navigation from services (PostgreSQL, sessions, authorization), never from templates.
Execute chat-related business logic.
Return appropriate responses (full pages or HTMX fragments).
Integrate with authentication and authorization once those layers are introduced.
Expose seeded or mock data only through the same handlers/services used in production-shaped code paths during development.

Existing Chat API request/response contracts (URLs, HTMX targets, partial shapes) should remain stable while subsequent architectural layers are added. Implementation behind those endpoints may change from mocks to database-backed services without redesigning the UI.

4.4 Authentication Layer

Status: Planned

The authentication layer will establish the identity of users.

Responsibilities:

Handle login and logout.
Validate user credentials.
Establish authenticated sessions.
Verify session validity on protected requests.
Handle authentication failures.

Authentication should be implemented server-side.

4.5 Session Management

Status: Planned

The application is expected to use server-managed sessions with opaque session identifiers stored in browser cookies.

The browser will maintain the session identifier, while the backend will validate it against server-side session state.

Responsibilities:

Create sessions.
Validate sessions.
Manage expiration.
Revoke sessions.
Invalidate sessions during logout.

PostgreSQL is the proposed persistent session store.

The exact session lifecycle and storage design remain to be finalized.

4.6 Authorization Layer

Status: Planned

Authentication establishes who the user is.

Authorization determines what that user is permitted to access.

Responsibilities:

Protect restricted endpoints.
Enforce access rules.
Prevent unauthorized resource access.
Apply user-level permissions where required.

Authorization must always be enforced by the backend.

4.7 PostgreSQL Persistence Layer

Status: Not implemented

PostgreSQL is planned as the application's relational persistence layer.

Potential responsibilities include:

User records.
Session records.
Application data.
Chat-related persistent data, if required.
Relationships between application entities.

Database access should be isolated from UI and presentation concerns.

Database schema, migrations, indexing and transaction requirements will be introduced during the persistence phase.

5. Request and Authentication Flow
5.1 Current Flow

Implemented: Phase 1

mermaid
sequenceDiagram
    participant U as User
    participant B as Browser
    participant H as HTMX
    participant API as Chat API

    U->>B: Interacts with UI
    B->>H: Initiates request
    H->>API: Sends chat request
    API-->>H: Returns response
    H-->>B: Updates UI
    B-->>U: Displays response


There is currently no real authentication or PostgreSQL-backed session management in this flow.

5.2 Intended Authenticated Flow

Planned

mermaid
sequenceDiagram
    participant B as Browser
    participant API as Backend
    participant AUTH as Authentication
    participant DB as PostgreSQL

    B->>API: Login request
    API->>AUTH: Validate credentials
    AUTH->>DB: Verify user
    DB-->>AUTH: User record
    AUTH->>DB: Create session
    AUTH-->>API: Session identifier
    API-->>B: Set HttpOnly session cookie

    B->>API: Protected request + cookie
    API->>AUTH: Validate session
    AUTH->>DB: Retrieve session
    DB-->>AUTH: Session state
    AUTH-->>API: Authentication result
    API-->>B: Protected response


The authenticated request flow must also enforce authorization before accessing protected resources.

6. Cookie and Transport Security

The intended authentication architecture uses browser-managed session cookies.

A proposed production cookie configuration:

http
Set-Cookie: session_id=<opaque-session-id>;
            HttpOnly;
            Secure;
            SameSite=Lax;
            Path=/


Cookie attributes serve different purposes:

Attribute	Responsibility
HttpOnly	Prevents JavaScript access to the cookie
Secure	Restricts cookie transmission to HTTPS
SameSite	Provides cross-site request protections
Path	Controls the cookie's URL path scope

Additional considerations:

Enforce HTTPS in production.
Implement CSRF protection appropriate to the request architecture.
Keep session identifiers opaque and unpredictable.
Avoid storing authentication credentials in localStorage.
Apply appropriate cookie expiration and session invalidation policies.
7. Implementation Roadmap
Phase	Scope	Status
Phase 1	UI and Chat API	Implemented
Phase 2	Authentication foundation	Planned
Phase 3	PostgreSQL integration and persistence	Planned
Phase 4	Authorization and security hardening	Planned
Phase 5	Production readiness	Planned
Phase 1: UI and Chat API

Completed scope:

Initial UI implementation.
HTMX integration.
Chat API connectivity.
Basic request/response flow.

Out of scope:

PostgreSQL.
Real authentication.
Persistent sessions.
Authorization.
Phase 2: Authentication Foundation

Planned scope:

Authentication endpoints.
Credential validation.
Login and logout.
Server-side session creation and validation.
HttpOnly cookie configuration.
Protection of selected API endpoints.

The implementation should preserve the existing UI and Chat API