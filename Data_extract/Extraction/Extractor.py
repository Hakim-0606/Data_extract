import os
import pymupdf4llm 
import camelot
import pandas as pd
class MarkdownTableExtractor:
    def __init__(self, file_path, pages_str=None):
        self.file_path = file_path
        self.pages = self._parse_pages_to_int_list(pages_str) if pages_str else None
        self.pages_str=pages_str

    def _parse_pages_to_int_list(self, pages_str):
        """Convertit '1,3-4' -> [0, 2, 3] (0-indexé pour PyMuPDF)"""
        pages = set()
        for part in pages_str.split(","):
            part = part.strip()
            if "-" in part:
                start, end = map(int, part.split("-"))
                pages.update(range(start - 1, end))  # PyMuPDF est 0-indexé
            else:
                pages.add(int(part) - 1)
        return sorted(pages)

    def extract_tables_markdown(self):
        print(f"\n Extraction Markdown depuis : {self.file_path}")
        markdown_text = pymupdf4llm.to_markdown(self.file_path, pages=self.pages)

        if markdown_text.strip():
            print(" Contenu Markdown extrait avec succès.")
        else:
            print(" Aucun contenu Markdown détecté.")

        return markdown_text  # Texte Markdown complet
    def extract_tables_frame(self):
        print(f"Traitement du fichier : {self.file_path} | Pages : {self.pages_str}")
        self.tables = camelot.read_pdf(
            self.file_path,
            pages=self.pages_str,
            flavor='stream',
            edge_tol=200)
        pd.set_option("display.max_rows", None)
        pd.set_option("display.max_columns", None)
        pd.set_option("display.width", None)

        dataframes = [table.df for table in self.tables]
        return dataframes

# Fonction principale
def main():
    file_path = input("Entrez le nom du fichier PDF (ex: Addoha.pdf) : ").strip()
    pages = input("Entrez la/les page(s) à traiter (ex: 1,2-3,5 ou vide pour tout) : ").strip()

    if not os.path.exists(file_path):
        print("Erreur : le fichier n'existe pas.")
        return

    extractor = MarkdownTableExtractor(file_path=file_path, pages_str=pages)
    markdown_text = extractor.extract_tables_markdown()
    table=extractor.extract_tables_frame()
    print(table)

if __name__ == "__main__":
    main()
