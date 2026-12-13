"""Connects the steps:

    read -> check -> nothing odd -> approve
                  -> odd -> investigate -> wait for a person -> approve or reject

LangGraph saves progress after each step, so a document can wait for days and
the app can be restarted in between.
"""

import shutil
import sqlite3
import uuid
from pathlib import Path
from typing import Optional, TypedDict

from langgraph.checkpoint.sqlite import SqliteSaver
from langgraph.graph import END, START, StateGraph
from langgraph.types import Command, interrupt

from . import investigator as investigator_agent
from .claude import ClaudeError, ReadError, make_client, read_document
from .models import Document
from .records import load_records
from .rules import check_expense, check_invoice, flag
from .store import Store


class DecisionError(Exception):
    """This decision isn't allowed. The message says why."""


class State(TypedDict, total=False):
    doc_id: str
    read_problem: Optional[str]
    odd: bool
    decision: dict


class Workflow:
    """reader(path, kind) returns (Document, usage). investigate(item, records, history) returns (note, usage)."""

    def __init__(self, folder, reader, investigate=None, records=None):
        self.folder = Path(folder)
        self.uploads = self.folder / "uploads"
        self.uploads.mkdir(parents=True, exist_ok=True)
        self.reader, self.investigator = reader, investigate
        self.records = records or load_records()
        self.store = Store(self.folder / "app.db")
        self.progress = sqlite3.connect(self.folder / "progress.db", timeout=10, check_same_thread=False)
        self.graph = self._build()

    def __enter__(self):
        return self

    def __exit__(self, *_):
        self.store.close()
        self.progress.close()

    def _build(self):
        graph = StateGraph(State)
        for step in (self.read, self.check, self.investigate, self.ask_person, self.finish):
            graph.add_node(step.__name__, step)
        graph.add_edge(START, "read")
        graph.add_edge("read", "check")
        graph.add_conditional_edges("check", lambda s: "investigate" if s["odd"] else "finish", ["investigate", "finish"])
        graph.add_edge("investigate", "ask_person")
        graph.add_edge("ask_person", "finish")
        graph.add_edge("finish", END)
        return graph.compile(checkpointer=SqliteSaver(self.progress))

    # The steps

    def read(self, state):
        item = self.store.get(state["doc_id"])
        try:
            document, usage = self.reader(item["path"], item["kind"])
        except ReadError as error:
            self.store.save_reading(item["id"], None, {"problem": str(error)})
            return {"read_problem": str(error)}
        self.store.save_reading(item["id"], document, {"document": document.model_dump(), "usage": usage})
        return {"read_problem": None}

    def check(self, state):
        item = self.store.get(state["doc_id"])
        order_id = None
        if item["document"] is None:
            flags = [flag("unreadable", state["read_problem"])]
        else:
            history = self.store.history(item["kind"], before=item["id"])
            if item["kind"] == "invoice":
                order_id, flags = check_invoice(item["document"], self.records, history)
            else:
                flags = check_expense(item["document"], item["claim"], self.records, history)
        self.store.save_check(item["id"], order_id, flags)
        return {"odd": bool(flags)}

    def investigate(self, state):
        item = self.store.get(state["doc_id"])
        if self.investigator and item["document"]:
            try:
                history = self.store.history(item["kind"], before=item["id"])
                note, usage = self.investigator(item, self.records, history)
                self.store.save_investigation(item["id"], note, {"note": note, "usage": usage})
            except ClaudeError as error:
                # The flags are enough for a person to decide, so carry on without the note
                self.store.save_investigation(item["id"], None, {"problem": str(error)})
        self.store.move(item["id"], "reading", "waiting", "rules")
        return {}

    def ask_person(self, state):
        # Stops here until decide() is called. Runs again from the top then, so it must not do anything else.
        return {"decision": interrupt({"doc_id": state["doc_id"]})}

    def finish(self, state):
        decision = state.get("decision")
        if decision:
            done = self.store.move(state["doc_id"], "waiting", decision["status"], decision["who"], decision["note"])
        else:
            done = self.store.move(state["doc_id"], "reading", "approved", "rules", "Nothing odd found")
        if not done:
            raise DecisionError("Someone else has already decided on this document.")
        return {}

    # What the app calls

    def _run(self, doc_id, start):
        try:
            self.graph.invoke(start, {"configurable": {"thread_id": doc_id}})
        except ClaudeError as error:
            self.store.move(doc_id, "reading", "failed", "reader", str(error))
        return self.store.get(doc_id)

    def submit(self, path, kind, claim=None, who="unknown", name=None):
        """Take in a document and work on it until it is approved, failed or waiting for a person."""
        if kind not in ("invoice", "expense"):
            raise ValueError(f"kind must be invoice or expense, not {kind!r}")
        doc_id = uuid.uuid4().hex
        copy = self.uploads / f"{doc_id}{Path(path).suffix.lower()}"
        shutil.copyfile(path, copy)
        self.store.add(doc_id, name or Path(path).name, copy, kind, claim, who)
        return self._run(doc_id, {"doc_id": doc_id})

    def retry(self, doc_id, who):
        """Try a failed document again, from the step that failed."""
        if not self.store.move(doc_id, "failed", "reading", who, "Trying again"):
            raise DecisionError("Only failed documents can be tried again.")
        return self._run(doc_id, None)

    def decide(self, doc_id, approve, who, note):
        """Record a person's decision on a waiting document."""
        item, who, note = self.store.get(doc_id), who.strip(), note.strip()
        if item["status"] != "waiting":
            raise DecisionError(f"This document is {item['status']}, not waiting for a decision.")
        if not who:
            raise DecisionError("Enter your name.")
        if not note:
            raise DecisionError("Write a short reason for the log.")
        if item["claim"] and item["claim"]["employee"].casefold() == who.casefold():
            raise DecisionError("You can't decide on your own expense claim.")
        decision = {"status": "approved" if approve else "rejected", "who": who, "note": note}
        return self._run(doc_id, Command(resume=decision))


def open_with_claude(folder, investigate=True):
    """The real thing. Needs an API key."""
    client = make_client()
    return Workflow(
        folder,
        reader=lambda path, kind: read_document(client, path, kind),
        investigate=(lambda *case: investigator_agent.investigate(client, *case)) if investigate else None,
    )


def tokens_used(store):
    """Tokens used so far, by model."""
    totals = {}
    for item in store.list():
        for entry in store.audit(item["id"]):
            usage = entry["detail"].get("usage")
            if usage and usage.get("model"):
                row = totals.setdefault(usage["model"], {"input_tokens": 0, "output_tokens": 0})
                for key in row:
                    row[key] += usage[key]
    return totals
