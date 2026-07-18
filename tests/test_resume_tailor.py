import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))

from ats_automator.ats_checker import check_ats
from ats_automator.resume_tailor import tailor_resume, tailor_until_pass


def test_tailor_resume_adds_core_competencies_section():
    resume = "Jane Doe\n\nEXPERIENCE\n- Built things with Python\n"
    jd = "Looking for Kubernetes Terraform Docker Golang experience"
    result = check_ats(resume, jd, threshold=70)
    tailored = tailor_resume(resume, result)
    assert "CORE COMPETENCIES" in tailored
    assert "Kubernetes" in tailored or "kubernetes" in tailored.lower()


def test_tailor_until_pass_improves_score():
    resume = "Jane Doe\n\nEXPERIENCE\n- Built things with Python\n"
    jd = "Looking for Python Kubernetes Terraform Docker Golang experience"
    tailored_text, result, iterations = tailor_until_pass(resume, jd, threshold=70, max_iterations=3)
    original = check_ats(resume, jd, threshold=70)
    assert result.score >= original.score
    assert iterations >= 1


def test_tailor_until_pass_no_op_if_already_passing():
    resume = "Python Django SQL AWS expert with years of experience"
    jd = "Python Django SQL AWS"
    tailored_text, result, iterations = tailor_until_pass(resume, jd, threshold=70)
    assert iterations == 0
    assert result.passed is True
    assert tailored_text == resume


def test_tailor_reorders_bullets_to_surface_matches():
    resume = (
        "EXPERIENCE\n"
        "- Wrote documentation for internal tools\n"
        "- Built REST APIs in Python using Django\n"
        "- Organized team lunch events\n"
    )
    jd = "Python Django REST API"
    result = check_ats(resume, jd, threshold=0)
    tailored = tailor_resume(resume, result)
    lines = [l for l in tailored.splitlines() if l.strip().startswith("-")]
    assert "Python" in lines[0] or "python" in lines[0].lower()
