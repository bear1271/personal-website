"""Generate the short public CV from the same source as the website.

Needs reportlab (pinned in requirements.txt):  python -m pip install -r requirements.txt
The creation date and file ID are fixed (invariant=1), so repeated runs on one machine give identical
bytes and git shows a change only when the profile content changes. Another platform may compress the
same pages a few bytes differently (zlib), so do not compare the PDF byte-for-byte across machines.
"""
import json
import sys
from pathlib import Path
from xml.sax.saxutils import escape

try:
    from reportlab.lib import colors
    from reportlab.lib.styles import ParagraphStyle
    from reportlab.platypus import SimpleDocTemplate, Paragraph, Spacer, HRFlowable, PageBreak, KeepTogether
except ImportError:
    sys.exit('reportlab is not installed. Run: python -m pip install -r requirements.txt')

root = Path(__file__).resolve().parent.parent


def en(value):
    """Content files hold translatable text as {"en": ..., "zh": ...}; the CV is English-only."""
    if isinstance(value, dict) and value and set(value) <= {'en', 'zh'}:
        return value.get('en')
    if isinstance(value, list):
        return [en(item) for item in value]
    if isinstance(value, dict):
        return {key: en(item) for key, item in value.items()}
    return value


p = en(json.loads((root / 'content/profile.json').read_text(encoding='utf-8')))
ui = en(json.loads((root / 'content/ui.json').read_text(encoding='utf-8')))
target = root / 'public/cv.pdf'
green = colors.HexColor('#284e40')
ink = colors.HexColor('#252d29')
muted = colors.HexColor('#626b63')
styles = {
    'name': ParagraphStyle('name', fontName='Times-Roman', fontSize=29, leading=34, textColor=ink, spaceAfter=9),
    'body': ParagraphStyle('body', fontName='Helvetica', fontSize=10, leading=15, textColor=ink, spaceAfter=8),
    'small': ParagraphStyle('small', fontName='Helvetica', fontSize=8.5, leading=13, textColor=muted, spaceAfter=8),
    'list': ParagraphStyle('list', fontName='Helvetica', fontSize=8.5, leading=12, textColor=muted, spaceAfter=4),
    'section': ParagraphStyle('section', fontName='Times-Roman', fontSize=17, leading=21, textColor=green, spaceBefore=19, spaceAfter=9),
    'title': ParagraphStyle('title', fontName='Helvetica-Bold', fontSize=10, leading=15, textColor=ink, spaceAfter=5),
}


def plain(text):
    return escape(text.replace('–', '-').replace('—', '-').replace('’', "'"))


def para(text, style='body'):
    return Paragraph(plain(text), styles[style])


def pending(project):
    """What is still open on an in-progress paper, derived from the data (same wording as the site)."""
    if project.get('progress'):
        return ''
    clauses = [ui['projects'][key] for key, field in (('statusTopic', 'topic'), ('statusMentor', 'mentor'), ('statusAbstract', 'abstract')) if project[field] is None]
    if not clauses:
        return ''
    text = '; '.join(clauses)
    return text[0].upper() + text[1:] + '.'


doc = SimpleDocTemplate(str(target), pagesize=(612, 792), leftMargin=49, rightMargin=49, topMargin=43, bottomMargin=43,
                        title=f'{p["name"]} - Short CV', author=p['name'], subject=f'Selected academic record; edition {p["updated"]}',
                        invariant=1)
in_progress_terms = ', '.join(dict.fromkeys(course['term'] for course in p['training']['inProgress']))
story = [para(p['name'], 'name'), para(f'{p["institutionShort"]} | {p["email"]}', 'small'),
         HRFlowable(width='100%', thickness=.7, color=green), Spacer(1, 13), para(p['bio']),
         para('Education', 'section'), para(p['institution'], 'title'),
         para(f'{p["role"]} | ' + ' & '.join(p['studies'])),
         para('Research interests', 'section'), para('; '.join(p['interests'])),
         para('Academic training', 'section'), para(p['training']['summary']),
         para(f'In progress - {in_progress_terms}', 'title')]
for course in p['training']['inProgress']:
    story += [para(f'{course["code"]}: {course["title"]}', 'list')]
story += [Spacer(1, 9), para('Selected completed coursework', 'title')]
for course in p['training']['completed']:
    story += [para(f'{course["code"]}: {course["title"]} ({course["term"]})', 'list')]
story += [para('Leadership and editorial service', 'section')]
for entry in p['experience']:
    story += [para(f'{entry["organization"]} | {entry["role"]} | {entry["period"]}', 'list')]
story += [PageBreak(), para(p['name'], 'name'), para('Research', 'small'),
          HRFlowable(width='100%', thickness=.7, color=green), para(ui['research']['inProgress'], 'section')]
for project in p['ongoingProjects']:
    record = [para(project['title'], 'title'), para(f'{project["period"]} | {project["type"]}', 'small'),
              para(f'{project["courseCode"]}: {project["courseTitle"]}', 'small'),
              para(project['description']), para(project['status'], 'small')]
    open_items = pending(project)
    if open_items:
        record.append(para(open_items, 'small'))
    story += [KeepTogether(record)]
story += [para(ui['research']['software'] + ' and ' + ui['research']['archival'].lower(), 'section')]
for project in [*p['researchSoftware'], *p['archivalWork']]:
    story += [para(f'{project["title"]} | {project["status"]}', 'list')]
story += [para(ui['research']['selected'], 'section')]
for project in p['projects']:
    story += [para(project['title'], 'title'), para(f'{project["period"]} | {project["type"]}', 'small'),
              para(project['description']), para(f'{project["context"]}. Instructor: {project["instructor"]}.', 'small'), Spacer(1, 7)]


def footer(canvas, document):
    canvas.setFont('Helvetica', 8)
    canvas.setFillColor(muted)
    canvas.drawString(49, 25, f'{p["name"]} | {p["updated"]}')
    canvas.drawRightString(563, 25, str(document.page))


doc.build(story, onFirstPage=footer, onLaterPages=footer)
print(f'Created {target}')
