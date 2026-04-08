import streamlit as st
import pandas as pd
from Extraction.Extractor import MarkdownTableExtractor
from Llms.Util_llm import LLMManager
from Llms.Classification.classifier import classify_table_llm
from Llms.Verification.actif_verifier import ActifVerifier
from Llms.Verification.passif_verifier import PassifVerifier
from Llms.Verification.cpc_verifier import CPCVerifier
import os

# Ta logique d'exécution centralisée
TYPE_TO_SCRIPT = {
    "bilan actif": ActifVerifier,
    "bilan passif": PassifVerifier,
    "compte de produits et charges (cpc)": CPCVerifier,
}

def execution(file_path: str, pages: str, section: str = "all") -> dict:
    extractor = MarkdownTableExtractor(file_path, pages_str=pages)
    df_md = extractor.extract_tables_markdown()
    df = extractor.extract_tables_frame()[0]

    predicted_type = classify_table_llm(df_md)
    verifier_class = TYPE_TO_SCRIPT.get(predicted_type)
    if not verifier_class:
        return {"type_table": predicted_type, "rapport": None}

    verifier = verifier_class(df)
    verifier.validate()
    rapport = verifier.afficher_rapport(section=section)
    return {"type_table": predicted_type, "rapport": rapport}


# UI Streamlit
st.set_page_config(page_title="Validation de tableaux financiers", layout="wide")
st.title("📝 Validation de tableaux financiers")

# 1. Uploader le PDF
uploaded = st.file_uploader("Choisissez un fichier PDF", type="pdf")
pages = st.text_input("Pages à analyser (ex : 1,3-5)", "1")
section = st.selectbox(
    "Section du rapport à afficher",
    options=["all", "sum", "business", "ratios", "summary", "errors"],
    index=0
)

if uploaded:
    # Sauvegarde temporaire
    temp_path = f"temp_{uploaded.name}"
    with open(temp_path, "wb") as f:
        f.write(uploaded.getbuffer())

    # Exécution
    with st.spinner("Analyse en cours …"):
        result = execution(temp_path, pages, section)
    os.remove(temp_path)

    # Affichage du type détecté
    st.subheader("Type de tableau détecté")
    st.info(result["type_table"])

    # Affichage du rapport
    st.subheader("Rapport de validation")
    if not result["rapport"]:
        st.warning("Aucun rapport généré (type non reconnu ou erreur).")
    else:
        # Si rapport est un dict, affichage interactif
        for key, value in result["rapport"].items():
            st.markdown(f"### {key.capitalize()}")
            if isinstance(value, list):
                df = pd.DataFrame(value)
                st.dataframe(df)
            else:
                st.write(value)
