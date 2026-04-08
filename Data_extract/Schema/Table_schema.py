'''Ce fichier est complémentaire aux règles métier. Il sert à :

Définir la structure attendue (titres, colonnes, clés) de chaque type de tableau (Actif, Passif, CPC, ECG).

Permettre au système de valider ou parser les tableaux extraits avant d’appliquer les règles.

T’aider à faire du debug ou des vérifications de format.

Et même guider le prompt des LLM !'''
# schema/table_schemas.py

table_schemas = {
    "actif": {
        "name": "Bilan Actif",
        "expected_columns": ["Brut", "Amortissements et provisions", "Net", "Net 1"],
        "required_lines": [
            "IMMOBILISATIONS EN NON VALEUR (A)",
            "IMMOBILISATIONS INCORPORELLES (B)",
            "IMMOBILISATIONS CORPORELLES (C)",
            "IMMOBILISATIONS FINANCIERES (D)",
            "ECARTS DE CONVERSION - ACTIF (E)",
            "TOTAL I (A+B+C+D+E)",
            "STOCKS (F)",
            "CREANCES DE LACTIF CIRCULANT (G)",
            "TITRES ET VALEURS DE PLACEMENT (H)",
            "ECARTS DE CONVERSION - ACTIF (1)",
            "TOTAL II (F+G+H)",
            "TRESORERIE ACTIF",
            "TOTAL III",
            "TOTAL GENERAL I + II + III"

        ]
        
    },

    "passif": {
        "name": "Bilan Passif",
        "expected_columns": ["EXERCICE", "EXERCICE PRECEDENT"],
        "required_lines": [
            "TOTAL DES CAPITAUX PROPRES (A)",
            "CAPITAUX PROPRES ASSIMILES (B)",
            " P E R M\nDETTES DE FINANCEMENT (C)",
            "PROVISIONS DURABLES POUR RISQUES ET CHARGES (D)",
            "ECARTS DE CONVERSION - PASSI (E)",
            "TOTAL I (A+B+C+D+E)",
            "DETTES DU PASSIF CIRCULANT (F)",
            "AUTRES PROVISIONS POUR RISQUES ET CHARGES (G)",
            "ECARTS DE CONVERSION - PASSIF (Elements circulants) (H)",
            "TOTAL II (F+G+H)",
            "TRESORERIE - PASSIF",
            "TOTAL III",
            "TOTAL GENERAL I + II + III"
        ]
    },

    "cpc": {
        "name": "Compte de Produits et Charges (CPC)",
        "expected_columns": ["Propre à la période 1 ", "Concernant les périodes précédentes 2 ", "TOTAUX DE L’EXERCICE 3=1+2 ","TOTAUX DE L’EXERCICE PRÉCÉDENT 4"],
        "required_lines": [
            "PRODUITS D'EXPLOITATION",
            "TOTAL I ",
            "CHARGES D'EXPLOITATION",
            "TOTAL II",
            "RÉSULTAT D'EXPLOITATIONS (I-II)",
            "PRODUITS FINANCIERS",
            "TOTAL IV",
            "CHARGES FINANCIERES",
            "TOTAL V",
            "RESULTAT FINANCIER (IV-V)",
            "RESULTAT COURANT (III V)",
            "PRODUITS NON COURANTS",
            "TOTAL VIII",
            "CHARGES NON COURANTES",
            "TOTAL IX",
            "RESULTAT NON COURANT (VIII-IX)",
            "RESULTAT AVANT IMPOTS (VII+/-X)",
            "IMPOTS SUR LES RESULTATS",
            "RESULTAT NET (XI-XII)",
            "TOTAL DES PRODUITS (I+VI+VIII)",
            "TOTAL DES CHARGES (II+V+IX+XII)",
            "RESULTAT NET (Total des produits - total des charges)"

        ],
        "comment": "Structure typique du CPC"
    },

    "ecg": {
        "name": "État DE SOLDE DE GESTION(ECG)",
        "expected_columns": ["Rubrique", "Flux N", "Flux N-1"],
        "required_lines": [
            "PRODUITS D'EXPLOITATION",
            "Flux de trésorerie liés aux activités d’investissement",
            "Flux de trésorerie liés aux activités de financement",
            "Variation nette de la trésorerie"
        ],
        "comment": "Structure standard de l’ECG"
    }
}

def get_schema_for_table_type(table_type: str) -> dict:
    """
    Retourne le schéma correspondant à un type de tableau (clé en minuscule).
    """
    return table_schemas.get(table_type.lower(), {})
