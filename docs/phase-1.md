# Comptes et sécurité

## F01 — Connexion

Définir INVESTMAP_APP_URL avec l’origine qui sert React et /api (par défaut http://127.0.0.1:8000). Dans Supabase Auth, activer la confirmation e-mail et autoriser cette URL suivie de / dans Redirect URLs. En production utiliser HTTPS. Conserver les modèles de mail Supabase utilisant ConfirmationURL. Le lien de récupération doit être ouvert dans le navigateur et sur le site à l’origine de la demande.

Le serveur vérifie l’identité et la session Supabase à chaque appel authentifié. Un cookie HttpOnly limité à /api/auth conserve le jeton de renouvellement. Le navigateur relance une seule fois les requêtes refusées pour expiration. Le mode démo local reste sans mot de passe et ne permet ni récupération ni renouvellement.

## F02 — Profil

Le menu du compte ouvre le profil personnel. Seuls le nom, l’adresse de contact, le téléphone, l’organisation, la présentation, le statut MRE, la page de démarrage et la photo sont modifiables. L’adresse de connexion reste gérée par Supabase Auth. Les photos sont converties en miniatures JPEG privées dans PostgreSQL.

## F03 — Matrice des droits

| Action | Visiteur | Porteur | Investisseur | Administrateur |
| --- | --- | --- | --- | --- |
| Lire les fiches et Reels publiés | Oui | Oui | Oui | Oui |
| Modifier un profil | Non | Le sien | Le sien | Le sien |
| Lire les projets privés, modifier une version, importer, retraiter ou soumettre | Non | Ses projets | Non | Oui |
| Gérer les Reels | Non | Ses projets | Non | Oui |
| Consulter un PDF, ses données extraites ou interroger le RAG | Non | Ses projets | Validation et autorisation du projet publié | Oui |
| Demander un contact | Non | Non | Projet publié | Non |
| Répondre à un contact | Non | Ses projets | Non | Oui |
| Déposer un justificatif, demander une habilitation | Non | Non | Son dossier | Non |
| Examiner les justificatifs, décider des accès, modérer et lire l’audit | Non | Non | Non | Oui |

La vérification porte sur le rôle enregistré en base et le propriétaire de la ressource demandée. Un identifiant fourni dans une URL ne vaut jamais autorisation.

## F04 — Validation des investisseurs

Dans Mon profil, l’investisseur dépose ses pièces réunies dans un seul PDF non chiffré de 5 Mo maximum. PostgreSQL conserve le dernier dossier dans une table privée du schéma investmap. Le navigateur le télécharge uniquement après authentification, sans lien public. La décision administrative porte sur la révision examinée et comporte un motif visible du demandeur. En cas de refus, une nouvelle soumission remplace le fichier et remet le dossier en attente. Le journal conserve les décisions sans le contenu des pièces.

## F05 — Dossiers confidentiels

Un investisseur validé demande un accès sur la fiche d’un projet publié. L’administrateur accorde, refuse ou révoque cet accès dans son espace. Un accès révoqué nécessite une nouvelle demande et une nouvelle décision. Les comptes de démonstration préconfigurés restent les seuls à disposer de droits initiaux.

Le PDF et le RAG exigent la même autorisation et la dernière version publiée. Après révocation, le serveur refuse les nouveaux liens et les nouvelles questions. Une URL Storage déjà signée est utilisable jusqu’à son expiration (120 secondes après émission). En local, le serveur revérifie aussi les droits à chaque téléchargement. Une copie déjà téléchargée reste chez son destinataire.
