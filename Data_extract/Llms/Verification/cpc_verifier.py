import pandas as pd
from Schema.Relations_rules import load_relation_rules
from Schema.Table_schema import get_schema_for_table_type
from fuzzywuzzy import fuzz
import unicodedata
from colorama import Fore, Back, Style, init
from Extraction.Extractor import MarkdownTableExtractor
from typing import Any
init(autoreset=True)

class CPCVerifier:
    def __init__(self, df: pd.DataFrame):
        self.df = self.restructure_dataframe(df)
        self.schema = get_schema_for_table_type("cpc")
        self.rules = load_relation_rules("cpc")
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

    def get_value(self, label: str, column: str = "Propre à la période") -> float:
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

    def check_relations(self, column: str = "Propre à la période"):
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
        """Restructure le DataFrame CPC pour avoir les bons en-têtes de colonnes avec translation"""
        print(f"\n{Back.CYAN}{Fore.BLACK} RESTRUCTURATION DU DATAFRAME CPC {Style.RESET_ALL}")
    
        # Afficher les premières lignes pour debug
        print("Premières lignes avant restructuration:")
        print(df.head(10))
    
        # Trouver la première ligne de données réelles
        start_row = 3  # À ajuster selon votre structure CPC
    
        # Créer le nouveau DataFrame
        new_df = df.iloc[start_row:].copy()
    
        # Mapping selon votre spécification CPC avec translation:
        # 0=nombre, 1=nature, 2=propre_periode, 3=periodes_precedentes, 4=totaux_exercice, 5=totaux_exercice_precedent
        expected_columns = [
            "Nombre",
            "Nature", 
            "Propre à la période",
            "Concernant les périodes précédentes", 
            "TOTAUX DE L'EXERCICE",
            "TOTAUX DE L'EXERCICE PRÉCÉDENT"
        ]
    
        if len(new_df.columns) == 6:
            new_df.columns = expected_columns
        elif len(new_df.columns) == 5:
            # Si pas de colonne "Nombre", on commence par "Nature"
            new_df.columns = expected_columns[1:]
        else:
            # Si nombre de colonnes différent, adapter dynamiquement
            new_columns = []
        
            # Assigner les colonnes selon l'ordre attendu
            for i in range(len(new_df.columns)):
                if i < len(expected_columns):
                    new_columns.append(expected_columns[i])
                else:
                    new_columns.append(f"Col_{i}")
        
            new_df.columns = new_columns
    
        new_df = new_df.reset_index(drop=True)
    
        # Nettoyer les données numériques avec la fonction _clean_number
        numeric_columns = [
            "Propre à la période",
            "Concernant les périodes précédentes", 
            "TOTAUX DE L'EXERCICE",
            "TOTAUX DE L'EXERCICE PRÉCÉDENT"
        ]
    
        for col in numeric_columns:
            if col in new_df.columns:
                # Appliquer _clean_number à chaque valeur de la colonne
                new_df[col] = new_df[col].apply(self._clean_number)
    
        print(f"\n{Fore.GREEN}DataFrame CPC restructuré:")
        print(f"Nouvelles colonnes: {list(new_df.columns)}")
        print("Premières lignes après restructuration:")
        print(new_df.head())
    
        return new_df

    def debug_dataframe(self):
        """Affiche des informations de debug sur le DataFrame"""
        print(f"\n{Back.YELLOW}{Fore.BLACK} DEBUG - DATAFRAME CPC INFO {Style.RESET_ALL}")
        print(f"Shape: {self.df.shape}")
        print(f"Colonnes: {list(self.df.columns)}")
        print(f"\nPremières lignes:")
        print(self.df.head(3).to_string())
        print(f"\nTypes des colonnes:")
        for col in self.df.columns:
            print(f"  {col}: {self.df[col].dtypes}")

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

        # 1. Vérification des relations de somme (adaptées aux règles CPC)
        try:
            for rule in self.rules.get("relations", []):
                grand_title = rule.get("name", rule.get("total", ""))
                sub_titles = rule.get("components", [])
                formula = rule.get("formula", "")

                # Ignorer les règles sans composants (comme IMPOTS SUR LES RESULTATS)
                if not sub_titles:
                    continue

                try:
                    grand_val = self.get_value(grand_title, "Propre à la période 1")
                    
                    # Traitement spécial pour les formules de soustraction
                    if "RESULTAT" in grand_title.upper() and len(sub_titles) >= 2:
                        # Pour les résultats, c'est généralement une soustraction
                        if "EXPLOITATION" in grand_title.upper():
                            # RÉSULTAT D'EXPLOITATION = PRODUITS - CHARGES
                            val1 = self.get_value(sub_titles[0], "Propre à la période")  # PRODUITS
                            val2 = self.get_value(sub_titles[1], "Propre à la période")  # CHARGES
                            calculated_val = val1 - val2
                        elif "FINANCIER" in grand_title.upper():
                            # RÉSULTAT FINANCIER = PRODUITS FINANCIERS - CHARGES FINANCIÈRES
                            val1 = self.get_value(sub_titles[0], "Propre à la période")
                            val2 = self.get_value(sub_titles[1], "Propre à la période")
                            calculated_val = val1 - val2
                        elif "NON COURANT" in grand_title.upper():
                            # RÉSULTAT NON COURANT = PRODUITS NON COURANTS - CHARGES NON COURANTES
                            val1 = self.get_value(sub_titles[0], "Propre à la période")
                            val2 = self.get_value(sub_titles[1], "Propre à la période")
                            calculated_val = val1 - val2
                        elif "COURANT" in grand_title.upper() and "NON" not in grand_title.upper():
                            # RÉSULTAT COURANT = RÉSULTAT D'EXPLOITATION + RÉSULTAT FINANCIER
                            val1 = self.get_value(sub_titles[0], "Propre à la période")
                            val2 = self.get_value(sub_titles[1], "Propre à la période")
                            calculated_val = val1 + val2
                        elif "AVANT IMPOTS" in grand_title.upper():
                            # RÉSULTAT AVANT IMPÔTS = RÉSULTAT COURANT + RÉSULTAT NON COURANT
                            val1 = self.get_value(sub_titles[0], "Propre à la période")
                            val2 = self.get_value(sub_titles[1], "Propre à la période")
                            calculated_val = val1 + val2
                        elif "NET" in grand_title.upper():
                            # RÉSULTAT NET = RÉSULTAT AVANT IMPÔTS - IMPÔTS
                            val1 = self.get_value(sub_titles[0], "Propre à la période")
                            val2 = self.get_value(sub_titles[1], "Propre à la période") if len(sub_titles) > 1 else 0
                            calculated_val = val1 - val2
                        else:
                            # Par défaut, somme
                            calculated_val = sum(self.get_value(s, "Propre à la période") for s in sub_titles)
                    else:
                        # Pour les autres cas, somme simple
                        calculated_val = sum(self.get_value(s, "Propre à la période") for s in sub_titles)
                        
                except ValueError as e:
                    self.errors.append(str(e))
                    continue

                diff = round(grand_val - calculated_val, 5)
                self.validation_report["sum_verification"].append({
                    "grand_title": grand_title,
                    "column": "Propre à la période",
                    "grand_title_value": grand_val,
                    "calculated_value": calculated_val,
                    "difference": diff,
                    "is_valid": abs(diff) < 1e-2,
                    "formula": formula
                })
        except Exception as e:
            self.errors.append(f"Erreur lors de la vérification des sommes CPC : {e}")

        # 2. Vérifications spécifiques au CPC (cohérence entre exercice actuel et précédent si disponible)
        try:
            if "Concernant les périodes précédentes 2" in self.df.columns:
                for idx, row in self.df.iterrows():
                    try:
                        exercice_actuel = self._clean_number(row.get("Propre à la période", 0))
                        exercice_precedent = self._clean_number(row.get("Concernant les périodes précédentes 2", 0))
                        
                        # Trouver un nom de ligne pour l'affichage
                        titre = "Ligne inconnue"
                        for cell in row:
                            if isinstance(cell, str) and cell.strip() and not cell.replace(".", "").replace(",", "").replace(" ", "").isdigit():
                                titre = str(cell).strip()
                                break

                        # Ne pas ajouter les lignes avec des valeurs nulles
                        if exercice_actuel != 0 or exercice_precedent != 0:
                            # Calculer la variation
                            variation = exercice_actuel - exercice_precedent
                            variation_pct = (variation / exercice_precedent * 100) if exercice_precedent != 0 else 0

                            self.validation_report["business_relations"].append({
                                "relation": "Évolution entre exercices",
                                "title": titre,
                                "relation_exists": True,
                                "type": "evolution_exercices",
                                "exercice_actuel": exercice_actuel,
                                "exercice_precedent": exercice_precedent,
                                "variation": variation,
                                "variation_pct": variation_pct,
                                "is_valid": True  # Toujours valide pour l'évolution
                            })
                    except Exception as e:
                        continue  # Ignorer les lignes avec des erreurs de conversion
        except Exception as e:
            self.errors.append(f"Erreur lors de la vérification des relations CPC : {e}")

        return self.errors if self.errors else ["Validation réussie : aucune erreur détectée"]

    def afficher_rapport(self):
        """Affiche le rapport de validation formaté pour CPC"""
        self._print_header("RAPPORT DE VALIDATION CPC")

        # Afficher les erreurs s'il y en a
        if self.errors:
            self._print_section("ERREURS DÉTECTÉES")
            for error in self.errors:
                print(f"  {Fore.RED}✗ {error}")
            return

        # 1. Vérification des relations comptables CPC
        self._print_section("1. Vérification des relations comptables CPC")
        if not self.validation_report["sum_verification"]:
            print("  Aucune vérification de relations comptables effectuée")
        else:
            for check in self.validation_report["sum_verification"]:
                formula_info = f" [{check.get('formula', 'N/A')}]" if check.get('formula') else ""
                self._print_result(
                    f"{check['grand_title']}{formula_info}",
                    f"calculé = {check['calculated_value']:,.2f}, valeur = {check['grand_title_value']:,.2f}, diff = {check['difference']:.5f}",
                    is_valid=check["is_valid"],
                    indent=2
                )

        # 2. Évolution entre exercices
        self._print_section("2. Évolution entre exercices")
        if not self.validation_report["business_relations"]:
            print("  Aucune comparaison entre exercices disponible")
        else:
            for check in self.validation_report["business_relations"]:
                label = check["title"]
                variation_info = f"Variation: {check['variation']:,.2f} ({check['variation_pct']:.1f}%)"
                self._print_result(
                    label,
                    f"Actuel = {check['exercice_actuel']:,.2f} | Précédent = {check['exercice_precedent']:,.2f} | {variation_info}",
                    is_valid=check["is_valid"],
                    indent=2
                )

        # Résumé
        total_checks = len(self.validation_report["sum_verification"]) + len(self.validation_report["business_relations"])
        valid_checks = sum(1 for check in self.validation_report["sum_verification"] if check["is_valid"]) + \
                      sum(1 for check in self.validation_report["business_relations"] if check["is_valid"])
        
        self._print_section("RÉSUMÉ")
        print(f"  Total des vérifications : {total_checks}")
        print(f"  {Fore.GREEN}Vérifications réussies : {valid_checks}")
        print(f"  {Fore.RED}Vérifications échouées : {total_checks - valid_checks}")

    def afficher_validation_bloc(self, titre_bloc, sous_lignes):
        """Affiche la validation d'un bloc spécifique pour CPC"""
        print(f"\n{Back.CYAN}{Fore.BLACK} VALIDATION BLOC CPC: {titre_bloc.upper()} {Style.RESET_ALL}")
        print("  Colonne: Propres à la période 1")

        try:
            valeur_bloc = self.get_value(titre_bloc, column="Propre à la période")
        except ValueError as e:
            print(f"  {Fore.RED}[ERREUR] {e}")
            return

        somme_sous_titres = 0
        lignes_utilisées = []

        for sous_titre in sous_lignes:
            try:
                val = self.get_value(sous_titre, column="Propre à la période")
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


if __name__ == "__main__":
    # Exemple d'utilisation
    file_path = "C:\\Users\\Dell\\Pictures\\Addoha_RFS_juin_24_0.pdf"  # À adapter
    pages = "9"  # À adapter selon les pages du CPC
    extractor = MarkdownTableExtractor(file_path=file_path, pages_str=pages)
    data = extractor.extract_tables_frame()

    df = data[0]
    
    verifier = CPCVerifier(df)  # La restructuration se fait automatiquement dans __init__
    
    # Optionnel: voir le DataFrame restructuré
    verifier.debug_dataframe()
    
    resultats = verifier.validate()

    if verifier.errors:
        print(Fore.RED + "\n✗ ERREURS DÉTECTÉES :")
        for err in verifier.errors:
            print(Fore.RED + " - " + err)
    else:
        verifier.afficher_rapport()