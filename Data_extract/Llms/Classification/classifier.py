import os
import pandas as pd


from langchain_community.chat_models import ChatOllama
from langchain_core.messages import HumanMessage
from Llms.Classification.prompt_templates import get_template
from Llms.Util_llm import LLMManager 
from Extraction.Extractor import MarkdownTableExtractor
from Llms.Verification.actif_verifier import ActifVerifier
from Llms.Verification.passif_verifier import PassifVerifier
from Llms.Verification.cpc_verifier import CPCVerifier
#from Llms.Verification.ecg_verifier import ECGVerifier

llm = LLMManager()


EXTRACTION_DIR = "C:\\Users\\Dell\\Pictures\\Addoha_RFS_juin_24_0.pdf"
page="8"
# Types possibles et leurs scripts de vérification
TYPE_TO_SCRIPT = {
    "bilan actif": ActifVerifier,
    "bilan passif": PassifVerifier,
    "compte de produits et charges (cpc)": CPCVerifier,
    "état des soldes de gestion (esg)": "Llms\\Verification\\ecg_verifier.py"
}



def clean_prediction(response: str) -> str:
    """
    Nettoie la réponse du LLM et extrait le type si présent.
    """
    response = response.lower()
    for table_type in TYPE_TO_SCRIPT.keys():
        if table_type in response:
            return table_type
    return "inconnu"

def classify_table_llm(markdown: str) -> str:
    """
    Classifie un tableau financier en utilisant un LLM et le prompt de classification.
    """
    #content = df.head(60).to_string(index=False)
    prompt_template = get_template("general")
    #prompt = prompt_template.format(tableau_content=content)

    response = llm.run_template(prompt_template,{"tableau_content": markdown})
    print("The answer of the llm:", response)
    prediction = clean_prediction(response)
    return prediction

def process_file(file_path: str,pages):
    
    extractor =MarkdownTableExtractor(file_path,pages_str=pages)
    df=extractor.extract_tables_markdown()
    dataframes=extractor.extract_tables_frame()
    data=dataframes[0]
    
    
    predicted_type = classify_table_llm(df)
    print(f" Fichier: {os.path.basename(file_path)} → Type détecté : {predicted_type}")

    verifier_class=TYPE_TO_SCRIPT.get(predicted_type)

    if verifier_class:
        print(f" Lancement de la vérification avec {verifier_class.__name__}")
        verifier = verifier_class(data)
        verifier.validate()
        verifier.afficher_rapport()
    else:
        print(" Type non reconnu — aucun traitement appliqué.")

def main():
    

    process_file(EXTRACTION_DIR,page)
    
if __name__ == "__main__":
    main()
