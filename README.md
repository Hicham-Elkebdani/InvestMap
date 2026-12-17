# InvestMap — Plateforme Deal Room & Diaspora MRE

## Configuration Supabase

Le serveur charge le fichier local `.env` à la racine du projet. Avec `INVESTMAP_SUPABASE=true`, FastAPI utilise le schéma privé **investmap** dans PostgreSQL, Supabase Auth et trois espaces Storage privés. Dans le Table Editor, sélectionner le schéma `investmap`. La base SQLite et les fichiers locaux restent une copie de départ, sans synchronisation automatique.

Sur cette machine, pour la première activation du compte administrateur déjà associé à la CLI, ouvrir PowerShell dans ce dossier et exécuter `.\activer_admin.ps1`. Le script compare l’adresse de la session Supabase CLI à celle du profil administrateur et de son identité Auth. Il demande un nouveau mot de passe InvestMap sans l’afficher, puis active uniquement cette identité. Il ne modifie pas le mot de passe du tableau de bord Supabase.

Pour lancer l’application après un arrêt, utiliser `.\start_backend.ps1` et ouvrir [InvestMap en local](http://127.0.0.1:8000). Les anciens profils de démonstration ne permettent pas de se connecter par simple adresse en mode Supabase. Les autres profils importés restent sans identité Auth tant que leur propriétaire n’a pas été vérifié. Les nouvelles inscriptions utilisent la confirmation par e-mail du projet et la validation des investisseurs par l’administrateur.

Les fichiers PDF, les vidéos et les images des projets sont dans `documents`, `reels` et `project-images`. Le backend fournit des liens temporaires aux utilisateurs autorisés. Le catalogue public conserve ses illustrations de secours. Les passages sont stockés dans PostgreSQL. L’assistant combine recherche lexicale et pgvector avec MiniLM local. Voir [l’installation et les tests de la phase 4](docs/phase-4.md).

### Migration vers un nouveau projet vide

1. Appliquer une fois chaque fichier SQL de `supabase/migrations/` dans l’ordre des noms. Attribuer un mot de passe unique au rôle `investmap_api` hors du dépôt.
2. Configurer le fichier local à partir de `.env.example`, avec le pooler de session du projet sur le port 5432 et les clés serveur. Ne jamais publier ce fichier. Le certificat Supabase pour PostgreSQL est dans `supabase/prod-ca-2021.crt`.
3. Lancer `.\.venv\Scripts\python.exe -B backend\migrate_supabase.py` uniquement pour une nouvelle destination. Le script contrôle les empreintes des fichiers, refuse une base déjà peuplée et compare les lignes dans une transaction. Il ne crée aucune identité Auth.

La suite de tests utilise une base et des fichiers temporaires. Les instructions ci-dessous concernant SQLite et les profils de démonstration s’appliquent uniquement au mode local.

InvestMap est une plateforme d'investissement territorial conçue pour aider les porteurs de projets à fort impact au Maroc à structurer leur dossier, valoriser leur solution et rencontrer des investisseurs qualifiés, avec une attention prioritaire portée à la diaspora des **Marocains résidant à l’étranger (MRE)**.

**Architecture technique :** [MVP actuel](architecture_investmap.png) · [architecture cible simplifiée](architecture_cible_simplifiee.png) · [workflow avec IA et agents](workflow_ia_agents_investmap.png) · [explications](ARCHITECTURE.md).

---

## 🌟 Les 6 Fonctionnalités Centrales du MVP

1. **Dépôt d’un Pitch Deck ou Business Plan PDF** : Téléversement sécurisé avec extraction automatisée.
2. **[Préparation documentaire](docs/phase-3.md)** — Lecture paginée et OCR local, extraction de 15 champs avec preuves, synthèse et contrôle de cohérence avant relecture humaine.
3. **Découverte de projets avec filtres multicritères** : Filtrage par région du Maroc (12 régions), secteur d'activité, stade d'avancement et montant recherché (en dirhams marocains, ex : « 800 000 DH »).
4. **Fiche projet complète & Assistant IA avec citations de pages** : L'assistant documentaire répond aux questions des investisseurs accrédités en citant explicitement le document et le numéro de page source (ex : *Business Plan SmartDrop, page 3*), ou en déclarant formellement que l'information est absente du dossier.
5. **Demande de mise en relation** : Canal direct entre investisseur et porteur avec protection anti-doublon et gestion d'acceptation/refus par le porteur.
6. **Fil de Pitchs Reels Verticaux** : Lecteur vidéo vertical (MP4 portrait 9:16 de 60s max) permettant une découverte dynamique et ouvrant directement la fiche du projet.

---

## 🚀 Démarrage Rapide sous Windows (PowerShell)

### Prérequis
- **Python 3.10+** (inclus dans l'environnement standard)
- **Node.js 20.19+ ou 22.12+** & npm

### 1. Démarrer le Backend (FastAPI)
Ouvrez un premier terminal PowerShell dans le dossier du projet. La première fois, créez l'environnement Python et installez les dépendances :
```powershell
python -m venv .venv
.\.venv\Scripts\python.exe -m pip install -r backend\requirements.txt
```

Pour utiliser Groq, renseignez le fichier privé `.env` selon la section ci-dessous avant de démarrer le backend.
```powershell
Set-Location backend
..\.venv\Scripts\python.exe -m uvicorn app.main:app --host 127.0.0.1 --port 8000 --reload
```
*Le backend s'initialise automatiquement avec la base de données SQLite locale, le business plan PDF généré de SmartDrop et les vidéos de démonstration.*

### 2. Démarrer le Frontend (React + Vite)
Ouvrez un second terminal PowerShell dans le dossier du projet :
```powershell
Set-Location frontend
npm.cmd ci
npm.cmd run dev
```
Ouvrez votre navigateur sur **http://localhost:5173**.

*(Alternativement, le build de production est déjà compilé dans `frontend/dist` et est directement accessible sur **http://127.0.0.1:8000** lorsque le backend tourne seul).*

---

## 🧪 Lancer la Suite de Tests Automatisés

Depuis la racine du dépôt, utiliser l’environnement Python du projet. Pytest crée une base SQLite et des fichiers temporaires. Les appels à Supabase sont simulés. Le fichier [test_phase_2.py](backend/tests/test_phase_2.py) couvre les cinq parcours de publication, de la création du projet au retrait d’une vidéo.

```powershell
Set-Location -Path "backend"
..\.venv\Scripts\python.exe -B -m pytest -p no:cacheprovider -v tests
```

## Groq pour la préparation et l’assistant documentaire

La [phase 3](docs/phase-3.md) réutilise la clé et le modèle Groq de l’assistant. Quand Groq est actif, chaque préparation de dossier peut transmettre des extraits de texte des pièces de la version traitée à l’API. Groq propose des faits et leur ordre dans le résumé. Le serveur vérifie les citations et traite les montants localement. Sans clé ou en démonstration, la préparation utilise uniquement les règles locales.

Le PDF est découpé en passages avec leur numéro de page. Lorsqu'un utilisateur autorisé pose une question, le backend recherche localement les passages pertinents uniquement dans les documents de la version du projet à laquelle il a accès. Avec Groq activé, il demande au modèle une réponse avec les identifiants de ses sources. Le backend vérifie les identifiants et compare chaque phrase aux extraits cités avant de répondre. Si les preuves manquent, il le signale. L’historique est privé et limité à la version accessible du dossier.

Dans le fichier privé `.env` à la racine, définir `GROQ_API_KEY` avec votre clé et `DEMO_MODE=false`. Le modèle par défaut est `openai/gpt-oss-120b`. La variable `GROQ_CHAT_MODEL` permet de le modifier.

Depuis la racine, vérifier la configuration avec deux appels réels facturables, sans consulter les dossiers ni écrire dans Supabase.

```powershell
.\.venv\Scripts\python.exe -B backend\check_groq.py
```

Le contrôle échoue si Groq est indisponible, si la citation est incorrecte ou si les règles locales sont utilisées seules. Après redémarrage, `/api/health` indique via `groq_configured` si le serveur a chargé la configuration. Cette indication ne vérifie pas la clé auprès du fournisseur. Le chat précise la provenance des réponses sourcées.

La clé reste sur le serveur : ne la mettez ni dans `frontend/` ni dans un fichier versionné. La recherche des passages fonctionne localement et ne nécessite pas de clé d'embeddings. Sans clé ou avec `DEMO_MODE=true`, l'assistant affiche directement l'extrait pertinent du dossier, sans génération IA. Redémarrez le backend après toute modification de ces variables. Les scans sont traités par le moteur OCR local décrit dans la [phase 3](docs/phase-3.md).

---

## 👥 Profils de Démonstration (Sélecteur 1-Clic)

La barre supérieure de l'application permet de basculer instantanément entre les profils de test :

| Profil | Email | Rôle | Description & Droits |
| :--- | :--- | :--- | :--- |
| **Amine El Fassi** | `porteur@investmap.ma` | **Porteur** | Fondateur de **SmartDrop** (AgriTech à Fès), profil MRE de retour au Maroc. Gère son projet, dépose des PDF et répond aux investisseurs. |
| **Karim Tazi** | `investisseur@investmap.ma` | **Investisseur Validé** | Business Angel MRE (Paris/Casablanca). Profil KYC validé avec **autorisation accordée** sur SmartDrop (assistant IA et citations débloqués). |
| **Mehdi Alami** | `investisseur_pending@investmap.ma` | **Investisseur En Attente** | Profil en attente de validation KYC. Permet de démontrer le blocage de sécurité sur les documents confidentiels. |
| **Sofia Benjelloun** | `admin@investmap.ma` | **Administrateur** | Modération des projets, validation des Reels de pitch, habilitation des investisseurs et consultation du journal d'audit. |

---

## 📁 Structure du Projet

```
investmap/
├── backend/
│   ├── app/
│   │   ├── config.py             # Configuration & variables d'environnement
│   │   ├── database.py           # Moteur SQLAlchemy & gestion des sessions
│   │   ├── main.py               # Application FastAPI, CORS & montage statique
│   │   ├── models/               # Modèles SQLAlchemy (User, Project, Version, Reel, etc.)
│   │   ├── routers/              # Endpoints REST (auth, projects, documents, reels, assistant, admin)
│   │   └── services/             # Pipeline PDF, Assistant avec citations, Générateurs PDF & MP4
│   ├── tests/                    # Tests unitaires et parcours API
│   └── requirements.txt
├── frontend/
│   ├── src/
│   │   ├── components/           # Navbar, ProjectCard, ReelViewer, AssistantChat, Modals
│   │   ├── api.js                # Client API & gestion des jetons
│   │   ├── App.jsx               # Application principale et vues
│   │   └── index.css             # Tailwind CSS & palette InvestMap
│   ├── package.json
│   └── vite.config.js
├── storage/                      # Stockage privé des documents PDF et vidéos MP4
├── data/                         # Données de référence
├── .env.example                  # Exemple de variables d'environnement
├── docker-compose.yml            # Configuration Docker Compose
├── ARCHITECTURE.md               # Documentation technique et sécurité
└── DEMO_JURY.md                  # Scénario chronométré pour le jury (3-5 min)
```

## Vidéos pitch : emplacement et affichage

- **Dossier de stockage :** `storage/reels/` à la racine du projet. Chemin Windows : `C:\Users\hicha\.gemini\antigravity\scratch\investmap\storage\reels\`.
- **Format recommandé :** `.mp4` avec vidéo H.264 et audio AAC, orientation portrait **9:16** (par exemple 720 × 1280), durée **60 secondes maximum**, taille **50 Mo maximum**. Le serveur accepte également `.mov`, mais MP4 offre une meilleure compatibilité navigateur.
- **Méthode conseillée :** connectez-vous comme porteur, ouvrez **Mon Espace Porteur**, puis utilisez **Déposer une vidéo** dans la carte du projet concerné. Le fichier est enregistré automatiquement dans `storage/reels/`, associé au projet et envoyé à la validation. Après publication par un administrateur, il apparaît dans **Pitchs Reels** et dans la fiche du projet.
- **Copie manuelle :** copier uniquement un fichier dans `storage/reels/` ne suffit pas. La plateforme lit aussi la fiche de la vidéo dans la base de données et vérifie son statut de publication ainsi que celui du projet. Pour les vidéos de démonstration déjà référencées, les fichiers sont `storage/reels/smartdrop_reel.mp4` et `storage/reels/argania_reel.mp4`.

Les photographies des projets sont des **photos d’illustration réelles** hébergées par Unsplash. Elles ne représentent pas les entreprises elles-mêmes. Une connexion Internet est nécessaire pour les charger ; les visuels locaux dans `frontend/public/images/projects/` servent de secours. Sources : [irrigation](https://unsplash.com/photos/a-sprinkler-spraying-water-on-a-green-field-6DMht7wYt6g), [solaire](https://unsplash.com/photos/a-large-array-of-solar-panels-in-a-desert-Ss73u_UKr3U), [arganier](https://unsplash.com/photos/VH7rArN3HOY), [logistique](https://unsplash.com/photos/a-white-delivery-truck-parked-in-a-warehouse-M-Owv7Ax-dE), [paiement](https://unsplash.com/photos/a-woman-is-making-a-card-payment-h8uuH7h17Ds).


## Phase 5 — Expérience utilisateur

Retrouvez les favoris, le comparateur, les recommandations et les échanges dans
**Ma sélection**. Les tableaux de bord dépendent du rôle connecté. La cloche
regroupe les notifications privées. Voir les [parcours et tests](docs/phase-5.md).


## Chat public et dossier privé

Le bouton de discussion ouvre **Chat public**, accessible sans compte. Groq interprète
la question et, pour une relance, la dernière question publique réussie. Le serveur
applique les critères aux fiches publiées et affiche jusqu’à cinq résultats. Pour
les questions d’aide, Groq choisit une rubrique et le serveur fournit le texte.
Ce mode ne consulte ni les PDF, ni le profil, ni les préférences enregistrées.
Changer de mode ou fermer le panneau efface le fil public de l’interface.

**Dossier privé** demande une connexion et un dossier actif avec un PDF traité.
L’investisseur doit être validé et autorisé pour le projet publié. Le porteur
consulte ses versions courantes et l’administration les dossiers actifs. Le serveur
revérifie les droits avant de restituer une conversation. Les questions privées
et les extraits pertinents sont envoyés à Groq lorsque la clé est configurée.

- `POST /api/assistant/public` accepte uniquement `question` et éventuellement
  `previous` (600 caractères par champ). Aucun historique public dans Supabase.
  Limites par processus de 10 demandes par minute par adresse et 60 au total.
  Pour plusieurs instances, prévoir une limite partagée en amont. Sans Groq,
  la route publique indique une indisponibilité.
- `POST /api/assistant/ask` conserve le contrat privé décrit en [phase 4](docs/phase-4.md).
  Les deux routes utilisent la configuration Groq du backend. Aucune migration
  supplémentaire n’est requise.

Tests de séparation depuis les dossiers correspondants avec
`python -m pytest tests/test_public_chat.py tests/test_conversations.py` dans
`backend` et `node --test tests/chat.test.mjs` dans `frontend`.
