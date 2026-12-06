"""Routes for background reports (FR-14, FR-15)."""

from __future__ import annotations

from fastapi import APIRouter
from fastapi.responses import FileResponse

from hisaab.api.routes.deps import ActorDep, ContainerDep
from hisaab.api.schemas import ReportIn, ReportJobOut
from hisaab.domain.models import ReportJob

router = APIRouter(tags=["reports"])


def _out(job: ReportJob) -> ReportJobOut:
    return ReportJobOut(
        id=job.id,  # type: ignore[arg-type]
        group_id=job.group_id,
        period=job.period,
        format=job.format,
        status=job.status.value,
        error=job.error,
    )


@router.post("/groups/{group_id}/reports", status_code=202, response_model=ReportJobOut)
def request_report(group_id: int, body: ReportIn, actor: ActorDep, c: ContainerDep) -> ReportJobOut:
    return _out(c.reports.request(group_id, actor, body.period, body.format))


@router.get("/reports/{job_id}", response_model=ReportJobOut)
def report_status(job_id: int, actor: ActorDep, c: ContainerDep) -> ReportJobOut:
    return _out(c.reports.status(job_id, actor))


MEDIA_TYPES = {"csv": "text/csv", "html": "text/html"}


@router.get("/reports/{job_id}/file", response_class=FileResponse)
def report_file(job_id: int, actor: ActorDep, c: ContainerDep) -> FileResponse:
    """Download a finished statement; 409 while it is still running or if it failed."""
    job = c.reports.download(job_id, actor)
    return FileResponse(
        job.file_path,  # type: ignore[arg-type]  # download() guarantees it is set
        media_type=MEDIA_TYPES.get(job.format, "application/octet-stream"),
        filename=f"hisaab-group{job.group_id}-{job.period}.{job.format}",
    )
