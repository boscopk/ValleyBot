# backend/scripts/wiki_crawl_preview.py
import os, re, time, argparse, hashlib, unicodedata
from urllib.parse import urljoin, urlparse
from collections import deque

import requests
from bs4 import BeautifulSoup

BASE_DIR   = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
DATA_DIR   = os.path.join(BASE_DIR, "data")
CHUNKS_DIR = os.path.join(DATA_DIR, "chunks")  # onde você já tem o que foi raspado
PREVIEW_DIR= os.path.join(DATA_DIR, "wiki_preview", "new")
os.makedirs(PREVIEW_DIR, exist_ok=True)

WIKI_ROOT  = "https://pt.stardewvalleywiki.com/"
USER_AGENT = "ValleyBot/1.0 (+local-crawl)"

# --- util ---
def slugify(s: str) -> str:
    s = unicodedata.normalize('NFKD', s).encode('ascii', 'ignore').decode('ascii')
    s = re.sub(r'[^a-zA-Z0-9_-]+', '_', s).strip('_').lower()
    return s or "page"

def sha1(s: str) -> str:
    import hashlib
    return hashlib.sha1(s.encode("utf-8")).hexdigest()[:10]

def is_article_url(u: str) -> bool:
    """
    Mantém só artigos (evita Categoria:, Ficheiro:, Discussão:, etc).
    Também restringe ao host pt.stardewvalleywiki.com.
    """
    p = urlparse(u)
    if p.netloc and "pt.stardewvalleywiki.com" not in p.netloc:
        return False
    path = p.path or ""
    if not path or path == "/":
        return False
    # namespaces indesejados
    bad_prefixes = (
        "/Categoria:", "/Ficheiro:", "/Arquivo:", "/MediaWiki:", "/Especial:",
        "/Discuss%C3%A3o", "/Discussao", "/Ajuda:", "/Predefini%C3%A7%C3%A3o", "/Predefinicao"
    )
    if any(path.startswith(bp) for bp in bad_prefixes):
        return False
    return True

def extract_article_text(html: str) -> str:
    soup = BeautifulSoup(html, "html.parser")
    content = soup.find("div", {"id": "mw-content-text"})
    if not content:
        return ""

    # remove lixo
    for el in content.select(".toc, .navbox, .mw-editsection, script, style"):
        el.decompose()

    # converte tabelas em Markdown simples (mantém informação densa como Peixes, etc.)
    for table in content.find_all("table"):
        md = []
        # tenta header
        headers = []
        thead = table.find("thead")
        if thead:
            ths = [th.get_text(" ", strip=True) for th in thead.find_all(["th","td"])]
            if ths:
                headers = ths
        else:
            first_tr = table.find("tr")
            if first_tr and first_tr.find_all("th"):
                headers = [th.get_text(" ", strip=True) for th in first_tr.find_all("th")]

        rows = []
        for tr in table.find_all("tr"):
            tds = tr.find_all(["td", "th"])
            if not tds: 
                continue
            cells = [td.get_text(" ", strip=True) for td in tds]
            rows.append(cells)

        if headers:
            md.append("| " + " | ".join(headers) + " |")
            md.append("| " + " | ".join(["---"] * len(headers)) + " |")
            # pula a primeira linha se era header
            start_idx = 1 if rows and len(rows[0]) == len(headers) and table.find("thead") is None else 0
            for r in rows[start_idx:]:
                md.append("| " + " | ".join(r) + " |")
        else:
            for r in rows:
                md.append("| " + " | ".join(r) + " |")

        table.replace_with("\n" + "\n".join(md) + "\n")

    text = content.get_text(separator=" ", strip=True)
    return text

def already_have_slug(slug: str) -> bool:
    """
    Verifica se você já tem esse tema nos CHUNKS (qualquer subpasta) para evitar duplicar.
    """
    for root, _, files in os.walk(CHUNKS_DIR):
        for f in files:
            if f.lower().startswith(slug.lower() + "."):
                return True
    return False

def save_preview(url: str, title: str, text: str) -> str:
    slug = slugify(title or urlparse(url).path.split("/")[-1])
    # Evita sobrescrever: adiciona hash curto do URL
    fname = f"{slug}-{sha1(url)}.txt"
    path  = os.path.join(PREVIEW_DIR, fname)
    header = [
        f"# {title or slug}",
        "Source: wiki | Category: auto",
        f"URL: {url}",
        "",
    ]
    with open(path, "w", encoding="utf-8") as f:
        f.write("\n".join(header))
        f.write(text)
    return path

def crawl(seeds, max_pages=25, delay=0.5, only_new=True):
    seen = set()
    q = deque()

    for s in seeds:
        q.append(urljoin(WIKI_ROOT, s))

    saved = []
    session = requests.Session()
    session.headers.update({"User-Agent": USER_AGENT})

    while q and len(saved) < max_pages:
        url = q.popleft()
        if url in seen:
            continue
        seen.add(url)

        if not is_article_url(url):
            continue

        try:
            r = session.get(url, timeout=30)
            r.raise_for_status()
        except Exception as e:
            print(f"[skip] {url} ({e})")
            continue

        soup = BeautifulSoup(r.text, "html.parser")
        title = soup.find("h1")
        title = title.get_text(" ", strip=True) if title else None

        slug = slugify(title or urlparse(url).path.split("/")[-1])
        if only_new and already_have_slug(slug):
            print(f"[have] {slug} (pulado; já existe nos chunks)")
        else:
            text = extract_article_text(r.text)
            if len(text) > 300:  # ignora páginas vazias
                path = save_preview(url, title, text)
                saved.append(path)
                print(f"[ok] {url}  -> {os.path.relpath(path, BASE_DIR)}")
            else:
                print(f"[thin] {url} (conteúdo curto)")

        # enfileira links internos
        for a in soup.select("a[href]"):
            href = a["href"]
            if href.startswith("#"):
                continue
            nxt = urljoin(WIKI_ROOT, href)
            if nxt not in seen and is_article_url(nxt):
                q.append(nxt)

        time.sleep(delay)

    print(f"\n[done] prévias novas salvas: {len(saved)} em {os.path.relpath(PREVIEW_DIR, BASE_DIR)}")
    if saved:
        for p in saved[:10]:
            print("  -", os.path.relpath(p, BASE_DIR))
        if len(saved) > 10:
            print("  ...")

def main():
    ap = argparse.ArgumentParser(description="Crawl da wiki PT com prévia apenas do que você ainda não tem.")
    ap.add_argument("--max-pages", type=int, default=40, help="quantidade máxima de novas páginas para salvar")
    ap.add_argument("--delay", type=float, default=0.6, help="delay (s) entre requests")
    ap.add_argument("--only-new", action="store_true", default=True, help="salvar só o que não existe nos chunks")
    ap.add_argument("--seed", action="append",
                    help="seed relativa (ex: 'Peixes', 'Agricultura'). Pode passar várias --seed.")
    args = ap.parse_args()

    # 🔥 lista grande de tópicos-base (em PT). Se a página 404, o script pula.
    default_seeds = [
        # índice
        "Stardew_Valley_Wiki", "Stardew_Valley", "ConcernedApe",

        # básicos / mecânicas gerais
        "O_jogador", "Controles", "Energia", "Saúde", "Habilidades",
        "Ciclo_do_dia", "Inventário", "Mapas_da_Fazenda", "Televisão",
        "Clima", "Estações", "Primavera", "Verão", "Outono", "Inverno",
        "Missões", "Conjuntos",

        # fazenda
        "Cultivo", "Estufa", "Árvores_frutíferas", "Casa_da_Fazenda",
        "Animais", "Rancho_da_Marnie", "Casa", "A_Caverna",

        # coleta / pesca / combate / mineração / artesanato / cozinha
        "Coleta", "Pesca", "Isca", "Anzóis", "Fertilizante",
        "Combate", "Mineração", "Artesanato", "Cozinha",

        # itens e colecionáveis
        "Carteira", "Recados_Secretos", "Artefatos", "Minerais",
        "Armas", "Ferramentas",

        # locais principais
        "Vila_Pelicanos", "Centro_Comunitário", "Mercado_Joja", "Museu",
        "Clínica_do_Harvey", "Saloon_Fruta_Estrelar", "Ferreiro", "Carpintaria",
        "As_Minas", "Mina_da_pedreira", "Guilda_dos_Aventureiros",
        "Deserto", "Cassino", "Oásis", "Caverna_da_Caveira", "Os_Esgotos", "Casa_Arruinada",

        # aldeões (alguns populares; você já tem muitos em chunks)
        "Abigail", "Emily", "Haley", "Leah", "Maru", "Penny",
        "Alex", "Elliott", "Harvey", "Sam", "Sebastian", "Shane",
    ]

    seeds = args.seed if args.seed else default_seeds
    crawl(seeds=seeds, max_pages=args.max_pages, delay=args.delay, only_new=args.only_new)

if __name__ == "__main__":
    main()
