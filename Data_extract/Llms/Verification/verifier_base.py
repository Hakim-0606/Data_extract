import pandas as pd
from typing import Dict, List, Any, Optional, Union
from Schema.Relations_rules import load_relation_rules
from Schema.Table_schema import get_schema_for_table_type
from fuzzywuzzy import fuzz
import unicodedata
from colorama import Fore, Back, Style, init

class BaseVerifier:
    def __init__(self, df: pd.DataFrame):
        self.df = self.restructure_dataframe(df)
        self.schema = get_schema_for_table_type("passif")
        self.rules = load_relation_rules("passif")
        self.errors = []
        self.validation_report = {
            "sum_verification": [],
            "business_relations": [],
            "extended_relations": []
        }
    @staticmethod
    def _clean_number(value: Any) -> float:
        """Convertit une valeur en float, en gérant différents formats."""
        if pd.isna(value) or value in ('-', '', ' ', '.'):
            return 0.0
        if isinstance(value, (int, float)):
            return float(value)
        
        value = str(value).strip().replace(' ', '').replace(',', '.')
        
        # Gestion des séparateurs de milliers
        if value.count('.') > 1:
            parts = value.split('.')
            value = ''.join(parts[:-1]) + '.' + parts[-1]
        
        try:
            return float(value)
        except ValueError:
            return 0.0

    def normalize_label(self, label: str) -> str:
        """Supprime accents, met en minuscules, retire espaces multiples"""
        if pd.isna(label) or label is None:
            return ""
        label = str(label)
        label = ''.join(
            c for c in unicodedata.normalize('NFD', label)
            if unicodedata.category(c) != 'Mn'
        )
        return " ".join(label.lower().strip().split())

    def find_best_match(self, target_label: str, labels_list: list, threshold=85) -> str | None:
        """Trouve la meilleure correspondance pour un label dans une liste"""
        target_norm = self.normalize_label(target_label)
        best_score = 0
        best_match = None
        for label in labels_list:
            label_norm = self.normalize_label(label)
            score = fuzz.ratio(target_norm, label_norm)
            if score > best_score:
                best_score = score
                best_match = label
        if best_score >= threshold:
            return best_match
        return None
   
    def map_columns(self):
        """Mappe les colonnes du DataFrame avec les colonnes attendues"""
        expected_cols = self.schema.get("expected_columns", [])
        actual_cols = list(self.df.columns)
        
        print(f"\n{Back.CYAN}{Fore.BLACK} DEBUG - COLONNES {Style.RESET_ALL}")
        print(f"Colonnes attendues: {expected_cols}")
        print(f"Colonnes trouvées: {actual_cols}")
        
        # Créer un mapping des colonnes
        column_mapping = {}
        
        for expected_col in expected_cols:
            best_match = self.find_best_match(expected_col, actual_cols, threshold=70)
            if best_match:
                column_mapping[expected_col] = best_match
                print(f"  {expected_col} -> {best_match}")
            else:
                print(f"  {Fore.RED}{expected_col} -> NON TROUVÉ")
        
        return column_mapping
    
    def check_structure(self):
        """Vérifie la structure du DataFrame (colonnes et lignes obligatoires)"""
        expected_cols = self.schema.get("expected_columns", [])
        column_mapping = self.map_columns()
        
        # Vérifier les colonnes manquantes
        missing_cols = []
        for col in expected_cols:
            if col not in column_mapping:
                missing_cols.append(col)
        
        if missing_cols:
            for col in missing_cols:
                self.errors.append(f"Colonne manquante : {col}")
        else:
            # Si toutes les colonnes sont trouvées, renommer le DataFrame
            rename_dict = {v: k for k, v in column_mapping.items()}
            self.df = self.df.rename(columns=rename_dict)
            print(f"{Fore.GREEN}✓ Colonnes mappées avec succès")

        required_lines = self.schema.get("required_lines", [])
        all_text_values = self.df.astype(str).values.flatten().tolist()

        for line in required_lines:
            match = self.find_best_match(line, all_text_values)
            if match is None:
                self.errors.append(f"Ligne obligatoire manquante : {line}")