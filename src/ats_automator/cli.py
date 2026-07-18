"""CLI orchestrator for the full workflow:

    ATS check -> (tailor + recheck loop if it fails) -> cover letter -> write output
"""
from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

from .ats_checker import check_ats
from .resume_tailor import tailor_until_pass
from .cover_letter import generate_cover_letter
from .file_loader import load_text


def _read_text(path: str) -> str:
    try:
        return load_text(path)
    except FileNotFoundError:
        print(f"error: file not found: {path}", file=sys.stderr)
        sys.exit(1)
    except (ValueError, ImportError) as exc:
        print(f"error: {exc}", file=sys.stderr)
        sys.exit(1)


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        prog="ats-automator",
        description="Check a resume against a job description, tailor it until "
                     "it passes an ATS-style keyword score, then generate a "
                     "matching cover letter.",
    )
    parser.add_argument("--resume", required=True, help="Path to base resume (.txt, .docx, or .pdf)")
    parser.add_argument("--jd", required=True, help="Path to job description (.txt, .docx, or .pdf)")
    parser.add_argument("--candidate-name", required=True, help="Your name")
    parser.add_argument("--company", required=True, help="Target company name")
    parser.add_argument("--role", required=True, help="Target role/job title")
    parser.add_argument("--threshold", type=float, default=70.0,
                         help="Minimum ATS match score (0-100) to pass. Default: 70")
    parser.add_argument("--max-iterations", type=int, default=3,
                         help="Max tailoring passes before giving up. Default: 3")
    parser.add_argument("--output-dir", default="output",
                         help="Directory to write generated files to. Default: output")
    return parser


def run(args: argparse.Namespace) -> int:
    resume_text = _read_text(args.resume)
    jd_text = _read_text(args.jd)

    initial_result = check_ats(resume_text, jd_text, threshold=args.threshold)
    print(f"[1/3] Initial ATS score: {initial_result.score:.1f} "
          f"({'PASS' if initial_result.passed else 'FAIL'}, threshold {args.threshold})")

    if initial_result.passed:
        final_resume, final_result, iterations = resume_text, initial_result, 0
    else:
        print("[2/3] Below threshold — tailoring resume to close keyword gaps...")
        final_resume, final_result, iterations = tailor_until_pass(
            resume_text, jd_text, threshold=args.threshold,
            max_iterations=args.max_iterations,
        )
        print(f"      Tailored in {iterations} pass(es). "
              f"New score: {final_result.score:.1f} "
              f"({'PASS' if final_result.passed else 'STILL BELOW THRESHOLD'})")

    if not final_result.passed:
        print("\nResume did not clear the ATS threshold after tailoring. "
              "Generating cover letter anyway, but review missing_keywords "
              "in ats_report.json and consider manually strengthening the resume.",
              file=sys.stderr)

    print("[3/3] Generating cover letter...")
    cover_letter = generate_cover_letter(
        candidate_name=args.candidate_name,
        company=args.company,
        role=args.role,
        ats_result=final_result,
    )

    out_dir = Path(args.output_dir)
    out_dir.mkdir(parents=True, exist_ok=True)

    (out_dir / "tailored_resume.txt").write_text(final_resume, encoding="utf-8")
    (out_dir / "cover_letter.txt").write_text(cover_letter, encoding="utf-8")

    report = {
        "initial": initial_result.to_dict(),
        "final": final_result.to_dict(),
        "tailoring_iterations": iterations,
    }
    (out_dir / "ats_report.json").write_text(json.dumps(report, indent=2), encoding="utf-8")

    print(f"\nDone. Wrote tailored_resume.txt, cover_letter.txt, and ats_report.json to {out_dir}/")
    return 0 if final_result.passed else 2


def main(argv: list[str] | None = None) -> int:
    parser = build_parser()
    args = parser.parse_args(argv)
    return run(args)


if __name__ == "__main__":
    sys.exit(main())