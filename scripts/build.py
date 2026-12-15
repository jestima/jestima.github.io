#!/usr/bin/env python3
"""Build jestima.github.io into the _site/ folder.

    python3 scripts/build.py

Reads publications.bib, projects.toml, students.toml and the pages in src/pages/, wraps each page in
src/layout.html, and writes the finished static site to _site/.
Uses only the Python standard library (3.11 or newer), so nothing needs installing.
The GitHub Action in .github/workflows/pages.yml runs this on every push.
"""
import datetime
import hashlib
import html
import re
import shutil
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
SRC = ROOT / "src"
OUT = ROOT / "_site"
BIB = ROOT / "publications.bib"
PROJECTS = ROOT / "projects.toml"
STUDENTS = ROOT / "students.toml"
SITE_URL = "https://jestima.github.io/"

ME = "Estima, J."                      # highlighted in author lists
EMAIL = "estima@dei.uc.pt"
CV_FILE = "files/CV_Jacinto_Estima.pdf"  # button and menu link appear once this file exists
STATIC = ["jestima.jpg", "dei-uc.png", "publications.bib", "files"]  # copied to _site if present

NAV = [
    ("research", "index.html#research", "Research"),
    ("publications", "publications.html", "Publications"),
    ("projects", "projects.html", "Projects"),
    ("students", "students.html", "Students"),
    ("teaching", "teaching.html", "Teaching"),
    ("service", "service.html", "Service"),
]

# entry type -> (filter id, badge label, order within a year)
TYPES = {
    "article": ("journal", "Journal", 0),
    "inproceedings": ("conference", "Conference", 1),
    "conference": ("conference", "Conference", 1),
    "incollection": ("book", "Book chapter", 2),
    "inbook": ("book", "Book chapter", 2),
    "book": ("book", "Book", 2),
    "proceedings": ("book", "Proceedings", 2),
    "techreport": ("report", "Technical report", 3),
    "misc": ("report", "Other", 3),
    "phdthesis": ("thesis", "PhD thesis", 4),
    "mastersthesis": ("thesis", "MSc thesis", 4),
}
FILTERS = [("all", "All"), ("journal", "Journals"), ("conference", "Conferences"),
           ("book", "Books & chapters"), ("report", "Reports & other"), ("thesis", "PhD thesis")]
BADGES = {"q1": "Scimago Q1", "q2": "Scimago Q2", "q3": "Scimago Q3", "q4": "Scimago Q4",
          "isi": "ISI", "scopus": "Scopus", "core-a": "CORE A", "core-b": "CORE B", "core-c": "CORE C"}
MONTHS = ["January", "February", "March", "April", "May", "June", "July",
          "August", "September", "October", "November", "December"]


class BuildError(Exception):
    pass


# --------------------------------------------------------------------------- BibTeX
def parse_bib(text):
    """Small BibTeX parser for the entries in publications.bib."""
    # Blank out comment lines but keep line numbers for error messages.
    text = re.sub(r"(?m)^[ \t]*%.*$", "", text)
    entries, pos = [], 0
    head = re.compile(r"@(\w+)\s*\{")
    while True:
        m = head.search(text, pos)
        if not m:
            break
        etype = m.group(1).lower()
        line = text.count("\n", 0, m.start()) + 1
        end = _match_brace(text, m.end() - 1, line)
        pos = end + 1
        if etype in ("comment", "string", "preamble"):
            continue
        body = text[m.end():end]
        if "," not in body:
            raise BuildError(f"publications.bib line {line}: entry has no key")
        key, rest = body.split(",", 1)
        key = key.strip()
        fields = _parse_fields(rest, key, line)
        if etype not in TYPES:
            raise BuildError(f"publications.bib line {line}: unsupported entry type @{etype}")
        if "title" not in fields or "year" not in fields:
            raise BuildError(f"publications.bib line {line} ({key}): title and year are required")
        if not re.fullmatch(r"\d{4}", clean(fields["year"])):
            raise BuildError(f"publications.bib line {line} ({key}): year must be four digits")
        entries.append({"type": etype, "key": key, "raw": fields, "line": line, "order": len(entries)})
    keys = [e["key"] for e in entries]
    dupes = sorted({k for k in keys if keys.count(k) > 1})
    if dupes:
        raise BuildError("publications.bib: duplicate keys: " + ", ".join(dupes))
    return entries


def _match_brace(text, i, line):
    depth = 0
    for j in range(i, len(text)):
        c = text[j]
        if c == "\\":
            continue
        if c == "{" and text[j - 1] != "\\":
            depth += 1
        elif c == "}" and text[j - 1] != "\\":
            depth -= 1
            if depth == 0:
                return j
    raise BuildError(f"publications.bib line {line}: unbalanced braces")


def _parse_fields(body, key, line):
    fields, i, n = {}, 0, len(body)
    name_re = re.compile(r"\s*([A-Za-z][\w-]*)\s*=\s*")
    while i < n:
        if body[i:].strip() in ("", ","):
            break
        m = name_re.match(body, i)
        if not m:
            raise BuildError(f"publications.bib line {line} ({key}): cannot read field near '{body[i:i+30].strip()}'")
        name = m.group(1).lower()
        i = m.end()
        if body[i] == "{":
            j = _match_brace(body, i, line)
            value, i = body[i + 1:j], j + 1
        elif body[i] == '"':
            j = body.index('"', i + 1)
            value, i = body[i + 1:j], j + 1
        else:
            j = body.find(",", i)
            j = n if j == -1 else j
            value, i = body[i:j].strip(), j
        fields[name] = value
        while i < n and body[i] in " \t\r\n,":
            i += 1
    return fields


def clean(value):
    v = value.replace("\\&", "&").replace("\\%", "%").replace("\\_", "_").replace("\\$", "$")
    v = v.replace("---", "—").replace("--", "–").replace("~", " ")
    v = v.replace("{", "").replace("}", "")
    return re.sub(r"\s+", " ", v).strip()


def names(value):
    out = []
    for n in re.split(r"\s+and\s+", clean(value)):
        out.append("…" if n.lower() == "others" else n)
    return out


# --------------------------------------------------------------------------- formatting
def esc(s):
    return html.escape(s, quote=True)


def fmt_names(people):
    shown = [f'<span class="me">{esc(p)}</span>' if p == ME else esc(p) for p in people]
    if len(shown) == 1:
        return shown[0]
    if len(shown) == 2:
        return f"{shown[0]} &amp; {shown[1]}"
    return ", ".join(shown[:-1]) + ", &amp; " + shown[-1]


def venue(e):
    f = {k: clean(v) for k, v in e["raw"].items()}
    t = e["type"]
    parts = []
    if t == "article":
        s = f"<em>{esc(f.get('journal', ''))}</em>"
        if f.get("volume"):
            s += f", {esc(f['volume'])}"
            if f.get("number"):
                s += f"({esc(f['number'])})"
        if f.get("pages"):
            s += f", {esc(f['pages'])}"
        parts.append(s)
    elif t in ("inproceedings", "conference"):
        parts.append(f"In <em>{esc(f.get('booktitle', ''))}</em>")
        if f.get("series"):
            parts.append(esc(f["series"]) + (f" {esc(f['volume'])}" if f.get("volume") else ""))
        elif f.get("volume"):
            parts.append(f"vol. {esc(f['volume'])}")
        if f.get("pages"):
            parts.append(f"pp. {esc(f['pages'])}")
        for k in ("publisher", "address", "note"):
            if f.get(k):
                parts.append(esc(f[k]))
    elif t in ("incollection", "inbook"):
        s = "In "
        if e["raw"].get("editor"):
            eds = names(e["raw"]["editor"])
            s += fmt_names(eds) + (" (Eds.), " if len(eds) > 1 else " (Ed.), ")
        s += f"<em>{esc(f.get('booktitle', ''))}</em>"
        if f.get("pages"):
            s += f" (pp. {esc(f['pages'])})"
        parts.append(s)
        for k in ("publisher", "address"):
            if f.get(k):
                parts.append(esc(f[k]))
    elif t in ("book", "proceedings"):
        for k in ("publisher", "address"):
            if f.get(k):
                parts.append(esc(f[k]))
        if f.get("isbn"):
            parts.append(f"ISBN {esc(f['isbn'])}")
    elif t == "techreport":
        parts.append("Technical report" + (f" {esc(f['number'])}" if f.get("number") else ""))
        for k in ("institution", "note"):
            if f.get(k):
                parts.append(esc(f[k]))
    elif t == "misc":
        for k in ("howpublished", "note"):
            if f.get(k):
                parts.append(esc(f[k]))
    elif t in ("phdthesis", "mastersthesis"):
        parts.append(("PhD thesis" if t == "phdthesis" else "MSc thesis") + f", {esc(f.get('school', ''))}")
        if f.get("address"):
            parts.append(esc(f["address"]))
    parts.append(esc(f["year"]))
    return ", ".join(p for p in parts if p) + "."


def bibtex_text(e):
    width = max(len(k) for k in e["raw"])
    lines = [f"@{e['type']}{{{e['key']},"]
    items = [(k, v) for k, v in e["raw"].items() if k != "keywords"]
    for idx, (k, v) in enumerate(items):
        comma = "," if idx < len(items) - 1 else ""
        value = re.sub(r"\s+", " ", v.strip())
        lines.append(f"  {k.ljust(width)} = {{{value}}}{comma}")
    lines.append("}")
    return "\n".join(lines)


def keywords(e):
    return [k.strip().lower() for k in clean(e["raw"].get("keywords", "")).split(",") if k.strip()]


# --------------------------------------------------------------------------- APA 7
def apa_names(people):
    """APA 7 author list: up to 20 names; 21 or more -> first 19, …, last."""
    if len(people) > 20:
        people = people[:19] + ["…"] + people[-1:]
    if len(people) == 1:
        return people[0]
    if len(people) > 2 and people[-2] == "…":
        # Truncated list: "First, A., Second, B., … Last, Z." (no ampersand)
        return ", ".join(people[:-2]) + ", … " + people[-1]
    return ", ".join(people[:-1]) + ", & " + people[-1]


def apa_publisher(p):
    # APA 7 leaves out the publisher's location ("Springer, Cham" -> "Springer").
    return "Springer" if p.startswith("Springer") else p


def apa(e):
    """Return the APA 7 reference as (html, plain text). Italics use <i>."""
    f = {k: clean(v) for k, v in e["raw"].items()}
    t = e["type"]
    it = lambda s: f"<i>{esc(s)}</i>"
    title, year = f["title"], f["year"]

    if e["raw"].get("author"):
        who = esc(apa_names(names(e["raw"]["author"])))
        head = f"{who} ({esc(year)})."
    else:
        eds = names(e["raw"].get("editor", ""))
        who = esc(apa_names(eds)) + (" (Eds.)." if len(eds) > 1 else " (Ed.).")
        head = f"{who} ({esc(year)})."
    head = head.replace("..", ".")

    def container_details():
        bits = []
        if f.get("volume"):
            bits.append(f"Vol. {esc(f['volume'])}")
        if f.get("pages"):
            bits.append(f"pp. {esc(f['pages'])}")
        if f.get("note"):
            bits.append(esc(f["note"]))
        return f" ({', '.join(bits)})" if bits else ""

    def eds_prefix():
        if not e["raw"].get("editor"):
            return ""
        eds = [n for n in names(e["raw"]["editor"])]
        # In a container, editors are written "I. Surname"; keep the bib form if it isn't "Surname, I."
        flipped = []
        for n in eds:
            if "," in n:
                last, first = n.split(",", 1)
                flipped.append(f"{first.strip()} {last.strip()}")
            else:
                flipped.append(n)
        if len(flipped) == 1:
            return esc(flipped[0]) + " (Ed.), "
        if len(flipped) == 2:
            return esc(flipped[0]) + " & " + esc(flipped[1]) + " (Eds.), "
        return esc(", ".join(flipped[:-1]) + ", & " + flipped[-1]) + " (Eds.), "

    if t == "article":
        body = f"{esc(title)}. {it(f.get('journal', ''))}"
        if f.get("volume"):
            body += f", {it(f['volume'])}"
            if f.get("number"):
                body += f"({esc(f['number'])})"
        if f.get("pages"):
            body += f", {esc(f['pages'])}"
        body += "."
    elif t in ("inproceedings", "conference", "incollection", "inbook"):
        body = f"{esc(title)}. In {eds_prefix()}{it(f.get('booktitle', ''))}{container_details()}."
        if f.get("publisher"):
            body += f" {esc(apa_publisher(f['publisher']))}."
    elif t in ("book", "proceedings"):
        body = f"{it(title)}."
        if f.get("publisher"):
            body += f" {esc(apa_publisher(f['publisher']))}."
    elif t == "techreport":
        body = it(title)
        if f.get("number"):
            body += f" (Report No. {esc(f['number'])})"
        body += "."
        if f.get("institution"):
            body += f" {esc(f['institution'])}."
    elif t in ("phdthesis", "mastersthesis"):
        kind = "Doctoral dissertation" if t == "phdthesis" else "Master's thesis"
        body = f"{it(title)} [{kind}, {esc(f.get('school', ''))}]."
    else:  # misc
        body = f"{it(title)}."
        if f.get("howpublished"):
            body += f" {esc(f['howpublished'])}."

    link = ""
    if f.get("doi"):
        link = " https://doi.org/" + esc(re.sub(r"^https?://(dx\.)?doi\.org/", "", f["doi"]))
    elif f.get("url"):
        link = " " + esc(f["url"])

    out_html = re.sub(r"\.\.+", ".", f"{head} {body}") + link
    out_html = out_html.replace("?.", "?").replace("!.", "!")
    text = html.unescape(re.sub(r"<[^>]+>", "", out_html))
    return out_html, text


def pub_item(e, show_bibtex=True):
    f = {k: clean(v) for k, v in e["raw"].items()}
    fid, label, _ = TYPES[e["type"]]
    if e["raw"].get("author"):
        who = fmt_names(names(e["raw"]["author"]))
    elif e["raw"].get("editor"):
        eds = names(e["raw"]["editor"])
        who = fmt_names(eds) + (" (Eds.)" if len(eds) > 1 else " (Ed.)")
    else:
        who = ""
    links = [f'<span class="badge">{esc(label)}</span>']
    links += [f'<span class="badge">{esc(BADGES[k])}</span>' for k in keywords(e) if k in BADGES]
    if f.get("doi"):
        doi = re.sub(r"^https?://(dx\.)?doi\.org/", "", f["doi"])
        links.append(f'<a href="https://doi.org/{esc(doi)}">DOI</a>')
    if f.get("url"):
        lab = "PDF" if f["url"].lower().endswith(".pdf") else "Link"
        links.append(f'<a href="{esc(f["url"])}">{lab}</a>')
    apa_html, apa_text = apa(e)
    copy_icon = ('<svg class="copy-icon" aria-hidden="true" width="12" height="12" viewBox="0 0 24 24" fill="none" '
                 'stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round">'
                 '<rect x="9" y="9" width="12" height="12" rx="2"/><path d="M5 15V5a2 2 0 0 1 2-2h10"/></svg>')
    links.append(f'<button type="button" class="copy-apa" data-apa="{esc(apa_text)}" '
                 f'data-apa-html="{esc(apa_html)}" title="Copy APA citation" aria-label="Copy APA citation">'
                 f'APA{copy_icon}</button>')
    if show_bibtex:
        links.append(f"<details><summary>BibTeX</summary><pre>{esc(bibtex_text(e))}</pre></details>")
    meta = f"{who} · {venue(e)}" if who else venue(e)
    return (f'<li class="pub" data-type="{fid}" id="{esc(e["key"])}">\n'
            f'\t<span class="pub-title">{esc(f["title"])}</span>\n'
            f'\t<span class="pub-meta">{meta}</span>\n'
            f'\t<div class="pub-links">{"".join(links)}</div>\n</li>')


def sort_key(e):
    return (-int(clean(e["raw"]["year"])), TYPES[e["type"]][2], e["order"])


def publications_list(entries):
    by_year = {}
    for e in sorted(entries, key=sort_key):
        by_year.setdefault(clean(e["raw"]["year"]), []).append(e)
    out = ['<div id="pub-list">']
    for year, items in by_year.items():
        out.append(f'<section class="pub-year" aria-labelledby="y{year}">\n<h2 id="y{year}">{year}</h2>\n<ol class="pubs">')
        out += [pub_item(e) for e in items]
        out.append("</ol>\n</section>")
    out.append("</div>")
    return "\n".join(out)


def selected_list(entries):
    sel = [e for e in entries if "selected" in keywords(e)]
    sel.sort(key=sort_key)
    if not sel:
        return "<p>No entries marked as selected in publications.bib.</p>"
    return '<ol class="pubs">\n' + "\n".join(pub_item(e, show_bibtex=False) for e in sel) + "\n</ol>"


def type_filters(counts):
    out = []
    for fid, label in FILTERS:
        n = sum(counts.values()) if fid == "all" else counts.get(fid, 0)
        if fid != "all" and n == 0:
            continue
        pressed = "true" if fid == "all" else "false"
        suffix = "" if fid == "all" else f" · {n}"
        out.append(f'<button type="button" class="chip" data-filter="{fid}" aria-pressed="{pressed}">{esc(label)}{suffix}</button>')
    return "\n\t\t\t".join(out)


# --------------------------------------------------------------------------- projects
def load_projects():
    data = load_toml(PROJECTS)
    projects = data.get("project", [])
    for i, p in enumerate(projects, 1):
        name = p.get("acronym", f"project #{i}")
        for k in ("acronym", "title", "url", "status"):
            if not str(p.get(k, "")).strip():
                raise BuildError(f"projects.toml: {name} is missing '{k}'")
        if p["status"] not in ("ongoing", "closed"):
            raise BuildError(f'projects.toml: {name} has status "{p["status"]}"; use "ongoing" or "closed"')
    return projects


def project_tiles(projects):
    shown = [p for p in projects if p["status"] == "ongoing" and p.get("home", True)]
    out = ['<div class="tiles">']
    for p in shown:
        text = p.get("summary") or p["title"]
        out.append(f'\t<a class="tile" href="{esc(p["url"])}"><strong>{esc(p["acronym"])}</strong>'
                   f'<span>{esc(text)}</span></a>')
    out.append("</div>")
    return "\n".join(out)


def project_list(projects, status):
    items = [p for p in projects if p["status"] == status]
    if not items:
        return "<p>None at the moment.</p>"
    out = ['<ul class="projects">']
    for p in items:
        role = f' <span class="tag">{esc(p["role"])}</span>' if p.get("role") else ""
        meta = [esc(p["grant"])] if p.get("grant") else []
        if p.get("funding"):
            meta.append(f'Funding: {esc(p["funding"])}')
        meta_html = f'<span class="proj-meta">{" · ".join(meta)}</span>' if meta else ""
        out.append(f'\t<li><a href="{esc(p["url"])}"><strong>{esc(p["acronym"])}</strong> – {esc(p["title"])}</a>'
                   f'{role}{meta_html}</li>')
    out.append("</ul>")
    return "\n".join(out)


# --------------------------------------------------------------------------- students
def load_toml(path):
    try:
        import tomllib
    except ModuleNotFoundError:
        raise BuildError(f"reading {path.name} needs Python 3.11 or newer (python3 --version)")
    try:
        return tomllib.loads(path.read_text(encoding="utf-8"))
    except tomllib.TOMLDecodeError as err:
        raise BuildError(f"{path.name}: {err}")


def load_students():
    data = load_toml(STUDENTS)
    phd, msc = data.get("phd", []), data.get("msc", [])
    programmes = data.get("programmes", {})
    if not isinstance(programmes, dict):
        raise BuildError("students.toml: [programmes] must be a table of ACRONYM = \"Full name\" lines")
    for kind, items in (("phd", phd), ("msc", msc)):
        for i, st in enumerate(items, 1):
            who = st.get("name", f"{kind} entry #{i}")
            for k in ("name", "institution") + (("year",) if kind == "msc" else ()):
                if not str(st.get(k, "")).strip():
                    raise BuildError(f"students.toml: [[{kind}]] {who} is missing '{k}'")
            if "year" in st and not re.fullmatch(r"\d{4}", str(st["year"])):
                raise BuildError(f"students.toml: [[{kind}]] {who}: year must be four digits, without quotes")
            if st.get("status") not in (None, "ongoing", "completed"):
                raise BuildError(f'students.toml: [[{kind}]] {who}: status must be "ongoing" or "completed"')
            if not isinstance(st.get("cosupervisors", []), list):
                raise BuildError(f'students.toml: [[{kind}]] {who}: cosupervisors must be a list, e.g. ["Prof. A"]')
    unknown = sorted({st["programme"] for st in phd + msc if st.get("programme") and st["programme"] not in programmes})
    if unknown:
        print("Warning: programme codes not in [programmes] (shown as typed): " + ", ".join(unknown), file=sys.stderr)
    return phd, msc, programmes


def join_names(items):
    return items[0] if len(items) == 1 else ", ".join(items[:-1]) + " and " + items[-1]


def student_item(st, kind, programmes=None):
    """Two lines: name — title [Ongoing] / programme · institution · co-supervisors · note."""
    programmes = programmes or {}
    tidy = lambda v: re.sub(r"\s+", " ", str(v)).strip()
    head = f"<strong>{esc(tidy(st['name']))}</strong>"
    if st.get("title"):
        t = esc(tidy(st["title"]))
        head += " — " + (f'<a href="{esc(st["url"])}">{t}</a>' if st.get("url") else t)
    elif kind == "phd" and st.get("status") == "ongoing":
        head += ' — <span class="tbd">thesis title to be defined</span>'
    if kind == "msc" and st.get("status") == "ongoing":
        head += ' <span class="tag tag-ongoing">Ongoing</span>'
    meta = []
    if st.get("programme"):
        meta.append(esc(programmes.get(st["programme"], st["programme"])))
    meta.append(esc(tidy(st["institution"])))
    if st.get("status") == "completed" and kind == "phd":
        meta.append(f"Defended in {st['year']}" if st.get("year") else "Defended")
    if st.get("cosupervisors"):
        meta.append("Co\u2011supervised with " + esc(join_names(st["cosupervisors"])))
    if st.get("note"):
        meta.append(esc(tidy(st["note"])))
    return (f'<li class="person"><span class="person-head">{head}</span>'
            f'<span class="person-meta">{" · ".join(meta)}</span></li>')


def phd_list(phd, programmes=None):
    """Two groups, laid out like the MSc year blocks: ongoing first, then completed (newest first)."""
    ongoing = [s for s in phd if s.get("status") != "completed"]
    done = sorted((s for s in phd if s.get("status") == "completed"), key=lambda s: -int(s.get("year", 0)))
    out = []
    for label, group in (("Ongoing", ongoing), ("Completed", done)):
        if not group:
            continue
        out.append(f'<div class="year-block">\n\t<h3 class="year">{label} <span class="group-count">{len(group)}</span></h3>\n\t<ul class="people">')
        out += ["\t\t" + student_item(s, "phd", programmes) for s in group]
        out.append("\t</ul>\n</div>")
    return "\n".join(out)


def msc_list(msc, programmes=None):
    years = sorted({int(s["year"]) for s in msc}, reverse=True)
    out = []
    for y in years:
        group = [s for s in msc if int(s["year"]) == y]
        out.append(f'<div class="year-block">\n\t<h3 class="year">{y} <span class="group-count">{len(group)}</span></h3>\n\t<ul class="people">')
        out += ["\t\t" + student_item(s, "msc", programmes) for s in group]
        out.append("\t</ul>\n</div>")
    return "\n".join(out)


# --------------------------------------------------------------------------- pages
def read_page(path):
    text = path.read_text(encoding="utf-8")
    m = re.match(r"---\n(.*?)\n---\n", text, flags=re.S)
    if not m:
        raise BuildError(f"{path.relative_to(ROOT)}: missing the --- header block")
    meta = {}
    for line in m.group(1).splitlines():
        if ":" in line:
            k, v = line.split(":", 1)
            meta[k.strip()] = v.strip()
    return meta, text[m.end():]


def explain_acronyms(content):
    """Inside each <section> with a <dl class="glossary">, wrap the programme acronyms
    in the course list, e.g. "(MEI, MES)", in <abbr title="..."> using that glossary."""
    def per_section(m):
        sec = m.group(0)
        if '<dl class="glossary">' not in sec:
            return sec
        terms = dict(re.findall(r"<dt>(.*?)</dt>\s*<dd>(.*?)</dd>", sec, flags=re.S))
        if not terms:
            return sec
        def wrap(par):
            inner = re.sub(r"\b(" + "|".join(map(re.escape, sorted(terms, key=len, reverse=True))) + r")\b",
                           lambda t: f'<abbr title="{html.escape(html.unescape(terms[t.group(1)]), quote=True)}">{t.group(1)}</abbr>',
                           par.group(1))
            return f"({inner})</li>"
        return re.sub(r"\(([^()<]*)\)</li>", wrap, sec)
    return re.sub(r"<section\b.*?</section>", per_section, content, flags=re.S)


def entities(s):
    return "".join(f"&#{ord(c)};" for c in s)


def nav_html(active, has_cv):
    items = []
    for key, href, label in NAV:
        cur = ' aria-current="page"' if key == active else ""
        items.append(f'\t\t\t<a href="{href}"{cur}>{label}</a>')
    if has_cv:
        items.append(f'\t\t\t<a class="nav-cv" href="{CV_FILE}">CV (PDF)</a>')
    return "\n".join(items)


def fill(template, values, where):
    def rep(m):
        k = m.group(1)
        if k not in values:
            raise BuildError(f"{where}: unknown placeholder {{{{{k}}}}}")
        return values[k]
    return re.sub(r"\{\{([A-Z_]+)\}\}", rep, template)


def build():
    entries = parse_bib(BIB.read_text(encoding="utf-8"))
    counts = {}
    for e in entries:
        fid = TYPES[e["type"]][0]
        counts[fid] = counts.get(fid, 0) + 1

    pages = sorted((SRC / "pages").glob("*.html"))
    has_cv = (ROOT / CV_FILE).exists()
    today = datetime.date.today()

    projects = load_projects()
    phd, msc, programmes = load_students()
    values = {
        "PHD_LIST": phd_list(phd, programmes),
        "MSC_LIST": msc_list(msc, programmes),
        "PROJECTS_HOME": project_tiles(projects),
        "PROJECTS_ONGOING": project_list(projects, "ongoing"),
        "PROJECTS_CLOSED": project_list(projects, "closed"),
        "COUNT_PROJECTS": str(len(projects)),
        "COUNT_PROJECTS_ONGOING": str(sum(p["status"] == "ongoing" for p in projects)),
        "COUNT_PROJECTS_CLOSED": str(sum(p["status"] == "closed" for p in projects)),
        "PUBLICATIONS_LIST": publications_list(entries),
        "SELECTED_PUBLICATIONS": selected_list(entries),
        "TYPE_FILTERS": type_filters(counts),
        "COUNT_TOTAL": str(sum(n for k, n in counts.items() if k != "thesis")),
        "COUNT_JOURNAL": str(counts.get("journal", 0)),
        "COUNT_CONFERENCE": str(counts.get("conference", 0)),
        "COUNT_BOOK": str(counts.get("book", 0)),
        "COUNT_REPORT": str(counts.get("report", 0)),
        "COUNT_PHD": str(len(phd)),
        "COUNT_MSC": str(len(msc)),
        "EMAIL": entities(EMAIL),
        "EMAIL_HREF": entities("mailto:" + EMAIL),
        "CV_BUTTON": f'<a class="btn" href="{CV_FILE}">CV (PDF)</a>' if has_cv else "",
        "LAST_UPDATED": f"{MONTHS[today.month - 1]} {today.year}",
        # Changes whenever style.css or site.js change, so browsers never use a stale copy.
        "ASSET_VERSION": hashlib.sha1(b"".join(
            p.read_bytes() for p in sorted((SRC / "assets").rglob("*")) if p.is_file())).hexdigest()[:8],
    }

    if OUT.exists():
        shutil.rmtree(OUT)
    OUT.mkdir()
    layout = (SRC / "layout.html").read_text(encoding="utf-8")
    urls = []
    for page in pages:
        meta, body = read_page(page)
        where = str(page.relative_to(ROOT))
        content = explain_acronyms(fill(body, values, where))
        page_url = "" if page.name == "index.html" else page.name
        full = fill(layout, {**values,
                             "TITLE": esc(meta.get("title", "Jacinto Estima")),
                             "DESCRIPTION": esc(meta.get("description", "")),
                             "PAGE_URL": page_url,
                             "NAV": nav_html(meta.get("nav", ""), has_cv),
                             "CONTENT": content}, "src/layout.html")
        (OUT / page.name).write_text(full, encoding="utf-8")
        urls.append(SITE_URL + page_url)

    shutil.copytree(SRC / "assets", OUT / "assets")
    for name in STATIC:
        p = ROOT / name
        if p.is_dir():
            shutil.copytree(p, OUT / name)
        elif p.exists():
            shutil.copy2(p, OUT / name)
    sitemap = "\n".join(f"  <url><loc>{u}</loc></url>" for u in urls)
    (OUT / "sitemap.xml").write_text(
        f'<?xml version="1.0" encoding="UTF-8"?>\n<urlset xmlns="http://www.sitemaps.org/schemas/sitemap/0.9">\n{sitemap}\n</urlset>\n',
        encoding="utf-8")

    print(f"Built {len(pages)} pages into {OUT.relative_to(ROOT)}/ from {len(entries)} BibTeX entries "
          f"({', '.join(f'{k}: {v}' for k, v in sorted(counts.items()))}), {len(projects)} projects "
          f"and {len(phd)} PhD + {len(msc)} MSc students.")


if __name__ == "__main__":
    try:
        build()
    except BuildError as err:
        print(f"Build failed: {err}", file=sys.stderr)
        sys.exit(1)
