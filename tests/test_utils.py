"""Basic unit tests for ISMS security utilities."""
import pytest
from app.utils import grade_for_score, validate_score, validate_password_strength


def test_grade_for_score():
    assert grade_for_score(85) == 'A'
    assert grade_for_score(65) == 'B'
    assert grade_for_score(55) == 'C'
    assert grade_for_score(47) == 'D'
    assert grade_for_score(30) == 'F'


def test_validate_score_valid():
    ok, value = validate_score('85.5')
    assert ok is True
    assert value == 85.5


def test_validate_score_invalid():
    ok, msg = validate_score('150')
    assert ok is False
    ok, msg = validate_score('abc')
    assert ok is False


def test_validate_password_strength():
    ok, _ = validate_password_strength('Password123!')
    assert ok is True
    ok, msg = validate_password_strength('weak')
    assert ok is False
