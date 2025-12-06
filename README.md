<<<<<<< HEAD
# NewsHub Log Analyzer


## But
Analyser 1 mois de fichiers `access.log` Apache pour identifier le gaspillage du crawl budget (Googlebot) et produire un rapport et un dashboard.


## Installation
1. Crée un env virtuel et active-le.
2. pip install -r requirements.txt


## Usage
python log_analyzer.py --log access.log --out_dir output --filter-googlebot


Résultats:
- output/crawl_report.csv
- output/dashboard.html
- output/recommendations.md


Notes:
- Le script détecte automatiquement le champ `response_time_ms` si présent dans le format de log (optionnel).
- Utilise un parsing robuste par regex et pandas.
=======
# newshub_log_analyzer
>>>>>>> 93f92af4b8798188d874264c64277c556322a0de
