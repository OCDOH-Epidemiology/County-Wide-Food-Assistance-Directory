#!/usr/bin/env python3
"""Update source/popups.json from the "Pop-ups" tab of Food Assistance Locations.xlsx.

Does not read All Locations and does not change directory.json.

Workflow, from the project root:
  1. Edit the "Pop-ups" tab and save. Put flyer files in flyers/.
  2. python3 source/import_popups.py
  3. python3 source/generate.py
"""
import json
import sys
from datetime import date, datetime, time
from pathlib import Path
from zoneinfo import ZoneInfo

from openpyxl import load_workbook

SRC = Path(__file__).parent
XLSX_PATH = SRC / "Food Assistance Locations.xlsx"
POPUPS_PATH = SRC / "popups.json"
FLYERS_DIR = SRC.parent / "flyers"
POPUPS_SHEET = "Pop-ups"
EASTERN = ZoneInfo("America/New_York")

POPUP_COLUMNS = [
    ("Title", "title"),
    ("Ends", "ends"),
    ("Starts", "starts"),
    ("Town", "town"),
    ("Address", "address"),
    ("Details", "details"),
    ("Phone", "phone"),
    ("Website", "website"),
    ("Flyer", "flyer"),
    ("Notes", "notes"),
]

WHEN_FORMATS = (
    "%Y-%m-%d %H:%M",
    "%Y-%m-%d",
    "%m/%d/%Y %I:%M %p",
    "%m/%d/%Y %H:%M",
    "%m/%d/%Y",
    "%m/%d/%y %I:%M %p",
    "%m/%d/%y %H:%M",
    "%m/%d/%y",
)


def present(value):
    if value is None:
        return False
    if isinstance(value, str) and not value.strip():
        return False
    return True


def as_text(value):
    if not present(value):
        return None
    if isinstance(value, float) and value.is_integer():
        return str(int(value))
    if isinstance(value, int) and not isinstance(value, bool):
        return str(value)
    if isinstance(value, str):
        return value.strip()
    return str(value).strip() or None


def _naive_eastern(value, row_num, field):
    if isinstance(value, datetime):
        if value.tzinfo is not None:
            return value.astimezone(EASTERN).replace(tzinfo=None)
        return value
    if isinstance(value, date):
        return datetime.combine(value, time())
    if isinstance(value, str):
        text = value.strip().replace("a.m.", "AM").replace("p.m.", "PM").replace("Z", "+00:00")
        try:
            parsed = datetime.fromisoformat(text)
        except ValueError:
            parsed = None
        if parsed is not None:
            if parsed.tzinfo is not None:
                parsed = parsed.astimezone(EASTERN).replace(tzinfo=None)
            return parsed
        for fmt in WHEN_FORMATS:
            try:
                return datetime.strptime(text, fmt)
            except ValueError:
                continue
    raise SystemExit(f"Pop-ups row {row_num}: can't parse {field} value {value!r}")


def parse_eastern(value, row_num, field):
    """Return (Eastern datetime, date_only).

    Excel stores a date-only cell as midnight. For Ends, that would hide the
    event at 12:00 a.m., so midnight means through 11:59:59 p.m. that day.
    """
    naive = _naive_eastern(value, row_num, field)
    date_only = naive.time().replace(microsecond=0) == time()
    if date_only and field == "Ends":
        naive = naive.replace(hour=23, minute=59, second=59, microsecond=0)
    return naive.replace(tzinfo=EASTERN), date_only


def flyer_value(value, row_num):
    text = as_text(value)
    if not text:
        return None
    if text.startswith("https://"):
        return text
    if "://" in text or text.startswith("//"):
        raise SystemExit(
            f"Pop-ups row {row_num}: Flyer must be a filename in flyers/ or an https:// URL"
        )
    if Path(text).name != text:
        raise SystemExit(f"Pop-ups row {row_num}: Flyer must be a file name, not a path")
    if not (FLYERS_DIR / text).is_file():
        raise SystemExit(f"Pop-ups row {row_num}: can't find flyers/{text}")
    return text


def read_popups(wb):
    if POPUPS_SHEET not in wb.sheetnames:
        raise SystemExit(f"'{POPUPS_SHEET}' tab not found in {XLSX_PATH.name}")
    ws = wb[POPUPS_SHEET]
    rows = ws.iter_rows(values_only=True)
    try:
        header = list(next(rows))
    except StopIteration:
        raise SystemExit(f"'{POPUPS_SHEET}' tab is empty")
    field_by_col = {}
    seen = []
    for idx, header_text in enumerate(header):
        if isinstance(header_text, str):
            header_text = header_text.strip()
        for label, field in POPUP_COLUMNS:
            if header_text == label:
                field_by_col[idx] = field
                seen.append(label)
                break
    missing = [label for label, _ in POPUP_COLUMNS if label not in seen]
    if missing:
        raise SystemExit(f"'{POPUPS_SHEET}' is missing expected column(s): {missing}")

    events = []
    for row_num, row in enumerate(rows, start=2):
        raw = {}
        for idx, value in enumerate(row):
            field = field_by_col.get(idx)
            if field:
                raw[field] = value
        if not any(present(v) for v in raw.values()):
            continue
        title = as_text(raw.get("title"))
        if not title:
            raise SystemExit(f"Pop-ups row {row_num}: Title is required")
        if not present(raw.get("ends")):
            raise SystemExit(f"Pop-ups row {row_num}: Ends is required ({title})")
        ends, ends_date_only = parse_eastern(raw.get("ends"), row_num, "Ends")
        event = {
            "title": title,
            "starts": None,
            "ends": ends.isoformat(),
            "town": as_text(raw.get("town")),
            "address": as_text(raw.get("address")),
            "details": as_text(raw.get("details")),
            "phone": as_text(raw.get("phone")),
            "website": as_text(raw.get("website")),
            "flyer": flyer_value(raw.get("flyer"), row_num),
            "notes": as_text(raw.get("notes")),
        }
        if present(raw.get("starts")):
            starts, starts_date_only = parse_eastern(raw.get("starts"), row_num, "Starts")
            event["starts"] = starts.isoformat()
            if starts_date_only:
                event["startsDateOnly"] = True
        if ends_date_only:
            event["endsDateOnly"] = True
        events.append(event)
    return events


def upcoming_events(events, now):
    kept = []
    for event in events:
        ends = datetime.fromisoformat(event["ends"])
        if ends > now:
            kept.append(event)
    kept.sort(key=lambda event: datetime.fromisoformat(event["starts"] or event["ends"]))
    return kept


def _self_check():
    end, date_only = parse_eastern(date(2026, 12, 13), 0, "Ends")
    assert date_only and end == datetime(2026, 12, 13, 23, 59, 59, tzinfo=EASTERN)
    assert parse_eastern(datetime(2026, 12, 13), 0, "Ends") == (end, True)
    assert parse_eastern("12/13/2026", 0, "Ends") == (end, True)
    timed, timed_date_only = parse_eastern(datetime(2026, 12, 13, 14, 0), 0, "Ends")
    assert not timed_date_only and timed == datetime(2026, 12, 13, 14, 0, tzinfo=EASTERN)
    events = [
        {"title": "past", "starts": None, "ends": timed.isoformat()},
        {"title": "later", "starts": None, "ends": end.isoformat()},
    ]
    assert [e["title"] for e in upcoming_events(events, timed)] == ["later"]
    assert upcoming_events(events, end) == []


_self_check()


def main():
    if not XLSX_PATH.exists():
        raise SystemExit(f"Can't find {XLSX_PATH.name} next to import_popups.py")
    wb = load_workbook(XLSX_PATH, data_only=True)
    popups = read_popups(wb)
    POPUPS_PATH.write_text(json.dumps(popups, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
    current = len(upcoming_events(popups, datetime.now(EASTERN)))
    print(f"Updated {POPUPS_PATH.name}: {len(popups)} events ({current} still upcoming).")
    print("Now run: python3 source/generate.py")


if __name__ == "__main__":
    sys.exit(main())
