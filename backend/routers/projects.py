import json
import os
from urllib.parse import quote

from fastapi import APIRouter, Depends, UploadFile, status
from fastapi.responses import FileResponse
from sqlmodel import Session
from starlette.background import BackgroundTask

from db import get_session
from models import Project
from schemas.project import ProjectCreate, ProjectRead, ProjectUpdate
from schemas.project_archive import ProjectImportResult
from services import project_export, project_import
from services import projects as projects_service

router = APIRouter(prefix="/api/projects", tags=["projects"])


@router.get("", response_model=list[ProjectRead])
def list_projects(session: Session = Depends(get_session)) -> list[Project]:
    return projects_service.list_projects(session)


@router.post("", response_model=ProjectRead, status_code=status.HTTP_201_CREATED)
def create_project(data: ProjectCreate, session: Session = Depends(get_session)) -> Project:
    return projects_service.create_project(session, data)


# Route littérale avant "/{project_id}" (cf. routers/devices.py).
@router.post("/import", response_model=ProjectImportResult, status_code=status.HTTP_201_CREATED)
def import_project(file: UploadFile, session: Session = Depends(get_session)) -> ProjectImportResult:
    """Importe une archive exportée : crée toujours un NOUVEAU projet (DEC-69)."""
    return project_import.import_project(session, file.file)


@router.get("/{project_id}/export")
def export_project(project_id: int, session: Session = Depends(get_session)) -> FileResponse:
    """Archive zip du projet (`project.json` + sons). Les avertissements (son hors bibliothèque ou
    manquant) sont dans l'en-tête `X-Export-Warnings` (JSON encodé pour l'URL)."""
    project = projects_service.get_project(session, project_id)
    path, warnings = project_export.export_project(session, project_id)
    return FileResponse(
        path,
        media_type="application/zip",
        filename=f"{project.name}.padloom2.zip",
        headers={"X-Export-Warnings": quote(json.dumps(warnings))},
        background=BackgroundTask(os.unlink, path),
    )


@router.get("/{project_id}", response_model=ProjectRead)
def get_project(project_id: int, session: Session = Depends(get_session)) -> Project:
    return projects_service.get_project(session, project_id)


@router.patch("/{project_id}", response_model=ProjectRead)
def update_project(
    project_id: int, data: ProjectUpdate, session: Session = Depends(get_session)
) -> Project:
    return projects_service.update_project(session, project_id, data)


@router.delete("/{project_id}", status_code=status.HTTP_204_NO_CONTENT)
def delete_project(project_id: int, session: Session = Depends(get_session)) -> None:
    projects_service.delete_project(session, project_id)
