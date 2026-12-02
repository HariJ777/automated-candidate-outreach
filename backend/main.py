from fastapi import FastAPI, HTTPException
from pydantic import BaseModel

from .providers import DemoCalendar, DemoGmail
from .persistence import StateStore
from .workflow import Workflow
import os

app = FastAPI(title="Automated Candidate Outreach & Scheduling Agent")
gmail, calendar = DemoGmail(), DemoCalendar()
store = StateStore(os.environ["DATABASE_URL"]) if os.environ.get("DATABASE_URL") else None
workflow = Workflow(gmail, calendar, store)
workflow.seed()

class EditRequest(BaseModel):
    body: str

class ReplyRequest(BaseModel):
    reply_id: str
    text: str

@app.get("/health")
def health(): return {"ok": True, "demo": True}

@app.get("/candidates")
def candidates(): return [workflow.view(c.id) for c in workflow.candidates.values()]

@app.post("/candidates/{candidate_id}/shortlist")
def shortlist(candidate_id: str):
    try: return workflow.shortlist(candidate_id)
    except KeyError: raise HTTPException(404, "candidate not found")

@app.patch("/candidates/{candidate_id}/drafts/{kind}")
def edit(candidate_id: str, kind: str, request: EditRequest):
    try: return workflow.edit_draft(candidate_id, kind, request.body)
    except (KeyError, ValueError) as e: raise HTTPException(400, str(e))

@app.post("/candidates/{candidate_id}/approve/{kind}")
def approve(candidate_id: str, kind: str):
    try: return workflow.approve(candidate_id, kind)
    except (KeyError, ValueError) as e: raise HTTPException(400, str(e))

@app.post("/candidates/{candidate_id}/replies")
def reply(candidate_id: str, request: ReplyRequest):
    try: return workflow.process_reply(candidate_id, request.reply_id, request.text)
    except KeyError: raise HTTPException(404, "candidate not found")

@app.post("/candidates/{candidate_id}/propose-slots")
def propose(candidate_id: str): return workflow.propose_slots(candidate_id)

@app.get("/candidates/{candidate_id}")
def candidate(candidate_id: str):
    try: return workflow.view(candidate_id)
    except KeyError: raise HTTPException(404, "candidate not found")
