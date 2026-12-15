"""Schéma du parcours InvestMap et des agents IA dans le style du workflow fourni."""

from pathlib import Path
from tempfile import TemporaryDirectory
import shutil
import subprocess

from reportlab.graphics import renderPDF, renderSVG
from reportlab.graphics.shapes import Drawing, Line, Polygon, Rect, String
from reportlab.lib.colors import HexColor
from reportlab.pdfbase import pdfmetrics
from reportlab.pdfbase.ttfonts import TTFont


ROOT = Path(__file__).resolve().parent
OUT = ROOT / "workflow_ia_agents_investmap"
W, H = 1800, 2830
pdfmetrics.registerFont(TTFont("FlowRegular", r"C:\Windows\Fonts\arial.ttf"))
pdfmetrics.registerFont(TTFont("FlowBold", r"C:\Windows\Fonts\arialbd.ttf"))

P = {
    "bg": "#15191E", "ink": "#E8F2FC", "soft": "#A9C3D9",
    "muted": "#8FA7BB", "line": "#8193A1", "border": "#33526D",
    "navy": "#082E50", "navy_hover": "#0A3A63", "blackblue": "#061B2D",
    "violet": "#30264D", "violet_border": "#8B73D7", "violet_text": "#DDD0FF",
    "green": "#123E3C", "green_border": "#46B6A2", "green_text": "#B9F2E5",
    "gold": "#55401E", "gold_border": "#D5A350", "gold_text": "#FFE0A1",
}


def color(key):
    return HexColor(P.get(key, key))


d = Drawing(W, H)


def box(x, y, w, h, fill="navy", stroke="border", r=20, sw=2):
    d.add(Rect(x, H-y-h, w, h, rx=r, ry=r, fillColor=color(fill),
               strokeColor=color(stroke) if stroke else None, strokeWidth=sw))


def text(x, y, value, size=21, fill="ink", bold=False):
    d.add(String(x, H-y, value, fontName="FlowBold" if bold else "FlowRegular",
                 fontSize=size, fillColor=color(fill)))


def wrap(value, max_width, size, bold=False):
    font = "FlowBold" if bold else "FlowRegular"
    lines, current = [], ""
    for word in value.split():
        candidate = f"{current} {word}".strip()
        if not current or pdfmetrics.stringWidth(candidate, font, size) <= max_width:
            current = candidate
        else:
            lines.append(current)
            current = word
    if current:
        lines.append(current)
    return lines


def centered(x, y, w, value, size=21, fill="ink", bold=False, leading=26):
    lines = wrap(value, w-38, size, bold)
    top = y - (len(lines)-1)*leading/2
    font = "FlowBold" if bold else "FlowRegular"
    for offset, part in enumerate(lines):
        text(x+(w-pdfmetrics.stringWidth(part, font, size))/2, top+offset*leading,
             part, size, fill, bold)


def rule(x1, y1, x2, y2, stroke="line", sw=2):
    d.add(Line(x1, H-y1, x2, H-y2, strokeColor=color(stroke), strokeWidth=sw))


def down(x, y1, y2, stroke="line"):
    rule(x, y1, x, y2-10, stroke)
    d.add(Polygon([x-6, H-y2+11, x+6, H-y2+11, x, H-y2],
                  fillColor=color(stroke), strokeColor=None))


def right(x1, x2, y, stroke="line"):
    rule(x1, y, x2-10, y, stroke)
    d.add(Polygon([x2-11, H-y+6, x2-11, H-y-6, x2, H-y],
                  fillColor=color(stroke), strokeColor=None))


def left(x1, x2, y, stroke="line"):
    rule(x1+10, y, x2, y, stroke)
    d.add(Polygon([x1+11, H-y+6, x1+11, H-y-6, x1, H-y],
                  fillColor=color(stroke), strokeColor=None))


def card(x, y, w, h, title, detail="", tech="", family="human"):
    style = {
        "human": ("navy", "border", "ink"),
        "ai": ("violet", "violet_border", "violet_text"),
        "data": ("green", "green_border", "green_text"),
        "admin": ("gold", "gold_border", "gold_text"),
    }[family]
    box(x, y, w, h, style[0], style[1], 20, 2)
    centered(x, y+39, w, title, 21, style[2], True)
    if detail:
        centered(x, y+h-34, w, detail, 15, "soft", False, 20)
    if tech:
        badge_w = pdfmetrics.stringWidth(tech, "FlowBold", 13)+25
        box(x+w-badge_w-12, y+9, badge_w, 26, "blackblue", style[1], 13, 1)
        text(x+w-badge_w, y+27, tech, 13, style[2], True)


# Background and heading.
box(0, 0, W, H, "bg", None, 0, 0)
text(76, 76, "INVESTMAP  /  WORKFLOW", 17, "soft", True)
text(76, 125, "Parcours de la plateforme, IA et agents", 37, "ink", True)
text(76, 160, "Schéma cible - les agents spécialisés préparent le dossier, puis l'assistant répond aux investisseurs", 17, "muted")
box(1560, 72, 165, 38, "blackblue", "violet_border", 19, 1.5)
centered(1560, 98, 165, "VISION CIBLE", 14, "violet_text", True)
rule(76, 185, 1724, 185, "border", 1.5)

# Entry point and role selection, matching the reference diagram.
card(645, 220, 510, 84, "Un visiteur arrive sur InvestMap")
rule(900, 304, 900, 332)
rule(365, 332, 1435, 332)
down(365, 332, 362)
down(1435, 332, 362)
card(115, 362, 500, 84, "Explore les projets et les reels")
card(1185, 362, 500, 84, "Crée un compte ou se connecte")
card(645, 480, 510, 77, "Rôle : porteur, investisseur, admin", family="data")
rule(1435, 446, 1435, 463)
rule(900, 463, 1435, 463)
down(900, 463, 480)

# Compact architecture layer.
text(76, 625, "INTERFACE ET SERVICES", 17, "soft", True)
card(76, 652, 500, 82, "Interface React + TypeScript", family="human")
card(650, 652, 500, 82, "Supabase Auth + FastAPI", family="human")
card(1224, 652, 500, 82, "PostgreSQL + stockage privé", family="data")
right(576, 650, 693)
right(1150, 1224, 693)

# Stage 1: founder, agents, administrator.
text(76, 817, "01  CONSTRUIRE ET PUBLIER UN PROJET", 18, "soft", True)
box(76, 845, 495, 55, "blackblue", "border", 14)
centered(76, 881, 495, "PORTEUR DE PROJET", 19, "soft", True)
box(653, 845, 495, 55, "violet", "violet_border", 14)
centered(653, 881, 495, "IA - 4 AGENTS DE PRÉPARATION", 19, "violet_text", True)
box(1230, 845, 495, 55, "gold", "gold_border", 14)
centered(1230, 881, 495, "ADMINISTRATEUR", 19, "gold_text", True)

card(76, 937, 495, 104, "Crée une fiche projet", "Secteur, région, financement en DH", "FastAPI")
down(324, 1041, 1081)
card(76, 1081, 495, 104, "Dépose le PDF et le reel", "Dossier privé et pitch vidéo 9:16", "Storage")
right(571, 653, 1133, "violet_border")

agent_steps = [
    (1081, "Agent 1 - Lecture", "Texte, pages et tableaux ; OCR si le PDF est scanné", "pypdf + OCR"),
    (1225, "Agent 2 - Extraction", "Faits et sources, calcul local des montants", "API Groq"),
    (1369, "Agent 3 - Synthèse", "Groq sélectionne les faits sourcés du résumé", "API Groq"),
    (1513, "Agent 4 - Contrôle", "Vérifie les sources et prépare les questions au porteur", "Python"),
]
for y, title, detail, tech in agent_steps:
    card(653, y, 495, 104, title, detail, tech, "ai")
for y in (1185, 1329, 1473):
    down(900, y, y+40, "violet_border")

card(76, 1657, 495, 104, "Relit et corrige la fiche", "Validation humaine des faits et des montants", "Porteur")
rule(900, 1617, 900, 1637, "violet_border")
rule(324, 1637, 900, 1637, "violet_border")
down(324, 1637, 1657, "violet_border")
down(324, 1761, 1801)
card(76, 1801, 495, 104, "Soumet projet et vidéo", "La fiche passe à la modération", "FastAPI")
right(571, 1230, 1853, "gold_border")
card(1230, 1801, 495, 104, "Examine la soumission", "Approuve ou demande des corrections", "Admin", "admin")
down(1477, 1905, 1945, "gold_border")
card(1230, 1945, 495, 104, "Publie le projet", "Visible dans le catalogue et les reels", "PostgreSQL", "data")

# Stage 2: investor assistant, positioned beneath publication.
text(76, 2134, "02  DÉCOUVRIR, INTERROGER ET CONTACTER", 18, "soft", True)
card(76, 2160, 495, 105, "Investisseur : consulte le projet", "Fiche, chiffres, reel et demande d'accès")
card(653, 2160, 495, 105, "Vérification des droits", "Investisseur validé et autorisé pour ce dossier", "FastAPI")
card(1230, 2160, 495, 105, "Dossier inaccessible si refus", "Le PDF et l'assistant restent privés", "Contrôle", "admin")
right(571, 653, 2212)
right(1148, 1230, 2212, "gold_border")
text(1184, 2194, "NON", 12, "gold_text", True)
text(918, 2290, "OUI", 12, "violet_text", True)
down(900, 2265, 2301, "violet_border")
card(653, 2301, 495, 105, "Assistant RAG", "Retrouve les passages et leurs pages sources", "PostgreSQL", "ai")
down(900, 2406, 2442, "violet_border")
card(653, 2442, 495, 105, "L’assistant répond", "Citation vérifiée ou information absente", "API Groq", "ai")
left(571, 653, 2494, "violet_border")
card(76, 2442, 495, 105, "Reçoit une réponse sourcée", "Document et page cités, ou absence signalée")
down(324, 2547, 2583)
card(76, 2583, 495, 105, "Demande une mise en relation", "Message envoyé au porteur du projet", "FastAPI")
right(571, 1230, 2635)
card(1230, 2583, 495, 105, "Le porteur donne sa réponse", "Il accepte ou refuse la demande de contact")

rule(76, 2740, 1724, 2740, "border", 1.5)
text(76, 2770, "La préparation documentaire et l’assistant utilisent la même API Groq. Sans clé, le traitement reste local.", 17, "muted")
text(76, 2799, "Traitement déclenché directement par FastAPI ; aucun Redis, Celery ou Docling dans cette version.", 17, "muted")

svg_path = OUT.with_suffix(".svg")
renderSVG.drawToFile(d, str(svg_path))
svg = svg_path.read_text(encoding="utf-8")
svg = svg.replace("<title>...</title>", "<title>Workflow InvestMap avec IA et quatre agents</title>")
svg = svg.replace("font-family: FlowBold;", "font-family: Arial, sans-serif; font-weight: 700;")
svg = svg.replace("font-family: FlowRegular;", "font-family: Arial, sans-serif; font-weight: 400;")
svg_path.write_text(svg, encoding="utf-8")

with TemporaryDirectory() as temporary:
    pdf_path = Path(temporary) / "workflow_ai.pdf"
    renderPDF.drawToFile(d, str(pdf_path))
    subprocess.run(["pdftoppm", "-f", "1", "-singlefile", "-png", "-r", "95",
                    str(pdf_path), str(OUT)], check=True)

for ext in ("svg", "png"):
    shutil.copyfile(OUT.with_suffix("."+ext), ROOT / "frontend" / "public" / f"workflow_ia_agents_investmap.{ext}")

print(svg_path)
print(OUT.with_suffix(".png"))
