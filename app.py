"""The web page. It only talks to the backend, never to Gemini or the database."""

import os
from html import escape

import requests
import streamlit as st

API_URL = os.environ.get("API_URL", "http://127.0.0.1:8000")
SECTIONS = [("missing", "Missing", "red"), ("partly_met", "Partly met", "orange"), ("met", "Met", "green")]
COLOURS = {"met": "#1a7f4b", "partly_met": "#b7791f"}


def call(method: str, path: str, **kwargs):
    """Call the backend. On a problem, show the message and return None."""
    token = st.session_state.get("token")
    headers = {"Authorization": f"Bearer {token}"} if token else {}
    try:
        response = requests.request(method, API_URL + path, headers=headers, timeout=600, **kwargs)
    except requests.RequestException:
        st.error("The backend is not reachable. Is it running?")
        return None
    if response.status_code == 401 and token:
        st.session_state.clear()
        st.rerun()
    if not response.ok:
        try:
            detail = response.json()["detail"]
        except (ValueError, KeyError):
            detail = "Something went wrong on the server."
        if isinstance(detail, list):  # FastAPI returns a list when a field is not valid
            detail = " ".join(f"{problem['loc'][-1]}: {problem['msg']}." for problem in detail)
        st.error(detail)
        return None
    return response.json() if response.content else True


def login_page():
    st.title("Match Checker")
    st.write("Compare a resume with a job post. Every match shows the resume line that proves it.")
    with st.form("login"):
        username = st.text_input("Username")
        password = st.text_input("Password", type="password", help="At least 8 characters")
        left, right = st.columns(2)
        log_in = left.form_submit_button("Log in", type="primary", use_container_width=True)
        sign_up = right.form_submit_button("Create account", use_container_width=True)
    if log_in or sign_up:
        body = {"username": username, "password": password}
        if sign_up and not call("POST", "/register", json=body):
            return
        answer = call("POST", "/login", json=body)
        if answer:
            st.session_state.token = answer["token"]
            st.session_state.username = username.strip().lower()
            st.rerun()


def proof_box(line: str, number: int, verdict: str):
    st.html(
        f'<div style="border-left:4px solid {COLOURS[verdict]};background:{COLOURS[verdict]}1f;'
        f'padding:8px 12px;border-radius:4px"><b>Line {number}</b>&nbsp; {escape(line)}</div>'
    )


def show_item(item: dict):
    with st.container(border=True):
        kind = "Must have" if item["importance"] == "must_have" else "Good to have"
        st.text(item["text"])
        st.caption(kind)
        if item["proof"]:
            proof_box(item["proof"], item["line_number"], item["verdict"])
        st.text(item["reason"])


def show_resume(result: dict):
    verdicts = {}
    for item in result["items"]:
        if item["line_number"] and verdicts.get(item["line_number"]) != "met":
            verdicts[item["line_number"]] = item["verdict"]
    st.caption("Green lines prove a met requirement. Amber lines prove a partly met one.")
    rows = []
    for number, line in enumerate(result["resume_lines"], 1):
        colour = COLOURS.get(verdicts.get(number))
        style = f"background:{colour}33;border-left:4px solid {colour}" if colour else "border-left:4px solid transparent"
        rows.append(f'<div style="{style};padding:3px 10px">{number}. {escape(line)}</div>')
    st.html("".join(rows))


def show_check(check: dict):
    result = check["result"]
    st.header(check["title"], anchor=False)
    counts = {verdict: [i for i in result["items"] if i["verdict"] == verdict] for verdict, _, _ in SECTIONS}
    columns = st.columns(4)
    columns[0].metric("Score out of 100", check["score"], help="Must haves count double. Partly met counts half.")
    for column, (verdict, label, _) in zip(columns[1:], reversed(SECTIONS)):
        column.metric(label, len(counts[verdict]))

    requirements_tab, resume_tab, job_tab = st.tabs(["Requirements", "Resume with proof", "Job post"])
    with requirements_tab:
        for verdict, label, colour in SECTIONS:
            st.subheader(f":{colour}[{label}] ({len(counts[verdict])})", anchor=False)
            if not counts[verdict]:
                st.caption("None")
            for item in sorted(counts[verdict], key=lambda i: i["importance"] != "must_have"):
                show_item(item)
    with resume_tab:
        show_resume(result)
    with job_tab:
        st.text(check["job_post"])

    if st.button("Delete this check") and call("DELETE", f"/checks/{check['id']}"):
        st.session_state.check_id = None
        st.rerun()


def load_upload():
    file = st.session_state.upload
    if file:
        answer = call("POST", "/resume-text", files={"file": (file.name, file.getvalue())})
        if answer:
            st.session_state.resume = answer["text"]


def new_check_page():
    st.header("New check", anchor=False)
    title = st.text_input("Name for this check", placeholder="Company and role")
    left, right = st.columns(2)
    with left:
        st.file_uploader("Upload a resume", type=["pdf", "docx", "txt"], key="upload", on_change=load_upload)
        resume = st.text_area("Resume text", key="resume", height=320, help="Each line here can be used as proof.")
    with right:
        job_post = st.text_area("Job post", key="job_post", height=440)
    if st.button("Check match", type="primary"):
        with st.spinner("Reading the job post and checking the resume. This can take a minute."):
            check = call("POST", "/checks", json={"title": title, "resume": resume, "job_post": job_post})
        if check:
            st.session_state.check_id = check["id"]
            st.rerun()


def open_check(check_id: int | None):
    st.session_state.check_id = check_id


def sidebar():
    with st.sidebar:
        st.write("Logged in as", st.session_state.username)
        st.button("New check", type="primary", use_container_width=True, on_click=open_check, args=(None,))
        st.subheader("History", anchor=False)
        for check in call("GET", "/checks") or []:
            label = f"{check['title']} ({check['score']}), {check['created_at'][:10]}"
            st.button(label, key=f"check_{check['id']}", use_container_width=True, on_click=open_check, args=(check["id"],))
        st.divider()
        if st.button("Log out", use_container_width=True):
            call("POST", "/logout")
            st.session_state.clear()
            st.rerun()


st.set_page_config(page_title="Match Checker", layout="wide" if "token" in st.session_state else "centered")
if "token" not in st.session_state:
    login_page()
else:
    sidebar()
    selected = st.session_state.get("check_id")
    if selected is None:
        new_check_page()
    else:
        saved = call("GET", f"/checks/{selected}")
        if saved:
            show_check(saved)
