#!/usr/bin/env python3
"""Generate the Food Assistance Directory HTML pages from directory.json + templates."""
import html
import json
import re
from datetime import datetime
from pathlib import Path
from urllib.parse import quote

from import_popups import EASTERN, upcoming_events

SRC = Path(__file__).parent
ROOT = SRC.parent
DIRECTORY = json.loads((SRC / "directory.json").read_text(encoding="utf-8"))
DATA_JSON = json.dumps(DIRECTORY, separators=(",", ":"), ensure_ascii=False)
POPUPS_PATH = SRC / "popups.json"
IMAGE_EXT = {".jpg", ".jpeg", ".png", ".gif", ".webp"}

OUTS = [
    (SRC / "page.template.html", ROOT / "index.html"),
    (SRC / "benefits.template.html", ROOT / "benefits.html"),
]


def load_popups():
    if not POPUPS_PATH.exists():
        return []
    return json.loads(POPUPS_PATH.read_text(encoding="utf-8"))


def fmt_date(dt):
    return f"{dt.strftime('%A')}, {dt.strftime('%B')} {dt.day}, {dt.year}"


def fmt_time(dt):
    hour = dt.hour % 12 or 12
    suffix = "a.m." if dt.hour < 12 else "p.m."
    if dt.minute:
        return f"{hour}:{dt.minute:02d} {suffix}"
    return f"{hour} {suffix}"


def when_pills(event):
    ends = datetime.fromisoformat(event["ends"]).astimezone(EASTERN)
    starts = datetime.fromisoformat(event["starts"]).astimezone(EASTERN) if event.get("starts") else None
    if starts and starts.date() != ends.date():
        pills = [f"{fmt_date(starts)} – {fmt_date(ends)}"]
    else:
        pills = [fmt_date(starts or ends)]
    start_timed = starts is not None and not event.get("startsDateOnly")
    end_timed = not event.get("endsDateOnly")
    if start_timed and end_timed and starts.date() == ends.date():
        pills.append(f"{fmt_time(starts)} to {fmt_time(ends)}")
    else:
        if start_timed:
            pills.append(f"Starts at {fmt_time(starts)}")
        if end_timed:
            pills.append(f"Until {fmt_time(ends)}")
    return pills


def text_html(value):
    return "<br>\n".join(html.escape(line) for line in str(value).splitlines()) or ""


def tel_href(phone):
    raw = re.sub(r"[^\d+]", "", phone)
    if raw.startswith("+"):
        return "tel:" + raw
    digits = re.sub(r"\D", "", phone)
    if len(digits) == 10:
        return "tel:+1" + digits
    if len(digits) == 11 and digits.startswith("1"):
        return "tel:+" + digits
    return "tel:" + digits


def slugify(name):
    slug = re.sub(r"[^a-z0-9]+", "-", name.lower()).strip("-")
    return slug or "popup"


def render_flyer(flyer, title):
    src = flyer if flyer.startswith("https://") else f"flyers/{flyer}"
    src_attr = html.escape(src, quote=True)
    alt = html.escape(title, quote=True)
    ext = Path(flyer.split("?", 1)[0]).suffix.lower()
    if ext in IMAGE_EXT:
        return f'<img class="flyer" src="{src_attr}" alt="{alt}" />'
    return (
        f'<p class="contacts"><a href="{src_attr}" target="_blank" rel="noopener noreferrer">View flyer</a></p>'
    )


def render_place(event):
    lines = []
    if event.get("town"):
        lines.append(f'<p class="town">{html.escape(event["town"])}</p>')
    if event.get("address"):
        query = quote(event["address"].replace("\n", ", "))
        lines.append(f"<address>{text_html(event['address'])}</address>")
        lines.append(
            f'<a class="dir" href="https://maps.google.com/?q={query}" target="_blank" rel="noopener noreferrer">Directions</a>'
        )
    return '<ul class="loc-grid"><li class="loc-card">\n' + "\n".join(lines) + "\n</li></ul>"


def render_event(event, slug):
    title = html.escape(event["title"])
    ends = html.escape(event["ends"], quote=True)
    pills = "".join(f'<span class="pill">{html.escape(text)}</span>' for text in when_pills(event))
    parts = [
        f'<section class="category" id="{slug}" data-ends="{ends}" aria-labelledby="{slug}-heading">',
        f'<h2 id="{slug}-heading">{title}</h2>',
        f'<div class="pills">{pills}</div>',
    ]
    if event.get("flyer"):
        parts.append(render_flyer(event["flyer"], event["title"]))
    if event.get("details"):
        parts.append(f'<p class="lede">{text_html(event["details"])}</p>')
    if event.get("address") or event.get("town"):
        parts.append(render_place(event))
    contacts = []
    if event.get("phone"):
        href = html.escape(tel_href(event["phone"]), quote=True)
        contacts.append(f'<a href="{href}">{html.escape(event["phone"])}</a>')
    if event.get("website"):
        url = event["website"]
        if not url.startswith(("http://", "https://")):
            url = "https://" + url
        contacts.append(
            f'<a href="{html.escape(url, quote=True)}" target="_blank" rel="noopener noreferrer">{html.escape(event["website"])}</a>'
        )
    if contacts:
        parts.append('<p class="contacts">' + " · ".join(contacts) + "</p>")
    if event.get("notes"):
        parts.append(f'<p class="note">{text_html(event["notes"])}</p>')
    parts.append("</section>")
    return "\n".join(parts)


def past_events(events, now):
    past = [event for event in events if datetime.fromisoformat(event["ends"]) <= now]
    past.sort(key=lambda event: datetime.fromisoformat(event["ends"]), reverse=True)
    return past


def render_blocks(events, used):
    blocks = []
    for event in events:
        slug = slugify(event["title"])
        n = 2
        while slug in used:
            slug = f"{slugify(event['title'])}-{n}"
            n += 1
        used.add(slug)
        blocks.append(render_event(event, slug))
    return "\n".join(blocks)


def render_events(current, past):
    used = set()
    return (
        f'<p id="popup-empty" data-i18n="empty"{" hidden" if current else ""}>No upcoming pop-ups right now. Check back soon.</p>\n'
        f'<div id="popup-list"{"" if current else " hidden"}>\n{render_blocks(current, used)}\n</div>\n'
        f'<section id="past" class="past"{"" if past else " hidden"} aria-labelledby="past-heading">\n'
        '<h2 class="past-title" id="past-heading" data-i18n="pastTitle">Past pop-ups</h2>\n'
        '<p class="past-lead" data-i18n="pastLead">These events are over. They are listed for reference only.</p>\n'
        f'<div id="popup-past">\n{render_blocks(past, used)}\n</div>\n'
        "</section>"
    )


def main():
    for template_path, out_path in OUTS:
        page = template_path.read_text(encoding="utf-8").replace("__DATA__", DATA_JSON)
        if "__DATA__" in page:
            raise SystemExit(f"Placeholder __DATA__ still present in {template_path.name}")
        out_path.write_text(page, encoding="utf-8")
        print(f"Wrote {out_path.name} ({out_path.stat().st_size:,} bytes)")

    popups = load_popups()
    now = datetime.now(EASTERN)
    current = upcoming_events(popups, now)
    past = past_events(popups, now)
    public = json.dumps(current, indent=2, ensure_ascii=False) + "\n"
    (ROOT / "popups.json").write_text(public, encoding="utf-8")
    print(f"Wrote popups.json ({len(current)} upcoming, {len(past)} past)")

    template = (SRC / "popups.template.html").read_text(encoding="utf-8")
    page = template.replace("__EVENTS__", render_events(current, past))
    if "__EVENTS__" in page:
        raise SystemExit("Placeholder __EVENTS__ still present in popups.template.html")
    out = ROOT / "popups.html"
    out.write_text(page, encoding="utf-8")
    print(f"Wrote {out.name} ({out.stat().st_size:,} bytes)")


if __name__ == "__main__":
    main()
