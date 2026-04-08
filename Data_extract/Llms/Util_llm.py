# llm/utils_llm.py
import os
from dotenv import load_dotenv
import pandas as pd
import logging
from typing import List
from langchain_ollama import OllamaLLM
#from langchain_community.llms import Ollama
#from langchain.chains import LLMChain
from langchain_core.prompts import PromptTemplate
from langchain_core.output_parsers import StrOutputParser
from langchain_core.prompts import PromptTemplate
from Llms.Classification.prompt_templates import get_template
from Extraction.Extractor import MarkdownTableExtractor
from langchain_core.messages import HumanMessage
from langchain_community.llms import OpenAI
import openai as openai_sdk


# Configuration des logs
logging.basicConfig(level=logging.INFO)
logger = logging.getLogger(__name__)
load_dotenv()

class LLMManager:
    '''def __init__(self, model_name: str = "gpt-4o-mini", temperature: float = 0.1,):
        api_key=os.getenv("OPENAI_API_KEY")
        if not api_key:
            raise ValueError("La variable d'environnement OPENAI_API_KEY n'est pas définie.")
        try:
            self.llm = OpenAI(
                model=model_name,
                openai_api_key=api_key,
                temperature=temperature,
                
            )
            logger.info(f"Modèle OpenAi initialisé : {model_name}")
        except Exception as e:
            logger.error(f"Erreur d'initialisation du Llm OpenAi : {str(e)}")
            raise'''

    def __init__(self, model_name: str = "llama3.2:latest", temperature: float = 0.1, base_url: str = "http://localhost:11434"):
        try:
            self.llm = OllamaLLM(
                model=model_name,
                temperature=temperature,
                base_url=base_url
            )
            logger.info(f"Modèle LLM initialisé : {model_name}")
        except Exception as e:
            logger.error(f"Erreur d'initialisation du LLM : {str(e)}")
            raise

    '''def run_template(self, template: str, variables: dict) -> str:
        """Utilise un template et des variables pour exécuter une chaîne LLM."""
        try:
            prompt = PromptTemplate(template=template, input_variables=list(variables.keys()))
            chain = LLMChain(llm=self.llm, prompt=prompt)
            return chain.run(**variables)
        except Exception as e:
            logger.error(f"Erreur dans run_template : {str(e)}")
            return f"Erreur : {str(e)}"'''
    def run_template(self, template: str, variables: dict) -> str:
        """Utilise un template et des variables pour exécuter une chaîne LLM (Version LCEL)."""
        try:
            # 1. Créer l'objet Prompt
            # .from_template est plus intelligent : il détecte seul les variables
            prompt_obj = PromptTemplate.from_template(template)

            # 2. Créer la Chaîne avec des "Pipes" (|)
            # Logique : Prompt -> Modèle (LLM) -> Convertisseur en String
            chain = prompt_obj | self.llm | StrOutputParser()

            # 3. Exécuter (invoke remplace run)
            return chain.invoke(variables)

        except Exception as e:
            logger.error(f"Erreur dans run_template : {str(e)}")
            return f"Erreur : {str(e)}"
        




def test_template():
    llm = LLMManager()

    extracted_tables_dir = r"C:\Users\Abdel\OneDrive\Documents\Addoha_RFS_juin_24_0.pdf"

    
    page="9"
    extractor = MarkdownTableExtractor(file_path=extracted_tables_dir, pages_str=page)
    tables = extractor.extract_tables_markdown()
    template =get_template("general")
    response = llm.run_template(template, {"tableau_content": tables})
    print("Analyse du tableau :\n", response)

if __name__ == "__main__":
    
    test_template()






