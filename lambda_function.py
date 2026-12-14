import json
import boto3
import logging
from datetime import datetime, timezone
from urllib.parse import unquote_plus

s3 = boto3.client('s3')
cloudwatch = boto3.client('cloudwatch')

logger = logging.getLogger()
logger.setLevel(logging.INFO)

BUCKET = 'mon-bucket-avis'
PROCESSED_KEY = 'processed/avis_consolides.json'


def lambda_handler(event, context):

# Charger les avis deja consolides
try:
existing = s3.get_object(
Bucket=BUCKET,
Key=PROCESSED_KEY
)

donnees = json.loads(
existing['Body'].read().decode('utf-8')
)

avis_existants = donnees.get('avis', [])

except s3.exceptions.NoSuchKey:
avis_existants = []

# Recuperer les identifiants deja connus
ids_existants = {
str(a['id']) for a in avis_existants
}

nouveaux_uniques = []

nb_lus = 0
nb_doublons = 0
nb_invalides = 0

# Traiter les fichiers recus depuis S3
for record in event['Records']:

source_key = unquote_plus(
record['s3']['object']['key']
)

# Eviter les declenchements en boucle
if not source_key.startswith('raw/'):
continue

logger.info(f"Traitement : {source_key}")

obj = s3.get_object(
Bucket=BUCKET,
Key=source_key
)

nouveaux_avis = json.loads(
obj['Body'].read().decode('utf-8')
)

nb_lus += len(nouveaux_avis)

for avis in nouveaux_avis:

# Verification de la note
try:
note = float(avis['note'])

if note not in [1, 2, 3, 4, 5]:
nb_invalides += 1
continue

except (KeyError, ValueError, TypeError):
nb_invalides += 1
continue

# Verification de l'identifiant Mozilla
identifiant = str(avis.get('id') or '').strip()

if not identifiant:
nb_invalides += 1
continue

# Dédoublonnage
if identifiant in ids_existants:
nb_doublons += 1
continue

# Nettoyage des donnees
avis_nettoye = {
'id': identifiant,
'auteur': avis.get('auteur') or 'Anonyme',
'texte': (avis.get('texte') or '').strip(),
'note': int(note),
'date': avis.get('date') or ''
}

nouveaux_uniques.append(avis_nettoye)
ids_existants.add(identifiant)

# Fusion des anciens et nouveaux avis
nb_nouveaux = len(nouveaux_uniques)
avis_consolides = avis_existants + nouveaux_uniques

# Calcul de la note moyenne
notes = [
float(a['note']) for a in avis_consolides
]

note_moyenne = (
round(sum(notes) / len(notes), 2)
if notes else 0
)

# Construction du resultat
resultat = {
'derniere_maj': datetime.now(timezone.utc).isoformat(),
'total_avis': len(avis_consolides),
'note_moyenne': note_moyenne,
'avis': avis_consolides
}

# Sauvegarde dans S3
s3.put_object(
Bucket=BUCKET,
Key=PROCESSED_KEY,
Body=json.dumps(
resultat,
ensure_ascii=False,
indent=2
),
ContentType='application/json'
)

# Metriques personnalisees CloudWatch
cloudwatch.put_metric_data(
Namespace='AvisConsommateurs',
MetricData=[
{
'MetricName': 'AvisLus',
'Value': nb_lus,
'Unit': 'Count'
},
{
'MetricName': 'NouveauxAvis',
'Value': nb_nouveaux,
'Unit': 'Count'
},
{
'MetricName': 'Doublons',
'Value': nb_doublons,
'Unit': 'Count'
},
{
'MetricName': 'AvisInvalides',
'Value': nb_invalides,
'Unit': 'Count'
},
{
'MetricName': 'TotalAvis',
'Value': len(avis_consolides),
'Unit': 'Count'
}
]
)

logger.info(
f"Avis lus : {nb_lus} | "
f"Nouveaux : {nb_nouveaux} | "
f"Doublons : {nb_doublons} | "
f"Invalides : {nb_invalides} | "
f"Total : {len(avis_consolides)}"
)

return {
'statusCode': 200,
'avis_lus': nb_lus,
'nouveaux_avis': nb_nouveaux,
'doublons': nb_doublons,
'avis_invalides': nb_invalides,
'total_avis': len(avis_consolides)
}
