"""Desktop GUI for the ATS Job Application Automator.

A single-window Tkinter app: paste/load a resume and job description on the
left, click Run, and see the ATS score, tailored resume, and cover letter on
the right. Reuses the same ats_checker / resume_tailor / cover_letter modules
as the CLI, so behavior is identical either way you run it.

Run with:
    python -m src.ats_automator.gui
"""
from __future__ import annotations

import json
import os
import subprocess
import sys
import tkinter as tk
from pathlib import Path
from tkinter import filedialog, messagebox, ttk

from .ats_checker import check_ats
from .resume_tailor import tailor_until_pass
from .cover_letter import generate_cover_letter
from .file_loader import load_text

FILE_TYPES = [
    ("Resume/JD files", "*.txt *.pdf *.docx"),
    ("Text files", "*.txt"),
    ("PDF files", "*.pdf"),
    ("Word documents", "*.docx"),
    ("All files", "*.*"),
]

APP_TITLE = "ATS Job Application Automator"
DEFAULT_THRESHOLD = 70
DEFAULT_MAX_ITER = 3


class ATSApp(tk.Tk):
    def __init__(self) -> None:
        super().__init__()
        self.title(APP_TITLE)
        self.geometry("1100x720")
        self.minsize(900, 600)

        self.last_result: dict | None = None
        self.last_tailored_resume: str = ""
        self.last_cover_letter: str = ""
        self.output_dir = str(Path.cwd() / "output")

        self._build_layout()

    # ------------------------------------------------------------------ UI

    def _build_layout(self) -> None:
        style = ttk.Style(self)
        try:
            style.theme_use("clam")
        except tk.TclError:
            pass

        root = ttk.Frame(self, padding=10)
        root.pack(fill="both", expand=True)
        root.columnconfigure(0, weight=1)
        root.columnconfigure(1, weight=1)
        root.rowconfigure(1, weight=1)

        # --- top bar: candidate/company/role/threshold ---
        top = ttk.LabelFrame(root, text="Application details", padding=10)
        top.grid(row=0, column=0, columnspan=2, sticky="ew", pady=(0, 10))
        for i in range(6):
            top.columnconfigure(i, weight=1)

        self.candidate_var = tk.StringVar()
        self.company_var = tk.StringVar()
        self.role_var = tk.StringVar()
        self.threshold_var = tk.IntVar(value=DEFAULT_THRESHOLD)
        self.max_iter_var = tk.IntVar(value=DEFAULT_MAX_ITER)

        ttk.Label(top, text="Your name").grid(row=0, column=0, sticky="w")
        ttk.Entry(top, textvariable=self.candidate_var).grid(row=1, column=0, sticky="ew", padx=(0, 8))

        ttk.Label(top, text="Company").grid(row=0, column=1, sticky="w")
        ttk.Entry(top, textvariable=self.company_var).grid(row=1, column=1, sticky="ew", padx=(0, 8))

        ttk.Label(top, text="Role").grid(row=0, column=2, sticky="w")
        ttk.Entry(top, textvariable=self.role_var).grid(row=1, column=2, sticky="ew", padx=(0, 8))

        ttk.Label(top, text="Pass threshold (%)").grid(row=0, column=3, sticky="w")
        ttk.Spinbox(top, from_=0, to=100, textvariable=self.threshold_var, width=6).grid(
            row=1, column=3, sticky="w", padx=(0, 8))

        ttk.Label(top, text="Max tailor passes").grid(row=0, column=4, sticky="w")
        ttk.Spinbox(top, from_=1, to=10, textvariable=self.max_iter_var, width=6).grid(
            row=1, column=4, sticky="w", padx=(0, 8))

        ttk.Button(top, text="Run", command=self.run_pipeline).grid(
            row=1, column=5, sticky="ew")

        # --- left: resume + JD input ---
        left = ttk.Frame(root)
        left.grid(row=1, column=0, sticky="nsew", padx=(0, 5))
        left.rowconfigure(1, weight=1)
        left.rowconfigure(3, weight=1)
        left.columnconfigure(0, weight=1)

        resume_header = ttk.Frame(left)
        resume_header.grid(row=0, column=0, sticky="ew")
        ttk.Label(resume_header, text="Resume").pack(side="left")
        ttk.Button(resume_header, text="Load file...", command=self.load_resume_file).pack(side="right")
        self.resume_text = tk.Text(left, wrap="word", undo=True)
        self.resume_text.grid(row=1, column=0, sticky="nsew", pady=(2, 8))

        jd_header = ttk.Frame(left)
        jd_header.grid(row=2, column=0, sticky="ew")
        ttk.Label(jd_header, text="Job description").pack(side="left")
        ttk.Button(jd_header, text="Load file...", command=self.load_jd_file).pack(side="right")
        self.jd_text = tk.Text(left, wrap="word", undo=True)
        self.jd_text.grid(row=3, column=0, sticky="nsew", pady=(2, 0))

        # --- right: results ---
        right = ttk.Frame(root)
        right.grid(row=1, column=1, sticky="nsew", padx=(5, 0))
        right.columnconfigure(0, weight=1)

        self.status_var = tk.StringVar(value="Fill in the fields and click Run.")
        status_label = ttk.Label(right, textvariable=self.status_var, font=("TkDefaultFont", 11, "bold"))
        status_label.grid(row=0, column=0, sticky="w")

        self.score_var = tk.StringVar(value="")
        ttk.Label(right, textvariable=self.score_var).grid(row=1, column=0, sticky="w", pady=(0, 8))

        ttk.Label(right, text="Tailored resume").grid(row=2, column=0, sticky="w", pady=(4, 0))
        self.resume_out = tk.Text(right, wrap="word", state="disabled", height=12)
        self.resume_out.grid(row=3, column=0, sticky="nsew", pady=(2, 8))

        ttk.Label(right, text="Cover letter").grid(row=4, column=0, sticky="w")
        self.cover_out = tk.Text(right, wrap="word", state="disabled", height=12)
        self.cover_out.grid(row=5, column=0, sticky="nsew", pady=(2, 8))

        btns = ttk.Frame(right)
        btns.grid(row=6, column=0, sticky="ew", pady=(8, 0))
        ttk.Button(btns, text="Save results to output/", command=self.save_results).pack(side="left")
        ttk.Button(btns, text="Open output folder", command=self.open_output_folder).pack(side="left", padx=8)

        right.rowconfigure(3, weight=1, minsize=140)
        right.rowconfigure(5, weight=1, minsize=140)

    # -------------------------------------------------------------- actions

    def load_resume_file(self) -> None:
        path = filedialog.askopenfilename(title="Select resume (.txt, .pdf, .docx)", filetypes=FILE_TYPES)
        if not path:
            return
        try:
            content = load_text(path)
        except Exception as exc:
            messagebox.showerror(APP_TITLE, str(exc))
            return
        self.resume_text.delete("1.0", "end")
        self.resume_text.insert("1.0", content)

    def load_jd_file(self) -> None:
        path = filedialog.askopenfilename(title="Select job description (.txt, .pdf, .docx)", filetypes=FILE_TYPES)
        if not path:
            return
        try:
            content = load_text(path)
        except Exception as exc:
            messagebox.showerror(APP_TITLE, str(exc))
            return
        self.jd_text.delete("1.0", "end")
        self.jd_text.insert("1.0", content)

    def run_pipeline(self) -> None:
        resume = self.resume_text.get("1.0", "end").strip()
        jd = self.jd_text.get("1.0", "end").strip()
        candidate = self.candidate_var.get().strip()
        company = self.company_var.get().strip()
        role = self.role_var.get().strip()

        if not resume or not jd:
            messagebox.showwarning(APP_TITLE, "Paste or load both a resume and a job description first.")
            return
        if not (candidate and company and role):
            messagebox.showwarning(APP_TITLE, "Fill in your name, the company, and the role first.")
            return

        threshold = float(self.threshold_var.get())
        max_iter = int(self.max_iter_var.get())

        self.status_var.set("Running...")
        self.update_idletasks()

        initial = check_ats(resume, jd, threshold=threshold)
        if initial.passed:
            tailored_resume, final, iterations = resume, initial, 0
        else:
            tailored_resume, final, iterations = tailor_until_pass(
                resume, jd, threshold=threshold, max_iterations=max_iter)

        cover_letter = generate_cover_letter(candidate, company, role, final)

        self.last_result = {
            "initial": initial.to_dict(),
            "final": final.to_dict(),
            "tailoring_iterations": iterations,
        }
        self.last_tailored_resume = tailored_resume
        self.last_cover_letter = cover_letter

        status = "PASSED" if final.passed else "STILL BELOW THRESHOLD"
        self.status_var.set(f"ATS check: {status}")
        self.score_var.set(
            f"Initial score: {initial.score:.1f}  ->  Final score: {final.score:.1f}"
            f"   (threshold {threshold:.0f}, {iterations} tailoring pass(es))"
        )

        self._set_readonly_text(self.resume_out, tailored_resume)
        self._set_readonly_text(self.cover_out, cover_letter)

    def _set_readonly_text(self, widget: tk.Text, content: str) -> None:
        widget.configure(state="normal")
        widget.delete("1.0", "end")
        widget.insert("1.0", content)
        widget.configure(state="disabled")

    def save_results(self) -> None:
        if not self.last_result:
            messagebox.showinfo(APP_TITLE, "Run the pipeline first.")
            return
        out_dir = Path(self.output_dir)
        out_dir.mkdir(parents=True, exist_ok=True)
        (out_dir / "tailored_resume.txt").write_text(self.last_tailored_resume, encoding="utf-8")
        (out_dir / "cover_letter.txt").write_text(self.last_cover_letter, encoding="utf-8")
        (out_dir / "ats_report.json").write_text(json.dumps(self.last_result, indent=2), encoding="utf-8")
        messagebox.showinfo(APP_TITLE, f"Saved to {out_dir}")

    def open_output_folder(self) -> None:
        out_dir = Path(self.output_dir)
        out_dir.mkdir(parents=True, exist_ok=True)
        if sys.platform == "darwin":
            subprocess.run(["open", str(out_dir)])
        elif sys.platform.startswith("win"):
            os.startfile(str(out_dir))  # type: ignore[attr-defined]
        else:
            subprocess.run(["xdg-open", str(out_dir)])


def main() -> int:
    app = ATSApp()
    app.mainloop()
    return 0


if __name__ == "__main__":
    sys.exit(main())