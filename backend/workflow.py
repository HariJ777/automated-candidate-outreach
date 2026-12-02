from __future__ import annotations

from dataclasses import dataclass, field, asdict
from datetime import datetime, timedelta
from zoneinfo import ZoneInfo
import re

from .providers import CalendarProvider, CalendarSlot, GmailProvider


@dataclass
class Candidate:
    id: str
    name: str
    email: str
    role: str
    verified_details: dict[str, str]
    interviewer_ids: list[str] = field(default_factory=list)
    status: str = "new"
    thread_id: str | None = None
    outreach_draft: dict | None = None
    slot_draft: dict | None = None
    invite_draft: dict | None = None
    offered_slots: list[dict] = field(default_factory=list)
    booked_event_id: str | None = None
    processed_reply_ids: set[str] = field(default_factory=set)
    audit: list[dict] = field(default_factory=list)


class Workflow:
    def __init__(self, gmail: GmailProvider, calendar: CalendarProvider, store=None) -> None:
        self.gmail, self.calendar = gmail, calendar
        self.store = store
        self.candidates: dict[str, Candidate] = {}

    def seed(self) -> Candidate:
        candidate = Candidate("cand-1", "Maya Chen", "maya@example.com", "Senior Product Designer", {"years": "7", "focus": "B2B workflow design"}, ["ava", "noah"])
        self.candidates[candidate.id] = candidate
        self._persist(candidate)
        return candidate

    def _persist(self, c: Candidate) -> None:
        if self.store:
            from dataclasses import asdict
            payload = asdict(c)
            payload["processed_reply_ids"] = list(c.processed_reply_ids)
            self.store.save(c.id, payload)

    def _audit(self, c: Candidate, action: str, payload: dict) -> None:
        c.audit.append({"action": action, "payload": payload, "at": datetime.now().isoformat()})
        self._persist(c)

    def shortlist(self, candidate_id: str) -> dict:
        c = self.candidates[candidate_id]
        c.status = "shortlisted"
        c.outreach_draft = {"subject": f"{c.role} opportunity", "body": f"Hi {c.name},\n\nYour {c.verified_details['years']} years of experience in {c.verified_details['focus']} stood out. We would love to discuss the {c.role} role.\n\nWould you be open to a 30-minute conversation?\n\nBest,\nRecruiting", "approved": False, "version": 1}
        self._audit(c, "outreach_drafted", {"verified_only": True})
        return c.outreach_draft

    def edit_draft(self, candidate_id: str, kind: str, body: str) -> dict:
        c = self.candidates[candidate_id]
        draft = getattr(c, f"{kind}_draft")
        if not draft:
            raise ValueError("draft does not exist")
        draft["body"] = body
        draft["approved"] = False
        draft["version"] += 1
        self._audit(c, f"{kind}_edited", {"version": draft["version"], "approval_invalidated": True})
        return draft

    def approve(self, candidate_id: str, kind: str) -> dict:
        c = self.candidates[candidate_id]
        draft = getattr(c, f"{kind}_draft")
        if not draft:
            raise ValueError("draft does not exist")
        draft["approved"] = True
        draft["approved_snapshot"] = dict(draft)
        self._audit(c, f"{kind}_approved", {"version": draft["version"]})
        if kind == "outreach":
            c.thread_id = self.gmail.send(c.email, draft["subject"], draft["body"])
            c.status = "outreach_sent"
            self._audit(c, "outreach_sent", {"thread_id": c.thread_id})
        elif kind == "slot":
            c.status = "slot_proposal_sent"
            self.gmail.send(c.email, draft["subject"], draft["body"], c.thread_id)
        elif kind == "invite":
            return self._book(c)
        return draft

    def process_reply(self, candidate_id: str, reply_id: str, text: str) -> dict:
        c = self.candidates[candidate_id]
        if reply_id in c.processed_reply_ids:
            return {"duplicate": True, "status": c.status}
        c.processed_reply_ids.add(reply_id)
        lower = text.lower()
        if not any(word in lower for word in ("yes", "interested", "works", "available", "schedule")) and not re.search(r"\b[123]\b", lower):
            c.status = "needs_recruiter_review"
            result = {"classification": "ambiguous", "needs_review": True}
        elif "decline" in lower or "not interested" in lower:
            c.status = "declined"
            result = {"classification": "decline", "needs_review": False}
        else:
            word_selection = {"first": 1, "second": 2, "third": 3}
            match = re.search(r"\b([123])(?:st|nd|rd)?\b", lower)
            selection = int(match.group(1)) if match else next((number for word, number in word_selection.items() if word in lower), None)
            if selection and c.offered_slots:
                selected = c.offered_slots[selection - 1]
                c.invite_draft = {"subject": f"Interview: {c.role}", "body": f"Invite for {c.name} on {selected['label']}", "slot": selected, "approved": False, "version": 1}
                c.status = "invite_pending_approval"
                result = {"classification": "slot_selection", "slot_index": selection, "needs_review": False}
            else:
                c.status = "interested"
                self.propose_slots(candidate_id)
                result = {"classification": "interested", "needs_review": False}
        self._audit(c, "reply_processed", {"reply_id": reply_id, **result})
        return result

    def propose_slots(self, candidate_id: str) -> dict:
        c = self.candidates[candidate_id]
        tz = ZoneInfo("Asia/Kolkata")
        base = datetime(2026, 12, 7, 10, tzinfo=tz)
        slots = []
        for i in range(3):
            start = base + timedelta(days=i)
            end = start + timedelta(minutes=30)
            if self.calendar.availability(c.interviewer_ids, start, end):
                label = f"{start.strftime('%a, %d %b %Y')} · {start.strftime('%I:%M %p').lstrip('0')} IST"
                slots.append({"start": start.isoformat(), "end": end.isoformat(), "timezone": "Asia/Kolkata", "label": label})
        c.offered_slots = slots
        c.slot_draft = {"subject": f"Choose a time for your {c.role} interview", "body": "\n".join(f"{i+1}. {s['label']}" for i, s in enumerate(slots)), "slots": slots, "approved": False, "version": 1}
        self._audit(c, "slots_proposed", {"count": len(slots), "timezone": "Asia/Kolkata"})
        return c.slot_draft

    def _book(self, c: Candidate) -> dict:
        if c.booked_event_id:
            return {"duplicate": True, "event_id": c.booked_event_id}
        slot = c.invite_draft["slot"]
        start, end = datetime.fromisoformat(slot["start"]), datetime.fromisoformat(slot["end"])
        if not self.calendar.availability(c.interviewer_ids, start, end):
            c.status = "slot_conflict"
            self.propose_slots(c.id)
            return {"conflict": True, "status": c.status}
        key = f"{c.id}:{start.isoformat()}"
        c.booked_event_id = self.calendar.create_event(f"Interview: {c.name} / {c.role}", CalendarSlot(start, end, slot["timezone"]), c.interviewer_ids + [c.email], key)
        c.status = "booked"
        self._audit(c, "invite_created", {"event_id": c.booked_event_id, "idempotency_key": key})
        return {"event_id": c.booked_event_id, "status": c.status}

    def view(self, candidate_id: str) -> dict:
        c = self.candidates[candidate_id]
        result = asdict(c)
        result["processed_reply_ids"] = list(c.processed_reply_ids)
        return result
