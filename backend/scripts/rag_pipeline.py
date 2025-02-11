import requests
from bs4 import BeautifulSoup
import re
from sentence_transformers import SentenceTransformer
import faiss
import numpy as np
import os
import nltk
import logging

# 🔹 Inicializar NLTK para tokenização
nltk.download('punkt')

# 🔹 Configurar logging
logging.basicConfig(level=logging.INFO, format='%(levelname)s: %(message)s')

# =============================
# Função para fazer scraping da página
# =============================
def scrape_page(url):
    """Faz scraping da página e remove elementos desnecessários."""
    try:
        response = requests.get(url)
        response.raise_for_status()  # Verifica se a requisição foi bem-sucedida
    except Exception as e:
        logging.error(f"Erro ao acessar a URL: {e}")
        return None

    soup = BeautifulSoup(response.text, 'html.parser')

    # Remover elementos desnecessários (tabelas, menus, edições, notas, referências)
    for element in soup.find_all(['table', 'div.navbox', 'span.mw-editsection', 'div.hatnote', 'div.references']):
        element.decompose()

    # Tentar encontrar o container principal
    main_content = soup.find('div', {'class': 'mw-parser-output'}) or soup.find('div', {'id': 'mw-content-text'})

    if not main_content:
        logging.error("Não foi possível encontrar o container de conteúdo!")
        return None

    logging.info("Container de conteúdo encontrado com sucesso.")
    return main_content

# =============================
# Função para dividir e organizar os chunks
# =============================
def split_and_clean_sections(content_container):
    """
    Divide o conteúdo renderizado em chunks usando cabeçalhos HTML e já formata corretamente.
    Remove metadados desnecessários e organiza listas.
    """
    chunks = []
    current_chunk = ""

    for element in content_container.find_all(recursive=False):
        if element.name in ['h1', 'h2', 'h3', 'h4']:
            if current_chunk.strip():
                chunks.append(current_chunk.strip())

            header_text = element.get_text(separator=" ", strip=True)
            current_chunk = f"TÍTULO: {header_text}\n"

        elif element.name in ['p', 'ul', 'ol']:
            text = element.get_text(separator=" ", strip=True)
            text = clean_text(text)

            if element.name in ['ul', 'ol']:
                text = format_lists(text)  # Converte listas para Markdown

            current_chunk += text + "\n"

    if current_chunk.strip():
        chunks.append(current_chunk.strip())

    logging.info(f"Total de seções extraídas: {len(chunks)}")
    return chunks

# =============================
# Função para limpar o conteúdo extraído
# =============================
def clean_text(text):
    """
    Remove referências desnecessárias e melhora a formatação do texto extraído.
    """
    text = re.sub(r'\[\[(?:[^\]|]+\|)?([^\]]+)\]\]', r'\1', text)  # Remove links wiki internos
    text = re.sub(r'\{\{.*?\}\}', '', text)  # Remove templates {{...}}
    text = re.sub(r'Página principal:\s*\S+\s*', '', text)  # Remove "Página principal:"
    text = re.sub(r'data-sort-value="\d+">', '', text)  # Remove valores de ordenação
    text = re.sub(r'\s+', ' ', text)  # Remove espaços e quebras de linha extras
    return text.strip()

# =============================
# Função para formatar listas
# =============================
def format_lists(text):
    """
    Formata listas para facilitar a leitura e melhorar a resposta da IA.
    """
    lines = text.split('\n')
    formatted_lines = []

    for line in lines:
        if re.match(r'^\s*-\s+', line):  # Se começa com um traço, é uma lista
            formatted_lines.append(f"• {line.strip('- ')}")  # Adiciona bullets
        else:
            formatted_lines.append(line)

    return "\n".join(formatted_lines)

# =============================
# Função para criar os embeddings e o índice FAISS
# =============================
def create_vector_db(texts):
    if not texts:
        raise ValueError("A lista de textos está vazia. Verifique a extração e divisão do conteúdo.")

    model = SentenceTransformer('sentence-transformers/all-MiniLM-L6-v2')
    embeddings = model.encode(texts, convert_to_numpy=True)
    logging.info(f"Forma dos embeddings: {embeddings.shape}")

    if embeddings.ndim == 1:
        embeddings = np.expand_dims(embeddings, axis=0)

    dimension = embeddings.shape[1]
    index = faiss.IndexFlatL2(dimension)
    index.add(embeddings)
    return index, texts

# =============================
# Função para salvar o índice FAISS e os chunks
# =============================
def save_vector_db(index, texts, index_path, texts_path):
    faiss.write_index(index, index_path)
    with open(texts_path, "w", encoding="utf-8") as f:
        for chunk in texts:
            f.write(chunk + "\n\n")

# =============================
# Função principal
# =============================
def main():
    os.makedirs("backend/data", exist_ok=True)
    os.makedirs("backend/vector_db", exist_ok=True)

    urls = [
        "https://pt.stardewvalleywiki.com/Guia_de_Introdu%C3%A7%C3%A3o",
        "https://pt.stardewvalleywiki.com/O_jogador",
        "https://pt.stardewvalleywiki.com/Controles",
        "https://pt.stardewvalleywiki.com/Energia",
        "https://pt.stardewvalleywiki.com/Sa%C3%BAde",
        "https://pt.stardewvalleywiki.com/Habilidades",
        "https://pt.stardewvalleywiki.com/Ciclo_do_dia",
        "https://pt.stardewvalleywiki.com/Invent%C3%A1rio",
        "https://pt.stardewvalleywiki.com/Mapas_da_Fazenda",
        "https://pt.stardewvalleywiki.com/Cultivo",
        "https://pt.stardewvalleywiki.com/Minera%C3%A7%C3%A3o",
        "https://pt.stardewvalleywiki.com/Pesca",
        "https://pt.stardewvalleywiki.com/Alde%C3%B5es",
        "https://pt.stardewvalleywiki.com/Ferreiro",
        "https://pt.stardewvalleywiki.com/Animais",
        "https://pt.stardewvalleywiki.com/Alde%C3%B5es",
        "https://pt.stardewvalleywiki.com/Sebastian",
        "https://pt.stardewvalleywiki.com/Emily",
        "https://pt.stardewvalleywiki.com/Abigail",
        "https://pt.stardewvalleywiki.com/Clint",
        "https://pt.stardewvalleywiki.com/Casamento",
        "https://pt.stardewvalleywiki.com/Miss%C3%B5es",
        "https://pt.stardewvalleywiki.com/Festivais",
        "https://pt.stardewvalleywiki.com/Clima",
        "https://pt.stardewvalleywiki.com/Esta%C3%A7%C3%B5es",
        "https://pt.stardewvalleywiki.com/Primavera",
        "https://pt.stardewvalleywiki.com/Ver%C3%A3o",
        "https://pt.stardewvalleywiki.com/Outono",
        "https://pt.stardewvalleywiki.com/Monstros",
        "https://pt.stardewvalleywiki.com/Televis%C3%A3o",
    ]

    all_chunks = []

    for url in urls:
        logging.info(f"Fazendo scraping de: {url}")
        content_container = scrape_page(url)

        if content_container:
            logging.info("Extraindo e organizando chunks...")
            sections = split_and_clean_sections(content_container)

            if sections:
                all_chunks.extend(sections)
    
    if not all_chunks:
        logging.error("Nenhum chunk válido extraído.")
        return

    logging.info("Criando banco vetorial...")
    vector_db, chunk_texts = create_vector_db(all_chunks)

    save_vector_db(vector_db, chunk_texts, "backend/vector_db/stardew_valley.index", "backend/vector_db/chunks.txt")
    logging.info("Processo concluído com sucesso!")

if __name__ == "__main__":
    main()
