#!/usr/bin/env python3
"""Render a CV PDF from a content YAML (CV.yaml / CV Research.yaml).

usage: python3 Render.py CONTENT.yaml OUT.pdf [--skills-under-summary | --skills-bottom] [--highlight]
--highlight paints yellow behind text marked in the yaml (summary_highlight: true, a skills line
with highlight: true, or a bullet written as {text: ..., highlight: true}); without it the marks are ignored.
Layout constants below were measured from the original Word/Quartz PDFs (points, y measured
from the top of an A4 page 594.96 x 841.92, baselines snapped to Quartz's 0.24pt grid).
"""
import re, sys, yaml, argparse, os
from reportlab.pdfgen import canvas
from reportlab.pdfbase import pdfmetrics
from reportlab.pdfbase.ttfonts import TTFont

HERE = os.path.dirname(os.path.abspath(__file__))
BULLET = '\u2022'  # plain built-in bullet; drawn in the body font
FONT = {'r': 'Helvetica', 'b': 'Helvetica-Bold', 'i': 'Helvetica-Oblique'}

def font_dir():
    """Optional folder with Arial.ttf, Arial Bold.ttf, and Arial Italic.ttf.

    JOB_SEEKER_FONT_DIR wins. Otherwise cv_font_dir in Config/Config.yaml.
    """
    env = os.environ.get('JOB_SEEKER_FONT_DIR', '').strip()
    if env:
        return os.path.expanduser(env)
    cfg_path = os.path.join(os.path.dirname(HERE), 'Config', 'Config.yaml')
    if not os.path.isfile(cfg_path):
        return ''
    try:
        loaded = yaml.safe_load(open(cfg_path, encoding='utf-8')) or {}
    except Exception:
        return ''
    if not isinstance(loaded, dict):
        return ''
    return os.path.expanduser(str(loaded.get('cv_font_dir') or '').strip())

def use_arial(directory):
    """Register the user's Arial files when all three are present."""
    regular = os.path.join(directory, 'Arial.ttf')
    bold = os.path.join(directory, 'Arial Bold.ttf')
    italic = os.path.join(directory, 'Arial Italic.ttf')
    if not (os.path.isfile(regular) and os.path.isfile(bold) and os.path.isfile(italic)):
        return None
    pdfmetrics.registerFont(TTFont('Arial', regular))
    pdfmetrics.registerFont(TTFont('Arial-Bold', bold))
    pdfmetrics.registerFont(TTFont('Arial-Italic', italic))
    return regular, bold, italic

# ---- page geometry ----
PW, PH = 594.96, 841.92
LEFT, RIGHT = 90.0, 505.04          # text column; justified lines end at RIGHT
INDENT = 104.19                      # bullet text / hanging indent
RULE_X0, RULE_X1, RULE_DY, RULE_T = 88.56, 506.40, 2.64, 0.48   # rule top = heading baseline + RULE_DY
DATE_RIGHT = 502.70                  # right edge of right-aligned dates
TOP_P1, TOP_PN = 85.20, 81.36        # first baseline on page 1 (name) / later pages
BOTTOM = 770.0                       # last allowed baseline
PAGENUM_X, PAGENUM_Y, PAGENUM_SZ = 294.24, 792.24, 12.0
BODY, HEAD, NAME = 10.08, 12.0, 13.92
HL_RGB = (1.0, 0.95, 0.0)             # highlight colour (yellow), used only with --highlight
HL_BELOW, HL_H = 2.88, 11.52          # band from baseline-2.88 up one line pitch -> wrapped lines touch
# ---- vertical rhythm (baseline to baseline) ----
G_NAME_CONTACT = 12.24
G_CONTACT_HEAD = 21.12
G_HEAD_FIRST = 15.36      # section heading -> first line under it
G_LINE = 11.52            # normal line pitch (wrapped lines, bullet to bullet, org -> role)
G_ROLE_BULLET = 12.72     # role/date line -> first bullet
G_ENTRY = 14.16           # last line of an entry -> next entry org
G_SECTION = 21.24         # last line of a section -> next section heading
GRID = 0.24
# Two text "metrics" modes exist in the originals:
#  'word' - text Word laid out itself: glyphs drawn at 10.08pt but advanced with 10pt widths
#           (every advance x 10/10.08), and justified lines may squeeze spaces down to
#           COMPRESS_MIN of normal to pull one more word onto the line.
#  'full' - text later re-set by the PDF edit tooling: normal 10.08pt advances, no squeezing.
# Default for body text is 'full'; entries/bullets can say metrics: word.
HSCALE = {'word': 10 / 10.08, 'full': 1.0}
COMPRESS_MIN = {'word': 0.75, 'full': 1.0}

def snap(y): return round(y / GRID) * GRID

# Pair kerning applies only when the user's Arial files include a kern table.
from fontTools.ttLib import TTFont as _FT
KERN = {}
ITALIC_CHARS = None  # None = Helvetica-Oblique, every character is allowed

def _kern_table(path):
    try:
        font = _FT(path)
        table = font['kern'].kernTables[0].kernTable
    except Exception:
        return {}
    cmap = font.getBestCmap(); inv = {}
    for uni, name in cmap.items():
        inv.setdefault(name, uni)
    upm = font['head'].unitsPerEm
    return {(chr(inv[a]), chr(inv[b])): v / upm for (a, b), v in table.items() if a in inv and b in inv}

_dir = font_dir()
_arial = use_arial(_dir) if _dir else None
if _arial:
    FONT = {'r': 'Arial', 'b': 'Arial-Bold', 'i': 'Arial-Italic'}
    regular, bold, italic = _arial
    KERN = {'r': _kern_table(regular), 'b': _kern_table(bold)}
    ITALIC_CHARS = set(chr(u) for u in _FT(italic).getBestCmap())
KERN_ON = {'word': True, 'full': False}

def kern_pairs(t, f, m):
    """list of (index, offset_in_em) where a kern applies before t[index]"""
    if not KERN_ON[m] or f not in KERN: return []
    k = KERN[f]; return [(i, k[(t[i-1], t[i])]) for i in range(1, len(t)) if (t[i-1], t[i]) in k]

def kern(a, b, f, m, s=BODY):
    if not KERN_ON[m] or f not in KERN: return 0.0
    return KERN[f].get((a, b), 0.0) * s * HSCALE[m]

def sw(t, f='r', s=BODY, m='full'):
    return (pdfmetrics.stringWidth(t, FONT[f], s) + sum(v for _, v in kern_pairs(t, f, m)) * s) * HSCALE[m]

def runs(text):
    """'**bold** plain *italic*' -> [(style, text)]"""
    out = []
    for part in re.split(r'(\*\*[^*]+\*\*|\*[^*]+\*)', text):
        if not part: continue
        if part.startswith('**'): out.append(('b', part[2:-2]))
        elif part.startswith('*'):
            body = part[1:-1]
            if ITALIC_CHARS is not None:
                bad = set(body) - ITALIC_CHARS
                if bad:
                    sys.exit(f'italic text uses characters missing from Arial Italic.ttf: {sorted(bad)}')
            out.append(('i', body))
        else: out.append(('r', part))
    return out

def words(text):
    """split rich text into words; each word = list of (style, chunk)."""
    ws, cur = [], []
    for st, t in runs(text):
        for i, piece in enumerate(t.split(' ')):
            if i > 0:
                if cur: ws.append(cur)
                cur = []
            if piece: cur.append((st, piece))
    if cur: ws.append(cur)
    return ws

def wwidth(w, m): return sum(sw(t, st, BODY, m) for st, t in w)

def wrap(text, x0, x1, m='full', justify=True):
    ws = words(text); lines, cur = [], []
    sp = sw(' ', 'r', BODY, m); cmin = COMPRESS_MIN[m] if justify else 1.0
    for w in ws:
        if cur:
            cand = cur + [w]
            glyphs = sum(wwidth(x, m) for x in cand)
            if glyphs + sp * cmin * (len(cand) - 1) > (x1 - x0) + 0.01:
                lines.append(cur); cur = [w]; continue
        cur.append(w)
    if cur: lines.append(cur)
    return lines

def draw(c, x, y, s, font, size, m='full'):
    t = c.beginText(x, PH - snap(y)); t.setFont(font, size); t.setHorizScale(HSCALE[m] * 100)
    t.textOut(s); c.drawText(t)

class Doc:
    def __init__(self, path):
        self.c = canvas.Canvas(path, pagesize=(PW, PH), pageCompression=1, initialFontName=FONT['r'], initialFontSize=BODY)
        self.c.setTitle(''); self.c.setAuthor(''); self.c.setCreator(''); self.c.setProducer('CV Template')
        self.page = 1
        self.hl_on = False          # set by render(highlight=True)

    def text(self, x, y, s, style='r', size=BODY, m='full'):
        cuts = kern_pairs(s, style, m); start = 0
        for i, v in cuts + [(len(s), 0)]:
            seg = s[start:i]
            if seg: draw(self.c, x, y, seg, FONT[style], size, m); x += sw(seg, style, size, m)
            x += v * size * HSCALE[m]; start = i

    def band(self, xa, xb, y):
        c = self.c; c.saveState(); c.setFillColorRGB(*HL_RGB)
        c.rect(xa, PH - snap(y) - HL_BELOW, xb - xa, HL_H, stroke=0, fill=1); c.restoreState()

    def line_words(self, line, x0, y, justify, x1=RIGHT, m='full', hl=False):
        sp = sw(' ', 'r', BODY, m)
        # kerning across the space: (last char, ' ') and (' ', next first char)
        kb = [(kern(w[-1][1][-1], ' ', w[-1][0], m), kern(' ', n[0][1][0], n[0][0], m)) for w, n in zip(line, line[1:])]
        nat = sum(wwidth(w, m) for w in line) + sp * (len(line) - 1) + sum(p + q for p, q in kb)
        extra = (x1 - x0 - nat) / (len(line) - 1) if justify and len(line) > 1 else 0
        if hl and self.hl_on: self.band(x0, x1 if (justify and len(line) > 1) else x0 + nat, y)
        x = x0
        for k, w in enumerate(line):
            for st, t in w:
                self.text(x, y, t, st, BODY, m); x += sw(t, st, BODY, m)
            if k < len(line) - 1:
                x += kb[k][0]
                self.text(x, y, ' ', w[-1][0], BODY, m)   # real space glyph keeps text extractable
                x += sp + kb[k][1] + extra

    def paragraph(self, text, x0, y, justify=True, x1=RIGHT, m='full', hl=False):
        lines = wrap(text, x0, x1, m, justify); ys = []
        for i, ln in enumerate(lines):
            self.line_words(ln, x0, y, justify and i < len(lines) - 1, x1, m, hl)
            ys.append(y); y = snap(y + G_LINE)
        return ys

    def pagenum(self):
        self.text(PAGENUM_X, PAGENUM_Y, str(self.page), 'r', PAGENUM_SZ)

    def newpage(self):
        self.pagenum(); self.c.showPage(); self.page += 1

    def save(self):
        self.pagenum(); self.c.save()

def norm_bullet(b, m_default):
    """bullet = 'text' or {text, subs: [..], metrics: word|full, highlight: bool}"""
    if isinstance(b, str): return b, [], m_default
    return b['text'], b.get('subs', []), b.get('metrics', m_default)

def is_hl(b): return isinstance(b, dict) and bool(b.get('highlight'))

def bullet_lines(b, m_default):
    bt, subs, m = norm_bullet(b, m_default)
    return len(wrap(bt, INDENT, RIGHT, m)) + sum(len(wrap(x, INDENT, RIGHT, m)) for x in subs)

def entry_height(e, first_only=False):
    """distance from an entry's org baseline to its last baseline (or its first bullet's)"""
    h = G_LINE; m = e.get('metrics', 'full')
    for k, b in enumerate(e.get('bullets', [])[:1] if first_only else e.get('bullets', [])):
        h += (G_ROLE_BULLET if k == 0 else G_LINE) + G_LINE * (bullet_lines(b, m) - 1)
    return h

def skill_texts(lines):
    return [f"{l['label']}: {', '.join(l['items'])}." for l in lines]

def render(data, out, skills_under=None, highlight=False):
    if skills_under is None: skills_under = bool(data.get('skills_under_summary'))
    q = data.get('quirks', {}) or {}
    d = Doc(out); c = d.c; d.hl_on = bool(highlight)
    sk = {'title': data['skills']['title'], 'skill_lines': data['skills']['lines']}
    secs = [s for s in data['sections'] if s != 'skills']
    if skills_under: secs.insert(0, sk)
    else: secs.insert(data['sections'].index('skills'), sk)

    # header: name (full metrics), contact line (Word metrics)
    y = TOP_P1
    nm = data['name']; d.text(q.get('name_x', (PW - sw(nm, 'b', NAME)) / 2), y, nm, 'b', NAME)
    y = snap(y + G_NAME_CONTACT)
    ct = data['contact']; d.text(q.get('contact_x', (PW - sw(ct, 'r', BODY, 'word')) / 2), y, ct, 'r', BODY, 'word')
    y = snap(y + G_CONTACT_HEAD)

    def heading(title, y):
        d.text(LEFT, y, title, 'b', HEAD)
        c.rect(RULE_X0, PH - snap(y + RULE_DY) - RULE_T, RULE_X1 - RULE_X0, RULE_T, stroke=0, fill=1)

    nudge = q.get('nudge', {}) or {}
    split = bool(data.get('split_entries'))   # true = an entry may break across pages between bullets     # measured per-block offsets of the original (pt, + = down)

    def bullets(lst, y, gap_first, m_default, key=''):
        last = y
        for k, b in enumerate(lst):
            bt, subs, m = norm_bullet(b, m_default)
            y = snap(last + (gap_first + nudge.get(key + '/bullets', 0) if k == 0 else G_LINE))
            if split and k > 0 and y + G_LINE * (bullet_lines(b, m_default) - 1) > BOTTOM:
                d.newpage(); y = TOP_PN                  # split_entries: break between bullets
            hl = is_hl(b)
            if hl and d.hl_on: d.band(LEFT, INDENT, y)      # cover the bullet symbol too
            draw(c, LEFT, y, BULLET, FONT['r'], BODY, m)
            ys = d.paragraph(bt, INDENT, y, True, RIGHT, m, hl)
            for x in subs:
                ys += d.paragraph(x, INDENT, snap(ys[-1] + G_LINE), True, RIGHT, m, hl)
            last = ys[-1]
        return last

    def room(y, need):
        if y + need > BOTTOM:
            d.newpage(); return TOP_PN
        return y

    heading('Summary', y)
    sr = q.get('summary_right', RIGHT)
    last = d.paragraph(' '.join(data['summary'].split()), LEFT, snap(y + G_HEAD_FIRST), True, sr,
                       hl=bool(data.get('summary_highlight')))[-1]
    for s in secs:
        y = snap(last + G_SECTION + nudge.get(s['title'], 0))
        if 'skill_lines' in s:                       # Skill section: one bullet per line
            txt = skill_texts(s['skill_lines'])
            n = sum(len(wrap(t, INDENT, RIGHT)) for t in txt)
            y = room(y, G_HEAD_FIRST + G_LINE * (n - 1))
            heading(s['title'], y)
            txt = [{'text': t, 'highlight': True} if l.get('highlight') else t for t, l in zip(txt, s['skill_lines'])]
            last = bullets(txt, y, G_HEAD_FIRST, 'full'); continue
        if 'text' in s:                              # plain one-paragraph section (Reference)
            y = room(y, G_HEAD_FIRST)
            heading(s['title'], y)
            last = d.paragraph(s['text'], LEFT, snap(y + G_HEAD_FIRST), True, RIGHT, s.get('metrics', 'word'))[-1]
            continue
        # experience / education: heading stays with its first entry; entries never split
        y = room(y, G_HEAD_FIRST + entry_height(s['entries'][0], split))
        heading(s['title'], y)
        y = snap(y + G_HEAD_FIRST)
        for k, e in enumerate(s['entries']):
            if k > 0: y = room(snap(last + G_ENTRY + nudge.get(e['role'], 0)), entry_height(e, split))
            d.text(LEFT, y, e['org'], 'b', BODY, 'word')
            y = snap(y + G_LINE + nudge.get(e['role'] + '/role', 0))
            d.text(LEFT, y, e['role'], 'r', BODY, 'word')
            dt = e['dates']; d.text(DATE_RIGHT - sw(dt, 'r', BODY, 'word'), y, dt, 'r', BODY, 'word')
            last = bullets(e.get('bullets', []), y, G_ROLE_BULLET, e.get('metrics', 'full'), e['role']) if e.get('bullets') else y
    d.save()
    return d.page

if __name__ == '__main__':
    ap = argparse.ArgumentParser()
    ap.add_argument('content'); ap.add_argument('out')
    g = ap.add_mutually_exclusive_group()
    g.add_argument('--skills-under-summary', dest='su', action='store_true', default=None)
    g.add_argument('--skills-bottom', dest='su', action='store_false')
    ap.add_argument('--highlight', action='store_true', help='paint yellow behind yaml-marked changes')
    a = ap.parse_args()
    os.makedirs(os.path.dirname(os.path.abspath(a.out)), exist_ok=True)
    pages = render(yaml.safe_load(open(a.content, encoding='utf-8')), a.out, a.su, a.highlight)
    print(f'wrote {a.out} ({pages} pages)')
