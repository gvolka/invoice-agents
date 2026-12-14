"""The review page. Start it with: python -m invoice_agents page"""

import os
import tempfile
from pathlib import Path

import pypdfium2
import streamlit as st

from invoice_agents.claude import MEDIA_TYPES, ClaudeError
from invoice_agents.demo import demo_reader, load_samples
from invoice_agents.records import load_records
from invoice_agents.settings import ROOT
from invoice_agents.workflow import DecisionError, Workflow, open_with_claude

DEMO = os.environ.get("INVOICE_AGENTS_DEMO") == "1"
FOLDER = Path(os.environ.get("INVOICE_AGENTS_DATA") or ROOT / "data" / ("demo" if DEMO else "live"))
STATUS = {"waiting": "Waiting", "approved": "Approved", "rejected": "Rejected", "failed": "Failed", "reading": "Reading"}


def open_workflow():
    """Returns (workflow, problem). Without a key you can still review, but not add documents."""
    if DEMO:
        return Workflow(FOLDER, demo_reader()), None
    try:
        return open_with_claude(FOLDER), None
    except ClaudeError as error:
        def no_reader(path, kind):
            raise error
        return Workflow(FOLDER, no_reader), str(error)


def show_file(path):
    if path.endswith(".pdf"):
        pdf = pypdfium2.PdfDocument(path)
        try:
            for page in pdf:
                st.image(page.render(scale=2).to_pil())
        finally:
            pdf.close()
    else:
        st.image(path)


def show_reading(item):
    doc = item["document"]
    if not doc:
        return
    facts = {"Vendor": doc.vendor, "Invoice number": doc.number, "Date": doc.date, "Order": doc.order_number,
             "Pay to": doc.bank_account, "Total": doc.total}
    if item["claim"]:
        facts |= {"Claimed by": item["claim"]["employee"], "Category": item["claim"]["category"],
                  "Claimed": item["claim"]["amount"]}
    # Not st.table, which renders Markdown: text from a document must not be able to add links or formatting
    st.dataframe({"Detail": list(facts), "Read from document": [str(v) if v else "Not found" for v in facts.values()]},
                 hide_index=True)


def show_log(flow, item):
    with st.expander("Log"):
        rows = [{"Time (UTC)": e["time"][:19].replace("T", " "), "Who": e["who"], "Step": e["step"],
                 "Note": e["detail"].get("note") or e["detail"].get("problem") or ""} for e in flow.store.audit(item["id"])]
        st.dataframe(rows, hide_index=True)


def title(item):
    return f"{item['name']} · {item['document'].total if item['document'] and item['document'].total else 'no total'}"


def review_tab(flow):
    waiting = flow.store.list("waiting")
    if not waiting:
        st.info("Nothing is waiting for a decision.")
        return
    items = {item["id"]: item for item in waiting}
    chosen = st.selectbox(f"{len(waiting)} waiting", items, format_func=lambda i: title(items[i]))
    item = items[chosen]
    left, right = st.columns([1, 1])
    with left:
        show_file(item["path"])
    with right:
        st.subheader("Why it was flagged")
        for problem in item["flags"]:
            st.warning(problem["code"].replace("_", " ").capitalize())
            st.text(problem["message"])
        if item["investigation"]:
            st.subheader("Investigator's note")
            st.text(item["investigation"])
        show_reading(item)
        with st.form(f"decide-{chosen}", clear_on_submit=False):
            who = st.text_input("Your name", key="reviewer")
            note = st.text_input("Reason", key=f"note-{chosen}")
            yes, no = st.columns(2)
            approve = yes.form_submit_button("Approve", width="stretch")
            reject = no.form_submit_button("Reject", width="stretch")
        if approve or reject:
            try:
                done = flow.decide(chosen, approve, who, note)
            except DecisionError as error:
                st.error(str(error))
            else:
                st.session_state.message = f"{done['name']} {done['status']}."
                st.rerun()
        show_log(flow, item)


def add_tab(flow, problem):
    if DEMO:
        st.info("The demo doesn't use Claude, so it can't read new documents.")
        return
    if problem:
        st.warning(problem)
        return
    kind = st.radio("Type", ["invoice", "expense"], format_func=str.capitalize, horizontal=True)
    with st.form("add", clear_on_submit=True):
        file = st.file_uploader("File", type=[s.strip(".") for s in MEDIA_TYPES])
        claim = None
        who = st.text_input("Your name", key="uploader")
        if kind == "expense":
            category = st.selectbox("Category", load_records().policy["limits"])
            amount = st.number_input("Amount claimed", min_value=0.01, step=0.01, format="%.2f")
            claim = {"employee": who.strip(), "category": category, "amount": f"{amount:.2f}"}
        sent = st.form_submit_button("Check it")
    if not sent:
        return
    if not file or not who.strip():
        st.error("Choose a file and enter your name.")
        return
    with tempfile.TemporaryDirectory() as folder, st.spinner("Reading"):
        path = Path(folder) / f"upload{Path(file.name).suffix}"
        path.write_bytes(file.getvalue())
        item = flow.submit(path, kind, claim, who.strip(), file.name)
    st.session_state.message = f"{item['name']}: {STATUS[item['status']].lower()}."
    st.rerun()


def all_tab(flow):
    items = flow.store.list()
    if not items:
        st.info("No documents yet.")
        return
    st.dataframe([{
        "Document": i["name"], "Status": STATUS[i["status"]], "Vendor": i["document"].vendor if i["document"] else None,
        "Total": i["document"].total if i["document"] else None, "Order": i["order_id"],
        "Flags": ", ".join(f["code"].replace("_", " ") for f in i["flags"]),
    } for i in items], hide_index=True)
    by_id = {i["id"]: i for i in items}
    chosen = st.selectbox("Show log for", by_id, format_func=lambda i: title(by_id[i]))
    show_log(flow, by_id[chosen])
    if by_id[chosen]["status"] == "failed" and st.button("Try again"):
        flow.retry(chosen, "page")
        st.rerun()


st.set_page_config(page_title="Invoice review", layout="wide")
st.title("Invoice review")
flow, problem = open_workflow()
with flow:
    if DEMO:
        st.caption("Demo with fake documents. Reading is simulated, not done by Claude.")
        if not flow.store.list():
            with st.spinner("Loading the fake documents"):
                load_samples(flow)
    if "message" in st.session_state:
        st.success(st.session_state.pop("message"))
    review, add, everything = st.tabs(["Review", "Add a document", "All documents"])
    with review:
        review_tab(flow)
    with add:
        add_tab(flow, problem)
    with everything:
        all_tab(flow)
