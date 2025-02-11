import os
import re
import json
import requests
import logging
import faiss
import numpy as np
from bs4 import BeautifulSoup
from sentence_transformers import SentenceTransformer
import nltk

# Inicializar NLTK para tokenização
nltk.download("punkt")

# Configurar logging
logging.basicConfig(level=logging.INFO, format="%(levelname)s: %(message)s")

# =============================
# Dicionário de mapeamento de páginas para categorias
# (as chaves devem corresponder aos nomes (slugs) extraídos das URLs)
# =============================
URL_CATEGORIES = {
    "guia_de_introducao": "geral",
    "o_jogador": "geral",
    "controles": "geral",
    "energia": "geral",
    "saude": "geral",
    "habilidades": "geral",
    "ciclo_do_dia": "geral",
    "inventario": "geral",
    "mapas_da_fazenda": "geral",
    "festivais": "geral",
    "missoes": "geral",
    "televisao": "geral",
    "clima": "geral",
    "estacoes": "geral",
    "primavera": "geral",
    "verao": "geral",
    "outono": "geral",
    "cultivo": "mecanicas",
    "mineracao": "mecanicas",
    "pesca": "mecanicas",
    "ferreiro": "mecanicas",
    "animais": "mecanicas",
    "monstros": "mecanicas",
    "aldeoes": "aldeoes",
    "sebastian": "aldeoes",
    "emily": "aldeoes",
    "abigail": "aldeoes",
    "clint": "aldeoes",
    "casamento": "aldeoes"
}

# Lista de URLs a serem processadas
URLS = [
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
    "https://pt.stardewvalleywiki.com/Televis%C3%A3o"
]

# =============================
# Função para extrair o nome da página a partir da URL
# =============================
def get_page_name(url):
    name = url.split("/")[-1]
    name = requests.utils.unquote(name).lower()
    name = re.sub(r"[^\w]+", "_", name).strip("_")
    return name

# =============================
# Função para fazer scraping da página
# =============================
def scrape_page(url):
    try:
        response = requests.get(url)
        response.raise_for_status()
    except Exception as e:
        logging.error(f"Erro ao acessar {url}: {e}")
        return None
    soup = BeautifulSoup(response.text, "html.parser")
    # Remover elementos indesejados (menus, seções de edição, notas, referências)
    for element in soup.find_all(['div.navbox', 'span.mw-editsection', 'div.hatnote', 'div.references']):
        element.decompose()
    main_content = soup.find("div", {"class": "mw-parser-output"}) or soup.find("div", {"id": "mw-content-text"})
    if not main_content:
        logging.error(f"Container de conteúdo não encontrado em {url}")
        return None
    logging.info("Container de conteúdo encontrado com sucesso.")
    return main_content

# =============================
# Função para extrair tabelas (ex.: para páginas como a do Sebastian)
# =============================
def scrape_tables_from_page(soup):
    tables = soup.find_all("table", {"class": "wikitable"})
    table_chunks = []
    for table in tables:
        # Tenta obter o título da tabela via <caption>
        caption = table.find("caption")
        if caption:
            title = caption.get_text(separator=" ", strip=True)
        else:
            # Se não houver caption, tenta buscar um link anterior com atributo title (ex.: "Primavera")
            prev_link = table.find_previous("a", title=True)
            if prev_link:
                title = prev_link.get_text(separator=" ", strip=True)
            else:
                title = "TABELA"
        table_text = f"TÍTULO: {title}\n"
        headers = [th.get_text(separator=" ", strip=True) for th in table.find_all("th")]
        rows = table.find_all("tr")
        if rows and headers:
            rows = rows[1:]  # Pula o cabeçalho
        for row in rows:
            cells = [td.get_text(separator=" ", strip=True) for td in row.find_all("td")]
            if cells:
                if headers and len(headers) == len(cells):
                    cell_text = " | ".join([f"{h}: {c}" for h, c in zip(headers, cells)])
                else:
                    cell_text = " | ".join(cells)
                table_text += cell_text + "\n"
        table_chunks.append(table_text.strip())
    return table_chunks

# =============================
# Função para dividir o conteúdo em chunks
# =============================
def split_into_chunks(content):
    """
    Divide o conteúdo em chunks usando os elementos de nível superior.
    Usa os cabeçalhos (h1-h4) como delimitadores.
    """
    chunks = []
    current_chunk = []
    for elem in content.find_all(recursive=False):
        if elem.name in ["h1", "h2", "h3", "h4"]:
            if current_chunk:
                chunks.append(" ".join(current_chunk).strip())
                current_chunk = []
            header = elem.get_text(separator=" ", strip=True)
            current_chunk.append(f"TÍTULO: {header}")
        elif elem.name in ["p", "ul", "ol"]:
            text = elem.get_text(" ", strip=True)
            text = clean_text(text)
            if elem.name in ["ul", "ol"]:
                text = format_lists(text)
            current_chunk.append(text)
    if current_chunk:
        chunks.append(" ".join(current_chunk).strip())
    return chunks

# =============================
# Função para limpar o texto extraído
# =============================
def clean_text(text):
    text = re.sub(r'\[\[(?:[^\]|]+\|)?([^\]]+)\]\]', r'\1', text)
    text = re.sub(r'\{\{.*?\}\}', '', text)
    text = re.sub(r'Página principal:\s*\S+\s*', '', text)
    text = re.sub(r'\s+', ' ', text)
    return text.strip()

# =============================
# Função para formatar listas
# =============================
def format_lists(text):
    lines = text.split("\n")
    formatted_lines = []
    for line in lines:
        if re.match(r"^\s*-\s+", line):
            formatted_lines.append("• " + line.strip("- ").strip())
        else:
            formatted_lines.append(line)
    return "\n".join(formatted_lines)

# =============================
# Função para criar o índice FAISS com os embeddings dos chunks
# =============================
def create_vector_db(chunks):
    if not chunks:
        raise ValueError("A lista de chunks está vazia. Verifique a extração do conteúdo.")
    model = SentenceTransformer("sentence-transformers/all-MiniLM-L6-v2")
    embeddings = model.encode(chunks, convert_to_numpy=True)
    logging.info(f"Embeddings shape: {embeddings.shape}")
    if embeddings.ndim == 1:
        embeddings = np.expand_dims(embeddings, axis=0)
    dimension = embeddings.shape[1]
    index = faiss.IndexFlatL2(dimension)
    index.add(embeddings)
    return index, chunks

# =============================
# Função principal
# =============================
def main():
    # Diretório base para salvar os chunks de forma hierárquica
    base_chunks_dir = os.path.join("backend", "chunks")
    os.makedirs(base_chunks_dir, exist_ok=True)

    all_chunks = []  # Lista global de todos os chunks
    pages_metadata = {}  # (Opcional) Mapeia o nome da página ao arquivo gerado

    for url in URLS:
        logging.info(f"Fazendo scraping de: {url}")
        content = scrape_page(url)
        if not content:
            continue

        page_name = get_page_name(url)
        # Determina a categoria com base no mapeamento; se não encontrar, usa "outros"
        category = URL_CATEGORIES.get(page_name, "outros")
        category_dir = os.path.join(base_chunks_dir, category)
        os.makedirs(category_dir, exist_ok=True)

        # Extrai chunks do texto
        text_chunks = split_into_chunks(content)
        # Extrai chunks de tabelas (se houver)
        table_chunks = scrape_tables_from_page(content)
        page_chunks = text_chunks + table_chunks

        if page_chunks:
            file_path = os.path.join(category_dir, f"{page_name}.txt")
            with open(file_path, "w", encoding="utf-8") as f:
                f.write("\n\n".join(page_chunks))
            logging.info(f"Chunks salvos em: {file_path}")
            all_chunks.extend(page_chunks)
            pages_metadata[page_name] = file_path

    if not all_chunks:
        logging.error("Nenhum chunk válido extraído.")
        return

    # Cria o índice FAISS com todos os chunks
    logging.info("Criando banco vetorial...")
    vector_db, chunks_for_index = create_vector_db(all_chunks)

    # Salva o índice FAISS e os metadados (lista global de chunks)
    vector_db_path = os.path.join("backend", "vector_db", "stardew_valley.index")
    os.makedirs(os.path.dirname(vector_db_path), exist_ok=True)
    metadata_path = os.path.join("backend", "vector_db", "chunks_metadata.json")
    with open(metadata_path, "w", encoding="utf-8") as f:
        json.dump({"chunks": chunks_for_index, "pages": pages_metadata}, f, indent=4)
    faiss.write_index(vector_db, vector_db_path)
    logging.info("Processo concluído com sucesso!")

if __name__ == "__main__":
    main()
