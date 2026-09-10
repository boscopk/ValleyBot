import sys, pathlib
ROOT = pathlib.Path(__file__).resolve().parents[2]  # raiz do repo
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

import os, re, argparse, time, hashlib
import requests
from bs4 import BeautifulSoup
from typing import Optional, List, Dict

BASE_OUTPUT = "backend/data/forum_preview"
GUIDES_URL = "https://forums.stardewvalley.net/forums/guides-resources.14/"
DISCUSS_URL = "https://forums.stardewvalley.net/forums/game-discussion.8/"

HEADERS = {"User-Agent": "Mozilla/5.0 (compatible; ValleyBot/1.0; +https://example.com)"}
SLEEP = 1.0

def _slugify(s: str) -> str:
    s = s.lower().strip()
    s = re.sub(r"[^a-z0-9\- ]+", "", s)
    s = s.replace(" ", "-")
    return re.sub(r"-+", "-", s).strip("-")

def _short(s: str, n=70): 
    return (s[:n] + "…") if len(s) > n else s

def _hash10(s: str) -> str:
    return hashlib.sha1(s.encode("utf-8")).hexdigest()[:10]

def _get_soup(url: str) -> Optional[BeautifulSoup]:
    r = requests.get(url, headers=HEADERS, timeout=30)
    if r.status_code != 200:
        print(f"[WARN] status={r.status_code} {url}")
        return None
    return BeautifulSoup(r.text, "html.parser")

def _extract_threads_from_category(cat_url: str, pages: int) -> List[str]:
    urls = []
    next_url = cat_url
    for p in range(1, pages + 1):
        soup = _get_soup(next_url)
        if not soup:
            break
        # links de threads
        for a in soup.select("div.structItem-title a[data-tp-primary='on']"):
            href = a.get("href") or ""
            if href.startswith("/threads/"):
                urls.append("https://forums.stardewvalley.net" + href)
        # paginação
        a_next = soup.select_one("a.pageNav-jump--next")
        if a_next and a_next.get("href"):
            next_url = "https://forums.stardewvalley.net" + a_next["href"]
        else:
            break
        time.sleep(SLEEP)
    print(f"[INFO] coletados {len(urls)} tópicos")
    return list(dict.fromkeys(urls))  # unique

def _parse_thread(thread_url: str, max_pages: int, max_posts: int) -> Dict:
    soup = _get_soup(thread_url)
    if not soup:
        return {}
    title = soup.select_one("h1.p-title-value")
    title = title.get_text(strip=True) if title else "Untitled"
    posts = []

    def parse_posts(soup_page):
        for i, article in enumerate(soup_page.select("article.message"), start=1):
            if len(posts) >= max_posts:
                break
            # autor
            author_el = article.select_one("h4.message-name a")
            author = author_el.get_text(strip=True) if author_el else "Unknown"
            # data
            time_el = article.select_one("time")
            date_iso = time_el.get("datetime") if time_el else ""
            # texto
            body = article.select_one("div.message-body") or article
            # remove quotes/citações colapsadas
            for q in body.select("blockquote, .bbCodeBlock, .bbCodeBlock-expandLink, .bbCodeBlock-title"):
                q.decompose()

            text = body.get_text("\n", strip=True)
            if not text:
                continue
            posts.append({"index": len(posts) + 1, "author": author, "date": date_iso, "text": text})

    parse_posts(soup)

    # paginas de thread
    # tenta encontrar “Próxima página”
    next_link = soup.select_one("a.pageNav-jump--next")
    current_url = thread_url
    pages_fetched = 1

    while next_link and pages_fetched < max_pages and len(posts) < max_posts:
        href = next_link.get("href")
        if not href:
            break
        current_url = "https://forums.stardewvalley.net" + href
        soup = _get_soup(current_url)
        if not soup: break
        parse_posts(soup)
        pages_fetched += 1
        next_link = soup.select_one("a.pageNav-jump--next")
        time.sleep(SLEEP)

    return {
        "title": title,
        "url": thread_url,
        "posts": posts
    }

def save_thread_to_txt(doc: Dict, out_dir: str, category: str):
    os.makedirs(out_dir, exist_ok=True)
    title = doc.get("title") or "Untitled"
    url = doc.get("url") or ""
    posts = doc.get("posts") or []
    slug = _slugify(title)
    name = f"{slug}-{_hash10(url)}.txt"
    path = os.path.join(out_dir, name)

    lines = []
    lines.append(f"# {title}")
    lines.append(f"Source: forum | Category: {category}")
    lines.append(f"URL: {url}")
    lines.append(f"Posts: {len(posts)}")
    lines.append("")
    for p in posts:
        lines.append(f"## Post {p['index']} — {p['author']} — {p['date']}")
        lines.append(p["text"])
        lines.append("---")

    with open(path, "w", encoding="utf-8") as f:
        f.write("\n".join(lines))
    print(f"[OK] salvo {path}")

def run_preview(
    output_dir: str,
    category: str,
    pages_per_category: int,
    max_thread_pages: int,
    max_posts_per_thread: int,
    single_thread: str | None = None,
    include_sticky: bool = False,
):
    if single_thread:
        doc = _parse_thread(single_thread, max_thread_pages, max_posts_per_thread)
        if doc and doc.get("posts"):
            save_thread_to_txt(doc, os.path.join(output_dir, "single"), category)
        else:
            print("[WARN] sem posts")
        return

    # categoria
    if category == "guides-resources":
        cat_url = GUIDES_URL
        cat_dir = os.path.join(output_dir, "guides-resources")
    elif category == "game-discussion":
        cat_url = DISCUSS_URL
        cat_dir = os.path.join(output_dir, "game-discussion")
    else:
        raise SystemExit("category inválida")

    urls = _extract_threads_from_category(cat_url, pages_per_category)
    for u in urls:
        doc = _parse_thread(u, max_thread_pages, max_posts_per_thread)
        if not doc or not doc.get("posts"):
            print(f"[SKIP] sem posts: {u}")
            continue
        save_thread_to_txt(doc, cat_dir, category)
        time.sleep(SLEEP)

def main():
    ap = argparse.ArgumentParser(description="Scraper preview do fórum (salva TXT por tópico)")
    g = ap.add_mutually_exclusive_group(required=True)
    g.add_argument("--thread-url", help="URL de um tópico específico")
    g.add_argument("--category", choices=["guides-resources", "game-discussion"], help="Categoria para varredura")
    ap.add_argument("--pages", type=int, default=1, help="Número de páginas do índice (categoria)")
    ap.add_argument("--thread-pages", type=int, default=3, help="Limite de páginas por tópico")
    ap.add_argument("--max-posts", type=int, default=40, help="Máximo de posts por tópico")
    args = ap.parse_args()

    out = BASE_OUTPUT
    os.makedirs(out, exist_ok=True)

    if args.thread_url:
        run_preview(out, "single", 1, args.thread_pages, args.max_posts, single_thread=args.thread_url)
    else:
        run_preview(out, args.category, args.pages, args.thread_pages, args.max_posts)

if __name__ == "__main__":
    main()
