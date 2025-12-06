# Recommendations — NewsHub crawl optimization


Résumé exécutif :
- Googlebot génère X requests/mois dans l'échantillon; Y% tombent sur 4xx/5xx ou pages peu pertinentes (archive, paramètres). Priorités : 1) robots.txt, 2) sitemap prioritization, 3) corriger erreurs 5xx, 4) redirections nettes.


Actions techniques détaillées :
- Bloquer les chemins oubliés (/archive/, /tag/*?sort=...) via robots.txt
- Retourner 410 pour contenus supprimés définitivement
- Sitemaps : partitionner (news / articles récents / resources); ajouter <priority> 0.8 pour pages d'actualité; <changefreq> daily
- Corriger chaînes de redirections et éviter redirections 302 temporaires non nécessaires
- Mettre en place canonical tags sur pages de pagination et utiliser rel="next/prev"


KPIs recommandés :
- % crawl utile (pages 200 indexables) — viser +20%
- Taux d'erreur Googlebot — descendre <1%
- Pages indexées/jour — augmenter de X%