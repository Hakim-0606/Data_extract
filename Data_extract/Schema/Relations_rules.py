'''Il permet de charger dynamiquement les fichiers .json.

Il fournit la classe Rule qui encapsule une règle métier + méthode d’évaluation.

Il centralise la logique pour évaluer proprement les expressions JSON sur des données extraites.'''

# schema/relation_rules.py

import json
import os

RULES_DIR = os.path.join(os.path.dirname(__file__), "rules")

def load_relation_rules(table_type: str) -> dict:

    filename = f"{table_type.lower()}_rules.json"
    file_path = os.path.join(RULES_DIR, filename)

    if not os.path.exists(file_path):
        raise FileNotFoundError(f" Fichier de règles introuvable : {file_path}")

    with open(file_path, "r", encoding="utf-8") as f:
        return json.load(f)

def format_rules_as_text(rules_data: dict) -> str:
    """
    Convertit les règles JSON en un texte lisible pour un prompt LLM.
    
    Args:
        rules_data (dict): Données JSON chargées
    
    Returns:
        str: Texte formaté des règles
    """
    formatted_rules = ""
    for rule in rules_data.get("rules", []):
        description = rule.get("description", "")
        expression = rule.get("expression", "")
        formatted_rules += f"- {description} : {expression}\n"
    return formatted_rules.strip()