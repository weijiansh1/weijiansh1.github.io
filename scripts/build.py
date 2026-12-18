#!/usr/bin/env python3
"""Build the homepage with Python's standard library; no install step required."""

import json
import re
import shutil
from datetime import date
from html import escape
from pathlib import Path
from string import Template
from urllib.parse import quote, urlsplit

ROOT = Path(__file__).resolve().parents[1]


def esc(value):
    return escape(str(value), quote=True)


def localized(value, tag="span", attrs=""):
    if isinstance(value, str):
        return f"<{tag}{attrs}>{esc(value)}</{tag}>"
    en, zh = value["en"], value["zh"]
    return f'<{tag}{attrs} data-en="{esc(en)}" data-zh="{esc(zh)}">{esc(en)}</{tag}>'


def safe_url(value, local=False):
    if not value:
        return ""
    parsed = urlsplit(value)
    if parsed.scheme == "https" and parsed.netloc and not parsed.username:
        return esc(value)
    if local and not parsed.scheme and not parsed.netloc and value.startswith("assets/"):
        path = (ROOT / parsed.path).resolve()
        if path.is_relative_to(ROOT / "assets") and path.is_file():
            return esc(value)
    raise ValueError(f"Expected an HTTPS URL or an existing assets/ file: {value!r}")


def icon(name, small=False):
    return f'<svg class="icon{" small" if small else ""}" aria-hidden="true"><use href="#icon-{esc(name)}"/></svg>'


def external_link(url, label, css_class="text-link"):
    return f'<a class="{css_class}" href="{safe_url(url, local=True)}" target="_blank" rel="noopener noreferrer">{localized(label)}{icon("external", True)}</a>'


def render_link(url, label, css_class="text-link", note_paths=None):
    parsed = urlsplit(url)
    if not parsed.scheme and not parsed.netloc and parsed.path.startswith("notes/") and parsed.path.endswith(".html"):
        note_file = (ROOT / parsed.path).resolve()
        if note_file.is_relative_to(ROOT / "notes") and ((note_paths and parsed.path in note_paths) or note_file.is_file()):
            return f'<a class="{css_class}" href="{esc(url)}">{localized(label)}{icon("arrow-right", True)}</a>'
    return external_link(url, label, css_class)


def image_tag(url, description, width, height, css_class="", lazy=False):
    width, height = int(width), int(height)
    if width <= 0 or height <= 0:
        raise ValueError("Image dimensions must be positive")
    attrs = ""
    if isinstance(description, dict):
        attrs = f' data-en="{esc(description["en"])}" data-zh="{esc(description["zh"])}" data-translate-attribute="alt"'
        description = description["en"]
    if lazy:
        attrs += ' loading="lazy"'
    return f'<img class="{esc(css_class)}" src="{safe_url(url, local=True)}" alt="{esc(description)}" width="{width}" height="{height}" decoding="async"{attrs}>'


def render_project(item, note_paths=None):
    questions = "".join(
        f'<li><span class="question-number" aria-hidden="true">{i:02d}</span>{localized(q)}</li>'
        for i, q in enumerate(item.get("questions", []), 1)
    )
    details = (
        '<details class="project-details" open><summary>' +
        localized({"en": "Research questions", "zh": "研究问题"}) +
        icon("plus") + f'</summary><ol role="list">{questions}</ol></details>'
    ) if questions else ""
    links = "".join(render_link(link["url"], link["label"], note_paths=note_paths) for link in item.get("links", []))
    thumbnail = (
        image_tag(item["image"], item.get("image_alt", item["name"]),
                  item.get("image_width", 352), item.get("image_height", 264), lazy=True)
        if item.get("image") else f'<span class="project-wordmark">{esc(item["name"])}</span>'
    )
    if item.get("image") and item.get("image_link"):
        thumbnail = (
            f'<a class="project-image-link" href="{safe_url(item["image_link"], local=True)}"'
            f' target="_blank" rel="noopener noreferrer">{thumbnail}</a>'
        )
    award = (
        '<p class="project-award">' + icon("award", True) + localized(item["award"]) + '</p>'
    ) if item.get("award") else ""
    return (
        '<article class="project"><div class="project-main">'
        f'<div class="project-visual">{thumbnail}</div><div class="project-content">'
        f'<div class="project-meta"><span class="project-name">{esc(item["name"])}</span>'
        + localized(item["status"], "span", ' class="project-status"')
        + f'</div>{localized(item["title"], "h3")}{award}{localized(item["description"], "p")}'
        + (f'<div class="project-links">{links}</div>' if links else "")
        + f'</div></div>{details}</article>'
    )


def render_campus_item(item, note_paths=None):
    links = "".join(render_link(link["url"], link["label"], note_paths=note_paths) for link in item.get("links", []))
    tag = localized(item["tag"], "span", ' class="campus-tag"') if item.get("tag") else ""
    return (
        '<article class="campus-item">'
        f'{localized(item["date"], "span", " class=\"campus-date\"")}'
        f'<div>{tag}{localized(item["title"], "h3")}'
        f'{localized(item["description"], "p")}'
        + (f'<div class="project-links">{links}</div>' if links else "")
        + '</div></article>'
    )


def parse_frontmatter(text):
    normalized = text.replace("\r\n", "\n")
    if not normalized.startswith("---\n"):
        return {}, normalized
    end = normalized.find("\n---\n", 4)
    if end == -1:
        return {}, normalized
    meta = {}
    for line in normalized[4:end].splitlines():
        line = line.strip()
        if not line or line.startswith("#") or ":" not in line:
            continue
        key, val = line.split(":", 1)
        val = val.strip()
        if len(val) >= 2 and val[0] == val[-1] and val[0] in {"'", '"'}:
            val = val[1:-1]
        meta[key.strip()] = val
    return meta, normalized[end + 5:]


def safe_note_url(url):
    parsed = urlsplit(url)
    if url.startswith("#"):
        return esc(url), False
    if parsed.scheme in {"https", "http"} and parsed.netloc and not parsed.username:
        return esc(url), True
    if not parsed.scheme and not parsed.netloc:
        if parsed.path.startswith("assets/"):
            target = (ROOT / parsed.path).resolve()
            if target.is_relative_to(ROOT / "assets") and target.is_file():
                return esc("../" + url), False
        if parsed.path.startswith("../assets/"):
            target = (ROOT / parsed.path.removeprefix("../")).resolve()
            if target.is_relative_to(ROOT / "assets") and target.is_file():
                return esc(url), False
        if parsed.path.startswith("notes/") and parsed.path.endswith(".html"):
            return esc(url.removeprefix("notes/")), False
        if parsed.path.endswith(".html") and "/" not in parsed.path:
            return esc(url), False
    raise ValueError(f"Unsupported URL in note markdown: {url!r}")


def _render_inline_plain(text, code_tokens):
    text = esc(text)
    text = re.sub(r"\*\*([^*]+)\*\*", r"<strong>\1</strong>", text)
    text = re.sub(r"\*([^*]+)\*", r"<em>\1</em>", text)
    for idx, html in enumerate(code_tokens):
        text = text.replace(f"\x00CODE{idx}\x00", html)
    return text


def render_inline_md(text):
    code_tokens = []

    def stash_code(match):
        code_tokens.append(f"<code>{esc(match.group(1))}</code>")
        return f"\x00CODE{len(code_tokens) - 1}\x00"

    text = re.sub(r"`([^`]+)`", stash_code, text)
    link_tokens = []

    def stash_link(match):
        label, raw_url = match.group(1), match.group(2).strip()
        href, is_ext = safe_note_url(raw_url)
        rendered_label = _render_inline_plain(label, code_tokens)
        if is_ext:
            html = f'<a href="{href}" target="_blank" rel="noopener noreferrer">{rendered_label}</a>'
        else:
            html = f'<a href="{href}">{rendered_label}</a>'
        link_tokens.append(html)
        return f"\x00LINK{len(link_tokens) - 1}\x00"

    text = re.sub(r"\[([^\]]+)\]\(([^)]+)\)", stash_link, text)
    text = _render_inline_plain(text, code_tokens)
    for idx, html in enumerate(link_tokens):
        text = text.replace(f"\x00LINK{idx}\x00", html)
    return text


def render_markdown(body):
    lines = body.replace("\r\n", "\n").splitlines()
    blocks = []
    i = 0
    while i < len(lines):
        line = lines[i]
        stripped = line.strip()
        if not stripped:
            i += 1
            continue
        if stripped.startswith("```"):
            lang = stripped[3:].strip()
            code_lines = []
            i += 1
            while i < len(lines) and not lines[i].strip().startswith("```"):
                code_lines.append(lines[i])
                i += 1
            if i < len(lines):
                i += 1
            lang_attr = f' class="language-{esc(lang)}"' if lang else ""
            blocks.append(f'<pre><code{lang_attr}>{esc(chr(10).join(code_lines))}</code></pre>')
            continue
        if stripped in {"---", "***", "___"}:
            blocks.append("<hr>")
            i += 1
            continue
        img_match = re.match(r'^!\[([^\]]*)\]\(([^)\s]+)(?:\s+"([^"]*)")?\)$', stripped)
        if img_match:
            alt, raw_src, caption = img_match.group(1), img_match.group(2), img_match.group(3)
            src, _ = safe_note_url(raw_src)
            cap = caption or alt
            cap_html = f"<figcaption>{esc(cap)}</figcaption>" if cap else ""
            blocks.append(f'<figure><img src="{src}" alt="{esc(alt)}" loading="lazy">{cap_html}</figure>')
            i += 1
            continue
        heading_match = re.match(r"^(#{1,4})\s+(.+)$", stripped)
        if heading_match:
            level = max(2, min(4, len(heading_match.group(1))))
            blocks.append(f"<h{level}>{render_inline_md(heading_match.group(2).strip())}</h{level}>")
            i += 1
            continue
        if stripped.startswith(">"):
            quote_lines = []
            while i < len(lines) and lines[i].strip().startswith(">"):
                quote_lines.append(lines[i].strip()[1:].lstrip())
                i += 1
            blocks.append(f"<blockquote><p>{render_inline_md(' '.join(quote_lines))}</p></blockquote>")
            continue
        if re.match(r"^[-*]\s+", stripped):
            items = []
            while i < len(lines) and re.match(r"^[-*]\s+", lines[i].strip()):
                items.append(f"<li>{render_inline_md(re.sub(r'^[-*]\s+', '', lines[i].strip()))}</li>")
                i += 1
            blocks.append(f'<ul>{"".join(items)}</ul>')
            continue
        if re.match(r"^\d+\.\s+", stripped):
            items = []
            while i < len(lines) and re.match(r"^\d+\.\s+", lines[i].strip()):
                items.append(f"<li>{render_inline_md(re.sub(r'^\d+\.\s+', '', lines[i].strip()))}</li>")
                i += 1
            blocks.append(f'<ol>{"".join(items)}</ol>')
            continue
        para_lines = [stripped]
        i += 1
        while i < len(lines):
            nxt = lines[i].strip()
            if not nxt or nxt.startswith(("```", "#", ">")) or nxt in {"---", "***", "___"} or re.match(r"^([-*]|\d+\.)\s+", nxt) or re.match(r"^!\[[^\]]*\]\(", nxt):
                break
            para_lines.append(nxt)
            i += 1
        blocks.append(f"<p>{render_inline_md(' '.join(para_lines))}</p>")
    return "\n".join(blocks)


def build_notes(profile, base_values, output):
    notes_dir = ROOT / "notes"
    if not notes_dir.is_dir():
        return set()
    md_files = sorted(notes_dir.glob("*.md"))
    if not md_files:
        return set()
    template = Template((ROOT / "templates" / "note.html").read_text(encoding="utf-8"))
    out_notes = output / "notes"
    out_notes.mkdir(exist_ok=True)
    generated = set()
    for md_path in md_files:
        meta, body = parse_frontmatter(md_path.read_text(encoding="utf-8"))
        if meta.get("title_en") and meta.get("title_zh"):
            title_val = {"en": meta["title_en"], "zh": meta["title_zh"]}
            page_title_raw = meta["title_en"]
            lang_toggle = (
                '<button class="language-button js-control" type="button" aria-label="Switch to Chinese" data-language-toggle>'
                '<span lang="en">EN</span><span class="language-divider">/</span><span lang="zh-CN">中</span></button>'
            )
        else:
            page_title_raw = meta.get("title") or md_path.stem
            title_val = page_title_raw
            lang_toggle = ""

        if meta.get("subtitle_en") and meta.get("subtitle_zh"):
            subtitle_html = localized({"en": meta["subtitle_en"], "zh": meta["subtitle_zh"]}, "p", ' class="note-subtitle"')
        elif meta.get("subtitle"):
            subtitle_html = f'<p class="note-subtitle">{esc(meta["subtitle"])}</p>'
        else:
            subtitle_html = ""

        meta_parts = []
        if meta.get("tag_en") and meta.get("tag_zh"):
            meta_parts.append(localized({"en": meta["tag_en"], "zh": meta["tag_zh"]}, "span", ' class="project-name"'))
        elif meta.get("tag"):
            meta_parts.append(f'<span class="project-name">{esc(meta["tag"])}</span>')
        if meta.get("date_en") and meta.get("date_zh"):
            meta_parts.append(localized({"en": meta["date_en"], "zh": meta["date_zh"]}, "span", ' class="project-status"'))
        elif meta.get("date"):
            meta_parts.append(f'<span class="project-status">{esc(meta["date"])}</span>')
        meta_html = f'<div class="note-meta">{"".join(meta_parts)}</div>' if meta_parts else ""

        name_en = profile["name"]["en"] if isinstance(profile["name"], dict) else profile["name"]
        note_values = base_values | {
            "NOTE_PAGE_TITLE": esc(f'{page_title_raw} · {name_en}'),
            "NOTE_DESCRIPTION": esc(meta.get("description") or meta.get("subtitle") or page_title_raw),
            "NOTE_LANG_TOGGLE": lang_toggle,
            "NOTE_META": meta_html,
            "NOTE_TITLE": localized(title_val) if isinstance(title_val, dict) else esc(title_val),
            "NOTE_SUBTITLE": subtitle_html,
            "NOTE_BODY": render_markdown(body),
        }
        html = template.substitute(note_values)
        html = "\n".join(line.rstrip() for line in html.splitlines()) + "\n"
        out_name = f"{md_path.stem}.html"
        (notes_dir / out_name).write_text(html, encoding="utf-8")
        (out_notes / out_name).write_text(html, encoding="utf-8")
        generated.add(f"notes/{out_name}")
    return generated


def build():
    profile = json.loads((ROOT / "site.json").read_text(encoding="utf-8"))
    research = []
    for item in profile["research"]:
        if item["icon"] not in {"embodied", "agent", "experts", "learning"}:
            raise ValueError("Choose one of the research icons: embodied, agent, experts, learning")
        research.append(
            f'<article class="research-item research-{esc(item["icon"])}">'
            f'<div class="research-icon">{icon(item["icon"])}</div>'
            f'{localized(item["title"], "h3")}{localized(item["description"], "p")}'
            + (localized(item["keywords"], "p", ' class="research-keywords"') if item.get("keywords") else "")
            + '</article>'
        )

    output = ROOT / "dist"
    output.mkdir(exist_ok=True)
    name_en = profile["name"]["en"] if isinstance(profile["name"], dict) else profile["name"]
    name_zh = profile["name"]["zh"] if isinstance(profile["name"], dict) else profile["name"]
    base_values = {
        "NAME": localized(profile["name"]),
        "AFFILIATION": localized(profile["affiliation"]),
        "YEAR": str(date.today().year),
    }
    note_paths = build_notes(profile, base_values, output)

    projects = [render_project(item, note_paths=note_paths) for item in profile.get("projects", [])]
    competitions = [render_project(item, note_paths=note_paths) for item in profile.get("competitions", [])]
    competitions_section = (
        '<section class="section" id="competitions" aria-labelledby="competitions-title">'
        '<div class="section-heading">'
        + localized({"en": "Competitions & engineering", "zh": "竞赛与工程实践"}, "h2", ' id="competitions-title"')
        + '<span class="heading-rule" aria-hidden="true"></span></div><div class="projects-list">'
        + "".join(competitions) + '</div></section>'
    ) if competitions else ""
    competitions_nav = (
        '<a class="nav-link" href="#competitions" data-en="Competitions" data-zh="竞赛实践">Competitions</a>'
    ) if competitions else ""
    competitions_mobile_nav = (
        '<a href="#competitions" data-en="Competitions" data-zh="竞赛实践">Competitions</a>'
    ) if competitions else ""

    campus_items = [render_campus_item(item, note_paths=note_paths) for item in profile.get("campus", [])]
    campus_section = (
        '<section class="section" id="campus" aria-labelledby="campus-title">'
        '<div class="section-heading">'
        + localized({"en": "Campus & honors", "zh": "校园经历与荣誉"}, "h2", ' id="campus-title"')
        + '<span class="heading-rule" aria-hidden="true"></span></div><div class="campus-list">'
        + "".join(campus_items) + '</div></section>'
    ) if campus_items else ""
    campus_nav = (
        '<a class="nav-link" href="#campus" data-en="Campus" data-zh="校园经历">Campus</a>'
    ) if campus_items else ""
    campus_mobile_nav = (
        '<a href="#campus" data-en="Campus" data-zh="校园经历">Campus</a>'
    ) if campus_items else ""

    publications = []
    for item in profile["publications"]:
        links = "".join(render_link(link["url"], link["label"], note_paths=note_paths) for link in item.get("links", []))
        publications.append(
            '<article class="publication">'
            f'<span class="publication-year">{esc(item["year"])}</span><div>'
            f'{localized(item["title"], "h3")}<p>{esc(item["authors"])}</p>'
            + localized(item["venue"], "p", ' class="venue"')
            + (f'<div class="project-links">{links}</div>' if links else "") + '</div></article>'
        )
    publications_section = (
        '<section class="section" id="publications" aria-labelledby="publications-title">'
        '<div class="section-heading">'
        + localized({"en": "Publications", "zh": "学术论文"}, "h2", ' id="publications-title"')
        + '<span class="heading-rule" aria-hidden="true"></span></div><div class="publication-list">'
        + "".join(publications) + '</div></section>'
    ) if publications else ""
    publications_nav = (
        '<a class="nav-link" href="#publications" data-en="Publications" data-zh="论文">Publications</a>'
    ) if publications else ""

    raw_emails = profile.get("email") or []
    if isinstance(raw_emails, str):
        raw_emails = [raw_emails] if raw_emails.strip() else []
    email_links = []
    for raw_email in raw_emails:
        email = raw_email.strip()
        if not email:
            continue
        if "@" not in email or any(c.isspace() for c in email):
            raise ValueError("Please use a complete email address without whitespace")
        email_links.append(
            f'<a class="text-link" href="mailto:{esc(quote(email, safe="@.+-_"))}">{icon("mail")}{esc(email).replace("@", "@<wbr>")}</a>'
        )
    email_link = "".join(email_links)

    structured_data = {
        "@context": "https://schema.org", "@type": "Person", "name": name_en,
        "url": profile["url"],
        "affiliation": {"@type": "Organization", "name": profile["affiliation"]["en"]},
        "sameAs": [profile["github"]] + ([profile["scholar"]] if profile.get("scholar") else []),
    }
    if name_zh != name_en:
        structured_data["alternateName"] = name_zh
    values = {
        "NAME": localized(profile["name"]),
        "NAME_PLAIN": esc(f"{name_en} / {name_zh}" if name_zh != name_en else name_en),
        "SITE_URL": safe_url(profile["url"]),
        "PAGE_TITLE": esc(f'{name_en} | {profile["affiliation"]["en"]}'),
        "PAGE_TITLE_EN": esc(f'{name_en} | {profile["affiliation"]["en"]}'),
        "PAGE_TITLE_ZH": esc(f'{name_zh} | {profile["affiliation"]["zh"]}'),
        "DESCRIPTION_EN": esc(profile["description"]["en"]),
        "DESCRIPTION_ZH": esc(profile["description"]["zh"]),
        "AFFILIATION": localized(profile["affiliation"]),
        "AFFILIATION_URL": safe_url(profile["affiliation_url"]),
        "COLLEGE": localized(profile["college"], "p", ' class="sidebar-college"') if profile.get("college") else "",
        "GITHUB": safe_url(profile["github"]),
        "INTRO": localized(profile["intro"]), "BIO": localized(profile["bio"]),
        "RESEARCH": "\n".join(research), "PROJECTS": "\n".join(projects),
        "COMPETITIONS": competitions_section, "COMPETITIONS_NAV": competitions_nav,
        "COMPETITIONS_MOBILE_NAV": competitions_mobile_nav,
        "CAMPUS": campus_section, "CAMPUS_NAV": campus_nav,
        "CAMPUS_MOBILE_NAV": campus_mobile_nav,
        "PUBLICATIONS": publications_section, "PUBLICATIONS_NAV": publications_nav,
        "CONTACT": localized(profile["contact"]), "EMAIL_LINK": email_link,
        "CV_LINK": external_link(profile["cv"], {"en": "CV", "zh": "简历"}) if profile.get("cv") else "",
        "SCHOLAR_LINK": external_link(profile["scholar"], "Google Scholar") if profile.get("scholar") else "",
        "PORTRAIT": (
            '<figure class="resume-portrait">'
            + image_tag(profile["portrait"], profile["name"], 152, 190, "portrait")
            + '</figure>'
        ) if profile.get("portrait") else "",
        "STRUCTURED_DATA": json.dumps(structured_data, ensure_ascii=False).replace("<", "\\u003c"),
        "YEAR": str(date.today().year),
        "REDIRECT_TARGET": "index.html",
        "REDIRECT_SCRIPT": "assets/redirect.js",
    }
    for page in ("index.html", "resume.html"):
        html = Template((ROOT / "templates" / page).read_text(encoding="utf-8")).substitute(values)
        html = "\n".join(line.rstrip() for line in html.splitlines()) + "\n"
        (ROOT / page).write_text(html, encoding="utf-8")
        shutil.copy2(ROOT / page, output / page)

    life_moments_count = 0
    if profile.get("life"):
        life = profile["life"]
        moments = []
        for item in life.get("moments", []):
            img = image_tag(
                item["image"],
                item.get("alt", item["caption"]),
                item.get("width", 1024),
                item.get("height", 768),
                css_class="life-photo",
                lazy=True,
            )
            photo_href = safe_url(item.get("link", item["image"]), local=True)
            date_html = localized(item["date"], "span", ' class="life-card-date"') if item.get("date") else ""
            cap_html = localized(item["caption"], "span", ' class="life-card-caption"') if item.get("caption") else ""
            moments.append(
                f'<figure class="life-card">'
                f'<a class="life-photo-link" href="{photo_href}" target="_blank" rel="noopener noreferrer">{img}</a>'
                f'<figcaption>{date_html}{cap_html}</figcaption></figure>'
            )
        life_moments_count = len(moments)
        life_notes = [render_campus_item(item, note_paths=note_paths) for item in life.get("notes", [])]
        life_notes_html = (
            '<div class="campus-list">' + "".join(life_notes) + '</div>'
            if life_notes else
            '<p class="life-empty" data-en="Essays and casual reflections on travel, campus life, and ideas outside research are on the way." data-zh="关于旅途、校园日常与随想的长文杂谈正在酝酿中，写好后会陆续放在这里。">Essays and casual reflections on travel, campus life, and ideas outside research are on the way.</p>'
        )
        life_title_en = life["title"]["en"]
        life_title_zh = life["title"]["zh"]
        life_values = base_values | {
            "SITE_URL": safe_url(profile["url"].rstrip("/") + "/life.html"),
            "LIFE_PAGE_TITLE_EN": esc(f'{life_title_en} · {name_en}'),
            "LIFE_PAGE_TITLE_ZH": esc(f'{life_title_zh} · {name_zh}'),
            "LIFE_DESCRIPTION_EN": esc(life["intro"]["en"]),
            "LIFE_DESCRIPTION_ZH": esc(life["intro"]["zh"]),
            "LIFE_KICKER": localized(life["kicker"]),
            "LIFE_TITLE": localized(life["title"]),
            "LIFE_INTRO": localized(life["intro"]),
            "LIFE_MOMENTS": "\n".join(moments),
            "LIFE_NOTES": life_notes_html,
        }
        life_html = Template((ROOT / "templates" / "life.html").read_text(encoding="utf-8")).substitute(life_values)
        life_html = "\n".join(line.rstrip() for line in life_html.splitlines()) + "\n"
        (ROOT / "life.html").write_text(life_html, encoding="utf-8")
        shutil.copy2(ROOT / "life.html", output / "life.html")

    shutil.copy2(ROOT / ".nojekyll", output / ".nojekyll")
    if (output / "assets").exists():
        shutil.rmtree(output / "assets")
    shutil.copytree(ROOT / "assets", output / "assets")

    # Preserve the former project-site URL and already-shared asset links.
    legacy = output / "weijianshi.github.io"
    if legacy.exists():
        shutil.rmtree(legacy)
    legacy.mkdir()
    redirect = Template((ROOT / "templates" / "resume.html").read_text(encoding="utf-8")).substitute(
        values | {"REDIRECT_TARGET": "../", "REDIRECT_SCRIPT": "../assets/redirect.js"}
    )
    for page in ("index.html", "resume.html"):
        (legacy / page).write_text(redirect, encoding="utf-8")
    shutil.copytree(output / "assets", legacy / "assets")
    print(
        f'Built homepage, life.html, redirects and dist/ — {len(research)} research areas, '
        f'{len(projects)} research project(s), {len(competitions)} competition(s), '
        f'{len(campus_items)} campus item(s), {life_moments_count} life moment(s), '
        f'{len(publications)} publication(s), {len(note_paths)} note(s).'
    )


if __name__ == "__main__":
    build()
