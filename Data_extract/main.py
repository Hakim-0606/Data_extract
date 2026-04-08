from Extraction.Extractor import MarkdownTableExtractor
from Llms.Util_llm import LLMManager
from Llms.Classification.classifier import classify_table_llm 
from Llms.Classification.prompt_templates import get_template 
from Llms.Verification.actif_verifier import ActifVerifier
from Llms.Verification.passif_verifier import PassifVerifier
from Llms.Verification.cpc_verifier import CPCVerifier
import os
from fastapi import FastAPI, UploadFile, File, Form
import shutil, tempfile

llm=LLMManager()
TYPE_TO_SCRIPT = {
    "bilan actif": ActifVerifier,
    "bilan passif": PassifVerifier,
    "compte de produits et charges (cpc)": CPCVerifier,
    "état des soldes de gestion (esg)": "Llms\\Verification\\ecg_verifier.py"
    }

def execution (file_path: str,pages, section: str = "all") -> dict:
    extractor =MarkdownTableExtractor(file_path,pages_str=pages)
    df=extractor.extract_tables_markdown()
    dataframes=extractor.extract_tables_frame()
    data=dataframes[0]
    
    predicted_type = classify_table_llm(df)
    #print(f" Fichier: {os.path.basename(file_path)} → Type détecté : {predicted_type}")

    verifier_class=TYPE_TO_SCRIPT.get(predicted_type)
    if not verifier_class:
        return {"type_table": predicted_type, "success": False, "rapport": None}

    verifier = verifier_class(data)
    verifier.validate()
    rapport = verifier.afficher_rapport(section=section)
    return {"type_table": predicted_type,
            "success": True,
            "rapport": rapport}

    '''if verifier_class:
        print(f" Lancement de la vérification avec {verifier_class.__name__}")
        verifier = verifier_class(data)
        verifier.validate()
        result=verifier.afficher_rapport()
    else:
        print(" Type non reconnu — aucun traitement appliqué.")
    
    return {
            
            "type_table": predicted_type,
            "rapport": result
        }'''

    
#if __name__ == "__main__":
file_path = " C:\\Users\\Abdel\\OneDrive\\Documents\\Addoha_RFS_juin_24_0.pdf"
pages = "7"
    
    #execution(file_path, pages)

app=FastAPI()
@app.get("/")
def read_root():

    return execution(file_path,pages)

'''app=FastAPI()
@app.post("/")
async def analyser_table(
    file: UploadFile = File("C:\\Users\\Dell\\Pictures\\Addoha_RFS_juin_24_0.pdf"),
    pages: str = Form(7),
    section: str = Form("all"),
):
    # Sauvegarde temporaire
    with tempfile.NamedTemporaryFile(delete=False, suffix=".pdf") as tmp:
        shutil.copyfileobj(file.file, tmp)
        pdf_path = tmp.name

    # Appel à ton exécution
    result = execution(pdf_path, pages, section)
    
    # Nettoyage
    os.remove(pdf_path)
    return result'''

   