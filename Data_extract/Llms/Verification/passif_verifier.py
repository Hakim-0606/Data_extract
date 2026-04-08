import pandas as pd
from typing import Dict, List, Any, Optional, Union
from Schema.Relations_rules import load_relation_rules
from Schema.Table_schema import get_schema_for_table_type
from fuzzywuzzy import fuzz
from colorama import Fore, Back, Style, init
import unicodedata
from Extraction.Extractor import MarkdownTableExtractor


class PassifVerifier:
    def __init__(self, df: pd.DataFrame):
        self.df = self.restructure_dataframe(df)
        self.schema = get_schema_for_table_type("passif")
        self.rules = load_relation_rules("passif")
        self.errors = []
        self.validation_report = {
            "sum_verification": [],
            "business_relations": [],
            "extended_relations": [],
            "financial_ratios": []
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
    
    def get_value(self, label: str, column: str = "EXERCICE") -> float:
        """Récupère une valeur numérique pour un label donné dans une colonne spécifique"""
        target_norm = self.normalize_label(label)
        best_score = 0
        best_row_index = None

        # Parcourt toutes les cellules pour trouver la meilleure correspondance
        for idx, row in self.df.iterrows():
            for cell in row:
                cell_str = str(cell)
                cell_norm = self.normalize_label(cell_str)
                score = fuzz.ratio(target_norm, cell_norm)
                if score > best_score:
                    best_score = score
                    best_row_index = idx

        if best_score < 65 or best_row_index is None:
            raise ValueError(f"Ligne '{label}' introuvable dans le tableau (score: {best_score})")

        # Récupérer la valeur dans la colonne demandée
        if column not in self.df.columns:
            raise ValueError(f"Colonne '{column}' absente du tableau")

        val = self.df.iloc[best_row_index][column]

        # Utiliser la fonction _clean_number pour convertir
        return self._clean_number(val)
    def check_relations(self, column: str = "EXERCICE"):
        """Vérifie les relations de somme définies dans les règles"""
        for rule in self.rules.get("relations", []):
            total_label = rule["total"]
            components = rule["components"]

            try:
                total_val = self.get_value(total_label, column)
            except ValueError as e:
                self.errors.append(str(e))
                continue

            comp_vals = []
            missing_components = []
            for comp in components:
                try:
                    val = self.get_value(comp, column)
                    comp_vals.append(val)
                except ValueError:
                    missing_components.append(comp)

            if missing_components:
                self.errors.append(f"Composantes manquantes pour '{total_label}' : {missing_components}")
                continue

            somme = sum(comp_vals)
            if abs(somme - total_val) > 1e-2:
                self.errors.append(
                    f"Incohérence pour '{total_label}': somme = {somme}, valeur totale = {total_val}"
                )

    def _print_header(self, title, width=80):
        """Affiche un en-tête formaté"""
        print(Fore.YELLOW + "═" * width)
        centered = title.center(width)
        print(Fore.YELLOW + centered)
        print(Fore.YELLOW + "═" * width)

    def _print_section(self, title):
        """Affiche un titre de section"""
        print(f"\n{Back.BLUE}{Fore.WHITE}{Style.BRIGHT} {title} {Style.RESET_ALL}\n")

    def _print_result(self, label, value, is_valid=True, indent=0):
        """Affiche un résultat de validation"""
        color = Fore.GREEN if is_valid else Fore.RED
        status = "✓ OK" if is_valid else "✗ ERREUR"
        print(" " * indent + f"{label}: {value} {color}{status}")

    def restructure_dataframe(self, df: pd.DataFrame) -> pd.DataFrame:
        """Restructure le DataFrame pour les données de passif"""
        print(f"\n{Back.CYAN}{Fore.BLACK} RESTRUCTURATION DU DATAFRAME PASSIF {Style.RESET_ALL}")
        
        # Afficher les premières lignes pour debug
        print("Premières lignes avant restructuration:")
        print(df.head(10))
        
        # Pour le passif, généralement la structure est différente de l'actif
        # Adapter selon votre format spécifique
        start_row = 2  # À ajuster selon votre format
        
        # Créer le nouveau DataFrame
        new_df = df.iloc[start_row:].copy()
        
        # Mapping typique pour un tableau de passif
        # Colonnes attendues: PASSIF, EXERCICE, EXERCICE PRECEDENT
        if len(new_df.columns) >= 3:
            new_df.columns = ["PASSIF", "EXERCICE", "EXERCICE PRECEDENT"] + list(new_df.columns[3:])
            #new_df["PASSIF"]=new_df["PASSIF"]+new_df["EXERCICE"]
            #new_df["EXERCICE"]=new_df["EXERCICE PRECEDENT"]
            #new_df["EXERCICE PRECEDENT"]=new_df[3]
            
        elif len(new_df.columns) == 2:
            new_df.columns = ["PASSIF", "EXERCICE"]
        else:
            # Garder les colonnes existantes si structure différente
            pass
        
        new_df = new_df.reset_index(drop=True)
        
        # Nettoyer les données numériques
        numeric_cols = ["EXERCICE", "EXERCICE PRECEDENT"]
        for col in numeric_cols:
            if col in new_df.columns:
                new_df[col] = new_df[col].apply(self._clean_number)
        
        print(f"\n{Fore.GREEN}DataFrame restructuré:")
        print(f"Nouvelles colonnes: {list(new_df.columns)}")
        print("Premières lignes après restructuration:")
        print(new_df)
        
        return new_df
    
    def debug_dataframe(self):
        """Affiche des informations de debug sur le DataFrame"""
        print(f"\n{Back.YELLOW}{Fore.BLACK} DEBUG - DATAFRAME PASSIF INFO {Style.RESET_ALL}")
        print(f"Shape: {self.df.shape}")
        print(f"Colonnes: {list(self.df.columns)}")
        print(f"\nPremières lignes:")
        print(self.df.head(5).to_string())
        print(f"\nTypes des colonnes:")
        for col in self.df.columns:
            print(f"  {col}: {self.df[col].dtype}")

    def validate(self):
        """Lance toutes les validations et génère le rapport"""
        self.errors = []
        self.validation_report = {
            "sum_verification": [],
            "business_relations": [],
            "extended_relations": [],
            "financial_ratios": []
        }
        
        # Vérification de la structure
        self.check_structure()
        if self.errors:
            return self.errors

       # 1. Vérification des relations de somme
        try:
            for rule in self.rules.get("relations", []):
                grand_title = rule.get("name", rule.get("total", ""))
                sub_titles = rule.get("components", [])

                try:
                    grand_val = self.get_value(grand_title, "EXERCICE")
                    sum_subs = sum(self.get_value(s, "EXERCICE") for s in sub_titles)
                except ValueError as e:
                    self.errors.append(str(e))
                    continue

                diff = round(grand_val - sum_subs, 5)
                self.validation_report["sum_verification"].append({
                    "grand_title": grand_title,
                    "column": "EXERCICE",
                    "grand_title_value": grand_val,
                    "sub_titles_sum": sum_subs,
                    "difference": diff,
                    "is_valid": abs(diff) < 1e-2
                })
        except Exception as e:
            self.errors.append(f"Erreur lors de la vérification des sommes : {e}")

        return self.errors if self.errors else ["Validation réussie : aucune erreur détectée"]
    
    def afficher_rapport(self, section : str="all")-> dict:
        """Affiche le rapport de validation formaté"""
        report={}
        self._print_header("RAPPORT DE VALIDATION PASSIF")

        # Afficher les erreurs s'il y en a
        if self.errors:
            report["errors"]= self.errors
            if section == "errors":
            #self._print_section("ERREURS DÉTECTÉES")
            #for error in self.errors:
                #print(f"  {Fore.RED}✗ {error}")
                return report 

        # 1. Vérification des relations de passif
        if section in ("all", "sum"):
            report["sum_verification"] = self.validation_report.get("sum_verification", [])
            if section == "sum":
                return {"sum_verification": report["sum_verification"]}
        '''self._print_section("1. Vérification des relations de passif")
        if not self.validation_report["sum_verification"]:
            print("  Aucune vérification de relations effectuée")
        else:
            for check in self.validation_report["sum_verification"]:
                self._print_result(
                f"{check['grand_title']} ({check['column']})",
                f"somme = {check['sub_titles_sum']:,.2f}, valeur = {check['grand_title_value']:,.2f}, diff = {check['difference']:,.5f}",
                is_valid=check["is_valid"]
                )'''
                

        # 2. Ratios financiers
        if section in ("all", "ratios"):
            report["financial_ratios"] = self.validation_report.get("financial_ratios", [])
            if section == "ratios":
                return {"financial_ratios": report["financial_ratios"]}
        '''self._print_section("2. Ratios financiers")
        if not self.validation_report["financial_ratios"]:
            print("  Aucun ratio calculé")
        else:
            for ratio in self.validation_report["financial_ratios"]:
                print(f"  {Fore.CYAN}{ratio['ratio_name']}")
                print(f"    Formule: {ratio['formula']}")
                print(f"    Valeur: {ratio['value']:.4f}")
                color = Fore.GREEN if ratio['interpretation'] == "Bon" or ratio['interpretation'] == "Acceptable" else Fore.YELLOW
                print(f"    Interprétation: {color}{ratio['interpretation']}")'''

        # Résumé
        if section in ("all", "summary"):
            total_checks = len(report.get("sum_verification", []))
            valid_checks = sum(1 for c in report.get("sum_verification", []) if c.get("is_valid"))
            report["summary"] = {
                "total_checks": total_checks,
                "valid": valid_checks,
                "invalid": total_checks - valid_checks,
                "ratios_computed": len(report.get("financial_ratios", []))
            }
            if section == "summary":
                return {"summary": report["summary"]}
        '''total_checks = len(self.validation_report["sum_verification"])
        valid_checks = sum(1 for check in self.validation_report["sum_verification"] if check["is_valid"])
        
        self._print_section("RÉSUMÉ")
        print(f"  Total des vérifications : {total_checks}")
        print(f"  {Fore.GREEN}Vérifications réussies : {valid_checks}")
        print(f"  {Fore.RED}Vérifications échouées : {total_checks - valid_checks}")
        print(f"  Ratios calculés : {len(self.validation_report['financial_ratios'])}")'''

        return report 


if __name__ == "__main__":
    # Exemple d'utilisation
    file_path = "C:\\Users\\Dell\\Pictures\\AFI.pdf"
    pages = "7"  # Page du passif
    extractor = MarkdownTableExtractor(file_path=file_path, pages_str=pages)
    data = extractor.extract_tables_frame()

    df = data[0]
    
    verifier = PassifVerifier(df)
    
    # Debug du DataFrame
    verifier.debug_dataframe()
    
    # Validation
    resultats = verifier.validate()

    if verifier.errors:
        print(Fore.RED + "\n✗ ERREURS DÉTECTÉES :")
        for err in verifier.errors:
            print(Fore.RED + " - " + err)
    else:
        verifier.afficher_rapport()