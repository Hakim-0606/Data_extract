import pandas as pd
from typing import Any, Optional, Union
import os
from Extraction.Extractor import MarkdownTableExtractor

class CleanData:
    def __init__(self, file_path: Optional[str] = None, df: Optional[pd.DataFrame] = None, skip_columns: int = 1):
        self.skip_columns = skip_columns
        self.df = None

        if df is not None:
            self.df = df.copy()
            print(" DataFrame chargé depuis argument.")
        elif file_path:
            self.file_path = file_path
            self._load_csv()
        else:
            raise ValueError("Vous devez fournir soit 'file_path', soit 'df'.")

    def _load_csv(self):
        if not os.path.exists(self.file_path):
            raise FileNotFoundError(f"Fichier introuvable : {self.file_path}")
        self.df = pd.read_csv(self.file_path, header=None)
        print(f" Chargé : {self.file_path}")

    @staticmethod
    def _clean_number(value: Any) -> float:
        if pd.isna(value) or value in ('-', '', ' ', '.'):
            return 0.0
        if isinstance(value, (int, float)):
            return float(value)

        value = str(value).strip().replace(' ', '').replace(',', '.')
        if value.count('.') > 1:
            parts = value.split('.')
            value = ''.join(parts[:-1]) + '.' + parts[-1]
        try:
            return float(value)
        except ValueError:
            return 0.0

    def _clean_all_numeric_columns(self):
        print(f"\nNettoyage des colonnes à partir de l'index {self.skip_columns}...")
        for col in range(self.skip_columns, self.df.shape[1]):
            self.df[col] = self.df[col].apply(self._clean_number)
            print(f" Colonne {col} nettoyée.")
        print(" Nettoyage terminé.")

    def clean(self)-> pd.DataFrame:
        self._clean_all_numeric_columns()
        return self.df

    def get_cleaned_dataframe(self) -> pd.DataFrame:
        return self.df.copy()


if __name__ == "__main__":

    # Étape 1 : Extraction du tableau
    file_path = "C:\\Users\\Dell\\Pictures\\Addoha_RFS_juin_24_0.pdf"
    pages = "7"

    extractor = MarkdownTableExtractor(file_path=file_path, pages=pages)
    tables = extractor.extract_tables()

    if tables.n == 0:
        print("Aucun tableau trouvé.")
    else:
        df_extracted = tables[0].df  # On prend le premier tableau

        print(" DataFrame extraite :")
        print(df_extracted)

        # Étape 2 : Nettoyage avec CleanData
        cleaner = CleanData(df=df_extracted, skip_columns=1)
        cleaner.clean()
        df_cleaned = cleaner.get_cleaned_dataframe()

        print("\n DataFrame nettoyée :")
        print(df_cleaned)