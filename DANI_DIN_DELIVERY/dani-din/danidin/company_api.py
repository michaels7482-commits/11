"""Company controls share the existing authenticated owner and CSRF boundary."""
from __future__ import annotations

from fastapi import APIRouter
from pydantic import BaseModel, ConfigDict, Field


class Input(BaseModel):
    model_config = ConfigDict(extra='forbid')


class Work(Input):
    title: str = Field(min_length=1, max_length=200)
    outcome: str = Field(min_length=1, max_length=10000)
    source_ids: list[str] = Field(min_length=1, max_length=10)
    department_id: str = Field(min_length=1, max_length=100)
    project_id: str | None = None
    idempotency_key: str = Field(min_length=1, max_length=300)
    adaptive_profile: str | None = None


class Intake(Input):
    text: str = Field(min_length=1, max_length=20000)
    source_id: str = Field(min_length=1, max_length=200)
    event_id: str = Field(min_length=1, max_length=200)
    device_id: str = Field(default='', max_length=200)
    chat_id: str = Field(default='', max_length=200)
    occurred_at: float | None = None
    project_id: str | None = None
    department_id: str = 'operations'
    source_kind: str = 'chat'


class IntakeDispatch(Input):
    source_ids: list[str] = Field(min_length=1, max_length=10)


class Adapt(Input):
    profile: str
    reason: str = Field(min_length=1, max_length=10000)
    evidence_ids: list[str] = Field(min_length=1, max_length=100)
    expected_revision: int = Field(ge=0)


class BrowserCapture(Input):
    source_id: str = Field(min_length=1, max_length=200)


def register_company(app, engine, owner_dependencies):
    router = APIRouter(prefix='/api/v1/manager', dependencies=owner_dependencies)

    @router.get('/status')
    def status():
        return engine.marathon.status()

    @router.get('/departments')
    def departments():
        return engine.enterprise.departments()

    @router.get('/work')
    def assignments():
        return engine.enterprise.list_assignments()

    @router.post('/work')
    def dispatch(body: Work):
        return engine.enterprise.dispatch(**body.model_dump())

    @router.get('/automations')
    def loops():
        return engine.marathon.loop_status()

    @router.post('/automations')
    def install():
        return engine.marathon.install_loops()

    @router.get('/intake')
    def proposals():
        return engine.intake.proposals()

    @router.post('/intake')
    def ingest(body: Intake):
        return engine.intake.ingest(**body.model_dump())

    @router.post('/intake/{identity}/dispatch')
    def dispatch_intake(identity: str, body: IntakeDispatch):
        # This fact is set only by the existing authenticated owner boundary.
        return engine.intake.dispatch(identity, body.source_ids, owner_authenticated=True)

    @router.post('/roles/{identity}/adapt')
    def adapt(identity: str, body: Adapt):
        return engine.enterprise.adapt(identity, **body.model_dump())

    @router.get('/lessons')
    def lessons():
        return engine.enterprise.lessons()

    @router.get('/sync')
    def sync():
        return engine.intake.snapshot()

    @router.get('/browser')
    def browser_status():
        return engine.independent_browser.status()

    @router.post('/browser')
    async def browser_capture(body: BrowserCapture):
        return await engine.owner_independent_browser(body.source_id)

    app.include_router(router)
