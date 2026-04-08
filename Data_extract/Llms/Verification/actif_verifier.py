import pandas as pd
from Schema.Relations_rules import load_relation_rules
from Schema.Table_schema import get_schema_for_table_type
from fuzzywuzzy import fuzz
import unicodedata
from colorama import Fore, Back, Style, init
from Extraction.Extractor import MarkdownTableExtractor
from typing import Any
init(autoreset=True)
from fastapi import FastAPI


class ActifVerifier:
    def __init__(self, df: pd.DataFrame):
        self.df = self.restructure_dataframe(df)
        self.schema = get_schema_for_table_type("actif")
        self.rules = load_relation_rules("actif")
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

    def get_value(self, label: str, column: str = "Net") -> float:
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

    def check_relations(self, column: str = "Net"):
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
        """Restructure le DataFrame pour avoir les bons en-têtes de colonnes"""
        print(f"\n{Back.CYAN}{Fore.BLACK} RESTRUCTURATION DU DATAFRAME {Style.RESET_ALL}")
        
        # Afficher les premières lignes pour debug
        print("Premières lignes avant restructuration:")
        print(df.head(10))
        
        # Trouver la première ligne de données réelles (probablement ligne 7)
        start_row = 3  # IMMOBILISATIONS EN NON VALEUR (A)
        
        # Créer le nouveau DataFrame
        new_df = df.iloc[start_row:].copy()
        
        # Mapping selon votre spécification:
        # 0=poste, 1=brut, 2=amortissement, 3=net(exercice), 4=net1(exercice precedent)
        if len(new_df.columns) == 5:
            new_df.columns = ["Poste", "Brut", "Amortissements et provisions", "Net", "Net 1"]
        else:
            # Si nombre de colonnes différent, adapter
            new_columns = ["Poste"]
            remaining_cols = len(new_df.columns) - 1
            
            if remaining_cols >= 1:
                new_columns.append("Brut")
            if remaining_cols >= 2:
                new_columns.append("Amortissements et provisions")
            if remaining_cols >= 3:
                new_columns.append("Net")
            if remaining_cols >= 4:
                new_columns.append("Net 1")
            
            # Ajouter des colonnes génériques si nécessaire
            for i in range(len(new_columns), len(new_df.columns)):
                new_columns.append(f"Col_{i}")
            
            new_df.columns = new_columns
        
        new_df = new_df.reset_index(drop=True)
        
        # Nettoyer les données avec la fonction _clean_number
        for col in ["Brut", "Amortissements et provisions", "Net", "Net 1"]:
            if col in new_df.columns:
                # Appliquer _clean_number à chaque valeur de la colonne
                new_df[col] = new_df[col].apply(self._clean_number)
        
        print(f"\n{Fore.GREEN}DataFrame restructuré:")
        print(f"Nouvelles colonnes: {list(new_df.columns)}")
        print("Premières lignes après restructuration:")
        print(new_df.head())
        
        return new_df

    def debug_dataframe(self):
        """Affiche des informations de debug sur le DataFrame"""
        print(f"\n{Back.YELLOW}{Fore.BLACK} DEBUG - DATAFRAME INFO {Style.RESET_ALL}")
        print(f"Shape: {self.df.shape}")
        print(f"Colonnes: {list(self.df.columns)}")
        print(f"\nPremières lignes:")
        print(self.df.head(3).to_string())
        print(f"\nTypes des colonnes:")
        for col in self.df.columns:
            print(f"  {col}: {self.df[col].dtype}")

    def validate(self):
        """Lance toutes les validations et génère le rapport"""
        self.errors = []
        self.validation_report = {
            "sum_verification": [],
            "business_relations": [],
            "extended_relations": []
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
                    grand_val = self.get_value(grand_title, "Brut")
                    sum_subs = sum(self.get_value(s, "Brut") for s in sub_titles)
                except ValueError as e:
                    self.errors.append(str(e))
                    continue

                diff = round(grand_val - sum_subs, 5)
                self.validation_report["sum_verification"].append({
                    "grand_title": grand_title,
                    "column": "Brut",
                    "grand_title_value": grand_val,
                    "sub_titles_sum": sum_subs,
                    "difference": diff,
                    "is_valid": abs(diff) < 1e-2
                })
        except Exception as e:
            self.errors.append(f"Erreur lors de la vérification des sommes : {e}")

        # 2. Relations Net = Brut - Amortissements
        try:
            for idx, row in self.df.iterrows():
                try:
                    # Utiliser _clean_number pour convertir les valeurs
                    brut = self._clean_number(row.get("Brut", 0))
                    amort = self._clean_number(row.get("Amortissements et provisions", 0))
                    net_reel = self._clean_number(row.get("Net", 0))
                    
                    net_calcule = brut - amort
                    diff_net = round(net_reel - net_calcule, 5)

                    # Trouver un nom de ligne pour l'affichage
                    titre = "Ligne inconnue"
                    for cell in row:
                        if isinstance(cell, str) and cell.strip() and not cell.replace(".", "").replace(",", "").replace(" ", "").isdigit():
                            titre = str(cell).strip()
                            break

                    # Ne pas ajouter les lignes avec des valeurs nulles
                    if brut != 0 or amort != 0 or net_reel != 0:
                        self.validation_report["business_relations"].append({
                            "relation": "Net = Brut - Amortissements",
                            "title": titre,
                            "relation_exists": True,
                            "type": "net_brut_amort",
                            "brut": brut,
                            "amort": amort,
                            "net": net_reel,
                            "expected_net": net_calcule,
                            "difference": diff_net,
                            "is_valid": abs(diff_net) < 1e-2
                        })
                except Exception as e:
                    continue  # Ignorer les lignes avec des erreurs de conversion
        except Exception as e:
            self.errors.append(f"Erreur lors de la vérification des relations métier : {e}")

        return self.errors if self.errors else ["Validation réussie : aucune erreur détectée"]

    def afficher_rapport(self, section: str = "all") -> dict:
        """Affiche le rapport de validation formaté"""
        report={}
        self._print_header("RAPPORT DE VALIDATION ACTIF")

        # Afficher les erreurs s'il y en a
        if self.errors:
            report["errors"]= self.errors
            if section == "errors":
            #self._print_section("ERREURS DÉTECTÉES")
            #for error in self.errors:
                #print(f"  {Fore.RED}✗ {error}")
                return report 

        # 1. Vérification des sous-totaux
        if section in ("all", "sum"):
            report["sum_verification"] = self.validation_report.get("sum_verification", [])
            if section == "sum":
                return {"sum_verification": report["sum_verification"]}
        '''self._print_section("1. Vérification des sous-totaux (sum_blocks)")
        if not self.validation_report["sum_verification"]:
            print("  Aucune vérification de sous-totaux effectuée")
        else:
            for check in self.validation_report["sum_verification"]:
                self._print_result(
                    f"{check['grand_title']} (Brut)",
                    f"somme = {check['sub_titles_sum']:,.2f}, valeur = {check['grand_title_value']:,.2f}, diff = {check['difference']:.5f}",
                    is_valid=check["is_valid"],
                    indent=2
                )'''

        # 2. Vérification Net = Brut - Amortissements
        if section in ("all", "business"):
            report["business_relations"] = self.validation_report.get("business_relations", [])
            if section == "business":
                return {"business_relations": report["business_relations"]}
        '''self._print_section("2. Vérification Net = Brut - Amortissements")
        if not self.validation_report["business_relations"]:
            print("  Aucune vérification de relation métier effectuée")
        else:
            for check in self.validation_report["business_relations"]:
                label = check["title"]
                self._print_result(
                    label,
                    f"Net = {check['net']:,.2f} | Attendu = {check['expected_net']:,.2f} | Diff = {check['difference']:.5f}",
                    is_valid=check["is_valid"],
                    indent=2
                )'''

        # Résumé
        if section in ("all", "summary"):
            total = len(report.get("sum_verification", [])) + len(report.get("business_relations", []))
            valid = sum(1 for c in report.get("sum_verification", []) if c.get("is_valid")) + \
                    sum(1 for c in report.get("business_relations", []) if c.get("is_valid"))
            report["summary"] = {"total": total, "valid": valid, "invalid": total - valid}
            if section == "summary":
                return {"summary": report["summary"]}
        '''total_checks = len(self.validation_report["sum_verification"]) + len(self.validation_report["business_relations"])
        valid_checks = sum(1 for check in self.validation_report["sum_verification"] if check["is_valid"]) + \
                      sum(1 for check in self.validation_report["business_relations"] if check["is_valid"])
        
        self._print_section("RÉSUMÉ")
        print(f"  Total des vérifications : {total_checks}")
        print(f"  {Fore.GREEN}Vérifications réussies : {valid_checks}")
        print(f"  {Fore.RED}Vérifications échouées : {total_checks - valid_checks}")'''
        
        return report 

    def afficher_validation_bloc(self, titre_bloc, sous_lignes):
        """Affiche la validation d'un bloc spécifique"""
        print(f"\n{Back.CYAN}{Fore.BLACK} VALIDATION BLOC: {titre_bloc.upper()} {Style.RESET_ALL}")
        print("  Colonne: Brut")

        try:
            valeur_bloc = self.get_value(titre_bloc, column="Brut")
        except ValueError as e:
            print(f"  {Fore.RED}[ERREUR] {e}")
            return

        somme_sous_titres = 0
        lignes_utilisées = []

        for sous_titre in sous_lignes:
            try:
                val = self.get_value(sous_titre, column="Brut")
                somme_sous_titres += val
                lignes_utilisées.append((sous_titre, val))
                print(f"    {sous_titre}: {val:,.2f}")
            except ValueError as e:
                print(f"    {Fore.RED}[ERREUR] {sous_titre}: {e}")

        diff = round(valeur_bloc - somme_sous_titres, 5)
        is_valid = abs(diff) < 1e-2

        print(f"\n  Valeur du titre principal: {valeur_bloc:,.2f}")
        print(f"  Somme des sous-titres: {somme_sous_titres:,.2f}")
        status_color = Fore.GREEN if is_valid else Fore.RED
        status_text = "✓ OK" if is_valid else "✗ KO"
        print(f"  Différence: {diff:.5f} {status_color}{status_text}")

        # Vérification des relations métier
        print(f"\n{Back.MAGENTA}{Fore.WHITE} VÉRIFICATION DES RELATIONS MÉTIER {Style.RESET_ALL}")
        print("◈ Valeur Net = Valeur Brut - Amortissements et Provisions")

        for label, _ in lignes_utilisées:
            try:
                brut = self.get_value(label, column="Brut")
                amort = self.get_value(label, column="Amortissements et provisions")
                net = self.get_value(label, column="Net")
                net_calc = brut - amort
                diff_net = round(net - net_calc, 5)
                is_valid_net = abs(diff_net) < 1e-2

                print(f"\n  Ligne: {label}")
                print(f"    Brut: {brut:,.2f}")
                print(f"    Amortissements: {amort:,.2f}")
                print(f"    Net (réel): {net:,.2f}")
                print(f"    Net (calculé): {net_calc:,.2f}")
                status_color = Fore.GREEN if is_valid_net else Fore.RED
                status_text = "✓ OK" if is_valid_net else "✗ KO"
                print(f"    Différence: {diff_net:.5f} {status_color}{status_text}")

            except ValueError as e:
                print(f"  {Fore.RED}[ERREUR] {label}: {e}")


if __name__ == "__main__":
    file_path = "C:\\Users\\Dell\\Pictures\\Atlanta.pdf"
    pages = "2"
    extractor = MarkdownTableExtractor(file_path=file_path, pages_str=pages)
    data = extractor.extract_tables_frame()

    df = data[0]
    
    verifier = ActifVerifier(df)  # La restructuration se fait automatiquement dans __init__
    
    # Optionnel: voir le DataFrame restructuré
    verifier.debug_dataframe()
    
    resultats = verifier.validate()

    if verifier.errors:
        print(Fore.RED + "\n✗ ERREURS DÉTECTÉES :")
        for err in verifier.errors:
            print(Fore.RED + " - " + err)
    else:
        verifier.afficher_rapport()


        