"""SecDailyBrief-social : le post quotidien des failles prioritaires, sur X et Bluesky.

Le dépôt consomme le rapport quotidien déjà produit par SecDailyBrief (archive texte,
``stats.db`` et cache SSVC) et ne refait aucune collecte. Il rédige, dans la limite de
chaque réseau, un résumé factuel, fabrique la page HTML publique du jour et publie avec
un état d'idempotence par jour et par réseau.
"""

__version__ = "1.0.0"
