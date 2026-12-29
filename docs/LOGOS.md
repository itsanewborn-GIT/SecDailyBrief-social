# Logos du pied de partage

Trois logos sont utilisés dans le pied « Partager sur » : **X**, **Bluesky** et
**Telegram**. **Discord est désormais un lien texte**, sans image : son logo a été retiré
du pied le 29 décembre 2026, après vérification des conditions de marque. Le fichier
`discord.png` reste publié sur `gh-pages` pour les anciens mails et les pages déjà
publiées, mais le nouveau pied, la liste blanche des images de Social et la CSP ne le
référencent plus.

Les logos utilisés sont hébergés sur la branche `gh-pages` du dépôt public
`itsanewborn-GIT/SecDailyBrief`, sous `social/logos/`. Le moteur les référence par leur
URL :
`https://itsanewborn-git.github.io/SecDailyBrief/social/logos/{x,bluesky,telegram}.png`.
La CSP accepte aussi l'ancienne origine `hormerty.github.io` pour les pages historiques.

| Clé | Fichier source (Wikimedia Commons) | Licence déclarée | Auteur |
|---|---|---|---|
| `x` | [File:X logo 2023.svg](https://commons.wikimedia.org/wiki/File:X_logo_2023.svg) | Public domain | Sawyer Merritt (X) |
| `bluesky` | [File:Bluesky Logo.svg](https://commons.wikimedia.org/wiki/File:Bluesky_Logo.svg) | Public domain | Eric Bailey |
| `telegram` | [File:Telegram_logo.svg](https://commons.wikimedia.org/wiki/File:Telegram_logo.svg) | Public domain | Telegram Messenger LLP |

- Images téléchargées en vignettes PNG de 120 px de large (x : 120×109, bluesky :
  120×106, telegram : 120×120). Les originaux SVG et les pages de licence sont sur
  Commons ; le JSON de provenance complet est dans
  `site/social/logos-sources.json` (non versionné) et publié sous
  `social/logos/sources.json`.
- **Discord, retiré du pied.** `discord.png` (120×120, 6 828 octets, SHA-256
  `5ab2562c338b17d6d3e36dbb6f3af136d6267499b670c731456eb4cab46958ed`) venait du PNG
  officiel de l'archive bleue Discord
  `a736b95923ddbc155e828651c92471292e40727655d770a06cec89c48ba0b41f.zip`, redimensionné
  puis centré sur un canevas transparent ; il n'est pas sous licence libre. La provenance
  et le traitement restent dans `social/logos/sources.json`.
- **Marques.** Le statut « public domain » de Commons ne couvre que le droit d'auteur et
  dépend du seuil d'originalité applicable ; les pages Commons elles-mêmes signalent que
  l'image peut être une marque. Les conditions publiées par les plateformes restent donc
  à respecter :
  - [X Trademark policy](https://help.x.com/en/rules-and-policies/x-trademark-policy) et
    [X Brand toolkit](https://about.x.com/en/who-we-are/brand-toolkit) : usage nominatif
    ou fair use, règles de marque X respectées.
  - [Bluesky Trademark Policy](https://bsky.social/about/support/trademarks) et
    [Brand Guidelines](https://bsky.social/about/support/branding) : papillon officiel,
    sans modification, notamment comme icône sociale ; les autres usages hors références
    descriptives peuvent demander une permission.
  - [Telegram Press Info](https://telegram.org/press) : logos autorisés notamment pour les
    boutons « forward to Telegram », sans laisser croire à une représentation officielle.
  - [Discord Brand Guidelines](https://discord.com/branding) : marque de Discord, permission
    requise hors usages permis ; le logo n'est plus utilisé ici.
- Dans le HTML du mail, chaque logo restant est une image de 20×20 (`alt` = X, Bluesky,
  Telegram), enveloppée dans le lien de partage du réseau. Discord est un lien texte
  `Discord` vers `https://discord.com/app`, sans image ; le message est collé par le
  lecteur. Les clients de messagerie qui bloquent les images distantes afficheront le
  texte alternatif ; le lien reste cliquable.
- Le JSON de provenance complet est aussi publié sous `social/logos/sources.json`. Les
  fichiers sont republiés sur la branche `gh-pages` reconstruite le 29 décembre 2026 ; le
  clone local de publication est `D:\Security Code GitHub\SecDailyBrief-pages`.
