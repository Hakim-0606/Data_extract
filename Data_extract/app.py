import gradio as gr
import os
from main import execution  # ta fonction execution(file_path, pages, section)

def gradio_wrapper(pdf_path, pages, section):
    """
    pdf_path est une chaîne (chemin vers le fichier temporaire uploadé).
    On l'envoie directement à execution().
    """
    # pdf_path est déjà un chemin vers le PDF sur disque,
    # pas besoin de tmp.write ni de pdf_path.read()
    result = execution(pdf_path, pages, section)
    return result

# Définition de l'interface :
iface = gr.Interface(
    fn=gradio_wrapper,
    inputs=[
        gr.File(label="Téléverse ton PDF", file_count="single", type="filepath"),
        gr.Textbox(value="1", label="Pages (ex: 1,3-5)"),
        gr.Dropdown(
            choices=["all", "sum", "business", "ratios", "summary", "errors"],
            value="all",
            label="Section du rapport"
        )
    ],
    outputs=gr.JSON(label="Résultat JSON"),
    title="Validation de tableaux financiers",
    description="Charge un PDF, spécifie les pages et la section à afficher"
)

if __name__ == "__main__":
    iface.launch()
