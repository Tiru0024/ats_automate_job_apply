import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))

from ats_automator.ats_checker import check_ats, tokenize, keyword_weights


def test_tokenize_drops_stopwords_and_short_tokens():
    tokens = tokenize("The quick and the dead run to a store")
    assert "the" not in tokens
    assert "and" not in tokens
    assert "quick" in tokens
    assert "dead" in tokens


def test_tokenize_captures_known_phrases():
    tokens = tokenize("Experience with machine learning and REST API design")
    assert "machine_learning" in tokens
    assert "rest_api" in tokens


def test_perfect_match_scores_100():
    jd = "Python Django SQL REST API AWS"
    resume = "I have experience with Python Django SQL REST API AWS"
    result = check_ats(resume, jd, threshold=70)
    assert result.score == 100.0
    assert result.passed is True
    assert result.missing_keywords == []


def test_no_overlap_scores_zero():
    jd = "Kubernetes Golang gRPC Terraform"
    resume = "Marketing copywriting social media content"
    result = check_ats(resume, jd, threshold=70)
    assert result.score == 0.0
    assert result.passed is False
    assert set(result.missing_keywords) == {"kubernetes", "golang", "grpc", "terraform"}


def test_partial_match_below_threshold_fails():
    jd = "Python Django SQL AWS Kubernetes Terraform Docker"
    resume = "Python developer with SQL experience"
    result = check_ats(resume, jd, threshold=70)
    assert 0 < result.score < 70
    assert result.passed is False
    assert "python" in result.matched_keywords
    assert "kubernetes" in result.missing_keywords


def test_keyword_weights_orders_by_frequency():
    text = "python python python sql sql aws"
    weights = keyword_weights(text)
    assert weights["python"] == 3
    assert weights["sql"] == 2
    assert weights["aws"] == 1
