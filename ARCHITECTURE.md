# Architecture Technique et Sécurité — InvestMap

Ce document synthétise les choix d'ingénierie logicielle, les flux de traitement documentaire, le modèle de données et les règles de sécurité par rôle appliqués dans le MVP d'InvestMap.

---

## 1. Principes d'Architecture

![Architecture technique InvestMap](architecture_investmap.png)

React 19 communique avec FastAPI sous /api. Le serveur vérifie les sessions,
les rôles et les autorisations par projet. Supabase assure Auth, PostgreSQL et
le stockage privé. Le mode de démonstration utilise SQLite et les fichiers locaux.
Le schéma historique précède ces évolutions. La [phase 3](docs/phase-3.md)
décrit le traitement documentaire actuel et les prérequis OCR.

### Architecture cible simplifiée

![Architecture cible simplifiée InvestMap](architecture_cible_simplifiee.png)

Cette vue reprend l'architecture proposée avec React et TypeScript, Supabase Auth, FastAPI, l'assistant RAG, PostgreSQL, un stockage privé, quatre étapes de préparation, la lecture PDF avec OCR et les modèles IA. FastAPI déclenche directement la lecture et la préparation des documents. Le serveur utilise l’OCR local pour les scans et pypdf pour les PDF textuels. Les composants de cette vue ne doivent pas être confondus avec ceux du MVP déjà implémenté.

Le [workflow combiné](WORKFLOW.md) associe chaque étape du parcours porteur, administrateur et investisseur aux composants de cette architecture cible.

---

## 2. Modèle de Données et Entités

1. **User (`users`)** :
   - `id`, `email`, `full_name`, `role` (`porteur`, `investisseur`, `admin`), `investor_status` (`none`, `pending`, `validated`, `rejected`), `organization`, `is_mre`.
2. **Project (`projects`)** :
   - `id`, `title`, `slug`, `sector`, `region`, `city`, `stage`, `target_amount_dh`, `status` (`draft`, `submitted`, `changes_requested`, `published`, `withdrawn`), `owner_id`, `current_version_id`.
3. **ProjectVersion (`project_versions`)** :
   - Versionnement immuable des fiches. `summary`, `detailed_description`, `team_description`, `target_amount_dh`, `extracted_facts` (JSON), `missing_fields`, `clarification_questions`, `status`.
4. **Document (`documents`)** :
   - Fichiers PDF attachés. `file_path`, `file_size_bytes`, `page_count`, `processing_status` (`pending`, `processing`, `completed`, `failed`), `extracted_text_by_page` (JSON).
5. **Passage (`passages`)** :
   - Segments textuels indexés avec `page_number`, `document_id`, `project_id`, `version_id`.
6. **Reel (`reels`)** :
   - Vidéos verticales de pitch. `video_path`, `duration_seconds` (≤ 60s), `width`, `height`, `is_vertical`, `transcript`, `status` (`draft`, `submitted`, `changes_requested`, `published`, `withdrawn`).
7. **InvestorAuthorization (`investor_authorizations`)** :
   - Droits d'accès accordés par l'administrateur aux documents confidentiels pour un investisseur validé.
8. **ContactRequest (`contact_requests`)** :
   - Demande de mise en relation : `investor_id`, `project_id`, `message`, `status` (`pending`, `accepted`, `rejected`), `response_message`.
9. **AuditLog (`audit_logs`)** :
   - Historique horodaté des décisions administratives et transitions de statuts.

---

## 3. Matrice des Rôles et Contrôles d'Accès Côté Serveur (RBAC)

| Ressource / Action | Porteur de projet | Investisseur Non Validé | Investisseur Validé & Autorisé | Administrateur |
| :--- | :---: | :---: | :---: | :---: |
| **Créer un projet** | ✅ | ❌ (403) | ❌ (403) | ✅ |
| **Téléverser un PDF / Reel** | ✅ (ses projets) | ❌ (403) | ❌ (403) | ✅ |
| **Voir catalogue public** | ✅ (ses projets + publiés) | ✅ (publiés uniquement) | ✅ (publiés uniquement) | ✅ (tous) |
| **Télécharger PDF confidentiel** | ✅ (ses projets) | ❌ (403) | ✅ (projet autorisé) | ✅ (tous) |
| **Assistant IA avec citations** | ✅ (ses projets) | ❌ (403) | ✅ (projet autorisé) | ✅ (tous) |
| **Demande de contact** | ❌ (répond aux demandes) | ✅ | ✅ (anti-doublon) | ❌ |
| **Valider / Publier projet** | ❌ (403) | ❌ (403) | ❌ (403) | ✅ |
| **Habiliter investisseurs (KYC)** | ❌ (403) | ❌ (403) | ❌ (403) | ✅ |

### Règle d'Escalade de Privilège
Les utilisateurs ne peuvent jamais modifier leur propre rôle (`role`) ou leur statut de validation (`investor_status`). Seul un administrateur authentifié peut modifier ces champs via l'endpoint dédié.

---

## 4. Pipeline de Traitement des Documents PDF

PDFProcessingPipeline coordonne la lecture, l’extraction, la synthèse et le contrôle
décrits dans [Préparation documentaire](docs/phase-3.md). Une relance remplace
les passages de la pièce traitée. Les autres PDF actifs contribuent à la fiche.
Le client Groq du serveur est commun à la préparation et à l’assistant. Quand il est
activé, le serveur lui envoie des extraits de la version traitée. Il vérifie les citations
proposées et construit le résumé à partir des faits sourcés, dans l’ordre suggéré par Groq.
L’administrateur reste responsable de la publication.

---

## 5. Moteur de Citations et Assistant IA

1. L'investisseur pose une question via `/api/assistant/ask`.
2. Le backend vérifie :
   - Que `user.role == "investisseur"` ET `user.investor_status == "validated"`.
   - Qu'une autorisation active existe dans `investor_authorizations` pour ce projet.
3. Fusion des résultats lexicaux et sémantiques (MiniLM local, pgvector), puis reclassement. Pour le porteur et l’administration, la version courante du projet actif sert de référence.
4. Le serveur cite l’extrait ou contrôle les phrases proposées par Groq. Une preuve insuffisante entraîne une réponse sans affirmation ni citation.
5. Chaque tour est conservé dans `assistant_turns`. La consultation revérifie les droits et le périmètre des documents. Voir la [phase 4](docs/phase-4.md).

---

## 6. Règles Métier des Reels

1. **Durée maximale** : 60 secondes.
2. **Taille maximale** : 50 Mo.
3. **Format** : MP4 vertical (hauteur > largeur).
4. **Dépendance de publication** : Un Reel ne peut être publié que si sa fiche projet parente est dans l'état `published`. Si la fiche est retirée ou renvoyée en correction, le Reel est masqué du fil public de découverte.
