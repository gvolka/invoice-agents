"""The review page. Start it with: streamlit run app.py"""

import os
from pathlib import Path

import pypdfium2
import streamlit as st

from invoice_agents.claude import ClaudeError
from invoice_agents.demo import demo_reader, load_samples
from invoice_agents.settings import ROOT
from invoice_agents.workflow import Workflow, open_with_claude

DEMO = os.environ.get("INVOICE_AGENTS_DEMO") == "1"
FOLDER = Path(os.environ.get("INVOICE_AGENTS_DATA") or ROOT / "data" / ("demo" if DEMO else "live"))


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


st.set_page_config(page_title="Invoice review", layout="wide")
st.title("Invoice review")
flow, problem = open_workflow()
with flow:
    if DEMO:
        st.caption("Demo with fake documents. Reading is simulated, not done by Claude.")
        if not flow.store.list():
            with st.spinner("Loading the fake documents"):
                load_samples(flow)
    review_tab(flow)
