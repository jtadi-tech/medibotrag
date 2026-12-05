"""Admin dashboard and document upload."""

import io
import uuid

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import select
from sqlalchemy.exc import OperationalError

from app.authorization.policy import ROLE_ADMIN
from app.core.config import settings
from app.core.passwords import hash_password
from app.db.session import get_engine, get_session_factory
from app.main import create_app
from app.authorization.collections import DocumentCollection
from app.authorization.policy import ROLE_CLINICAL
from app.models.document import Document
from app.models.user import User
from app.services.access_policy import can_access_collection, ensure_default_grants


def _database_available() -> bool:
    try:
        from sqlalchemy import text

        with get_engine().connect() as conn:
            conn.execute(text("SELECT 1"))
        return True
    except OperationalError:
        return False


pytestmark = [
    pytest.mark.postgres,
    pytest.mark.skipif(
        not _database_available(),
        reason="PostgreSQL not available",
    ),
]


@pytest.fixture
def admin_client():
    email = f"admin-{uuid.uuid4()}@test.local"
    password = "admin-test-password"
    session = get_session_factory()()
    user = User(
        email=email,
        password_hash=hash_password(password),
        full_name="Admin Tester",
        role=ROLE_ADMIN,
        department="Executive / IT",
        initials="AT",
        is_active=True,
    )
    session.add(user)
    session.commit()
    ensure_default_grants(session)
    session.close()

    client = TestClient(create_app())
    login = client.post(
        "/login",
        data={"email": email, "password": password},
        follow_redirects=False,
    )
    assert login.status_code == 303

    yield client, email

    cleanup = get_session_factory()()
    db_user = cleanup.scalar(select(User).where(User.email == email))
    if db_user is not None:
        for doc in cleanup.scalars(select(Document)).all():
            if doc.uploaded_by_user_id == db_user.id:
                cleanup.delete(doc)
        cleanup.delete(db_user)
        cleanup.commit()
    cleanup.close()


@pytest.fixture
def doctor_client():
    email = f"doctor-{uuid.uuid4()}@test.local"
    password = "doctor-test-password"
    session = get_session_factory()()
    user = User(
        email=email,
        password_hash=hash_password(password),
        full_name="Doctor Tester",
        role="doctor",
        department="Clinical",
        initials="DT",
        is_active=True,
    )
    session.add(user)
    session.commit()
    session.close()

    client = TestClient(create_app())
    client.post("/login", data={"email": email, "password": password})
    yield client
    cleanup = get_session_factory()()
    db_user = cleanup.scalar(select(User).where(User.email == email))
    if db_user is not None:
        cleanup.delete(db_user)
        cleanup.commit()
    cleanup.close()


def test_admin_dashboard_renders(admin_client) -> None:
    client, email = admin_client
    response = client.get("/admin")
    assert response.status_code == 200
    assert "Administration" in response.text
    assert email in response.text


def test_non_admin_forbidden(doctor_client: TestClient) -> None:
    response = doctor_client.get("/admin")
    assert response.status_code == 403


def test_admin_can_upload_pdf(admin_client, tmp_path, monkeypatch: pytest.MonkeyPatch) -> None:
    from app.core import config as config_module
    from app.core.config import Settings

    client, _email = admin_client
    monkeypatch.setattr(
        config_module,
        "settings",
        Settings(_env_file=None, document_upload_dir=str(tmp_path)),
    )
    csrf = client.cookies.get(settings.csrf_cookie_name)
    pdf_bytes = b"%PDF-1.4\n%\xe2\xe3\xcf\xd3\n1 0 obj\n<<>>\nendobj\n"
    response = client.post(
        "/admin/documents",
        data={
            "title": "Test Protocol",
            "department": "Clinical",
            "access_classification": "clinical_protocols",
            "csrf_token": csrf or "",
        },
        files={
            "upload": ("protocol.pdf", io.BytesIO(pdf_bytes), "application/pdf"),
        },
        follow_redirects=False,
    )
    assert response.status_code == 303
    db = get_session_factory()()
    try:
        document = db.scalar(select(Document).where(Document.title == "Test Protocol"))
        assert document is not None
        assert document.upload_status == "uploaded"
        assert document.ingestion_status == "pending"
        assert document.department == "Clinical"
        assert (tmp_path / document.storage_key).is_file()
    finally:
        db.close()


def test_admin_can_update_access_policy(admin_client) -> None:
    client, _email = admin_client
    csrf = client.cookies.get(settings.csrf_cookie_name)
    response = client.post(
        "/admin/access-policy",
        data={
            "role": ROLE_CLINICAL,
            "collections": [DocumentCollection.GENERAL.value],
            "csrf_token": csrf or "",
        },
        follow_redirects=False,
    )
    assert response.status_code == 303

    db = get_session_factory()()
    try:
        assert (
            can_access_collection(
                db,
                ROLE_CLINICAL,
                DocumentCollection.CLINICAL_PROTOCOLS,
            )
            is False
        )
        assert can_access_collection(db, ROLE_CLINICAL, DocumentCollection.GENERAL) is True
    finally:
        db.close()