import os, requests
from bs4 import BeautifulSoup

HEADERS = {"User-Agent": "Mozilla/5.0 (compatible; data-fetcher/1.0)"}
CANDIDATE_PAGES = [
    "https://www.saemangeum.go.kr/",
]

def find_attachment_links(html, base_url):
    soup = BeautifulSoup(html, "lxml")
    links = []
    for a in soup.find_all("a", href=True):
        href = a["href"]
        if any(href.lower().endswith(ext) for ext in (".pdf", ".xlsx", ".xls", ".hwp")) or "fileDown" in href or "download" in href.lower():
            links.append(requests.compat.urljoin(base_url, href))
    dedup = []
    for u in links:
        if u not in dedup:
            dedup.append(u)
    return dedup

def fetch_candidate_attachments():
    urls = []
    for page in CANDIDATE_PAGES:
        try:
            r = requests.get(page, headers=HEADERS, timeout=20)
            r.raise_for_status()
        except Exception:
            continue
        urls += find_attachment_links(r.text, page)
    sorted_urls = sorted(urls, key=lambda u: (".pdf" not in u.lower(), ".xlsx" not in u.lower(), ".xls" not in u.lower()))
    return sorted_urls

def download_file(url, outdir):
    os.makedirs(outdir, exist_ok=True)
    local = os.path.join(outdir, os.path.basename(url.split("?")[0]))
    r = requests.get(url, headers=HEADERS, timeout=30)
    r.raise_for_status()
    with open(local, "wb") as f:
        f.write(r.content)
    return local

def run_fetch(outdir):
    candidates = fetch_candidate_attachments()
    results = []
    for url in candidates[:5]:
        try:
            path = download_file(url, outdir)
            results.append(path)
        except Exception:
            continue
    return results
