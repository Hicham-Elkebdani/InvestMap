# Phase 4 — Assistant documentaire

## Indexation et recherche

Le découpage conserve la page physique, la section et, pour les tableaux reconnus,
l’en-tête avec sa page d’origine. Deux lectures du même document produisent les
mêmes identifiants. Le traitement conserve les champs modifiés par le porteur.

Le serveur lance un processus ONNX local à la première demande. L’environnement
d’inférence Python 3.13 est indépendant du Python de FastAPI. Les commandes
PowerShell suivantes s’exécutent à la racine, après installation du backend.
Le modèle quantifié cible un processeur x64 avec AVX2.

```powershell
.\.venv\Scripts\python.exe -m pip install uv
.\.venv\Scripts\uv.exe venv --python 3.13 .venv\rag
.\.venv\Scripts\uv.exe pip install --python .venv\rag\Scripts\python.exe -r backend\requirements-rag.txt
.\.venv\Scripts\python.exe backend\install_embeddings.py
```

Le script vérifie les empreintes SHA-256 des deux fichiers téléchargés.
Le dossier `.rag-models` est exclu de Git. Pour un interpréteur installé ailleurs,
définir `RAG_PYTHON` dans l’environnement avant le démarrage. Sans modèle ou
en cas d’indisponibilité du processus, la recherche lexicale reste disponible.

Appliquer les migrations Supabase 20261216000100 à 20261216000300 avant de
démarrer le backend mis à jour. Pour compléter les vecteurs des passages existants
dans la base configurée, exécuter `.\.venv\Scripts\python.exe backend/reindex_rag.py`.
Cette commande est réexécutable. Elle préserve les extraits existants, les fiches,
les corrections et les versions. Le nouveau découpage concerne les futurs traitements.

Les questions et les passages utilisent le même modèle multilingue MiniLM,
avec normalisation sur 384 dimensions. La révision et la méthode de calcul
sont enregistrées avec les vecteurs. PostgreSQL utilise la distance cosinus
et un index HNSW. SQLite compare les vecteurs en mémoire.
Le test réel associe « Qui dirige l’entreprise ? » à « La société est administrée
par Salma. » sans mot-clé partagé. Ce test est ignoré si le modèle est absent.
La fusion additionne les rangs réciproques (constante 60) par identifiant
de passage dans le seul périmètre autorisé.

## Réponses et conversations

Sans Groq, l’assistant renvoie l’extrait sélectionné. Avec Groq, chaque phrase
doit reprendre une phrase complète de la source, avec une tolérance de format
pour le libellé d’un montant. Une paraphrase valable peut donc être refusée.
Le contrôle vérifie la fidélité au texte, sans certifier la véracité du PDF.

`POST /api/assistant/ask` crée un fil, ou le reprend si `conversation_id` est fourni.
`GET /api/assistant/conversations/{project_id}` liste les fils. Ajouter
`/{conversation_id}` pour lire les échanges et leurs citations.
Le contexte reprend la question précédente pour des relances simples, par exemple
« Et en 2026 ? ». Chaque réponse est recherchée à nouveau dans les documents.
La révocation bloque la lecture. Une nouvelle version ou une modification
des documents rend l’ancien fil indisponible. Les échanges restent stockés en
base privée tant que leur utilisateur, projet et version existent.

## Évaluation du reclassement (F19)

Depuis la racine, exécuter `.\.venv\Scripts\python.exe backend/benchmark_rag.py`.
Le script utilise une base SQLite en mémoire, 11 extraits fictifs dont des renvois
vers des annexes et deux années de chiffre d’affaires, et 9 questions annotées.
Les mêmes cinq candidats sont évalués avant et après reclassement. Mesures sur
ce poste avec MiniLM local, trois répétitions après chargement du modèle.

| Mesure | Fusion | Après reclassement |
| --- | ---: | ---: |
| Bonne source au premier rang | 6/9 | 9/9 |
| Moyenne des inverses du rang dans les cinq premiers | 0,833 | 1,000 |
| Durée moyenne par question | 16,452 ms | 16,602 ms |

Le surcoût mesuré est de 0,150 ms. Ce petit jeu de développement ne permet pas
d’estimer les performances sur les dossiers réels ni les temps réseau Supabase.
Le reclassement local tient compte de la proximité des termes, des années
demandées, de la présence de chiffres et du score sémantique. En cas d’exception
le service restitue l’ordre hybride initial et journalise un avertissement.
