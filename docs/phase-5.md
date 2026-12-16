# Phase 5 — Expérience utilisateur

## Parcours

- **F22 et F23** — Dans le catalogue ou sur une fiche, choisir Favori ou Comparer.
  Le menu Ma sélection regroupe les fiches publiques enregistrées pour le compte.
  Le comparateur défile horizontalement sur petit écran. Un besoin non renseigné
  apparaît comme « Non spécifié ». Les zéros historiques sont conservés car il
  est impossible de déduire si le porteur avait volontairement saisi zéro.
- **F24** — Dans Ma sélection, l’investisseur peut enregistrer un secteur, une région,
  un stade et un plafond en DH. Chaque critère satisfait vaut un point, avec priorité
  aux projets créés le plus récemment en cas d’égalité. Seules les fiches publiées
  sont utilisées. Sans correspondance, les six dernières sont proposées.
- **F25** — Le porteur répond dans son espace. Une acceptation ouvre une discussion
  accessible aux deux participants. L’investisseur la retrouve dans Ma sélection.
  Les messages sont actualisés toutes les 15 secondes lorsque le fil est ouvert.
- **F26** — La cloche affiche les demandes, décisions, corrections et messages.
  Les notifications internes sont actualisées à l’ouverture et chaque minute
  lorsque la page est visible. Le statut lu ou non lu est personnel. La clé unique
  associe un événement de l’audit ou un message à son destinataire.
- **F27** — L’espace du porteur affiche progression, champs sans preuve, publication,
  mises en relation et consultations. Le compteur démarre à la migration et compte
  chaque ouverture publique de la fiche hors gestionnaires, y compris les répétitions.
  Il ne conserve aucune identité de visiteur. L’investisseur peut reprendre une
  discussion RAG encore autorisée dans Ma sélection. L’administration voit les
  actions en attente, les traitements terminés et les huit derniers échecs des agents.

## Installation et vérification

Appliquer les migrations Supabase 20261216000400 à 20261216000900 avant de démarrer
le nouveau serveur. Les trois tables privées sont protégées par RLS avec accès
réservé au rôle du backend. Le mode local initialise les tables avec SQLAlchemy.
Aucune nouvelle clé API ni dépendance supplémentaire n’est requise.

Depuis la racine sous PowerShell, avec les dépendances déjà installées :

```powershell
Set-Location backend
..\.venv\Scripts\python.exe -B -m pytest -p no:cacheprovider -q
Set-Location ..\frontend
node --test tests/workspace.test.mjs
npm.cmd run build
```

Les tests backend utilisent une base temporaire. Le test React rend le tableau
et les boutons côté serveur. Il ne teste pas les gestes ni la disposition visuelle.
