"""Browser web UI for the ATS Job Application Automator, built with Streamlit.

Run with:
    streamlit run app.py

This opens automatically in your default browser. It runs the exact same
scoring/tailoring/cover-letter pipeline as the CLI (src/ats_automator/cli.py)
and the desktop GUI (src/ats_automator/gui.py) — pick whichever interface you
like, the underlying logic is identical.
"""
from __future__ import annotations

import json
import sys
import tempfile
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent / "src"))

import streamlit as st

from ats_automator.ats_checker import check_ats
from ats_automator.resume_tailor import tailor_until_pass
from ats_automator.cover_letter import generate_cover_letter
from ats_automator.file_loader import load_text
from ats_automator.resume_renderer import render_resume_pdf, TEMPLATES, TEMPLATE_LABELS

st.set_page_config(page_title="ATS Job Application Automator", layout="wide")
st.title("ATS Job Application Automator")
st.caption(
    "Paste or upload your resume and a job description. It scores your resume "
    "like an ATS would, auto-tailors it until it passes, and writes a matching "
    "cover letter."
)

with st.sidebar:
    st.header("Application details")
    candidate = st.text_input("Your name")
    company = st.text_input("Company")
    role = st.text_input("Role")
    threshold = st.slider("Pass threshold (%)", 0, 100, 70)
    max_iterations = st.slider("Max tailoring passes", 1, 10, 3)
    run_clicked = st.button("Run", type="primary", use_container_width=True)


def _text_input_area(label: str, key: str) -> str:
    uploaded = st.file_uploader(
        f"Upload {label} (.txt, .docx, .pdf) — optional, or just paste below",
        type=["txt", "docx", "pdf"],
        key=f"{key}_upload",
    )

    extracted_text = ""
    if uploaded is not None:
        suffix = Path(uploaded.name).suffix
        tmp_path = Path(tempfile.gettempdir()) / f"ats_automator_upload_{key}{suffix}"
        tmp_path.write_bytes(uploaded.getvalue())
        try:
            extracted_text = load_text(tmp_path)
        except Exception as exc:
            st.error(str(exc))

    text_key = f"{key}_text_{uploaded.name if uploaded is not None else 'blank'}"
    return st.text_area(f"{label} text", value=extracted_text, height=320, key=text_key)


col1, col2 = st.columns(2)
with col1:
    st.subheader("Resume")
    resume_text = _text_input_area("resume", "resume")
with col2:
    st.subheader("Job description")
    jd_text = _text_input_area("job description", "jd")

if run_clicked:
    if not resume_text.strip() or not jd_text.strip():
        st.warning("Paste or upload both a resume and a job description first.")
    elif not (candidate.strip() and company.strip() and role.strip()):
        st.warning("Fill in your name, company, and role in the sidebar first.")
    else:
        with st.spinner("Running ATS check..."):
            initial = check_ats(resume_text, jd_text, threshold=threshold)
            if initial.passed:
                tailored_resume, final, iterations = resume_text, initial, 0
            else:
                tailored_resume, final, iterations = tailor_until_pass(
                    resume_text, jd_text, threshold=threshold, max_iterations=max_iterations
                )
            cover_letter = generate_cover_letter(candidate, company, role, final)

        st.session_state["last_run"] = {
            "initial": initial,
            "final": final,
            "iterations": iterations,
            "tailored_resume": tailored_resume,
            "cover_letter": cover_letter,
            "candidate": candidate,
        }

if "last_run" in st.session_state:
    data = st.session_state["last_run"]
    initial, final = data["initial"], data["final"]
    iterations = data["iterations"]
    tailored_resume, cover_letter = data["tailored_resume"], data["cover_letter"]

    status = "PASSED" if final.passed else "STILL BELOW THRESHOLD"
    st.subheader(f"ATS check: {status}")

    m1, m2, m3 = st.columns(3)
    m1.metric("Initial score", f"{initial.score:.1f}")
    m2.metric("Final score", f"{final.score:.1f}", delta=f"{final.score - initial.score:+.1f}")
    m3.metric("Tailoring passes", iterations)

    tab1, tab2, tab3, tab4 = st.tabs(
        ["Tailored resume", "Cover letter", "ATS report (JSON)", "Styled resume (PDF)"]
    )
    with tab1:
        st.text_area("Tailored resume output", tailored_resume, height=400, label_visibility="collapsed")
        st.download_button("Download tailored_resume.txt", tailored_resume, file_name="tailored_resume.txt")
    with tab2:
        st.text_area("Cover letter output", cover_letter, height=400, label_visibility="collapsed")
        st.download_button("Download cover_letter.txt", cover_letter, file_name="cover_letter.txt")
    with tab3:
        report = {
            "initial": initial.to_dict(),
            "final": final.to_dict(),
            "tailoring_iterations": iterations,
        }
        st.json(report)
        st.download_button(
            "Download ats_report.json",
            json.dumps(report, indent=2),
            file_name="ats_report.json",
        )
    with tab4:
        st.write("Pick a design and download a formatted, ready-to-send resume PDF.")
        template = st.selectbox(
            "Resume design",
            options=TEMPLATES,
            format_func=lambda t: TEMPLATE_LABELS[t],
        )
        pdf_bytes = render_resume_pdf(template, tailored_resume, candidate_name=data["candidate"])
        st.download_button(
            "Download styled resume (PDF)",
            pdf_bytes,
            file_name=f"resume_{template}.pdf",
            mime="application/pdf",
        )