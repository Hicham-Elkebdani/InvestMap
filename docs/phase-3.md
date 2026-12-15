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

## Groq

La préparation et l’assistant utilisent le même client serveur, la même clé GROQ_API_KEY
et le même modèle GROQ_CHAT_MODEL. Sans clé ou en mode démonstration, seuls les traitements
locaux fonctionnent. Le mode Supabase désactive la démonstration.

À chaque préparation (ajout, remplacement, retrait ou relance), si Groq est actif et
du texte est disponible, le serveur envoie au maximum 12 extraits de 1 400 caractères,
en alternant les pièces actives. Le PDF binaire et les métadonnées de fichier restent
hors de la requête. Les extraits peuvent contenir des informations confidentielles.
Les règles locales analysent toutes les pages, y compris celles hors de cet échantillon.

Groq complète les champs textuels manquants et suggère les priorités du résumé en un appel.
Le serveur exige une citation présente dans l’extrait indiqué et une valeur incluse dans
cette citation. Il retrouve lui-même la page et le document. Les montants restent calculés
localement. La vérification des extraits ne garantit pas leur interprétation, que le porteur
doit relire. La consultation réutilise le classement enregistré sans rappeler Groq.
En cas d’indisponibilité ou de réponse invalide, le suivi indique le retour aux règles
locales. Les tests de backend/tests/test_groq_agents.py simulent l’API.

Les tests de backend/tests/test_agents.py couvrent les PDF mixtes, les sources,
les montants, le calcul du taux, les erreurs, les reprises et l’isolation des versions.
