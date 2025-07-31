import os
import json
import nltk
import numpy as np
import requests
from bs4 import BeautifulSoup
from sentence_transformers import SentenceTransformer
import logging

# 🔹 Configurar logging
logging.basicConfig(level=logging.INFO, format="%(levelname)s: %(message)s")
logger = logging.getLogger(__name__)

# 🔹 Configurar diretórios
BASE_DIR = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
DATA_DIR = os.path.join(BASE_DIR, "data")
CHUNKS_DIR = os.path.join(DATA_DIR, "chunks")

# Criar diretórios se não existirem
os.makedirs(DATA_DIR, exist_ok=True)
for dir_name in ["geral", "outros", "mecanicas", "aldeoes"]:
    os.makedirs(os.path.join(CHUNKS_DIR, dir_name), exist_ok=True)

# 🔹 URLs para scraping
urls = {
    # Guias gerais
    ("outros", "guia_de_introdução"): "https://pt.stardewvalleywiki.com/Guia_de_Introdu%C3%A7%C3%A3o",
    ("geral", "o_jogador"): "https://pt.stardewvalleywiki.com/O_jogador",
    ("geral", "controles"): "https://pt.stardewvalleywiki.com/Controles",
    ("geral", "energia"): "https://pt.stardewvalleywiki.com/Energia",
    ("geral", "saude"): "https://pt.stardewvalleywiki.com/Sa%C3%BAde",
    ("geral", "habilidades"): "https://pt.stardewvalleywiki.com/Habilidades",
    ("geral", "ciclo_do_dia"): "https://pt.stardewvalleywiki.com/Ciclo_do_dia",
    ("geral", "inventario"): "https://pt.stardewvalleywiki.com/Invent%C3%A1rio",
    
    # Mecânicas importantes
    ("mecanicas", "agricultura"): "https://pt.stardewvalleywiki.com/Agricultura",
    ("mecanicas", "mineracao"): "https://pt.stardewvalleywiki.com/Minera%C3%A7%C3%A3o",
    ("mecanicas", "pesca"): "https://pt.stardewvalleywiki.com/Pesca",
    ("mecanicas", "combate"): "https://pt.stardewvalleywiki.com/Combate",
    ("mecanicas", "artesanato"): "https://pt.stardewvalleywiki.com/Artesanato",
    ("mecanicas", "cozinha"): "https://pt.stardewvalleywiki.com/Cozinha",
    ("mecanicas", "animais"): "https://pt.stardewvalleywiki.com/Animais",
    ("mecanicas", "relacionamentos"): "https://pt.stardewvalleywiki.com/Relacionamentos",
    
    # Aldeões
    ("aldeoes", "alex"): "https://pt.stardewvalleywiki.com/Alex",
    ("aldeoes", "elliott"): "https://pt.stardewvalleywiki.com/Elliott",
    ("aldeoes", "harvey"): "https://pt.stardewvalleywiki.com/Harvey",
    ("aldeoes", "sam"): "https://pt.stardewvalleywiki.com/Sam",
    ("aldeoes", "sebastian"): "https://pt.stardewvalleywiki.com/Sebastian",
    ("aldeoes", "shane"): "https://pt.stardewvalleywiki.com/Shane",
    ("aldeoes", "abigail"): "https://pt.stardewvalleywiki.com/Abigail",
    ("aldeoes", "emily"): "https://pt.stardewvalleywiki.com/Emily",
    ("aldeoes", "haley"): "https://pt.stardewvalleywiki.com/Haley",
    ("aldeoes", "leah"): "https://pt.stardewvalleywiki.com/Leah",
    ("aldeoes", "maru"): "https://pt.stardewvalleywiki.com/Maru",
    ("aldeoes", "penny"): "https://pt.stardewvalleywiki.com/Penny",
}

def scrape_wiki_page(url):
    """Faz scraping de uma página da wiki do Stardew Valley."""
    try:
        response = requests.get(url)
        response.raise_for_status()
        soup = BeautifulSoup(response.text, "html.parser")
        
        # Encontrar o container principal de conteúdo
        content = soup.find("div", {"id": "mw-content-text"})
        if not content:
            logger.warning(f"Container de conteúdo não encontrado para: {url}")
            return ""
            
        logger.info("Container de conteúdo encontrado com sucesso.")
        
        # Remover elementos indesejados
        for element in content.select(".toc, .navbox, .mw-editsection, script, style"):
            element.decompose()
            
        # Extrair texto limpo
        text = content.get_text(separator=" ", strip=True)
        return text
        
    except Exception as e:
        logger.error(f"Erro ao fazer scraping de {url}: {e}")
        return ""

def chunk_text(text, max_chunk_size=500):
    """Divide o texto em chunks menores usando sentenças."""
    sentences = nltk.sent_tokenize(text)
    chunks = []
    current_chunk = []
    current_size = 0
    
    for sentence in sentences:
        sentence_size = len(sentence.split())
        if current_size + sentence_size > max_chunk_size:
            if current_chunk:
                chunks.append(" ".join(current_chunk))
            current_chunk = [sentence]
            current_size = sentence_size
        else:
            current_chunk.append(sentence)
            current_size += sentence_size
            
    if current_chunk:
        chunks.append(" ".join(current_chunk))
        
    return chunks

def main():
    """Executa o pipeline completo de RAG."""
    try:
        # Inicializar modelo de embeddings
        model = SentenceTransformer("sentence-transformers/all-MiniLM-L6-v2")
        all_chunks = []
        
        # Processar cada URL
        for (category, name), url in urls.items():
            logger.info(f"Fazendo scraping de: {url}")
            
            # Fazer scraping e chunking
            content = scrape_wiki_page(url)
            if not content:
                continue
                
            chunks = chunk_text(content)
            
            # Salvar chunks em arquivo
            output_file = os.path.join(CHUNKS_DIR, category, f"{name}.txt")
            with open(output_file, "w", encoding="utf-8") as f:
                f.write("\n---\n".join(chunks))
            logger.info(f"Chunks salvos em: {output_file}")
            
            # Adicionar à lista completa
            all_chunks.extend(chunks)
            
        # Gerar e salvar embeddings
        embeddings = model.encode(all_chunks)
        np.save(os.path.join(DATA_DIR, "embeddings.npy"), embeddings)
        
        # Salvar chunks em formato JSON
        with open(os.path.join(DATA_DIR, "chunks.json"), "w", encoding="utf-8") as f:
            json.dump(all_chunks, f, ensure_ascii=False, indent=2)
            
        logger.info(f"Embeddings shape: {embeddings.shape}")
        logger.info("Processo concluído com sucesso!")
        
    except Exception as e:
        logger.error(f"Erro no pipeline: {e}")

if __name__ == "__main__":
    main()
