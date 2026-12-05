#!/usr/bin/env python3
"""Build a tailored, ATS-friendly resume from a reusable JSON profile."""

from __future__ import annotations

import argparse
import html
import json
import re
import shutil
import subprocess
import textwrap
from pathlib import Path
from typing import Any

PROJECT_DIR = Path(__file__).resolve().parent
DEFAULT_PROFILE = PROJECT_DIR / "profile.json"


def csv_items(values: list[str] | None) -> list[str]:
    items: list[str] = []
    for value in values or []:
        items.extend(part.strip() for part in value.split(",") if part.strip())
    return items


def slugify(value: str) -> str:
    return re.sub(r"[^A-Za-z0-9]+", "_", value).strip("_") or "resume"


def esc(value: Any) -> str:
    return html.escape(str(value or ""), quote=True)


def load_profile(path: Path) -> dict[str, Any]:
    try:
        return json.loads(path.read_text(encoding="utf-8"))
    except FileNotFoundError:
        raise SystemExit(f"Profile not found: {path}")
    except json.JSONDecodeError as exc:
        raise SystemExit(f"Invalid JSON in {path}: {exc}")


def apply_overrides(profile: dict[str, Any], args: argparse.Namespace) -> dict[str, Any]:
    result = json.loads(json.dumps(profile))
    for key in ("name", "title", "about", "email", "phone", "location", "linkedin", "github"):
        value = getattr(args, key, None)
        if value:
            result[key] = value
    supplied = csv_items(args.skill)
    if supplied:
        if args.replace_skills:
            result["skills"] = supplied
        else:
            existing = result.setdefault("skills", [])
            seen = {str(item).casefold() for item in existing}
            existing.extend(item for item in supplied if item.casefold() not in seen)
    result["target_job_title"] = args.job_title or ""
    result["target_company"] = args.company or ""
    if args.target_keywords:
        result["target_keywords"] = csv_items(args.target_keywords)
    return result


def render_experience(items: list[dict[str, Any]]) -> str:
    blocks = []
    for item in items:
        bullets = "".join(f"<li>{esc(point)}</li>" for point in item.get("bullets", []))
        blocks.append(f"""<section class="role"><div class="dates">{esc(item.get('dates'))}</div><div>
<h3>{esc(item.get('company'))}</h3><div class="meta">{esc(item.get('location'))}</div>
<h4>{esc(item.get('role'))}</h4><ul>{bullets}</ul></div></section>""")
    return "".join(blocks)


def render_html(profile: dict[str, Any]) -> str:
    def experience_table(item: dict[str, Any]) -> str:
        date = esc(item.get("dates", "")).replace(" ", "&nbsp;")
        bullets = "".join(f"<li>{esc(point)}</li>" for point in item.get("bullets", []))
        if profile.get("single_column"):
            return f'''<section class="experience"><div class="role">{esc(item.get('role'))} | {esc(item.get('company'))}</div>
<div class="company">{date} | {esc(item.get('location'))}</div><ul>{bullets}</ul></section>'''
        return f"""<table class="experience"><tr><td class="date">{date}</td><td class="detail">
<div class="role">{esc(item.get('role'))}</div>
<div class="company">{esc(item.get('company'))} <span class="meta">| {esc(item.get('location'))}</span></div>
<ul>{bullets}</ul></td></tr></table>"""

    all_skills = list(dict.fromkeys(profile.get("skills", []) + profile.get("target_keywords", [])))
    categories = {
        "Backend": ["ruby", "rails", "postgres", "mysql", "mongo", "redis", "sidekiq", "memcached", "rest", "graphql", "node", "kafka", "data model", "query optim"],
        "Healthcare": ["healthcare", "hipaa", "hl7", "mirth", "fhir", "ehr", "clinical rules"],
        "Integrations": ["stripe", "paypal", "braintree", "payment", "webhook", "twilio", "docusign", "document-signing", "google maps", "google places", "google api"],
        "AI and automation": ["ai ", "openai", "anthropic", "claude", "n8n", "automation", "llm"],
        "Other languages": ["python"],
        "Cloud and delivery": ["aws", "azure", "cloud", "docker", "kubernetes", "ci/cd", "observability", "digitalocean", "heroku", "fly.io", "linode"],
        "Testing": ["rspec", "component testing", "automated testing"],
        "Leadership": ["leadership", "review", "mentor", "architecture"],
        "Frontend": ["react", "javascript", "typescript", "html", "css", "frontend"],
    }
    grouped: dict[str, list[str]] = {key: [] for key in categories}
    other: list[str] = []
    for skill in all_skills:
        low = skill.casefold()
        label = next((name for name, terms in categories.items() if any(term in low for term in terms)), None)
        (grouped[label] if label else other).append(skill)
    if other:
        grouped["Additional skills"] = other
    skill_rows = "".join(
        f"<tr><td class='label'>{esc(label)}</td><td>{esc(', '.join(values))}</td></tr>"
        for label, values in grouped.items() if values
    )
    skills_body = f'<table class="skills">{skill_rows}</table>'
    if profile.get("single_column"):
        skills_body = "".join(
            f'<p><strong>{esc(label)}:</strong> '
            + ", ".join(f'<span class="skill-phrase">{esc(skill)}</span>' for skill in values)
            + "</p>"
            for label, values in grouped.items() if values
        )
    experience = profile.get("experience", [])
    experience_html = "".join(experience_table(item) for item in experience)
    project_html = "".join(
        f"<article class='project'><h3>{esc(item.get('title'))}</h3>"
        f"<p>{esc(item.get('description'))}</p></article>"
        for item in profile.get("projects", [])
    )
    education_rows = "".join(
        f"<tr><td class='label'>Education</td><td><strong>{esc(item.get('degree'))}</strong>"
        f"<div class='education-meta'>{esc(item.get('school'))}</div>"
        + (f"<div class='education-meta'>CGPA: {esc(item['gpa'])}</div>" if item.get('gpa') else "")
        + "</td>"
        f"<td class='education-date'>{esc(item.get('dates'))}</td></tr>"
        for item in profile.get("education", [])
    )
    professional_development = profile.get(
        "professional_development",
        ["Python course", "DevOps Training", "Ruby on Rails Global Summit 2023", "Google Soft Skills Program"],
    )
    if professional_development:
        education_rows += (
            "<tr><td class='label'>Professional Development</td>"
            f"<td class='development-list' colspan='2'>{esc(' | '.join(professional_development))}</td></tr>"
        )
    relocation = f" &nbsp;|&nbsp; {esc(profile['relocation'])}" if profile.get("relocation") else ""
    speaking = "".join(f"<p>{esc(item)}</p>" for item in profile.get("speaking", []))
    speaking_section = f"<section><h2>Speaking</h2>{speaking}</section>" if speaking else ""
    education_heading = "Education and Professional Development" if professional_development else "Education"
    education_body = f'<table class="education">{education_rows}</table>'
    if profile.get("single_column") and not professional_development:
        education_body = "".join(
            f"<p><strong>{esc(item.get('degree'))}</strong> | {esc(item.get('dates'))}<br>"
            f"{esc(item.get('school'))}"
            + (f"<br>CGPA: {esc(item['gpa'])}" if item.get("gpa") else "")
            + "</p>"
            for item in profile.get("education", [])
        )
    return f"""<!DOCTYPE html><html lang="en-GB"><head><meta charset="UTF-8"><title>{esc(profile.get('name'))} Resume</title>
<style>
@page {{ size: A4; margin: 14mm 18mm 18mm 18mm; }} * {{ box-sizing: border-box; }}
body {{ margin: 0; font-family: Georgia, 'Times New Roman', serif; color: #222; font-size: 8.8pt; line-height: 1.26; }}
h1 {{ margin: 0 0 1mm; color: #16324a; font-size: 23pt; line-height: 1; letter-spacing: .2pt; }}
.tagline {{ color: #2e78a8; font-size: 11pt; font-weight: bold; margin-bottom: 1.4mm; }}
.contact {{ color: #5b6775; font-size: 8pt; line-height: 1.35; margin-bottom: 2.5mm; }} .contact a {{ color: #5b6775; text-decoration: none; }}
h2 {{ color: #16324a; font-size: 11pt; margin: 3.2mm 0 1.2mm; text-transform: uppercase; border-bottom: 1.2pt solid #2e78a8; padding-bottom: .8mm; page-break-after: avoid; }}
p {{ margin: 0 0 1.5mm; }} .profile {{ font-size: 8.7pt; line-height: 1.32; }}
.experience,.skills,.education,.languages {{ width: 100%; border-collapse: collapse; table-layout: fixed; }}
.experience {{ margin-bottom: 1.2mm; page-break-inside: avoid; }}
.experience .date {{ width: 40mm; min-width: 40mm; max-width: 40mm; background: #eaf2f8; color: #2e78a8; font-weight: bold; vertical-align: top; padding: 1.5mm 2mm; font-size: 8pt; line-height: 1.2; white-space: nowrap; word-break: keep-all; hyphens: none; }}
.experience .detail {{ vertical-align: top; padding: .3mm 0 .5mm 3mm; }} .company {{ color: #666; font-size: 7.8pt; margin-bottom: .5mm; }}
.meta {{ color: #666; font-size: 7.8pt; font-weight: normal; }} .role {{ color: #16324a; font-weight: bold; font-size: 9.2pt; margin-bottom: .2mm; }}
ul {{ margin: 0; padding-left: 4.4mm; }} li {{ margin: 0 0 .55mm; }} .page-break {{ page-break-before: always; }}
.project {{ page-break-inside: avoid; margin: 0 0 2mm; }} .project h3 {{ margin: 0 0 .5mm; color: #16324a; font-size: 9.4pt; }} .project p {{ margin: 0; }}
.spaced .profile, .spaced .experience .detail, .spaced .project p {{ font-size: 10pt; line-height: 1.35; }}
.spaced .experience {{ margin-bottom: 2mm; }}
.spaced .project {{ margin-bottom: 2.6mm; }}
.skills {{ border: .5pt solid #dbe8f1; }}
.skills tr:nth-child(even) {{ background: #f5f9fc; }}
.skills td {{ vertical-align: top; padding: 1.05mm 1.6mm; font-size: 8.2pt; line-height: 1.28; border-bottom: .35pt solid #e4edf4; }}
.skills tr:last-child td {{ border-bottom: 0; }}
.skills .label {{ width: 38mm; color: #1f6f9f; font-weight: bold; padding-right: 2mm; border-left: 2pt solid #2e78a8; }}
.education {{ border: .5pt solid #dbe8f1; page-break-inside: avoid; }}
.education tr:nth-child(even) {{ background: #f5f9fc; }}
.education td {{ vertical-align: top; padding: 1.5mm 1.8mm; font-size: 8.4pt; line-height: 1.3; border-bottom: .35pt solid #e4edf4; }}
.education tr:last-child td {{ border-bottom: 0; }}
.education .label {{ width: 44mm; color: #1f6f9f; font-weight: bold; border-left: 2pt solid #2e78a8; }}
.education .education-date {{ width: 27mm; text-align: right; white-space: nowrap; color: #5b6775; font-weight: bold; }}
.education-meta {{ color: #5b6775; margin-top: .35mm; }}
.development-list {{ color: #2f3e4d; }}
.languages td {{ padding-right: 10mm; }}
.skill-phrase {{ white-space: nowrap; }}
body {{ font-family: Arial, 'Liberation Sans', sans-serif; font-size: 10pt; }}
.profile, .contact, .company, .meta, .role, .project h3, .experience .date, .skills td, .education td {{ font-size: 10pt; }}
h2 {{ font-weight: bold; }} section {{ page-break-inside: avoid; }}
.spaced .profile, .spaced .experience li, .spaced .project p {{ font-size: 10.5pt; line-height: 1.32; }}
.spaced .experience {{ margin-bottom: 2mm; }}
.spaced .project {{ margin-bottom: 2.3mm; }}
.skills td, .education td, .languages td {{ font-size: 10.5pt; line-height: 1.4; }}
</style></head><body>
<div class="{'spaced' if profile.get('skills_on_new_page') else ''}"><h1>{esc(profile.get('name', '')).upper()}</h1><div class="tagline">{esc(profile.get('title'))}</div>
<div class="contact">{esc(profile.get('location'))} &nbsp;|&nbsp; {esc(profile.get('email'))} &nbsp;|&nbsp; {esc(profile.get('phone'))}<br>{esc(profile.get('linkedin'))} &nbsp;|&nbsp; {esc(profile.get('github'))}{relocation}</div>
<h2>Professional Profile</h2><p class="profile">{esc(profile.get('about')).replace(chr(10) * 2, '</p><p class="profile">')}</p>
<h2>Work Experience</h2>{experience_html}
<h2>{esc(profile.get('projects_heading', 'Selected Projects'))}</h2>{project_html}</div>
<section><h2>Technical Skills</h2>{skills_body}</section>
<section><h2>{education_heading}</h2>{education_body}</section>
{speaking_section}
<h2>Languages</h2><table class="languages"><tr><td><b>English</b> - Professional working proficiency</td><td><b>Urdu</b> - Native / full professional proficiency</td></tr></table>
</body></html>"""


def pdf_escape(value: str) -> str:
    return value.replace("\\", "\\\\").replace("(", "\\(").replace(")", "\\)")


def plaintext_lines(profile: dict[str, Any]) -> list[tuple[str, int]]:
    lines: list[tuple[str, int]] = [(str(profile.get("name", "")), 18), (str(profile.get("title", "")), 12)]
    contact = " | ".join(str(profile.get(k)) for k in ("location", "email", "phone", "linkedin", "github") if profile.get(k))
    lines.append((contact, 8))
    if profile.get("target_job_title") or profile.get("target_company"):
        target = f"Target: {profile.get('target_job_title') or 'Role'}"
        if profile.get("target_company"):
            target += f" at {profile['target_company']}"
        lines.append((target, 10))
    lines.append(("PROFESSIONAL PROFILE", 11))
    lines.extend((part, 9) for part in textwrap.wrap(str(profile.get("about", "")), 105))
    lines.append(("CORE SKILLS", 11))
    lines.extend((part, 9) for part in textwrap.wrap(" | ".join(profile.get("skills", [])), 105))
    lines.append(("PROFESSIONAL EXPERIENCE", 11))
    for item in profile.get("experience", []):
        lines.append((f"{item.get('dates', '')}  {item.get('company', '')}", 10))
        lines.append((f"{item.get('role', '')} | {item.get('location', '')}", 9))
        for bullet in item.get("bullets", []):
            wrapped = textwrap.wrap(str(bullet), 100) or [""]
            lines.append((f"- {wrapped[0]}", 9))
            lines.extend((f"  {part}", 9) for part in wrapped[1:])
    lines.append(("EDUCATION", 11))
    for item in profile.get("education", []):
        lines.append((f"{item.get('degree', '')} - {item.get('school', '')} | {item.get('dates', '')}", 9))
    if profile.get("target_keywords"):
        lines.append(("TARGET KEYWORDS", 11))
        lines.extend((part, 9) for part in textwrap.wrap(" | ".join(profile["target_keywords"]), 105))
    return lines


def write_basic_pdf(profile: dict[str, Any], path: Path) -> None:
    pages: list[list[tuple[str, int]]] = [[]]
    used = 0
    for line in plaintext_lines(profile):
        height = 24 if line[1] >= 18 else 18 if line[1] >= 11 else 13
        if used + height > 745 and pages[-1]:
            pages.append([])
            used = 0
        pages[-1].append(line)
        used += height
    objects: list[bytes] = [b"<< /Type /Catalog /Pages 2 0 R >>"]
    page_ids = [4 + i * 2 for i in range(len(pages))]
    objects.append(f"<< /Type /Pages /Count {len(pages)} /Kids [{' '.join(f'{n} 0 R' for n in page_ids)}] >>".encode())
    objects.append(b"<< /Type /Font /Subtype /Type1 /BaseFont /Helvetica >>")
    for index, page in enumerate(pages):
        content_id = page_ids[index] + 1
        objects.append(f"<< /Type /Page /Parent 2 0 R /MediaBox [0 0 595 842] /Resources << /Font << /F1 3 0 R >> >> /Contents {content_id} 0 R >>".encode())
        y, commands = 806, []
        for line, size in page:
            commands.append(f"BT /F1 {size} Tf 44 {y} Td ({pdf_escape(line)}) Tj ET")
            y -= 24 if size >= 18 else 18 if size >= 11 else 13
        stream = "\n".join(commands).encode("latin-1", "replace")
        objects.append(b"<< /Length " + str(len(stream)).encode() + b" >>\nstream\n" + stream + b"\nendstream")
    data = bytearray(b"%PDF-1.4\n%\xe2\xe3\xcf\xd3\n")
    offsets = [0]
    for number, obj in enumerate(objects, 1):
        offsets.append(len(data))
        data.extend(f"{number} 0 obj\n".encode() + obj + b"\nendobj\n")
    xref = len(data)
    data.extend(f"xref\n0 {len(objects)+1}\n0000000000 65535 f \n".encode())
    data.extend(b"".join(f"{offset:010d} 00000 n \n".encode() for offset in offsets[1:]))
    data.extend(f"trailer\n<< /Size {len(objects)+1} /Root 1 0 R >>\nstartxref\n{xref}\n%%EOF\n".encode())
    path.write_bytes(data)


def write_output(profile: dict[str, Any], output: Path, fmt: str) -> list[Path]:
    output.parent.mkdir(parents=True, exist_ok=True)
    html_text = render_html(profile)
    written = []
    if fmt in {"html", "both"}:
        html_path = output if output.suffix.lower() == ".html" else output.with_suffix(".html")
        html_path.write_text(html_text, encoding="utf-8")
        written.append(html_path)
    if fmt in {"pdf", "both"}:
        pdf_path = output if output.suffix.lower() == ".pdf" else output.with_suffix(".pdf")
        wkhtmltopdf = shutil.which("wkhtmltopdf") or "/home/umair/Documents/Codex/2026-08-15/update-my-linkedin-according-to-docx-4/wkhtmltopdf-local"
        if Path(wkhtmltopdf).is_file():
            source = output.with_suffix(".render.html")
            source.write_text(html_text, encoding="utf-8")
            try:
                subprocess.run([wkhtmltopdf, "--quiet", "--enable-local-file-access", str(source), str(pdf_path)], check=True)
            finally:
                source.unlink(missing_ok=True)
        else:
            try:
                from weasyprint import HTML
            except ImportError:
                write_basic_pdf(profile, pdf_path)
            else:
                HTML(string=html_text, base_url=str(PROJECT_DIR)).write_pdf(pdf_path)
        written.append(pdf_path)
    return written


def build_parser() -> argparse.ArgumentParser:
    p = argparse.ArgumentParser(description="Create a tailored resume from simple arguments.")
    p.add_argument("--profile", type=Path, default=DEFAULT_PROFILE)
    for flag in ("name", "title", "about", "email", "phone", "location", "linkedin", "github"):
        p.add_argument(f"--{flag}")
    p.add_argument("--skill", action="append", help="Skill or comma-separated skills; repeatable")
    p.add_argument("--replace-skills", action="store_true")
    p.add_argument("--job-title")
    p.add_argument("--company")
    p.add_argument("--target-keywords", action="append", help="Comma-separated; repeatable")
    p.add_argument("--format", choices=("pdf", "html", "both"), default="pdf")
    p.add_argument("--output", type=Path)
    return p


def main(argv: list[str] | None = None) -> int:
    args = build_parser().parse_args(argv)
    profile = apply_overrides(load_profile(args.profile), args)
    name = "_".join(filter(None, [profile.get("name"), args.company, args.job_title, "Resume"]))
    output = args.output or PROJECT_DIR / "output" / slugify(name)
    for path in write_output(profile, output.expanduser().resolve(), args.format):
        print(path)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
