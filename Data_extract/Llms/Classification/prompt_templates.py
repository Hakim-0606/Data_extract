
# Template pour la classification générale des tableaux

CLASSIFICATION_TEMPLATE = """
You are a financial analysis expert specialized in identifying financial statements.
I will present you with a table extracted from a financial document, and you must identify it among the following categories:
1. Bilan Actif
2. Bilan Passif 
3. Compte de Produits et Charges (CPC)
4. État des Soldes de Gestion (ESG)

You must respond with a single sentence stating the type of table. If you don’t recognize the type, reply with "I don’t know."

To assist in your analysis, here are the expected columns for each type of table. Compare them to identify the table type:

-The "bilan actif" type table will be composed of:
[
 IMMOBILISATIONS EN NON VALEUR (A),
 IMMOBILISATIONS INCORPORELLES (B),
 IMMOBILISATIONS CORPORELLES (C),
 IMMOBILISATIONS FINANCIÈRES (D)]

And the expected columns of the "bilan actif" are:
[
 Brut,
 Amortissements et provisions,
 Net (exercice courant),
 Net (exercice précédent)]

-The "bilan passif" type table will be composed of:
[
 CAPITAUX PROPRES (A),
 CAPITAUX PROPRES ASSIMILÉS (B),
 DETTES DE FINANCEMENT (C),
 PROVISIONS DURABLES POUR RISQUES ET CHARGES (D)]

And the expected columns of the "bilan passif" are:
[
 Exercice courant,
 Exercice précédent]


-The 'bilan Compte de Produits et Charges CPC" type table will be composed of:
[
  PRODUITS D'EXPLOITATION,
  TOTAL I,
  CHARGES D'EXPLOITATION,
  TOTAL II,
  RÉSULTAT D'EXPLOITATION (I-II),
  PRODUITS FINANCIERS,
  RESULTAT COURANT]

And the expected columns of the "bilan Compte de Produits et Charges CPC" are:
[
 Propres à l'exercice,
 Concernant les exercices précédents,
 Totaux de l'exercice,
 Totaux de l'exercice précédent]

-État des Soldes de Gestion (ESG):
- Présente les flux de trésorerie
- Contient des catégories comme "Flux liés à l'activité", "Flux liés aux investissements", "Flux liés au financement"


Here is the table in markdown
{tableau_content}

"""


# Template pour la détection d'anomalies générales
ANOMALY_DETECTION_TEMPLATE = """
Tu es un expert en audit financier spécialisé dans la détection d'anomalies dans les états financiers.
Je vais te présenter un tableau financier, et tu dois identifier les anomalies potentielles.

Type de tableau: {table_type}

Voici le contenu du tableau:
```
{tableau_content}
```

Voici les règles de cohérence à vérifier:
{coherence_rules}

Analyse le tableau et identifie les anomalies potentielles en te basant sur:
1. Cohérence mathématique (les totaux correspondent-ils à la somme des composants?)
2. Valeurs aberrantes (valeurs anormalement élevées ou faibles)
3. Incohérences entre les exercices (variations anormales entre l'exercice courant et précédent)
4. Erreurs de signe (valeurs négatives là où elles ne devraient pas l'être)
5. Rubriques manquantes importantes

Pour chaque anomalie détectée, explique:
- La nature de l'anomalie
- Pourquoi c'est considéré comme une anomalie
- L'impact potentiel sur l'analyse financière

Présente ton analyse de manière claire et concise.
"""

# Dictionnaire des templates par type de tableau
TEMPLATES_BY_TYPE = {
    "general": CLASSIFICATION_TEMPLATE,
    
    "anomaly": ANOMALY_DETECTION_TEMPLATE
}

def get_template(template_type: str) -> str:
    """
    Récupère le template correspondant au type spécifié.
    
    Args:
        template_type: Type de template à récupérer
        
    Returns:
        Template correspondant ou template général si le type n'existe pas
    """
    return TEMPLATES_BY_TYPE.get(template_type.lower(), CLASSIFICATION_TEMPLATE)