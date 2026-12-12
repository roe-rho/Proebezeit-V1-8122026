"""Month arithmetic and highlight offsets (exact integers; edge cases locked)."""

from __future__ import annotations

import pytest

from proebezeit.intake import dates
from proebezeit.intake.offsets import OffsetError, slice_lines, utf16_to_cp

REF = (2026, 11)


@pytest.mark.parametrize(
    ("text", "start", "end", "months", "flags"),
    [
        ("09/2018 – 02/2021", (2018, 9), (2021, 2), 30, ""),
        ("2019-03 - 2020-02", (2019, 3), (2020, 2), 12, ""),
        ("März 2020 – Juni 2020", (2020, 3), (2020, 6), 4, ""),
        ("Jan 2015 - Dec 2015", (2015, 1), (2015, 12), 12, ""),
        ("05/2022 - heute", (2022, 5), (2026, 11), 55, "ongoing"),
        ("seit 2021", (2021, 1), (2026, 11), 71, "ongoing,year_only"),
        ("2014 – 2018", (2014, 1), (2018, 12), 60, "year_only"),
        ("2016", (2016, 1), (2016, 12), 12, "year_only"),
        ("11/2026 - 11/2026", (2026, 11), (2026, 11), 1, ""),
        ("06/2026 - 03/2027", (2026, 6), (2026, 11), 6, "clipped"),
    ],
)
def test_parse_range(text: str, start: dates.YM, end: dates.YM, months: int, flags: str) -> None:
    r = dates.parse_range(text, REF)
    assert (r.start, r.end, r.months, r.error) == (start, end, months, None)
    assert r.ongoing == ("ongoing" in flags)
    assert r.year_only == ("year_only" in flags)
    assert r.clipped == ("clipped" in flags)


def test_parse_errors() -> None:
    assert dates.parse_range("Python, SQL", REF).error == "E_DATE_PARSE"
    assert dates.parse_range("", REF).error == "E_DATE_PARSE"
    assert dates.parse_range("05/2021 - 03/2020", REF).error == "E_DATE_ORDER"


def test_month_helpers() -> None:
    assert dates.months_inclusive((2020, 1), (2020, 1)) == 1
    assert dates.months_inclusive((2019, 12), (2020, 1)) == 2
    with pytest.raises(ValueError):
        dates.months_inclusive((2020, 2), (2020, 1))
    assert dates.months_between((2020, 5), (2020, 5)) == 0
    assert dates.months_between((2021, 1), (2020, 1)) == 0  # never negative
    assert len(dates.month_set((2020, 11), (2021, 2))) == 4


def test_date_words() -> None:
    assert dates.date_only("09/2018 – 02/2021")
    assert not dates.date_only("09/2018 – 02/2021 QA-Tester")
    assert dates.non_date_words("09/2018 – 02/2021 QA-Tester") == ["QA-Tester"]


def test_utf16_offsets() -> None:
    s = "QA 👩‍💻 Tester"  # emoji = surrogate pairs in UTF-16
    assert utf16_to_cp(s, 0) == 0
    assert utf16_to_cp(s, 3) == 3
    assert utf16_to_cp(s, 5) == 4  # after the first surrogate pair
    with pytest.raises(OffsetError):
        utf16_to_cp(s, 4)  # inside a pair
    with pytest.raises(OffsetError):
        utf16_to_cp(s, 99)
    with pytest.raises(OffsetError):
        utf16_to_cp(s, -1)


def test_slice_lines() -> None:
    lines = ["05/2022 - heute Qualitätsprüfer", "Beispielwerk GmbH"]
    assert slice_lines(lines[:1], 16, 31) == ["Qualitätsprüfer"]
    assert slice_lines(lines, 16, 12) == ["Qualitätsprüfer", "Beispielwerk"]
