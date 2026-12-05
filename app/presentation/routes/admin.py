import uuid
from typing import Annotated
from urllib.parse import quote

from fastapi import APIRouter, Depends, File, Form, Request, UploadFile
from fastapi.responses import HTMLResponse, RedirectResponse, Response
from sqlalchemy.orm import Session

from app.api import admin as admin_api
from app.core.config import settings
from app.dependencies.admin import require_admin_user
from app.dependencies.csrf import verify_csrf_form
from app.dependencies.database import get_db
from app.presentation.templating import templates
from app.schemas.user_context import UserContext
from app.services.document_storage import DocumentUploadError, save_upload
from app.services.access_policy import AccessPolicyError, replace_grants_for_role
from app.services.documents import DocumentValidationError, create_document_record
from app.services.ingestion.errors import IngestionServiceError
from app.services.ingestion.jobs import enqueue_ingestion

router = APIRouter(prefix="/admin", include_in_schema=False)


@router.get("", response_class=HTMLResponse)
async def admin_dashboard(
    request: Request,
    db: Session = Depends(get_db),
    admin: UserContext = Depends(require_admin_user),
) -> Response:
    message = request.query_params.get("msg")
    error = request.query_params.get("error")
    return templates.TemplateResponse(
        request=request,
        name="admin/dashboard.html",
        context=admin_api.admin_dashboard_context(
            db,
            admin,
            csrf_token=request.cookies.get(settings.csrf_cookie_name, ""),
            flash_message=message,
            flash_error=error,
        ),
    )


@router.post("/documents", response_class=HTMLResponse)
async def upload_document(
    request: Request,
    title: str = Form(""),
    description: str = Form(""),
    department: str = Form(...),
    access_classification: str = Form(...),
    csrf_token: str = Form(...),
    upload: UploadFile = File(...),
    db: Session = Depends(get_db),
    admin: UserContext = Depends(require_admin_user),
) -> Response:
    verify_csrf_form(request, csrf_token)
    redirect_base = "/admin"
    try:
        storage_key, mime_type, original_filename, size = await save_upload(upload)
        create_document_record(
            db,
            uploader=admin,
            title=title,
            description=description,
            original_filename=original_filename,
            storage_key=storage_key,
            mime_type=mime_type,
            file_size=size,
            department=department,
            access_classification=access_classification,
        )
    except (DocumentUploadError, DocumentValidationError) as exc:
        return RedirectResponse(
            url=f"{redirect_base}?error={quote(str(exc))}",
            status_code=303,
        )
    return RedirectResponse(
        url=f"{redirect_base}?msg=Document+uploaded",
        status_code=303,
    )


@router.post("/access-policy", response_class=HTMLResponse)
async def update_access_policy(
    request: Request,
    role: str = Form(...),
    csrf_token: str = Form(...),
    collections: Annotated[list[str], Form()] = [],
    db: Session = Depends(get_db),
    _admin: UserContext = Depends(require_admin_user),
) -> Response:
    verify_csrf_form(request, csrf_token)
    redirect_base = "/admin"
    try:
        replace_grants_for_role(db, role=role, collections=collections)
    except AccessPolicyError as exc:
        return RedirectResponse(
            url=f"{redirect_base}?error={quote(str(exc))}",
            status_code=303,
        )
    return RedirectResponse(
        url=f"{redirect_base}?msg=Access+policy+updated",
        status_code=303,
    )


@router.post("/documents/{document_id}/ingest", response_class=HTMLResponse)
async def start_document_ingestion(
    request: Request,
    document_id: uuid.UUID,
    csrf_token: str = Form(...),
    db: Session = Depends(get_db),
    admin: UserContext = Depends(require_admin_user),
) -> Response:
    verify_csrf_form(request, csrf_token)
    redirect_base = "/admin"
    try:
        enqueue_ingestion(db, document_id=document_id, requested_by=admin)
    except IngestionServiceError as exc:
        return RedirectResponse(
            url=f"{redirect_base}?error={quote(str(exc))}",
            status_code=303,
        )
    return RedirectResponse(
        url=f"{redirect_base}?msg=Ingestion+queued",
        status_code=303,
    )