"""Crée le workflow cible InvestMap avec les composants d'architecture associés."""

from pathlib import Path
from tempfile import TemporaryDirectory
import shutil
import subprocess

from reportlab.graphics import renderPDF, renderSVG
from reportlab.graphics.shapes import Circle, Drawing, Line, Polygon, Rect, String
from reportlab.lib.colors import HexColor
from reportlab.pdfbase import pdfmetrics
from reportlab.pdfbase.ttfonts import TTFont


ROOT = Path(__file__).resolve().parent
W, H = 1600, 1910
OUT = ROOT / "workflow_architecture_investmap"

pdfmetrics.registerFont(TTFont("InvestSans", r"C:\Windows\Fonts\arial.ttf"))
pdfmetrics.registerFont(TTFont("InvestSansBold", r"C:\Windows\Fonts\arialbd.ttf"))

COLORS = {
    "white": "#FFFFFF", "ink": "#183127", "muted": "#587064",
    "line": "#D8E6DC", "green": "#087B55", "green_soft": "#ECF7F0",
    "blue": "#315E8B", "blue_soft": "#EEF5FB", "orange": "#A96622",
    "orange_soft": "#FFF6EA", "violet": "#6552AE", "violet_soft": "#F3F0FC",
    "surface": "#F8FBF8", "shadow": "#E7EFE9",
}


def c(name):
    return HexColor(COLORS.get(name, name))


d = Drawing(W, H)


def box(x, y, w, h, fill="white", stroke="line", radius=18, width=1.4):
    d.add(Rect(x, H-y-h, w, h, rx=radius, ry=radius, fillColor=c(fill),
               strokeColor=c(stroke) if stroke else None, strokeWidth=width))


def txt(x, y, value, size=16, fill="ink", bold=False):
    d.add(String(x, H-y, value, fontName="InvestSansBold" if bold else "InvestSans",
                 fontSize=size, fillColor=c(fill)))


def rule(x1, y1, x2, y2, stroke="line", width=2):
    d.add(Line(x1, H-y1, x2, H-y2, strokeColor=c(stroke), strokeWidth=width))


def arrow_down(x, y1, y2, stroke="green", width=2.2):
    rule(x, y1, x, y2-9, stroke, width)
    d.add(Polygon([x-6, H-y2+10, x+6, H-y2+10, x, H-y2],
                  fillColor=c(stroke), strokeColor=None))


def arrow_right(x1, x2, y, stroke="green", width=2.2):
    rule(x1, y, x2-9, y, stroke, width)
    d.add(Polygon([x2-10, H-y+6, x2-10, H-y-6, x2, H-y],
                  fillColor=c(stroke), strokeColor=None))


def wrap(value, width, size=16, bold=False):
    font = "InvestSansBold" if bold else "InvestSans"
    lines, current = [], ""
    for word in value.split():
        attempt = f"{current} {word}".strip()
        if pdfmetrics.stringWidth(attempt, font, size) <= width or not current:
            current = attempt
        else:
            lines.append(current)
            current = word
    if current:
        lines.append(current)
    return lines


def paragraph(x, y, value, width, size=15, fill="muted", leading=20, bold=False):
    for line_number, value_line in enumerate(wrap(value, width, size, bold)):
        txt(x, y + line_number*leading, value_line, size, fill, bold)


def chip(x, y, value, fill="green_soft", foreground="green", width=None):
    width = width or pdfmetrics.stringWidth(value, "InvestSansBold", 12) + 25
    box(x, y, width, 29, fill, None, 14, 0)
    txt(x+12, y+19, value, 12, foreground, True)


def lane_step(x, y, width, number, title, body, technology, accent="green"):
    box(x+3, y+5, width, 105, "shadow", None, 16, 0)
    box(x, y, width, 105, "white", "line", 16)
    d.add(Circle(x+29, H-y-30, 16, fillColor=c("green_soft" if accent == "green" else "blue_soft"), strokeColor=None))
    txt(x+20, y+36, f"{number:02d}", 13, accent, True)
    txt(x+58, y+35, title, 18, "ink", True)
    paragraph(x+20, y+62, body, width-210, 13, "muted", 17)
    chip(x+width-184, y+61, technology, "green_soft" if accent == "green" else "blue_soft", accent, 164)


# En-tête : distinguer explicitement le projet cible du logiciel actuel.
box(0, 0, W, H, "white", None, 0, 0)
box(0, 0, W, 8, "green", None, 0, 0)
txt(64, 67, "InvestMap", 19, "green", True)
txt(64, 111, "Workflow + architecture de la plateforme", 34, "ink", True)
txt(65, 145, "Parcours utilisateur et technologies mobilisées à chaque étape", 16, "muted")
chip(1413, 62, "VISION CIBLE", "violet_soft", "violet", 123)
rule(64, 170, 1536, 170, "line", 1.5)

# Acteurs.
txt(64, 207, "01  UTILISATEURS", 13, "green", True)
actors = [
    (64, "Porteur de projet", "Crée et présente son dossier"),
    (564, "Investisseur", "Explore et interroge les projets"),
    (1064, "Administrateur", "Examine et publie les contenus"),
]
for x, title, subtitle in actors:
    box(x, 224, 472, 76, "surface", "line", 13)
    txt(x+20, 253, title, 17, "ink", True)
    txt(x+20, 278, subtitle, 13, "muted")
    arrow_down(x+236, 300, 337, "line", 1.8)

# Architecture transverse.
box(64, 337, 1472, 93, "violet_soft", "violet", 17)
chip(83, 351, "INTERFACE", "white", "violet", 106)
txt(213, 371, "React + TypeScript", 20, "ink", True)
txt(83, 408, "Accueil, catalogue, détail, reels, espaces par rôle et assistant", 15, "muted")

arrow_down(370, 430, 466, "violet")
arrow_down(800, 430, 466, "violet")
box(64, 466, 610, 92, "violet_soft", "violet", 16)
txt(86, 501, "Supabase Auth", 19, "ink", True)
txt(86, 530, "Connexion et émission des jetons", 14, "muted")
box(704, 466, 832, 92, "violet_soft", "violet", 16)
txt(726, 501, "FastAPI", 19, "ink", True)
txt(726, 530, "Contrôle des droits, API et orchestration directe du traitement", 14, "muted")
arrow_right(674, 704, 512, "violet")
rule(1120, 558, 1120, 573, "green", 2.2)
rule(419, 573, 1170, 573, "green", 2.2)
arrow_down(419, 573, 587, "green")
arrow_down(1170, 573, 587, "green")

box(64, 587, 710, 93, "green_soft", "green", 16)
txt(86, 623, "PostgreSQL · Supabase", 19, "ink", True)
txt(86, 651, "Projets, versions, faits, passages et autorisations", 14, "muted")
box(804, 587, 732, 93, "green_soft", "green", 16)
txt(826, 623, "Stockage privé", 19, "ink", True)
txt(826, 651, "Business plans PDF et vidéos pitch MP4", 14, "muted")

# Deux parcours complémentaires. Chaque carte indique le composant responsable.
txt(64, 740, "02  PARCOURS MÉTIER", 13, "green", True)
paragraph(64, 768, "Après la préparation et la publication à gauche, le projet devient visible dans le parcours investisseur à droite.", 1450, 15)
box(64, 795, 716, 58, "green", None, 14, 0)
txt(86, 830, "A · Préparer et publier un projet", 20, "white", True)
box(820, 795, 716, 58, "blue", None, 14, 0)
txt(842, 830, "B · Découvrir et échanger", 20, "white", True)

left = [
    ("Créer la fiche projet", "Le porteur saisit le secteur, la région et le montant en DH.", "FastAPI + base"),
    ("Déposer PDF et vidéo", "Les fichiers sont associés au projet et conservés en accès privé.", "Stockage privé"),
    ("Lire le dossier", "pypdf lit le texte par page. L’OCR local traite les scans.", "pypdf + OCR"),
    ("4 agents de préparation", "Lecture, extraction, synthèse et contrôle : quatre étapes guidées.", "API Groq"),
    ("Relire et corriger", "Le porteur confirme les faits et complète les champs incertains.", "React + API"),
    ("Examiner la soumission", "L'administrateur approuve ou demande des corrections.", "Admin + API"),
    ("Publier le projet", "La fiche et le reel approuvés deviennent visibles au catalogue.", "PostgreSQL"),
]
right = [
    ("Explorer le catalogue", "Le visiteur parcourt les projets publiés et les reels 9:16.", "React + API"),
    ("Se connecter", "L'investisseur accède à son espace et à ses projets suivis.", "Supabase Auth"),
    ("Vérifier les droits", "L'API contrôle la validation et l'accès au dossier demandé.", "FastAPI"),
    ("Retrouver les sources", "L'assistant recherche les passages autorisés et leurs pages.", "RAG + base"),
    ("Répondre avec preuves", "Groq fournit une réponse sourcée ou signale une absence.", "API Groq"),
    ("Demander un contact", "L'investisseur contacte le porteur depuis la fiche du projet.", "FastAPI + base"),
    ("Décider de la suite", "Le porteur accepte ou refuse la demande de mise en relation.", "Espace porteur"),
]

start_y, stride = 870, 132
for index, (title, body, tech) in enumerate(left, 1):
    y = start_y + (index-1)*stride
    lane_step(64, y, 716, index, title, body, tech, "green")
    if index < len(left):
        arrow_down(422, y+105, y+stride, "green")
for index, (title, body, tech) in enumerate(right, 1):
    y = start_y + (index-1)*stride
    lane_step(820, y, 716, index, title, body, tech, "blue")
    if index < len(right):
        arrow_down(1178, y+105, y+stride, "blue")

rule(64, 1817, 1536, 1817, "line", 1.5)
txt(64, 1844, "La préparation et l’assistant partagent le même accès à Groq. La lecture PDF, l’OCR et le contrôle restent locaux.", 14, "muted")
txt(64, 1873, "FastAPI déclenche directement les étapes ; pas de service de tâches séparé. La validation humaine précède la publication.", 14, "muted")

svg_path = OUT.with_suffix(".svg")
png_path = OUT.with_suffix(".png")
renderSVG.drawToFile(d, str(svg_path))
svg = svg_path.read_text(encoding="utf-8")
svg = svg.replace("<title>...</title>", "<title>InvestMap - workflow et architecture cible</title>")
svg = svg.replace("font-family: InvestSansBold;", "font-family: Arial, sans-serif; font-weight: 700;")
svg = svg.replace("font-family: InvestSans;", "font-family: Arial, sans-serif; font-weight: 400;")
svg_path.write_text(svg, encoding="utf-8")

with TemporaryDirectory() as temporary:
    pdf_path = Path(temporary) / "workflow.pdf"
    renderPDF.drawToFile(d, str(pdf_path))
    subprocess.run(["pdftoppm", "-f", "1", "-singlefile", "-png", "-r", "100",
                    str(pdf_path), str(OUT)], check=True)

for extension in ("svg", "png"):
    shutil.copyfile(OUT.with_suffix("."+extension), ROOT / "frontend" / "public" / f"workflow_architecture_investmap.{extension}")

print(svg_path)
print(png_path)
