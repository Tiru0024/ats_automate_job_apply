# ATS Job Application Automator

A Python CLI tool that automates the first three steps of applying to a job:

1. **ATS Check** — scores a resume against a job description the way an Applicant
   Tracking System would (keyword overlap, weighted by frequency/importance).
2. **Auto-Tailor** — if the resume doesn't clear the pass threshold, it rewrites the
   resume (adds a "Core Competencies" section, injects missing keywords, reorders
   bullets to surface the best-matching ones) and re-checks the score in a loop
   until it passes or a max-iteration cap is hit.
3. **Cover Letter Generation** — once the resume passes, a tailored cover letter is
   generated from the job description, matched keywords, and resume highlights.

Output is a ready-to-send application package: `tailored_resume.txt`,
`cover_letter.txt`, and an `ats_report.json` showing the before/after score.

## Why this exists

Manually rewriting a resume for every job posting and guessing whether it'll survive
an ATS filter is slow and error-prone. This tool turns that into one command, and
gives you a transparent, inspectable score instead of a black box.

## Project structure

```
ats-job-application-automator/
├── README.md
├── requirements.txt
├── LICENSE
├── src/ats_automator/
│   ├── __init__.py
│   ├── ats_checker.py       # keyword extraction + ATS scoring
│   ├── resume_tailor.py     # resume rewriting to close keyword gaps
│   ├── cover_letter.py      # cover letter template engine
│   └── cli.py                # orchestrates the full workflow
├── sample_data/
│   ├── resume.txt
│   └── job_description.txt
└── tests/
    ├── test_ats_checker.py
    └── test_resume_tailor.py
```

## Install

```bash
python3 -m venv .venv && source .venv/bin/activate
pip install -r requirements.txt
```

No external APIs or API keys required — scoring and tailoring are done with
deterministic NLP (tokenization, stopword filtering, TF-based keyword ranking).

## Usage

Run against the bundled sample data:

```bash
python -m src.ats_automator.cli \
  --resume sample_data/resume.txt \
  --jd sample_data/job_description.txt \
  --candidate-name "Your Name" \
  --company "Acme Corp" \
  --role "Software Engineer" \
  --output-dir output
```

Run against your own resume and a real job posting:

```bash
python -m src.ats_automator.cli \
  --resume /path/to/my_resume.txt \
  --jd /path/to/job_posting.txt \
  --candidate-name "Jane Doe" \
  --company "Company Name" \
  --role "Job Title" \
  --threshold 75 \
  --output-dir output
```

This writes `output/tailored_resume.txt`, `output/cover_letter.txt`, and
`output/ats_report.json`.

### Flags

| Flag | Description | Default |
|---|---|---|
| `--resume` | Path to your base resume (plain text) | required |
| `--jd` | Path to the job description (plain text) | required |
| `--candidate-name` | Your name, for the cover letter | required |
| `--company` | Target company name | required |
| `--role` | Target role/job title | required |
| `--threshold` | Minimum ATS match score (0-100) to "pass" | `70` |
| `--max-iterations` | Max tailoring passes before giving up | `3` |
| `--output-dir` | Where to write the generated files | `output` |

## How the ATS score works

1. Both the resume and job description are tokenized and stripped of stopwords.
2. Job description terms are ranked by frequency to approximate importance.
3. Score = `(matched keyword weight) / (total keyword weight)`, expressed as 0-100.
4. Missing high-weight keywords are reported explicitly so the tailoring step (or
   you, manually) knows exactly what to add.

This mirrors how real ATS platforms (Workday, Taleo, Greenhouse, etc.) primarily
work: keyword/skill matching against the job description, not deep semantic
understanding — so a deterministic keyword-based scorer is a fair proxy.

## Notes / limitations

- Resume and JD input are plain text for simplicity. If your resume is a
  `.docx`/`.pdf`, export/paste it to `.txt` first (or extend `ats_checker.py`'s
  loader — it's a single function).
- The tailoring step is conservative: it won't invent experience you don't have.
  It only resurfaces and rephrases keywords that are plausibly already implied by
  your resume content, and adds a keyword-matched skills section.
- This is a portfolio/personal-automation project, not a scraper — it doesn't log
  into job boards or auto-submit applications. Feed it one job description at a
  time, or wrap the CLI in your own loop/script for batch runs.

## License

MIT — see [LICENSE](LICENSE).
