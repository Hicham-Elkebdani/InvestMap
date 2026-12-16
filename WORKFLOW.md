# InvestMap - workflow et architecture cible

## Parcours complet avec IA et agents

![Parcours InvestMap avec quatre agents de préparation et assistant IA](workflow_ia_agents_investmap.png)

[Ouvrir la version vectorielle du parcours](workflow_ia_agents_investmap.svg). Les quatre agents préparent le dossier sous contrôle du porteur ; l'assistant RAG répond ensuite à l'investisseur autorisé à partir des passages du PDF. Ce schéma représente la **vision cible**.

## Vue architecture et technologies

![Workflow et architecture cible InvestMap](workflow_architecture_investmap.png)

Ce schéma combine le **parcours des utilisateurs** avec les technologies responsables de chaque étape. Il décrit la **vision cible**, et non l'état complet du MVP actuel. Le [schéma du MVP](architecture_investmap.png) présente séparément les composants déjà codés.

## 1. Accès à la plateforme

Le porteur, l'investisseur et l'administrateur utilisent une interface **React + TypeScript** adaptée à leur rôle. **Supabase Auth** gère la connexion et émet les jetons. **FastAPI** vérifie ces jetons, les droits sur chaque projet et les données envoyées par l'interface. **PostgreSQL** conserve les fiches, les faits, les passages des documents et les autorisations ; un **stockage privé** conserve les PDF et les vidéos.

## 2. Préparation et publication d'un projet

1. Le porteur crée une fiche avec la région, le secteur et le financement demandé en **DH**.
2. Il dépose son business plan PDF et, éventuellement, un pitch vidéo vertical **9:16**. Les fichiers restent associés au projet et enregistrés dans un stockage privé.
3. FastAPI déclenche directement la lecture. **pypdf** lit les PDF textuels ; un **OCR local** lit les pages scannées. Les numéros de page sont conservés.
4. Quatre étapes spécialisées préparent la fiche : **lecture**, **extraction des faits**, **synthèse** et **contrôle des informations manquantes ou incohérentes**. L’API **Groq** complète les champs manquants et sélectionne les faits du résumé. Le serveur vérifie chaque extrait et traite les montants en DH.
5. Le porteur vérifie et corrige les informations proposées. L'administrateur approuve le projet et la vidéo ou demande des corrections. La publication rend les éléments approuvés visibles dans le catalogue.

## 3. Découverte et assistant investisseur

1. Un visiteur parcourt les projets publiés et les reels. Un investisseur se connecte pour accéder aux actions réservées à son rôle.
2. Avant une question portant sur un dossier confidentiel, FastAPI vérifie la validation de l'investisseur et son autorisation pour **ce projet**.
3. L'assistant retrouve uniquement les passages autorisés, avec le nom du document et le numéro de page.
4. **Groq**, s’il est activé, sélectionne des phrases entières. Le serveur vérifie leur correspondance avec les sources. À défaut de preuves suffisantes, l’assistant le signale.
5. L’utilisateur peut reprendre une conversation ou en créer une. Le serveur revérifie les droits, la version et les documents avant toute reprise. Voir la [phase 4](docs/phase-4.md).
5. L'investisseur peut demander une mise en relation ; le porteur accepte ou refuse la demande.

## 4. Différence avec le MVP actuel

L’interface actuelle utilise React en JavaScript. La [phase 3](docs/phase-3.md)
décrit les quatre étapes de préparation et le suivi dans FastAPI. Supabase est intégré.
SQLite reste disponible en démonstration. La recherche de passages utilise des mots-clés.
La préparation et l’assistant partagent la configuration Groq. Sans clé ou en démonstration, les règles et la recherche de passages fonctionnent localement. TypeScript reste une piste.

Le workflow cible **n'inclut ni Redis/Celery ni Docling** : FastAPI déclenche directement la préparation du dossier.
