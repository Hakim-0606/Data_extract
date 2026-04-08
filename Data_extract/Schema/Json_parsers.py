# Transforme les outputs bruts des LLM en dictionnaires Python normalisés
import json
import os
from typing import Dict, List, Any, Optional, Union

class RuleParser:
    """
    Classe pour analyser et charger les règles métier à partir de fichiers JSON
    """
    
    def __init__(self, rules_dir: str = "Rules"):
        """
        Initialise le parseur de règles.
        
        Args:
            rules_dir: Chemin vers le répertoire des règles
        """
        self.rules_dir = rules_dir
        self.rules_cache = {}  # Cache pour éviter de charger plusieurs fois les mêmes règles
    
    def load_rule_file(self, file_path: str) -> Dict[str, Any]:
        """
        Charge un fichier de règles JSON.
        
        Args:
            file_path: Chemin vers le fichier de règles
            
        Returns:
            Dictionnaire contenant les règles
        """
        if file_path in self.rules_cache:
            return self.rules_cache[file_path]
        
        try:
            with open(file_path, 'r', encoding='utf-8') as file:
                rules = json.load(file)
                self.rules_cache[file_path] = rules
                return rules
        except Exception as e:
            print(f"Erreur lors du chargement du fichier de règles {file_path}: {str(e)}")
            return {}
    
    def get_rules_for_table(self, table_type: str) -> Dict[str, Any]:
        """
        Récupère les règles pour un type de tableau spécifique.
        
        Args:
            table_type: Type de tableau (actif, passif, cpc, ecg)
            
        Returns:
            Dictionnaire contenant les règles pour ce tableau
        """
        file_name = f"{table_type}_rules.json"  # ou .json selon votre convention
        file_path = os.path.join(self.rules_dir, file_name)
        
        # Vérifier si le fichier existe
        if os.path.exists(file_path):
            return self.load_rule_file(file_path)
        else:
            print(f"Fichier de règles introuvable pour {table_type}: {file_path}")
            return {}
    
    def get_all_rules(self) -> Dict[str, Dict[str, Any]]:
        """
        Récupère toutes les règles disponibles.
        
        Returns:
            Dictionnaire avec le type de tableau comme clé et les règles comme valeur
        """
        all_rules = {}
        
        # Chercher tous les fichiers de règles
        if os.path.exists(self.rules_dir):
            for file_name in os.listdir(self.rules_dir):
                if file_name.endswith("_rules.js") or file_name.endswith("_rules.json"):
                    # Extraire le type de tableau du nom de fichier
                    table_type = file_name.split("_rules")[0]
                    
                    file_path = os.path.join(self.rules_dir, file_name)
                    rules = self.load_rule_file(file_path)
                    
                    if rules:
                        all_rules[table_type] = rules
        
        return all_rules

class RelationRulesParser:
    """
    Classe pour analyser et charger les règles de relations entre tableaux
    """
    
    def __init__(self, relation_rules_path: str = "Relations_rules.py"):
        """
        Initialise le parseur de règles de relations.
        
        Args:
            relation_rules_path: Chemin vers le fichier de règles de relations
        """
        self.relation_rules_path = relation_rules_path
        self.relation_rules = None
    
    def load_relation_rules(self) -> Dict[str, Any]:
        """
        Charge les règles de relations entre tableaux.
        
        Returns:
            Dictionnaire contenant les règles de relations
        """
        if self.relation_rules is not None:
            return self.relation_rules
        
        try:
            # Cette méthode suppose que relation_rules.py exporte une variable 'relation_rules'
            # Import dynamique du module
            import importlib.util
            spec = importlib.util.spec_from_file_location("relation_rules", self.relation_rules_path)
            module = importlib.util.module_from_spec(spec)
            spec.loader.exec_module(module)
            
            self.relation_rules = getattr(module, "relation_rules", {})
            return self.relation_rules
        except Exception as e:
            print(f"Erreur lors du chargement des règles de relations: {str(e)}")
            return {}
    
    ''' def get_relations_for_tables(self, table_type1: str, table_type2: str) -> List[Dict[str, Any]]:
        """
        Récupère les règles de relations entre deux tableaux.
        
        Args:
            table_type1: Premier type de tableau
            table_type2: Second type de tableau
            
        Returns:
            Liste de règles de relations
        """
        relation_rules = self.load_relation_rules()
        
        # Chercher les relations directes entre les deux tableaux
        relation_key = f"{table_type1}_{table_type2}"
        relations = relation_rules.get(relation_key, [])
        
        # Chercher également les relations dans l'autre sens
        reverse_relation_key = f"{table_type2}_{table_type1}"
        reverse_relations = relation_rules.get(reverse_relation_key, [])
        
        # Combiner les résultats
        return relations + reverse_relations'''

# Exemple d'utilisation
if __name__ == "__main__":
    # Parser les règles pour un tableau spécifique
    rule_parser = RuleParser()
    actif_rules = rule_parser.get_rules_for_table("Passif")
    
    print("Règles pour le tableau Actif:")
    print(json.dumps(actif_rules, indent=2, ensure_ascii=False))
    
    # Parser les règles de relations
    relation_parser = RelationRulesParser()
    #actif_passif_relations = relation_parser.get_relations_for_tables("Actif", "Passif")
    
    #print("\nRelations entre Actif et Passif:")
    #print(json.dumps(actif_passif_relations, indent=2, ensure_ascii=False))