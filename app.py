import streamlit as st
import boto3
import json
import pandas as pd

BUCKET = 'mon-bucket-avis'
PROCESSED_KEY = 'processed/avis_consolides.json'

st.set_page_config(
page_title="Analyse des avis Elementor",
page_icon="📊",
layout="wide"
)

st.title("📊 Tableau de bord - Elementor")
st.caption("Analyse des avis utilisateurs sur WordPress")


@st.cache_data(ttl=30)
def charger_donnees():
s3 = boto3.client('s3', region_name='eu-north-1')

try:
obj = s3.get_object(
Bucket=BUCKET,
Key=PROCESSED_KEY
)
return json.loads(obj['Body'].read().decode('utf-8'))

except Exception as e:
st.error(f"Erreur S3 : {e}")
return None


data = charger_donnees()

if data and data.get('avis'):

df = pd.DataFrame(data['avis'])

df['note'] = pd.to_numeric(df['note'], errors='coerce')
df['texte'] = df['texte'].fillna('').str.strip()

avec_commentaire = df['texte'].ne('').sum()
sans_commentaire = df['texte'].eq('').sum()
taux_positif = df['note'].ge(4).mean() * 100

# Indicateurs principaux
col1, col2, col3, col4 = st.columns(4)

col1.metric("Avis uniques", data['total_avis'])
col2.metric("Note moyenne", f"{data['note_moyenne']} / 5")
col3.metric("Avis positifs", f"{taux_positif:.1f} %")
col4.metric("Avec commentaire", int(avec_commentaire))

st.caption(
f"Dernière mise à jour : {data['derniere_maj'][:19]}"
)

st.divider()

# Graphiques
col1, col2 = st.columns(2)

with col1:
st.subheader("Répartition des notes")

repartition = (
df['note']
.value_counts()
.reindex([1, 2, 3, 4, 5], fill_value=0)
)

repartition.index = [
'1 étoile', '2 étoiles', '3 étoiles',
'4 étoiles', '5 étoiles'
]

st.bar_chart(repartition)

with col2:
st.subheader("Présence de commentaires")

commentaires = pd.DataFrame({
'Nombre': [
avec_commentaire,
sans_commentaire
]
}, index=[
'Avec commentaire',
'Sans commentaire'
])

st.bar_chart(commentaires)

st.divider()

# Filtres
st.subheader("Liste des avis")

col1, col2 = st.columns(2)

with col1:
notes = st.multiselect(
"Filtrer par note",
[1, 2, 3, 4, 5],
default=[1, 2, 3, 4, 5]
)

with col2:
uniquement_commentaires = st.checkbox(
"Afficher uniquement les avis avec commentaire"
)

df_filtre = df[df['note'].isin(notes)]

if uniquement_commentaires:
df_filtre = df_filtre[df_filtre['texte'] != '']

st.write(f"{len(df_filtre)} avis affichés")

st.dataframe(
df_filtre[['auteur', 'note', 'texte', 'date']],
use_container_width=True,
hide_index=True
)

# Export CSV
st.download_button(
label="Télécharger les avis en CSV",
data=df_filtre.to_csv(index=False).encode('utf-8-sig'),
file_name="avis_elementor.csv",
mime="text/csv"
)

else:
st.warning(
"Aucune donnée disponible. "
"Vérifiez le scraper et la fonction Lambda."
)

if st.button("Rafraîchir les données"):
st.cache_data.clear()
st.rerun()
