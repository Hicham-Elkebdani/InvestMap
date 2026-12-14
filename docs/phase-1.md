# Comptes et sécurité

## F01 — Connexion

Définir INVESTMAP_APP_URL avec l’origine qui sert React et /api (par défaut http://127.0.0.1:8000). Dans Supabase Auth, activer la confirmation e-mail et autoriser cette URL suivie de / dans Redirect URLs. En production utiliser HTTPS. Conserver les modèles de mail Supabase utilisant ConfirmationURL. Le lien de récupération doit être ouvert dans le navigateur et sur le site à l’origine de la demande.

Le serveur vérifie l’identité et la session Supabase à chaque appel authentifié. Un cookie HttpOnly limité à /api/auth conserve le jeton de renouvellement. Le navigateur relance une seule fois les requêtes refusées pour expiration. Le mode démo local reste sans mot de passe et ne permet ni récupération ni renouvellement.
