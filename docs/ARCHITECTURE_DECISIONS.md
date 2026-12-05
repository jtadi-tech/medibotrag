Architecture Decisions and Technical Rationale
1. Purpose

This document records the architectural discussions, questions, concerns, trade-offs and decisions that influence the design and evolution of the application.

It captures the reasoning behind architectural choices rather than simply documenting the final implementation.

The intention is to preserve the technical context so future development does not lose the reasoning behind previous decisions.

2. Decision Status Convention

Every architectural decision should have one of the following statuses:

Discussed: A topic or approach has been examined.
Proposed: An approach has been recommended but not finalized.
Accepted: An approach has been explicitly agreed upon.
Implemented: The approach has been implemented and verified.
Superseded: A previous decision has been replaced.

A proposed approach must not be interpreted as an implemented feature.

3. Decision 001: Incremental Architectural Implementation

Status: Accepted

Context

The application initially required a working UI and Chat API without introducing the complete authentication and persistence infrastructure.

Implementing UI, authentication, database persistence and security simultaneously would introduce unnecessary complexity at the initial stage.

Discussion

The implementation should progress layer by layer.

The first phase should establish a functional application foundation. Subsequent phases should introduce authentication, session management, PostgreSQL and authorization without unnecessarily disrupting the existing functionality.

Decision

Adopt incremental implementation.

Proposed implementation sequence:

UI and Chat API.
Authentication foundation.
PostgreSQL and persistence.
Authorization and security hardening.
Production readiness.
Rationale
Reduces initial implementation complexity.
Makes individual layers easier to test.
Helps isolate architectural problems.
Prevents premature infrastructure decisions.
Preserves existing working functionality.
4. Decision 002: Browser-Managed Cookies for Authentication

Status: Proposed

Context

During the authentication discussion, a concern was raised about whether cookies introduce additional client-side resource consumption.

Discussion

Cookies are managed by the browser.

For applicable requests, the browser automatically attaches matching cookies to outgoing HTTP requests.

Application JavaScript does not need to manually retrieve the cookie and attach it to every request.

Cookies do introduce some request overhead because their contents are transmitted with matching requests. This should be controlled by keeping cookies small and appropriately scoped.

Decision

Prefer browser-managed session cookies for the proposed authentication architecture.

Rationale
Avoids manually managing authentication credentials in JavaScript.
Integrates naturally with browser HTTP requests.
Works with HTMX requests.
Supports server-managed session architecture.
Considerations
Cookie size should remain small.
Cookie scope should be restricted appropriately.
CSRF protection must be addressed.
Secure transport must be enforced in production.
5. Decision 003: HttpOnly Is Not the Same as HTTPS

Status: Accepted

Context

A clarification was requested about whether implementing HttpOnly cookies means that the application communicates over HTTP rather than HTTPS.

Discussion

HttpOnly and HTTPS operate at different layers.

HttpOnly is a browser cookie access restriction.

HTTPS is HTTP communication protected by TLS encryption.

They are complementary security mechanisms.

Decision

Use HttpOnly cookies for session confidentiality against JavaScript access and HTTPS for production transport security.

Proposed Cookie Configuration
http
Set-Cookie: session_id=<opaque-session-id>;
            HttpOnly;
            Secure;
            SameSite=Lax;
            Path=/

Rationale
HttpOnly reduces exposure of session cookies to JavaScript.
Secure prevents cookie transmission over unencrypted HTTP.
SameSite provides additional cross-site request protection.
HTTPS protects communication between browser and server.
Important Clarification

HttpOnly does not encrypt a cookie.

It does not prevent the browser from sending the cookie with matching requests.

It does not independently prevent CSRF attacks.

6. Decision 004: Use HTMX for HTML-Driven Interactions

Status: Discussed / Existing Implementation

Context

HTMX was mentioned as part of the Phase 1 implementation.

A clarification was needed about its purpose and its relationship with the rest of the application.

Discussion

HTMX allows HTML elements to initiate HTTP requests and update portions of the page using server responses.

It reduces the need for extensive JavaScript-based client-side interaction.

However, HTMX does not replace:

Backend APIs.
Authentication.
Authorization.
Session management.
Database persistence.
Decision

Retain HTMX as the UI interaction mechanism in the current architecture.

Keep business logic and security responsibilities in the backend.

Rationale
Simplifies browser-to-server interaction.
Supports server-rendered HTML responses.
Reduces unnecessary client-side JavaScript.
Keeps UI interactions separate from authentication and persistence.
Security Considerations

HTMX requests are still HTTP requests.

They must be subject to the same authentication, authorization, input validation and CSRF protections as other requests.

7. Decision 005: Prefer Server-Managed Sessions

Status: Proposed

Context

The authentication architecture needs a mechanism to maintain authenticated user state across requests.

Discussion

One possible approach is storing authentication tokens in browser-accessible storage.

Another is using an opaque session identifier in a browser-managed cookie while maintaining session state on the backend.

Decision

Prefer server-managed sessions with opaque session identifiers stored in HttpOnly cookies.

Rationale
Keeps session credentials inaccessible to ordinary JavaScript.
Allows backend-controlled session expiration.
Supports server-side session revocation.
Separates browser identity references from session validation logic.
Proposed Flow
User submits login credentials.
Backend validates the credentials.
Backend creates a session.
Backend sends an HttpOnly session cookie.
Browser automatically includes the cookie in subsequent applicable requests.
Backend validates the session before granting access to protected resources.
Logout invalidates the session.
Open Questions
Where should sessions be persisted?
What should the session expiration policy be?
Should session renewal be supported?
How should concurrent sessions be handled?
8. Decision 006: Introduce PostgreSQL as a Separate Implementation Phase

Status: Proposed

Context

The initial implementation intentionally excludes PostgreSQL and real authentication.

However, persistent user and session management will eventually require a database-backed architecture.

Decision

Introduce PostgreSQL as a separate implementation phase rather than coupling it prematurely to Phase 1.

Proposed Responsibilities
User persistence.
Session persistence.
Application data persistence.
Database migrations.
Data access abstraction.
Rationale
Keeps the initial implementation lightweight.
Allows authentication design to be considered independently.
Provides a clear boundary between application logic and persistence.
Makes database integration easier to test.
Open Questions
Database schema.
Session table structure.
Migration tooling.
Connection management.
Transaction boundaries.
9. Decision 007: Separate Authentication from Authorization

Status: Proposed

Context

The application will eventually need to protect resources and restrict access based on user identity and permissions.

Discussion

Authentication and authorization are related but different responsibilities.

Authentication answers:

"Who is the user?"

Authorization answers:

"What is this user allowed to do?"

Decision

Keep authentication and authorization as distinct backend responsibilities.

Rationale
Prevents authentication logic from becoming coupled to business permissions.
Makes protected resource policies easier to maintain.
Allows authorization rules to evolve independently.
Improves testability.
10. Decision 008: Chat API Owns All View Data (No Mocks or Seeds in the UI)

Status: Accepted

Date: 2025-12-05

Context

Incremental phases should not require redesigning the Phase 1 UI. At the same time, mock users, seeded users and placeholder conversations must not live in templates or static presentation code. Development data must follow the same delivery path as production data.

Discussion

If Jinja or static assets import mock modules, every later phase leaks persistence and auth into the UI layer.

Seed users belong to database initialization or management commands, not to the presentation tree.

The user sees whatever the Chat API (route handler plus service) puts in template context.

Decision

Lock the following rules:

Templates and partials render only handler-supplied context. No mock, seed or ORM imports in the UI layer.
Mock and seeded data are served only through Chat API / controller code paths that call services or repositories.
Phase 2+ replaces mock service implementations with PostgreSQL-backed implementations without changing template markup or HTMX contracts.
Sidebar nav_items, user profile fields and conversation lists are assembled on the server per request (later: per UserContext and role).

Rationale

Preserves a stable presentation layer across phases.
Keeps seed and mock concerns testable behind APIs.
Aligns with backend-enforced identity and authorization.
Prevents duplicate sources of truth (mock.py in routes vs templates).

Implementation status

Implemented: presentation routes call app.api.chat only; Phase 1 fixtures are confined to app.api._fixtures.phase1.

Consequences

New UI-facing data requires a handler and service method, not a new template import.
Documentation and reviews should reject mock or seed references under templates/ or static/ except static display copies with no domain data.

11. Cross-Questions and Architectural Concerns

The following questions shaped the architectural discussion:

Question / Concern	Architectural Implication
Do cookies consume client-side resources?	Browser-managed cookies have request overhead, but avoid manual JavaScript token handling.
What is HTMX?	It is an HTML-driven interaction mechanism, not an authentication framework.
Does HttpOnly mean HTTP without SSL?	No. HttpOnly controls JavaScript access; HTTPS protects transport.
Will the browser automatically send cookies?	Yes, for applicable requests according to cookie scope and browser policies.
Should authentication be introduced before PostgreSQL?	The implementation can be staged, but the final session persistence design must account for the database.
Should credentials be stored in localStorage?	Prefer HttpOnly cookies with server-managed sessions instead.
Should all architectural layers be implemented together?	No. Introduce and validate them incrementally.
12. Consolidated Architectural Direction

The current architectural direction is based on the following principles:

Incremental implementation instead of introducing every layer simultaneously.
HTMX for browser-to-server UI interactions.
Backend-controlled authentication and authorization.
Browser-managed HttpOnly session cookies.
HTTPS for production transport security.
Server-managed sessions.
PostgreSQL for persistent application and session data.
Clear separation between authentication and authorization.
Preservation of existing UI and Chat API functionality.
Chat API / services own all view data; UI templates never import mocks or seeds.
13. Future Decision Records

Significant future decisions should be documented using the following template.

ADR-XXX: [Decision Title]

Status: Proposed / Accepted / Implemented / Superseded

Date: YYYY-MM-DD

Context

What problem or architectural requirement led to this decision?

Options Considered

What alternatives were evaluated?

Discussion and Trade-offs

What are the advantages, disadvantages and risks of each option?

Decision

What approach was selected?

Rationale

Why was this approach selected?

Consequences

What changes, constraints or future considerations follow from this decision?

Implementation Status

Has the decision been implemented and verified?

14. Maintenance Guidelines

Update this document whenever:

A new architectural decision is made.
An existing decision is challenged or reconsidered.
A proposed approach is accepted or rejected.
A significant security concern is identified.
An implementation phase changes the architecture.

Keep historical decisions intact when possible.

If an accepted decision is later replaced, mark it as superseded and record the new decision rather than silently rewriting history.