# Phase 2 — Projets et publication

## Mise à niveau

Sur une base Supabase de phase 1, appliquer la migration
[20261214000600_version_fields.sql](../supabase/migrations/20261214000600_version_fields.sql)
avant de lancer le nouveau backend. Elle ajoute cinq colonnes facultatives aux versions.
Les anciennes fiches conservent leurs valeurs. Les bases SQLite locales sont mises à niveau au démarrage.

## F06 — Mes projets

Le catalogue affiche les projets publiés. La requête GET /api/projects?mine=true
alimente l’espace du porteur, archives comprises. L’archivage est définitif.
La couverture JPEG, PNG ou WebP de 5 Mo maximum est réencodée en JPEG et stockée
sous une nouvelle clé privée. Seule la couverture approuvée devient publique.

## F07 — PDF

Chaque ajout crée un document. Le paramètre replace_id désigne la pièce à remplacer.
Le retrait et le remplacement conservent le fichier et les références historiques.
Les téléchargements investisseur et la recherche se limitent aux pièces actives
de la dernière version publiée. Les liens Supabase déjà émis restent valables jusqu’à leur expiration.
La première pièce fournit les suggestions de fiche. Les autres enrichissent la recherche.

## F08 — Publication

La première modification d’une version publiée crée un brouillon, reprend ses documents actifs
et copie leurs passages sous de nouveaux identifiants sans dupliquer les fichiers.
Les champs du catalogue restent dans projects. Les corrections portent sur project_versions.
Ainsi une correction de 800 000 à 900 000 DH ne change pas les filtres avant approbation.
L’approbation actualise la fiche, ses filtres et le statut de la version dans une transaction.
Les PDF et les réponses documentaires suivent le numéro de version publié le plus élevé.

## F09 — Validation

Seul un brouillon peut être soumis. La fiche et ses pièces sont verrouillées pendant
l’examen. Un retour exige un motif. Le porteur peut ensuite corriger le texte, la
couverture ou les PDF, puis soumettre de nouveau. La file de modération affiche
uniquement les versions soumises. L’interface envoie l’identifiant de la soumission
examinée pour détecter un avis périmé. Les décisions et les transitions sont
horodatées, attribuées et consultables depuis l’espace du porteur.

## F10 — Vidéos de présentation

La prévisualisation privée est réservée au porteur du projet et aux administrateurs.
L’administrateur peut demander des corrections avec un motif ou publier une vidéo
soumise si le projet est public. Une approbation retire l’ancienne vidéo du même projet.
Le porteur voit la décision et peut déposer une nouvelle vidéo. Un retrait ou un
archivage coupe le fil et les nouvelles demandes de lecture publique. Les liens
Storage de lecture déjà émis expirent après cinq minutes.
