import os
import socket
from pathlib import Path
import requests
from bs4 import BeautifulSoup

try:
    from ddgs import DDGS
except ImportError:
    DDGS = None

try:
    from pypdf import PdfReader
except ImportError:
    PdfReader = None

try:
    import docx
except ImportError:
    docx = None


def check_internet(timeout: float = 2.0) -> bool:
    """Verifica rapidamente si hay salida a internet sin colgar el flujo."""
    for host in (("1.1.1.1", 53), ("8.8.8.8", 53)):
        try:
            with socket.create_connection(host, timeout=timeout):
                return True
        except OSError:
            continue
    return False


def read_document(file_path: str, max_chars: int = 6000) -> str:
    """Lee texto plano, codigo, PDF o DOCX de forma segura."""
    p = Path(os.path.expanduser(file_path)).resolve()
    if not p.is_file():
        return f"[ERROR] El archivo no existe: {p}"

    ext = p.suffix.lower()
    try:
        if ext == ".pdf":
            if PdfReader is None:
                return "[ERROR] pypdf no esta instalado."
            reader = PdfReader(str(p))
            chunks = []
            for idx, page in enumerate(reader.pages[:15], 1):
                txt = page.extract_text() or ""
                if txt.strip():
                    chunks.append(f"--- Pagina {idx} ---\n{txt.strip()}")
            content = "\n\n".join(chunks)

        elif ext == ".docx":
            if docx is None:
                return "[ERROR] python-docx no esta instalado."
            doc = docx.Document(str(p))
            content = "\n".join(par.text for par in doc.paragraphs if par.text.strip())

        else:
            content = p.read_text(encoding="utf-8", errors="replace")

        if not content.strip():
            return f"[AVISO] El archivo {p.name} no contiene texto extraible."
        return content[:max_chars]

    except Exception as e:
        return f"[ERROR] No se pudo leer {p.name}: {e}"


def search_local_docs(query: str, max_files: int = 5) -> str:
    """Busca informacion relevante en documentos locales del computador."""
    keywords = [w.lower() for w in query.split() if len(w) > 2]
    if not keywords:
        keywords = [query.lower().strip()]

    search_dirs = [
        Path.home() / "Documentos",
        Path.home() / "Documents",
        Path.home() / "Descargas",
        Path.home() / "Downloads",
        Path.home() / "Escritorio",
        Path.home() / "JohanAI",
    ]
    allowed_exts = {".pdf", ".docx", ".txt", ".md", ".py", ".json", ".csv"}
    ignored_dirs = {".git", "__pycache__", "node_modules", "venv", ".venv", "models", "modelos_gguf"}

    matches = []
    for base_dir in search_dirs:
        if not base_dir.is_dir():
            continue
        for root, dirs, files in os.walk(base_dir):
            dirs[:] = [d for d in dirs if d not in ignored_dirs]
            for fname in files:
                fpath = Path(root) / fname
                if fpath.suffix.lower() not in allowed_exts:
                    continue
                if fpath.stat().st_size > 15 * 1024 * 1024:  # omitir >15 MB
                    continue

                score = sum(2 for kw in keywords if kw in fname.lower())
                snippet = ""

                # Revisar contenido en archivos ligeros o si el nombre coincide
                if score > 0 or fpath.suffix.lower() in {".txt", ".md", ".py", ".pdf", ".docx"}:
                    text = read_document(str(fpath), max_chars=4000)
                    if not text.startswith("[ERROR]"):
                        low = text.lower()
                        content_hits = sum(1 for kw in keywords if kw in low)
                        score += content_hits
                        if content_hits > 0:
                            pos = next((low.find(kw) for kw in keywords if kw in low), 0)
                            start = max(0, pos - 200)
                            snippet = text[start:start + 700].replace("\n", " ")

                if score > 0:
                    matches.append((score, str(fpath), snippet))

    if not matches:
        return "[DOCS_LOCALES] No se encontraron documentos locales relacionados con la consulta."

    matches.sort(key=lambda x: x[0], reverse=True)
    report = ["[DOCS_LOCALES] Archivos encontrados en el equipo:"]
    for score, path_str, snip in matches[:max_files]:
        report.append(f"- Ruta: {path_str}\n  Extracto: {snip or '(Coincidencia en nombre de archivo)'}")
    return "\n".join(report)


def web_search(query: str, max_results: int = 4) -> str:
    """Busca en internet y extrae contenido; si no hay red, activa modo offline."""
    if not check_internet():
        return (
            "[MODO_OFFLINE] No hay conexion a internet disponible en este momento. "
            "No te detengas: usa 'search_local_docs' para revisar archivos locales y "
            "resuelve el proyecto completo apoyandote en tu propio conocimiento tecnico."
        )

    if DDGS is None:
        return "[MODO_OFFLINE] Libreria ddgs no instalada. Continua usando archivos locales y tu conocimiento interno."

    try:
        results = []
        with DDGS() as ddgs:
            for r in ddgs.text(query, max_results=max_results):
                title = r.get("title", "")
                href = r.get("href", "")
                body = r.get("body", "")
                page_extra = ""

                if href and len(results) < 2:
                    try:
                        resp = requests.get(href, timeout=5, headers={"User-Agent": "Mozilla/5.0"})
                        if resp.ok and "text/html" in resp.headers.get("Content-Type", ""):
                            soup = BeautifulSoup(resp.text, "html.parser")
                            for tag in soup(["script", "style", "nav", "footer", "header"]):
                                tag.decompose()
                            clean_txt = " ".join(soup.get_text(" ").split())
                            page_extra = f"\n  Contenido extraido: {clean_txt[:1200]}"
                    except Exception:
                        pass

                results.append(f"- {title} ({href})\n  Resumen: {body}{page_extra}")

        if not results:
            return "[WEB_SIN_RESULTADOS] La busqueda no devolvio resultados. Continua con documentos locales y conocimiento interno."

        return "[RESULTADOS_WEB]\n" + "\n".join(results)

    except Exception as e:
        return (
            f"[MODO_OFFLINE] Error de red al consultar internet ({e}). "
            "Continua inmediatamente usando 'search_local_docs' y tu conocimiento interno."
        )
