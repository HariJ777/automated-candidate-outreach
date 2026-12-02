from datetime import datetime

from .providers import DemoCalendar, DemoGmail
from .workflow import Workflow


def make_workflow():
    w = Workflow(DemoGmail(), DemoCalendar())
    w.seed()
    w.shortlist("cand-1")
    return w


def test_approval_gate_and_edit_invalidation():
    w = make_workflow()
    assert w.candidates["cand-1"].thread_id is None
    w.approve("cand-1", "outreach")
    assert w.candidates["cand-1"].thread_id
    w.edit_draft("cand-1", "outreach", "edited")
    assert w.candidates["cand-1"].outreach_draft["approved"] is False


def test_ambiguous_reply_routes_to_recruiter():
    w = make_workflow()
    result = w.process_reply("cand-1", "r-1", "Can you tell me more?")
    assert result["needs_review"] is True
    assert w.candidates["cand-1"].status == "needs_recruiter_review"


def test_timezone_and_conflict_recovery_creates_one_event():
    w = make_workflow()
    c = w.candidates["cand-1"]
    w.process_reply(c.id, "r-2", "Yes, interested and available")
    w.approve(c.id, "slot")
    w.process_reply(c.id, "r-3", "the second slot works")
    second = c.invite_draft["slot"]
    w.calendar.conflict_once_for = (datetime.fromisoformat(second["start"]), datetime.fromisoformat(second["end"]))
    assert w.approve(c.id, "invite")["conflict"] is True
    assert c.slot_draft["slots"][0]["timezone"] == "Asia/Kolkata"
    w.approve(c.id, "slot")
    w.process_reply(c.id, "r-4", "the second slot works")
    assert w.approve(c.id, "invite")["status"] == "booked"
    assert w.approve(c.id, "invite")["duplicate"] is True
    assert len(w.calendar.events) == 1


def test_duplicate_reply_is_idempotent():
    w = make_workflow()
    first = w.process_reply("cand-1", "same", "Yes, interested")
    second = w.process_reply("cand-1", "same", "Yes, interested")
    assert first != second
    assert second["duplicate"] is True
