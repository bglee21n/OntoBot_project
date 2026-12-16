"""질문의 숫자가 계획에 반영됐는가(query.coverage) — 다른 수의 일부로 반영된 척하지 않는다."""

from __future__ import annotations

from typing import Any

import pytest

from ontobot.query.coverage import uncovered_in


@pytest.mark.parametrize(
    ("question", "values", "missing"),
    [
        ("위험등급 4 이상", [4], []),
        ("위험등급 4 이상", [4.0], []),
        ("용량 1,200 이상", [1200], []),
        # 날짜 값 안의 4·식별자 안의 4 는 위험등급 4 조건이 아니다(점검 2026-12-16).
        ("2024-01-01 이후 설치된 위험등급 4 이상 시설", ["2024-01-01"], ["4"]),
        ("F-0004 와 위험등급 4 이상", ["F-0004"], ["4"]),
        ("위험등급 4 이상", [14], ["4"]),
        ("위험등급 4 이상", [4.5], ["4"]),
        # 날짜의 연·월·일은 그 날짜 값으로 반영된 것이다.
        ("2024년 1월 1일 이후", ["2024-01-01"], []),
        ("2024년 이후", ["2024-01-01"], []),
        ("F-0004 의 점검 이력", ["F-0004"], []),
    ],
)
def test_uncovered_numbers_respect_number_boundaries(
    question: str, values: list[Any], missing: list[str]
) -> None:
    assert uncovered_in(question, values) == missing
