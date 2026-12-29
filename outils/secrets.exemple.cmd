@echo off
rem Modele a copier vers D:\Security Code GitHub\SecDailyBrief-social-secrets\env.cmd
rem et a remplir sur la machine uniquement. Ne jamais versionner le vrai fichier.
rem
rem Bluesky : identifiant (pseudo ex. moi.bsky.social) + MOT DE PASSE D'APPLICATION dedie,
rem jamais le mot de passe principal du compte.
set "SECD_SOCIAL_BLUESKY_IDENTIFIER="
set "SECD_SOCIAL_BLUESKY_APP_PASSWORD="
rem Facultatif : X API payante (jeton OAuth 2.0 utilisateur, portee tweet.write).
rem Sans jeton, le texte X est dans site\social\AAAA-MM-JJ.x.txt pour un copier-coller manuel.
rem set "SECD_SOCIAL_X_TOKEN="
rem Facultatif : Discord. Collez l'URL du webhook du salon (Parametres du serveur,
rem Integrations, Webhooks). Le webhook est un secret : ne le versionnez jamais.
rem set "SECD_SOCIAL_DISCORD_WEBHOOK="
rem Facultatif : Telegram. Jeton fourni par @BotFather, puis identifiant de conversation
rem (negatif pour un groupe ou un canal). Le bot doit deja etre membre du salon.
rem set "SECD_SOCIAL_TELEGRAM_TOKEN="
rem set "SECD_SOCIAL_TELEGRAM_CHAT="
