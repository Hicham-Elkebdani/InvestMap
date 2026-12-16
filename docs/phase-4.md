# Phase 4 — Assistant documentaire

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
