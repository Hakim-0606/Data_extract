import pandas as pd
from typing import Dict, List, Any, Optional, Union
import logging
from Verification.verifier_base import BaseVerifier
from Schema.Relations_rules import load_relation_rules, format_rules_as_text

logger = logging.getLogger(__name__)

class ECGVerifier(BaseVerifier):
    """
    Vérificateur spécifique pour les tableaux d'État des Changements des Capitaux Propres (ECG).
    Implémente les règles métier spécifiques aux états de variation des capitaux propres.
    """
    
    def __init__(self, llm_tool):
        """
        Initialise le vérificateur d'ECG.
        
        Args:
            llm_tool: Outil LLM pour les vérifications avancées
        """
        super().__init__(llm_tool)
        self.table_type = "ecg"
        
        # Charger les règles spécifiques à l'ECG
        try:
            self.default_rules = load_relation_rules("ecg")
        except FileNotFoundError as e:
            logger.warning(f"Impossible de charger les règles par défaut: {str(e)}")
            self.default_rules = {"rules": []}
    
    def verify(self, data: pd.DataFrame, rules: Optional[Dict[str, Any]] = None) -> Dict[str, Any]:
        """
        Vérifie les données d'un tableau d'ECG en appliquant les règles métier.
        
        Args:
            data: DataFrame contenant les données du tableau
            rules: Règles métier personnalisées à appliquer (facultatif, utilise les règles par défaut si None)
            
        Returns:
            Résultats de la vérification (erreurs, avertissements, etc.)
        """
        # Utiliser les règles par défaut si aucune règle n'est fournie
        if rules is None:
            rules = self.default_rules
            
        # Appeler la méthode de vérification de la classe parente
        return super().verify(data, rules) 

    def _verify_type_specific(self, data: pd.DataFrame, rules: Dict[str, Any]) -> Dict[str, Any]:
        """
        Effectue des vérifications spécifiques au tableau d'ECG.
        
        Args:
            data: DataFrame contenant les données du tableau d'ECG
            rules: Règles métier à appliquer
            
        Returns:
            Résultats des vérifications spécifiques
        """
        results = {
            "errors": [],
            "warnings": []
        }
        
        # 1. Vérification de la cohérence des variations des capitaux propres
        variation_results = self._check_capital_variations(data)
        results["errors"].extend(variation_results.get("errors", []))
        results["warnings"].extend(variation_results.get("warnings", []))
        
        # 2. Vérification de l'équilibre entre soldes d'ouverture, variations et soldes de clôture
        balance_results = self._check_opening_closing_balance(data)
        results["errors"].extend(balance_results.get("errors", []))
        results["warnings"].extend(balance_results.get("warnings", []))
        
        # 3. Vérification des totaux (somme des composantes individuelles)
        totals_results = self._check_totals(data)
        results["errors"].extend(totals_results.get("errors", []))
        results["warnings"].extend(totals_results.get("warnings", []))
        
        # 4. Vérification des règles de relation spécifiques à l'ECG
        relation_results = self._check_ecg_relations(data, rules)
        results["errors"].extend(relation_results.get("errors", []))
        results["warnings"].extend(relation_results.get("warnings", []))
        
        return results
    
    def _check_capital_variations(self, data: pd.DataFrame) -> Dict[str, Any]:
        """
        Vérifie la cohérence des variations des différentes composantes des capitaux propres.
        
        Args:
            data: DataFrame à vérifier
            
        Returns:
            Résultats de la vérification des variations
        """
        results = {
            "errors": [],
            "warnings": []
        }
        
        # Identifier les colonnes pertinentes
        columns_info = self._identify_ecg_columns(data)
        
        # Si on ne peut pas identifier les colonnes nécessaires, renvoyer un avertissement
        if not columns_info.get("opening") or not columns_info.get("closing"):
            missing_cols = []
            if not columns_info.get("opening"):
                missing_cols.append("Solde d'ouverture")
            if not columns_info.get("closing"):
                missing_cols.append("Solde de clôture")
            
            results["warnings"].append({
                "type": "missing_columns",
                "message": "Colonnes essentielles manquantes pour la vérification des variations",
                "details": {
                    "missing_columns": missing_cols
                }
            })
            return results
        
        # Vérifier si la somme des variations correspond à la différence entre solde de clôture et solde d'ouverture
        opening_col = columns_info["opening"]
        closing_col = columns_info["closing"]
        
        # Identifier les colonnes de variation
        variation_cols = []
        for col in data.columns:
            # Exclure les colonnes d'ouverture et de clôture
            if col != opening_col and col != closing_col:
                # Vérifier si la colonne contient principalement des valeurs numériques
                try:
                    numeric_ratio = pd.to_numeric(data[col], errors='coerce').notna().mean()
                    if numeric_ratio > 0.5:  # Si plus de 50% des valeurs sont numériques
                        variation_cols.append(col)
                except:
                    pass
        
        # Pour chaque ligne du tableau
        for idx, row in data.iterrows():
            try:
                # Ignorer les lignes avec des valeurs manquantes dans les soldes d'ouverture/clôture
                if pd.isna(row[opening_col]) or pd.isna(row[closing_col]):
                    continue
                
                # Convertir en valeurs numériques
                opening_value = pd.to_numeric(row[opening_col], errors='coerce')
                closing_value = pd.to_numeric(row[closing_col], errors='coerce')
                
                # Calculer la somme des variations
                variations_sum = 0
                for col in variation_cols:
                    if not pd.isna(row[col]):
                        variations_sum += pd.to_numeric(row[col], errors='coerce')
                
                # Calculer la variation attendue
                expected_variation = closing_value - opening_value
                
                # Tolérance pour les erreurs d'arrondi
                tolerance = 0.01
                
                # Vérifier si la somme des variations correspond à la différence attendue
                if abs(variations_sum - expected_variation) > tolerance:
                    # Obtenir le nom de la ligne si disponible
                    row_name = data.iloc[idx, 0] if len(data.columns) > 0 else f"Ligne {idx}"
                    
                    results["errors"].append({
                        "type": "variation_mismatch",
                        "message": f"Incohérence dans les variations pour '{row_name}'",
                        "details": {
                            "row_index": idx,
                            "row_name": row_name,
                            "opening_value": float(opening_value),
                            "closing_value": float(closing_value),
                            "expected_variation": float(expected_variation),
                            "calculated_variation": float(variations_sum),
                            "difference": float(variations_sum - expected_variation)
                        }
                    })
            
            except Exception as e:
                results["warnings"].append({
                    "type": "calculation_error",
                    "message": f"Erreur lors du calcul des variations à la ligne {idx}",
                    "details": {
                        "row_index": idx,
                        "error": str(e)
                    }
                })
        
        return results
    
    def _check_opening_closing_balance(self, data: pd.DataFrame) -> Dict[str, Any]:
        """
        Vérifie l'équilibre entre les soldes d'ouverture, les variations et les soldes de clôture.
        
        Args:
            data: DataFrame à vérifier
            
        Returns:
            Résultats de la vérification d'équilibre
        """
        results = {
            "errors": [],
            "warnings": []
        }
        
        # Identifier les colonnes pertinentes
        columns_info = self._identify_ecg_columns(data)
        
        # Vérifier si on a identifié les colonnes de total
        if not columns_info.get("total_row"):
            results["warnings"].append({
                "type": "missing_total_row",
                "message": "Ligne de total non identifiée pour la vérification d'équilibre",
                "details": {}
            })
            return results
        
        # Obtenir l'index de la ligne de total
        total_row = columns_info["total_row"]
        
        # Identifier les colonnes d'ouverture et de clôture
        opening_col = columns_info.get("opening")
        closing_col = columns_info.get("closing")
        
        if not opening_col or not closing_col:
            results["warnings"].append({
                "type": "missing_columns",
                "message": "Colonnes de solde d'ouverture ou de clôture non identifiées",
                "details": {}
            })
            return results
        
        try:
            # Extraire les valeurs totales
            total_opening = pd.to_numeric(data.loc[total_row, opening_col], errors='coerce')
            total_closing = pd.to_numeric(data.loc[total_row, closing_col], errors='coerce')
            
            # Calculer la somme des valeurs individuelles (hors ligne de total)
            individual_opening_sum = pd.to_numeric(data[opening_col], errors='coerce').sum() - total_opening
            individual_closing_sum = pd.to_numeric(data[closing_col], errors='coerce').sum() - total_closing
            
            # Tolérance pour les erreurs d'arrondi
            tolerance = 0.01
            
            # Vérifier si la somme des composantes individuelles correspond au total
            if abs(individual_opening_sum - total_opening) > tolerance:
                results["errors"].append({
                    "type": "opening_balance_mismatch",
                    "message": "La somme des soldes d'ouverture ne correspond pas au total",
                    "details": {
                        "calculated_sum": float(individual_opening_sum),
                        "indicated_total": float(total_opening),
                        "difference": float(individual_opening_sum - total_opening)
                    }
                })
            
            if abs(individual_closing_sum - total_closing) > tolerance:
                results["errors"].append({
                    "type": "closing_balance_mismatch",
                    "message": "La somme des soldes de clôture ne correspond pas au total",
                    "details": {
                        "calculated_sum": float(individual_closing_sum),
                        "indicated_total": float(total_closing),
                        "difference": float(individual_closing_sum - total_closing)
                    }
                })
        
        except Exception as e:
            results["warnings"].append({
                "type": "balance_calculation_error",
                "message": f"Erreur lors de la vérification de l'équilibre des soldes: {str(e)}",
                "details": {}
            })
        
        return results
    
    def _check_totals(self, data: pd.DataFrame) -> Dict[str, Any]:
        """
        Vérifie la cohérence des totaux dans chaque colonne.
        
        Args:
            data: DataFrame à vérifier
            
        Returns:
            Résultats de la vérification des totaux
        """
        results = {
            "errors": [],
            "warnings": []
        }
        
        # Identifier les colonnes pertinentes
        columns_info = self._identify_ecg_columns(data)
        total_row = columns_info.get("total_row")
        
        if not total_row:
            results["warnings"].append({
                "type": "missing_total_row",
                "message": "Ligne de total non identifiée pour la vérification des totaux",
                "details": {}
            })
            return results
        
        # Pour chaque colonne numérique
        for col in data.columns:
            try:
                # Vérifier si la colonne contient des valeurs principalement numériques
                numeric_values = pd.to_numeric(data[col], errors='coerce')
                if numeric_values.notna().mean() < 0.5:  # Si moins de 50% sont numériques
                    continue
                
                # Extraire la valeur du total
                total_value = numeric_values.iloc[total_row]
                
                # Calculer la somme des valeurs individuelles (hors ligne de total)
                mask = pd.Series([True] * len(data), index=data.index)
                mask.iloc[total_row] = False
                individual_sum = numeric_values[mask].sum()
                
                # Tolérance pour les erreurs d'arrondi
                tolerance = 0.01
                
                # Vérifier si la somme correspond au total
                if abs(individual_sum - total_value) > tolerance:
                    results["errors"].append({
                        "type": "column_total_mismatch",
                        "message": f"La somme des valeurs dans la colonne '{col}' ne correspond pas au total",
                        "details": {
                            "column": col,
                            "calculated_sum": float(individual_sum),
                            "indicated_total": float(total_value),
                            "difference": float(individual_sum - total_value)
                        }
                    })
            
            except Exception as e:
                # Ignorer les colonnes non numériques
                pass
        
        return results
    
    def _check_ecg_relations(self, data: pd.DataFrame, rules: Dict[str, Any]) -> Dict[str, Any]:
        """
        Vérifie les relations spécifiques entre les éléments de l'ECG.
        
        Args:
            data: DataFrame à vérifier
            rules: Règles métier à appliquer
            
        Returns:
            Résultats de la vérification des relations
        """
        results = {
            "errors": [],
            "warnings": []
        }
        
        # Appliquer les règles métier spécifiques à l'ECG
        ecg_rules = rules.get("rules", [])
        
        for rule in ecg_rules:
            rule_type = rule.get("type")
            expression = rule.get("expression")
            description = rule.get("description", "")
            
            if rule_type == "relation":
                # Évaluer l'expression de relation dans le contexte du DataFrame
                try:
                    is_valid = eval(expression, {"data": data, "pd": pd})
                    
                    if not is_valid:
                        results["errors"].append({
                            "type": "relation_rule_violation",
                            "message": f"Violation de la règle: {description}",
                            "details": {
                                "rule_expression": expression
                            }
                        })
                except Exception as e:
                    results["warnings"].append({
                        "type": "rule_evaluation_error",
                        "message": f"Erreur lors de l'évaluation de la règle: {description}",
                        "details": {
                            "rule_expression": expression,
                            "error": str(e)
                        }
                    })
        
        # Vérifier la cohérence entre les composantes des capitaux propres
        # Par exemple, vérifier que le capital social n'a pas de variations négatives sans justification
        components_results = self._check_components_consistency(data)
        results["errors"].extend(components_results.get("errors", []))
        results["warnings"].extend(components_results.get("warnings", []))
        
        return results
    
    def _check_components_consistency(self, data: pd.DataFrame) -> Dict[str, Any]:
        """
        Vérifie la cohérence des différentes composantes des capitaux propres.
        
        Args:
            data: DataFrame à vérifier
            
        Returns:
            Résultats de la vérification des composantes
        """
        results = {
            "errors": [],
            "warnings": []
        }
        
        # Identifier les lignes correspondant aux différentes composantes
        capital_social_idx = self._find_row_with_text(data, ["capital social", "capital"])
        reserves_idx = self._find_row_with_text(data, ["réserves", "reserves"])
        resultats_idx = self._find_row_with_text(data, ["résultats", "resultats", "bénéfices", "résultat reporté"])
        
        # Identifier les colonnes de variation
        columns_info = self._identify_ecg_columns(data)
        opening_col = columns_info.get("opening")
        closing_col = columns_info.get("closing")
        
        # Identifier les colonnes de variation (toutes les colonnes sauf ouverture et clôture)
        variation_cols = [col for col in data.columns if col != opening_col and col != closing_col]
        
        # Vérifier les variations du capital social
        if capital_social_idx is not None:
            for col in variation_cols:
                try:
                    # Ignorer les colonnes non numériques
                    if not pd.api.types.is_numeric_dtype(data[col]):
                        continue
                    
                    variation = pd.to_numeric(data.loc[capital_social_idx, col], errors='coerce')
                    
                    # Le capital social ne devrait pas avoir de diminution sans justification spécifique
                    if variation is not None and variation < 0:
                        results["warnings"].append({
                            "type": "negative_capital_variation",
                            "message": "Variation négative du capital social détectée",
                            "details": {
                                "column": col,
                                "variation": float(variation)
                            }
                        })
                except:
                    pass
        
        # Vérifier la cohérence entre résultat et variation des réserves
        if resultats_idx is not None and reserves_idx is not None:
            # Chercher la colonne de résultat net
            resultat_net_col = self._find_column_with_text(data, ["résultat net", "resultat net", "bénéfice net"])
            
            if resultat_net_col:
                try:
                    resultat_value = pd.to_numeric(data.loc[resultats_idx, resultat_net_col], errors='coerce')
                    
                    # Vérifier si une partie du résultat est affectée aux réserves
                    for col in variation_cols:
                        reserves_variation = pd.to_numeric(data.loc[reserves_idx, col], errors='coerce')
                        
                        # Si variation positive des réserves et résultat positif, cohérent
                        # Si variation négative des réserves et résultat négatif, peut indiquer un problème
                        if reserves_variation is not None and reserves_variation < 0 and resultat_value > 0:
                            results["warnings"].append({
                                "type": "inconsistent_reserves_variation",
                                "message": "Variation négative des réserves malgré un résultat positif",
                                "details": {
                                    "reserves_variation_column": col,
                                    "reserves_variation": float(reserves_variation),
                                    "resultat_net": float(resultat_value)
                                }
                            })
                except:
                    pass
        
        return results
    
    def _identify_ecg_columns(self, data: pd.DataFrame) -> Dict[str, Any]:
        """
        Identifie les colonnes et lignes pertinentes dans le tableau d'ECG.
        
        Args:
            data: DataFrame à analyser
            
        Returns:
            Dictionnaire des informations de colonnes et lignes identifiées
        """
        info = {
            "opening": None,
            "closing": None,
            "total_row": None
        }
        
        # Rechercher les colonnes de solde d'ouverture et de clôture
        for col in data.columns:
            col_lower = str(col).lower()
            
            if any(term in col_lower for term in ["solde d'ouverture", "solde initial", "ouverture", "début", "debut"]):
                info["opening"] = col
            
            elif any(term in col_lower for term in ["solde de clôture", "solde final", "clôture", "cloture", "fin"]):
                info["closing"] = col
        
        # Si on n'a pas pu identifier les colonnes par leur nom, essayer par leur position
        # (généralement, la première colonne numérique est l'ouverture, la dernière est la clôture)
        if info["opening"] is None or info["closing"] is None:
            numeric_cols = []
            
            for col in data.columns:
                try:
                    numeric_ratio = pd.to_numeric(data[col], errors='coerce').notna().mean()
                    if numeric_ratio > 0.5:  # Si plus de 50% des valeurs sont numériques
                        numeric_cols.append(col)
                except:
                    pass
            
            if len(numeric_cols) >= 2:
                if info["opening"] is None:
                    info["opening"] = numeric_cols[0]
                if info["closing"] is None:
                    info["closing"] = numeric_cols[-1]
        
        # Rechercher la ligne de total
        for idx, row in data.iterrows():
            # Vérifier chaque valeur de la ligne
            for val in row:
                val_str = str(val).lower()
                # Chercher des termes liés aux totaux
                if any(term in val_str for term in ["total des capitaux propres", "capitaux propres total", "total"]):
                    info["total_row"] = idx
                    break
            
            if info["total_row"] is not None:
                break
        
        # Si on n'a pas trouvé de ligne de total, prendre la dernière ligne
        if info["total_row"] is None and len(data) > 0:
            # Vérifier si la dernière ligne contient principalement des valeurs numériques
            last_row_idx = len(data) - 1
            try:
                numeric_count = 0
                for col in data.columns:
                    if not pd.isna(pd.to_numeric(data.iloc[last_row_idx][col], errors='coerce')):
                        numeric_count += 1
                
                # Si plus de la moitié des colonnes ont des valeurs numériques, c'est probablement un total
                if numeric_count > len(data.columns) / 2:
                    info["total_row"] = last_row_idx
            except:
                pass
        
        return info
    
    def _find_row_with_text(self, data: pd.DataFrame, text_list: List[str]) -> Optional[int]:
        """
        Trouve l'index de la première ligne contenant l'un des textes spécifiés.
        
        Args:
            data: DataFrame à analyser
            text_list: Liste des textes à rechercher
            
        Returns:
            Index de la ligne trouvée ou None si aucune ligne ne correspond
        """
        for idx, row in data.iterrows():
            # Vérifier chaque valeur de la ligne
            for val in row:
                val_str = str(val).lower()
                # Vérifier si l'un des textes est présent
                if any(text in val_str for text in text_list):
                    return idx
        
        return None
    
    def _find_column_with_text(self, data: pd.DataFrame, text_list: List[str]) -> Optional[str]:
        """
        Trouve le nom de la première colonne contenant l'un des textes spécifiés.
        
        Args:
            data: DataFrame à analyser
            text_list: Liste des textes à rechercher
            
        Returns:
            Nom de la colonne trouvée ou None si aucune colonne ne correspond
        """
        # Vérifier d'abord les noms de colonnes
        for col in data.columns:
            col_str = str(col).lower()
            if any(text in col_str for text in text_list):
                return col
        
        # Si pas trouvé dans les noms de colonnes, chercher dans les valeurs
        for col in data.columns:
            for val in data[col]:
                val_str = str(val).lower()
                if any(text in val_str for text in text_list):
                    return col
        
        return None
    
    def _get_llm_prompt_template(self) -> str:
        """
        Retourne le template de prompt spécifique pour les tableaux d'ECG.
        
        Returns:
            Template de prompt
        """
        return """
        Tu es un expert-comptable spécialisé dans l'analyse des états de variation des capitaux propres (ECG).
        
        Voici les données du tableau d'ECG à analyser:
        {table_data}\n\n
        
        Voici les règles métier à appliquer pour la vérification:
        {rules}\n\n
        
        En tant qu'expert, vérifie si les données respectent les règles suivantes:
        1. Pour chaque ligne, le solde de clôture doit être égal au solde d'ouverture plus la somme des variations
        2. Le total des capitaux propres doit correspondre à la somme des différentes composantes (capital, réserves, etc.)
        3. Les variations du capital social doivent être cohérentes avec les opérations de l'entreprise
        4. Les affectations de résultat doivent être cohérentes avec le résultat de l'exercice précédent
        5. Les totaux en colonne doivent correspondre à la somme des éléments de leur colonne
        
        Vérifie également la cohérence entre les différentes composantes des capitaux propres.
        Identifie toute anomalie ou incohérence dans les données selon ton expertise comptable.
        
        Fournis une liste d'erreurs si des incohérences sont détectées.
        Fournis également des avertissements pour les cas limites qui méritent attention.
        """