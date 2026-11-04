from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware

from .config import FRONTEND_URL
from .routers import academics, agent, ai, alerts, calendar, competency, dashboards, ingest, kanban, me, meetings, reports, roadmap
from .routers import evaluation
from .routers import cohort
from .routers import teams
app = FastAPI(title="Annual Report Portal API")

@app.get("/")
def root():
    return {
        "message": "Annual Report Portal API is running",
        "status": "ok",
        "docs": "/docs"
    }
app.add_middleware(
    CORSMiddleware,
    allow_origins=[FRONTEND_URL, "http://127.0.0.1:5173"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)


@app.get("/health")
def health():
    return {"status": "ok"}


app.include_router(me.router)
app.include_router(academics.router)
app.include_router(alerts.router)
app.include_router(meetings.router)
app.include_router(dashboards.router)
app.include_router(ingest.router)
app.include_router(reports.router)
app.include_router(ai.router)
app.include_router(agent.router)
app.include_router(calendar.router)
app.include_router(kanban.router)
app.include_router(competency.router)
app.include_router(roadmap.router)
app.include_router(evaluation.router)
app.include_router(cohort.router)
app.include_router(teams.router)