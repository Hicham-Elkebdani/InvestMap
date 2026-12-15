# Phase 3 — Préparation documentaire

## Parcours du porteur

Dans **Mes projets**, ajouter un PDF ou choisir **Relancer**. Sur une version publiée,
**Analyser dans un brouillon** crée une copie privée. La fiche publique conserve ses documents.
Le détail de la lecture indique les pages à vérifier. La fenêtre de relecture affiche les
extraits, la proposition de synthèse, la couverture documentaire et les questions.
Le porteur peut corriger les champs, enregistrer son brouillon puis le soumettre.
La publication reste une décision administrative distincte.

## Installation

Mettre à jour l’environnement virtuel avec les dépendances de backend/requirements.txt
et reconstruire le frontend avec npm.cmd --prefix frontend run build.
La phase réutilise les champs JSON des documents, des versions et du journal existant.
Aucune migration supplémentaire n’est nécessaire après la phase 2.

Sous Windows, installer la reconnaissance optique de caractères dans les options linguistiques
de Windows si elle est absente. La lecture privilégie le français, puis les langues du profil.
Sur les autres systèmes, installer Tesseract et les données de langue fra et eng.
La variable INVESTMAP_OCR_LANG permet de changer ces langues. Sans moteur fonctionnel,
les pages nécessitant une reconnaissance sont signalées pour contrôle.

## Traitement et limites

- **F11** — pypdf conserve la disposition du texte et sépare les colonnes espacées.
  PDFium rend les pages sans texte ou limitées à un numéro avant l’OCR local.
  Les pages illisibles gardent leur numéro. Les tableaux complexes ou scannés
  et les pages associant une image à du texte peuvent nécessiter une relecture manuelle.
- **F12** — Le service repère les libellés en français et les montants en dirhams
  dans les documents actifs. Il conserve le fichier, la page et l’extrait.
  Les formulations libres peuvent échapper aux règles.
- **F13** — La synthèse est extractive. Elle réutilise les informations sourcées,
  conserve les textes modifiés par le porteur et laisse les autres rubriques à compléter.
- **F14** — Le taux indique la part des 15 champs disposant d’une preuve non ambiguë.
  Une correction manuelle ne remplace pas une preuve documentaire. Le contrôle compare
  les valeurs aux extraits, relève notamment les montants contradictoires et vérifie
  les totaux explicites de tableaux en DH et les répartitions en pourcentage sur une ligne.
- **F15** — La requête FastAPI coordonne les étapes, avec trois essais au maximum
  par étape et sans nouvelle tentative sur une erreur de saisie. Le retrait d’un PDF
  réutilise les pages restantes. En cas d’échec, la transaction est annulée et un bilan
  est écrit dans audit_logs. Un nouvel envoi est nécessaire après l’échec définitif
  d’un premier dépôt. Une pièce enregistrée peut être retraitée.

Le suivi actif de GET /api/documents/progress/{project_id} est local au processus FastAPI.
Le porteur et l’administrateur retrouvent le dernier bilan en base. Une installation avec
plusieurs processus nécessite un stockage partagé pour le suivi en direct.
La préparation utilise des règles locales et ne transmet pas les PDF à un modèle distant.
Le paramétrage de Groq concerne uniquement les questions de l’assistant.

Les tests de backend/tests/test_agents.py couvrent les PDF mixtes, les sources,
les montants, le calcul du taux, les erreurs, les reprises et l’isolation des versions.
