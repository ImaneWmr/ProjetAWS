import requests
from bs4 import BeautifulSoup
import json
import boto3
import time
from datetime import datetime, timezone

BUCKET = 'mon-bucket-avis'
URL = 'https://wordpress.org/support/plugin/elementor/reviews/'

NB_PAGES = 1
DELAI = 2

session = requests.Session()
session.headers.update({
'User-Agent': 'ProjetEtudiantAWS/1.0'
})


def charger_page(url):
response = session.get(url, timeout=30)
response.raise_for_status()

time.sleep(DELAI)

return BeautifulSoup(response.text, 'html.parser')


def scraper_avis():
avis = []
ids_connus = set()

for page in range(1, NB_PAGES + 1):

url_page = URL if page == 1 else f"{URL}page/{page}/"

print(f"Scraping de la page {page}/{NB_PAGES}")

soup = charger_page(url_page)

blocs = soup.select('ul[id^="bbp-topic-"]')

if not blocs:
raise RuntimeError("Aucun bloc d'avis trouve")

for bloc in blocs:

lien = bloc.select_one('a.bbp-topic-permalink')

if not lien:
continue

identifiant = bloc.get('id', '')

if not identifiant or identifiant in ids_connus:
continue

# Recuperation de la note
note = len(bloc.select(
'.bbp-topic-title .dashicons-star-filled'
))

if not 1 <= note <= 5:
print(f"Note introuvable : {identifiant}")
continue

# Ouvrir la page individuelle de l'avis
detail = charger_page(lien['href'])

contenu = detail.select_one(
'.bbp-lead-topic .bbp-topic-content'
)

auteur = detail.select_one(
'.bbp-lead-topic .bbp-author-name'
)

date = detail.select_one(
'.bbp-lead-topic .bbp-topic-post-date a'
)

if contenu is None:
print(f"Contenu introuvable : {identifiant}")
continue

avis.append({
'id': identifiant,
'auteur': auteur.get_text(strip=True)
if auteur else 'Anonyme',
'texte': contenu.get_text(' ', strip=True),
'note': note,
'date': date.get('title', '')
if date else ''
})

ids_connus.add(identifiant)

print(
f"Avis {len(avis)} collecte "
f"- Note : {note}/5"
)

print(f"Total : {len(avis)} avis collectes")

return avis


def deposer_sur_s3(avis):

s3 = boto3.client('s3', region_name='eu-north-1')

date = datetime.now(timezone.utc)

nom_fichier = (
f"raw/avis_{date.strftime('%Y%m%d_%H%M%S_%f')}.json"
)

s3.put_object(
Bucket=BUCKET,
Key=nom_fichier,
Body=json.dumps(avis, ensure_ascii=False),
ContentType='application/json'
)

print(f"Depose : {nom_fichier} ({len(avis)} avis)")


if __name__ == '__main__':

avis = scraper_avis()

if avis:
deposer_sur_s3(avis)
else:
print("Aucun avis collecte. Aucun fichier envoye.")
