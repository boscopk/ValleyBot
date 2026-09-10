import os
import json
import nltk
import time
import hashlib
import numpy as np
import requests
from bs4 import BeautifulSoup
from sentence_transformers import SentenceTransformer
import logging

# Pinecone helpers do seu projeto
from db.pinecone_db import ensure_index_exists, store_stardew_valley_chunk

# 🔹 Logging
logging.basicConfig(level=logging.INFO, format="%(levelname)s: %(message)s")
logger = logging.getLogger("RAG")

# 🔹 Diretórios
BASE_DIR = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
DATA_DIR = os.path.join(BASE_DIR, "data")
CHUNKS_DIR = os.path.join(DATA_DIR, "chunks")
os.makedirs(DATA_DIR, exist_ok=True)

# 🔹 Subpastas
for dir_name in ["geral", "outros", "mecanicas", "aldeoes"]:
    os.makedirs(os.path.join(CHUNKS_DIR, dir_name), exist_ok=True)

# 🔹 URLs-alvo
urls = {
    ("outros", "guia_de_introducao"): "https://pt.stardewvalleywiki.com/Guia_de_Introdu%C3%A7%C3%A3o",
    ("geral", "o_jogador"): "https://pt.stardewvalleywiki.com/O_jogador",
    ("geral", "controles"): "https://pt.stardewvalleywiki.com/Controles",
    ("geral", "energia"): "https://pt.stardewvalleywiki.com/Energia",
    ("geral", "saude"): "https://pt.stardewvalleywiki.com/Sa%C3%BAde",
    ("geral", "habilidades"): "https://pt.stardewvalleywiki.com/Habilidades",
    ("geral", "ciclo_do_dia"): "https://pt.stardewvalleywiki.com/Ciclo_do_dia",
    ("geral", "inventario"): "https://pt.stardewvalleywiki.com/Invent%C3%A1rio",
    ("mecanicas", "agricultura"): "https://pt.stardewvalleywiki.com/Agricultura",
    ("mecanicas", "mineracao"): "https://pt.stardewvalleywiki.com/Minera%C3%A7%C3%A3o",
    ("mecanicas", "pesca"): "https://pt.stardewvalleywiki.com/Pesca",
    ("mecanicas", "combate"): "https://pt.stardewvalleywiki.com/Combate",
    ("mecanicas", "artesanato"): "https://pt.stardewvalleywiki.com/Artesanato",
    ("mecanicas", "cozinha"): "https://pt.stardewvalleywiki.com/Cozinha",
    ("mecanicas", "animais"): "https://pt.stardewvalleywiki.com/Animais",
    ("mecanicas", "relacionamentos"): "https://pt.stardewvalleywiki.com/Relacionamentos",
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

# ---------- Scraping & chunking ----------
def scrape_wiki_page(url: str) -> str:
    try:
        headers = {"User-Agent": "ValleyBot/1.0 (+https://example.local)"}
        resp = requests.get(url, headers=headers, timeout=30)
        resp.raise_for_status()
        soup = BeautifulSoup(resp.text, "html.parser")
        content = soup.find("div", {"id": "mw-content-text"})
        if not content:
            logger.warning(f"[skip] container vazio: {url}")
            return ""
        for el in content.select(".toc, .navbox, .mw-editsection, script, style"):
            el.decompose()
        text = content.get_text(separator=" ", strip=True)
        return text
    except Exception as e:
        logger.error(f"[erro] scraping {url}: {e}")
        return ""

def chunk_text(text: str, max_chunk_words=350):
    nltk.download("punkt", quiet=True)
    sentences = nltk.sent_tokenize(text)
    chunks, buf, count = [], [], 0
    for s in sentences:
        w = len(s.split())
        if count + w > max_chunk_words:
            if buf:
                chunks.append(" ".join(buf))
            buf, count = [s], w
        else:
            buf.append(s); count += w
    if buf:
        chunks.append(" ".join(buf))
    return chunks

# ---------- Helpers ----------
def sha1(text: str) -> str:
    return hashlib.sha1(text.encode("utf-8")).hexdigest()

def save_local_cache(all_chunks):
    import numpy as np
    from sentence_transformers import SentenceTransformer
    model = SentenceTransformer("sentence-transformers/all-MiniLM-L6-v2")
    emb = model.encode(all_chunks)
    np.save(os.path.join(DATA_DIR, "embeddings.npy"), emb)
    with open(os.path.join(DATA_DIR, "chunks.json"), "w", encoding="utf-8") as f:
        json.dump(all_chunks, f, ensure_ascii=False, indent=2)
    logger.info(f"[local] embeddings.npy + chunks.json salvos ({len(all_chunks)} chunks)")

# ---------- Main ----------
def main():
    # garante que o índice exista (dim 384 p/ MiniLM)
    ensure_index_exists(dimension=384)

    model = SentenceTransformer("sentence-transformers/all-MiniLM-L6-v2")
    total, all_chunks_plain = 0, []

    for (category, name), url in urls.items():
        logger.info(f"[scrape] {category}/{name} -> {url}")
        raw = scrape_wiki_page(url)
        if not raw:
            continue

        chunks = chunk_text(raw, max_chunk_words=350)
        if not chunks:
            continue

        out_file = os.path.join(CHUNKS_DIR, category, f"{name}.txt")
        os.makedirs(os.path.dirname(out_file), exist_ok=True)
        with open(out_file, "w", encoding="utf-8") as f:
            f.write("\n---\n".join(chunks))
        logger.info(f"[chunks] {len(chunks)} salvos em {out_file}")

        # embeddings + upsert por lote
        vectors = model.encode(chunks).tolist()
        for i, (content, vec) in enumerate(zip(chunks, vectors)):
            cid = sha1(f"{url}::{i}::{content[:120]}")
            metadata = {
                "content": content,
                "category": category,
                "name": name,
                "source_url": url,
                "chunk_index": i,
                "lang": "pt",
            }
            ok = store_stardew_valley_chunk(chunk_id=cid, content=content, embedding=vec, metadata=metadata)
            if not ok:
                logger.warning(f"[warn] falhou upsert {cid}")
        total += len(chunks)
        all_chunks_plain.extend(chunks)
        time.sleep(0.5)

    logger.info(f"[done] {total} chunks upsertados no Pinecone.")
    save_local_cache(all_chunks_plain)

if __name__ == "__main__":
    main()
