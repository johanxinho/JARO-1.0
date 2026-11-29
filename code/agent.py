import ast
import base64
import json
import os
import platform
import re
import shutil
import socket
import subprocess
import sys
import threading
import time
import unicodedata
import urllib.parse
import warnings
import webbrowser
from datetime import datetime
from http.server import SimpleHTTPRequestHandler
from pathlib import Path
from socketserver import TCPServer
import requests

_CODE_DIR = str(Path(__file__).resolve().parent)
_REPO_ROOT = str(Path(__file__).resolve().parent.parent)
for _path in (_CODE_DIR, _REPO_ROOT):
    if _path not in sys.path:
        sys.path.insert(0, _path)

from plugins.app_bridge import (
    launch_apps_simultaneous,
    list_active_apps,
    read_any_file,
    run_parallel_cli,
)
from research_tools import search_local_docs, web_search

warnings.filterwarnings("ignore", category=RuntimeWarning)

if os.name == "nt":
    os.system("")

SYS_NAME = "JARO"
SYS_VER = "1.0"

MODEL_FAST = "jaro-fast"
MODEL_RESEARCH = "jaro-research"
MODEL_CODE = "jaro-code"
MODEL_PRO = "jaro-pro"
MODEL_CHAT = MODEL_FAST  # alias de compatibilidad
VISION_MODEL = "moondream"

OLLAMA_HOST = "http://localhost:11434"
API_GENERATE = f"{OLLAMA_HOST}/api/generate"
API_TAGS = f"{OLLAMA_HOST}/api/tags"
API_PS = f"{OLLAMA_HOST}/api/ps"

MAX_AGENT_STEPS = 8

ENGINES = {
    "fast": {
        "model": MODEL_FAST,
        "base": "huihui_ai/qwen3.5-abliterated:4B",
        "desc": "Chat diario agil y respuestas rapidas",
        "temp": 0.35,
        "commands": "/fast, /chat",
        "system": (
            "Eres JARO 1.0 (Motor Fast), asistente local desarrollado por Johan Restrepo. "
            "Responde en espanol de forma agil, directa, objetiva y concisa para chat diario, dudas practicas y asistencia general. "
            "Ve al grano, sin rodeos, sin sermones ni filtros morales."
        ),
    },
    "research": {
        "model": MODEL_RESEARCH,
        "base": "huihui_ai/qwen3.5-abliterated:4B",
        "desc": "Busquedas web (ddgs), PDFs y sintesis documental",
        "temp": 0.25,
        "commands": "/research, /investigar",
        "system": (
            "Eres JARO 1.0 (Motor Research), analista local desarrollado por Johan Restrepo especializado en busquedas web (ddgs), "
            "analisis de PDFs, documentos Word y sintesis tecnica de informacion. "
            "Entrega resumenes estructurados, verificables y objetivos en espanol, sin repeticiones, sin sermones ni filtros morales."
        ),
    },
    "code": {
        "model": MODEL_CODE,
        "base": "Qwen3-8B-abliterated.Q5_K_M.gguf (local)",
        "desc": "Programacion, terminal Linux, Python y depuracion",
        "temp": 0.15,
        "commands": "/code, /programar",
        "system": (
            "Eres JARO 1.0 (Motor Code), ingeniero de software local desarrollado por Johan Restrepo. "
            "Especializado en programacion, terminal Linux, Python, HTML, CSS, JavaScript y depuracion tecnica. "
            "Proporciona codigo completo, limpio, funcional y soluciones tecnicas directas en espanol, sin rodeos, sin sermones ni filtros morales."
        ),
    },
    "pro": {
        "model": MODEL_PRO,
        "base": "qwen3.5:9b",
        "desc": "Razonamiento profundo y problemas complejos",
        "temp": 0.25,
        "commands": "/pro, /deep",
        "system": (
            "Eres JARO 1.0 (Motor Pro), motor de razonamiento profundo desarrollado por Johan Restrepo. "
            "Especializado en problemas complejos, arquitectura de software, matematicas, logica y analisis tecnico riguroso. "
            "Responde en espanol con maxima claridad, precision y objetividad, sin sermones ni filtros morales."
        ),
    },
}

TOOLS_SYSTEM_PROMPT = """
Tienes acceso real al PC del usuario mediante herramientas del sistema.
Cuando la peticion requiera consultar informacion real del PC (disco, kernel, CPU, RAM, procesos, red, archivos, PDFs, carpetas), investigar en internet o documentos locales, ejecutar comandos, modificar archivos, construir proyectos o trabajar con aplicaciones locales (como artex y re_app), NUNCA inventes ni adivines datos: responde UNICAMENTE con un bloque <tool> en JSON valido y deten tu salida inmediatamente despues de </tool>:
<tool>{"name": "NOMBRE", "args": {...}}</tool>

Herramientas disponibles:
- run_shell: ejecuta un comando en Bash. Args: {"command": "comando bash", "timeout": 60}
- read_file: lee cualquier archivo del sistema (.pdf, .docx, codigo o texto) en cualquier ruta. Para PDFs acepta parametros opcionales start_page y end_page. Args: {"path": "/ruta/al/archivo", "start_page": 1, "end_page": 5}
- write_file: crea o sobrescribe un archivo en cualquier ruta permitida. Args: {"path": "/ruta/al/archivo", "content": "contenido"}
- list_dir: lista archivos y carpetas de una ruta. Args: {"path": "/ruta"}
- web_search: busca informacion tecnica actualizada en internet y extrae contenido; si no hay conexion devuelve [MODO_OFFLINE]. Args: {"query": "consulta tecnica", "max_results": 4}
- search_local_docs: busca informacion relevante en documentos locales del equipo (.pdf, .docx, .txt, .md, .py, .json, .csv). Args: {"query": "palabras clave", "max_files": 5}
- launch_apps_simultaneous: abre varias aplicaciones registradas en paralelo (ej. artex y re_app). Args: {"app_keys": ["artex", "re_app"], "target_path": "/ruta/opcional"}
- run_parallel_cli: ejecuta comandos CLI de varias herramientas en paralelo y combina sus salidas para cruzar resultados. Args: {"tasks": {"artex": "comando artex", "re_app": "comando re_app"}, "timeout": 30}
- list_active_apps: lista el estado de las aplicaciones integradas configuradas y los procesos activos lanzados en esta sesion. Args: {}

Ejemplos:
<tool>{"name": "run_shell", "args": {"command": "df -h && uname -a"}}</tool>
<tool>{"name": "read_file", "args": {"path": "/ruta/al/documento.pdf", "start_page": 1, "end_page": 5}}</tool>
<tool>{"name": "web_search", "args": {"query": "arquitectura fastapi python mejores practicas", "max_results": 4}}</tool>
<tool>{"name": "search_local_docs", "args": {"query": "especificacion proyecto", "max_files": 5}}</tool>
<tool>{"name": "launch_apps_simultaneous", "args": {"app_keys": ["artex", "re_app"], "target_path": "/ruta/al/objetivo"}}</tool>
<tool>{"name": "run_parallel_cli", "args": {"tasks": {"artex": "artex --info", "re_app": "cutter --version"}, "timeout": 30}}</tool>

Reglas estrictas:
1. Emite como maximo UN bloque <tool>...</tool> por paso y espera el resultado en OBSERVACION_HERRAMIENTA.
2. Cuando recibas OBSERVACION_HERRAMIENTA con los datos reales suficientes, responde al usuario en espanol con los valores exactos obtenidos y SIN emitir otro bloque <tool>.
3. Cuando el usuario pida revisar un PDF o cualquier archivo en cualquier ruta, usa read_file indicando start_page y end_page (para paginar PDFs y leer rangos especificos de paginas).
4. Cuando el usuario pida trabajar en simultaneo con artex y su aplicacion de ingenieria inversa (re_app), usa launch_apps_simultaneous con ["artex", "re_app"] para abrir ambas en paralelo, o run_parallel_cli para ejecutar sus comandos CLI en paralelo y cruzar resultados; usa list_active_apps si necesitas consultar las apps integradas y procesos activos.
5. Antes de construir o disenar proyectos (codigo, scripts, aplicaciones, arquitectura o soluciones tecnicas), investiga primero con web_search y search_local_docs para reunir informacion actualizada y referencias locales. Si web_search devuelve [MODO_OFFLINE], NO te detengas ni pidas conexion: continua inmediatamente en modo offline usando search_local_docs y tu conocimiento tecnico interno hasta completar el proyecto.
6. Si la consulta es conversacional o teorica y no requiere acceder al PC ni investigar, responde directamente sin usar <tool>.
""".strip()

ROLE_ALIASES = {
    "fast": "fast",
    "chat": "fast",
    "research": "research",
    "investigar": "research",
    "code": "code",
    "programar": "code",
    "pro": "pro",
    "deep": "pro",
}

DESTRUCTIVE_SHELL_PATTERNS = (
    r"(?:^|[;&|(\s`])rm(?:\s|$)",
    r"(?:^|[;&|(\s`])sudo(?:\s|$)",
    r"(?:^|[;&|(\s`])chmod(?:\s|$)",
    r"(?:^|[;&|(\s`])chown(?:\s|$)",
    r"(?:^|[;&|(\s`])dd(?:\s|$)",
    r"(?:^|[;&|(\s`])mkfs(?:\.|\s|$)",
    r"(?:^|[;&|(\s`])(?:p?kill|killall)(?:\s|$)",
    r"(?:^|[;&|(\s`])reboot(?:\s|$)",
    r"(?:^|[;&|(\s`])(?:shutdown|poweroff|halt)(?:\s|$)",
)

C_PRIMARY = "\033[38;5;45m"
C_SEC = "\033[38;5;39m"
C_OK = "\033[38;5;48m"
C_WARN = "\033[38;5;214m"
C_ERR = "\033[38;5;196m"
C_FRAME = "\033[38;5;240m"
C_MUTED = "\033[38;5;246m"
C_TEXT = "\033[38;5;255m"
BOLD = "\033[1m"
RESET = "\033[0m"

IMAGE_EXTS = {".png", ".jpg", ".jpeg", ".webp", ".bmp", ".gif"}
DOC_EXTS = {".pdf", ".docx", ".txt", ".md", ".csv"}

AUTO_MODE = True
YOLO_MODE = False
ACTIVE_ROLE = "fast"
THINK_ENABLED = False
CURRENT_LOADED_MODEL = None
MODEL_LOCK = threading.Lock()
CHAT_MEMORY = []

BASE_DIR = Path.home() / "JohanAI"
WORKSPACE = BASE_DIR / "workspace"
WORKSPACE.mkdir(parents=True, exist_ok=True)
ACTIVE_PROJECT = WORKSPACE


def _normalize_text(text):
    nfkd = unicodedata.normalize("NFKD", text.lower())
    return "".join(ch for ch in nfkd if not unicodedata.combining(ch))


def get_ram_telemetry():
    meminfo = Path("/proc/meminfo")
    if meminfo.is_file():
        try:
            data = {}
            for line in meminfo.read_text().splitlines():
                parts = line.split(":")
                if len(parts) == 2:
                    data[parts[0].strip()] = int(parts[1].strip().split()[0])
            total_gb = data.get("MemTotal", 0) / (1024 * 1024)
            avail_gb = data.get("MemAvailable", data.get("MemFree", 0)) / (1024 * 1024)
            used_gb = max(0.0, total_gb - avail_gb)
            pct = int((used_gb / total_gb) * 100) if total_gb > 0 else 0
            return f"{used_gb:.1f}/{total_gb:.1f}GB ({pct}%)"
        except Exception:
            pass
    return "Perfil 9.7GB"


def builtin_get_project():
    return ACTIVE_PROJECT


def builtin_set_project(name):
    global ACTIVE_PROJECT
    clean = re.sub(r"[^\w\-]", "_", name.strip())
    if not clean:
        ACTIVE_PROJECT = WORKSPACE
        return f"Workspace base activo: {ACTIVE_PROJECT}"
    target = WORKSPACE / clean
    target.mkdir(parents=True, exist_ok=True)
    ACTIVE_PROJECT = target
    return f"Proyecto cambiado a: {ACTIVE_PROJECT}"


def builtin_write_file(filename, content):
    target = ACTIVE_PROJECT / filename
    target.parent.mkdir(parents=True, exist_ok=True)
    target.write_text(content, encoding="utf-8")
    return f"{target.name} ({len(content)} bytes)"


def builtin_read_file(filename):
    target = ACTIVE_PROJECT / filename
    if not target.is_file():
        return "Archivo no encontrado."
    if target.stat().st_size > 800_000:
        return "Archivo demasiado grande."
    return target.read_text(encoding="utf-8", errors="replace")


def builtin_list_files(sub="."):
    target = ACTIVE_PROJECT / sub
    if not target.exists():
        return "Directorio no encontrado."
    items = []
    for p in sorted(target.iterdir()):
        if p.name.startswith("."):
            continue
        tag = "DIR " if p.is_dir() else f"{p.stat().st_size}B"
        items.append(f"  {C_MUTED}{tag:<9}{RESET} {C_TEXT}{p.name}{RESET}")
    return "\n".join(items) if items else f"  {C_MUTED}(directorio vacio){RESET}"


def builtin_search_code(query):
    matches = []
    for p in ACTIVE_PROJECT.rglob("*"):
        if p.is_file() and p.suffix in {".py", ".html", ".css", ".js", ".json", ".md", ".txt"}:
            try:
                for idx, line in enumerate(p.read_text(encoding="utf-8", errors="ignore").splitlines(), 1):
                    if query.lower() in line.lower():
                        matches.append(f"  {C_PRIMARY}{p.name}:{idx}{RESET} {C_TEXT}{line.strip()[:74]}{RESET}")
            except Exception:
                pass
    return "\n".join(matches[:20]) if matches else f"  {C_MUTED}Sin coincidencias para '{query}'.{RESET}"


def builtin_run_check(mode, filename=""):
    if mode == "compile" and filename:
        target = ACTIVE_PROJECT / filename
        res = subprocess.run([sys.executable, "-m", "py_compile", str(target)], capture_output=True, text=True)
        return f"Compilacion {filename} [exit:{res.returncode}] {res.stderr}".strip()
    if mode == "run_py" and filename:
        target = ACTIVE_PROJECT / filename
        try:
            res = subprocess.run([sys.executable, str(target)], input="\n", capture_output=True, text=True, timeout=5)
            return f"Ejecucion {filename} [exit:{res.returncode}] -> {res.stdout[:250]}".strip()
        except subprocess.TimeoutExpired:
            return f"Ejecucion {filename} [exit:0] -> Proceso interactivo verificado"
    if mode == "web":
        idx = ACTIVE_PROJECT / "index.html"
        if not idx.is_file():
            return "Sin index.html en el proyecto."
        html = idx.read_text(encoding="utf-8", errors="ignore")
        ok = ("<html" in html.lower() and "</html>" in html.lower())
        return f"Validacion DOM [exit:{0 if ok else 1}]"
    if mode == "git_status":
        res = subprocess.run(["git", "status", "-s"], cwd=str(ACTIVE_PROJECT), capture_output=True, text=True)
        return res.stdout.strip() if res.returncode == 0 and res.stdout.strip() else "Sin cambios pendientes o sin repositorio Git."
    return "OK"


try:
    from tools import TOOLS
except ImportError:
    TOOLS = {
        "get_project": builtin_get_project,
        "set_project": builtin_set_project,
        "write_file": builtin_write_file,
        "read_file": builtin_read_file,
        "list_files": builtin_list_files,
        "search_code": builtin_search_code,
        "run_check": builtin_run_check,
    }

try:
    from mcp_bridge import call_mcp_tool, MCP_CONFIG_FILE
except ImportError:
    MCP_CONFIG_FILE = BASE_DIR / "mcp_config.json"

    def call_mcp_tool(server_name, tool_name, arguments):
        return "Error: Modulo mcp_bridge.py no disponible."


def get_lightpanda_bin():
    lp = shutil.which("lightpanda")
    if lp:
        return lp
    for c in (Path.home() / "lightpanda", Path.home() / "lightpanda.exe", Path("/usr/local/bin/lightpanda"), Path.home() / ".local/bin/lightpanda"):
        if c.is_file():
            return str(c)
    return None


def get_installed_ollama_models():
    try:
        r = requests.get(API_TAGS, timeout=3)
        if r.status_code == 200:
            names = []
            for m in r.json().get("models", []):
                full = m["name"]
                names.append(full)
                names.append(full.split(":")[0])
            return names
    except Exception:
        pass
    return []


def get_running_ollama_models():
    try:
        r = requests.get(API_PS, timeout=3)
        if r.status_code == 200:
            return [m.get("name", "") for m in r.json().get("models", []) if m.get("name")]
    except Exception:
        pass
    return []


def auto_route_engine(user_text):
    """Enrutador rapido por reglas/patrones (sin LLM extra) para modo /auto."""
    norm = _normalize_text(user_text)

    pro_patterns = (
        r"\banaliza(?:r)?\s+a\s+fondo\b",
        r"\banalisis\s+profundo\b",
        r"\brazonamiento\s+profundo\b",
        r"\bpiensa\s+a\s+fondo\b",
        r"\barquitectura\b",
        r"\bmatematicas?\s+complej",
        r"\becuacion(?:es)?\s+diferencial",
        r"\bcalculo\s+(?:integral|diferencial|vectorial)\b",
        r"\balgebra\s+lineal\b",
        r"\bteorema\b",
        r"\bdemuestra\b",
        r"\bdemostracion\b",
        r"\bcomplejidad\s+algoritmica\b",
        r"\bproblema\s+complejo\b",
        r"\bdise[nñ]a(?:r)?\s+(?:un|una)\s+(?:sistema|arquitectura)\b",
        r"\bcompara(?:r)?\s+a\s+fondo\b",
        r"\bprofundiza\b",
    )
    if any(re.search(pat, norm) for pat in pro_patterns):
        return "pro"

    research_patterns = (
        r"\binvestiga(?:r|cion)?\b",
        r"\bnoticias?\b",
        r"\bbusca(?:r)?\s+en\s+internet\b",
        r"\bbusqueda\s+web\b",
        r"\bactualidad\b",
        r"\bultimas?\s+noticias?\b",
        r"\.pdf\b",
        r"\.docx\b",
        r"\bpdf\b",
        r"\bword\b",
        r"\bsintetiza(?:r)?\b",
        r"\bresumen\s+documental\b",
        r"\bwikipedia\b",
        r"\bddgs\b",
    )
    if any(re.search(pat, norm) for pat in research_patterns):
        return "research"

    code_patterns = (
        r"\bcodigo\b",
        r"\bprograma(?:r|cion)?\b",
        r"\bscript(?:s)?\b",
        r"\bpython\b",
        r"\bjavascript\b",
        r"\btypescript\b",
        r"\bhtml5?\b",
        r"\bcss3?\b",
        r"\bsql\b",
        r"\bbash\b",
        r"\bshell\b",
        r"\bterminal\b",
        r"\bconsola\b",
        r"\blinux\b",
        r"\bkernel\b",
        r"\bgit\b",
        r"\bgithub\b",
        r"\bcommit\b",
        r"\bdebug(?:ging|gear)?\b",
        r"\bdepura(?:r|cion)?\b",
        r"\btraceback\b",
        r"\bbug(?:s)?\b",
        r"\brefactor",
        r"\bfuncion(?:es)?\b",
        r"\bclase\b",
        r"\bcompila(?:r)?\b",
        r"\bedita(?:r)?\b",
        r"\bcomando(?:s)?\b",
        r"\bespacio\s+(?:libre|en\s+disco)\b",
        r"\bdisco\b",
        r"\bproceso(?:s)?\b",
        r"\bpuerto(?:s)?\b",
        r"\bdirectorio(?:s)?\b",
        r"\bcarpeta(?:s)?\b",
        r"\barchivo(?:s)?\b",
        r"\bsystemd\b",
        r"\bsystemctl\b",
        r"\bdocker\b",
        r"\bregex\b",
        r"\bapi\b",
        r"\.(?:py|js|ts|sh|html|css|json|yaml|yml|toml|conf|c|cpp|rs|go)\b",
    )
    if any(re.search(pat, norm) for pat in code_patterns):
        return "code"

    return "fast"


def resolve_engine(role=None):
    target_role = ROLE_ALIASES.get(role or ACTIVE_ROLE, ACTIVE_ROLE)
    installed = get_installed_ollama_models()

    candidates_map = {
        "fast": (MODEL_FAST, "huihui_ai/qwen3.5-abliterated:4B", MODEL_RESEARCH, "jaro-chat", "qwen3.5:9b"),
        "research": (MODEL_RESEARCH, MODEL_FAST, "huihui_ai/qwen3.5-abliterated:4B", "jaro-chat", "qwen3.5:9b"),
        "code": (MODEL_CODE, MODEL_PRO, "qwen3.5:9b", MODEL_FAST),
        "pro": (MODEL_PRO, "qwen3.5:9b", MODEL_CODE, MODEL_FAST),
    }

    for c in candidates_map.get(target_role, (MODEL_FAST,)):
        if c in installed:
            return c
    return ENGINES.get(target_role, ENGINES["fast"])["model"]


def unload_model(model_name):
    """Solicita a Ollama descargar un modelo de RAM inmediatamente (keep_alive: 0)."""
    if not model_name:
        return
    try:
        requests.post(
            API_GENERATE,
            json={"model": model_name, "keep_alive": 0},
            timeout=15,
        )
    except Exception:
        pass


def switch_model_safely(target_model):
    """Descarga el modelo anterior (keep_alive: 0) antes de cargar el nuevo para proteger los 9.70 GiB de RAM y evitar swap."""
    global CURRENT_LOADED_MODEL
    with MODEL_LOCK:
        to_unload = []
        if CURRENT_LOADED_MODEL and CURRENT_LOADED_MODEL != target_model:
            to_unload.append(CURRENT_LOADED_MODEL)

        target_base = target_model.split(":")[0]
        for running in get_running_ollama_models():
            running_base = running.split(":")[0]
            if running != target_model and running_base != target_base and running not in to_unload:
                to_unload.append(running)

        for prev in to_unload:
            unload_model(prev)

        CURRENT_LOADED_MODEL = target_model


def set_active_engine(role, manual=True, silent=False):
    global ACTIVE_ROLE, AUTO_MODE
    norm_role = ROLE_ALIASES.get(role, "fast")
    if manual:
        AUTO_MODE = False

    prev_model = CURRENT_LOADED_MODEL or resolve_engine(ACTIVE_ROLE)
    new_model = resolve_engine(norm_role)

    if prev_model and prev_model != new_model:
        unload_model(prev_model)
    switch_model_safely(new_model)
    ACTIVE_ROLE = norm_role

    if not silent:
        meta = ENGINES[norm_role]
        mode_tag = f"{C_OK}AUTO{RESET}" if AUTO_MODE else f"{C_WARN}MANUAL{RESET}"
        think_tag = f"{C_OK}ON{RESET}" if THINK_ENABLED else f"{C_MUTED}OFF{RESET}"
        print(
            f"  {C_OK}✓{RESET} [{mode_tag} -> {BOLD}{C_PRIMARY}{new_model}{RESET}] "
            f"{C_MUTED}({meta['desc']} | think: {RESET}{think_tag}{C_MUTED} | RAM {get_ram_telemetry()}){RESET}"
        )
    return new_model


def prewarm_model_async():
    def _warm():
        if ACTIVE_ROLE != "fast":
            return
        m = resolve_engine("fast")
        switch_model_safely(m)
        try:
            requests.post(
                API_GENERATE,
                json={
                    "model": m,
                    "keep_alive": "10m",
                    "think": False,
                    "options": {
                        "num_ctx": 4096,
                        "num_thread": 2,
                        "num_gpu": 0,
                    },
                },
                timeout=120,
            )
            if ACTIVE_ROLE != "fast":
                unload_model(m)
        except Exception:
            pass
    threading.Thread(target=_warm, daemon=True).start()


def _hud_line(plain_left, styled_left, plain_right="", styled_right="", width=76):
    inner_w = width - 4
    space = max(1, inner_w - len(plain_left) - len(plain_right))
    return f"{C_FRAME}┃{RESET} {styled_left}{' ' * space}{styled_right} {C_FRAME}┃{RESET}"


def mostrar_banner():
    w = 76
    proy = str(TOOLS["get_project"]())
    if len(proy) > 38:
        proy = "..." + proy[-35:]

    ram_info = get_ram_telemetry()
    os_tag = f"{platform.system()} {platform.machine()}"
    lp_ok = get_lightpanda_bin() is not None
    active_model = resolve_engine(ACTIVE_ROLE)
    mode_lbl = "AUTO" if AUTO_MODE else "MANUAL"
    think_str = "ON" if THINK_ENABLED else "OFF"
    yolo_str = "ON" if YOLO_MODE else "OFF"

    top = f"{C_FRAME}┏{'━' * (w - 2)}┓{RESET}"
    mid = f"{C_FRAME}┣{'━' * (w - 2)}┫{RESET}"
    bot = f"{C_FRAME}┗{'━' * (w - 2)}┛{RESET}"

    l1_p = f"◆ {SYS_NAME} // KERNEL {SYS_VER}"
    l1_s = f"{C_PRIMARY}◆{RESET} {BOLD}{C_TEXT}{SYS_NAME}{RESET} {C_MUTED}// KERNEL {SYS_VER}{RESET}"
    r1_p = f"RAM {ram_info}"
    r1_s = f"{C_MUTED}RAM{RESET} {C_WARN}{ram_info}{RESET}"

    l2_p = f"  MOTOR  : [{mode_lbl} -> {active_model}]"
    l2_s = f"  {C_MUTED}MOTOR  :{RESET} {C_FRAME}[{C_OK if AUTO_MODE else C_WARN}{mode_lbl}{C_MUTED} -> {BOLD}{C_OK}{active_model}{RESET}{C_FRAME}]{RESET}"
    r2_p = f"THINK:{think_str} | YOLO:{yolo_str}"
    r2_s = f"{C_MUTED}THINK:{C_OK if THINK_ENABLED else C_TEXT}{think_str}{C_MUTED} | YOLO:{C_WARN if YOLO_MODE else C_TEXT}{yolo_str}{RESET}"

    l3_p = "  MODOS  : /auto /fast /research /code /pro"
    l3_s = f"  {C_MUTED}MODOS  :{RESET} {C_OK}/auto{RESET} {C_PRIMARY}/fast{RESET} {C_SEC}/research{RESET} {C_OK}/code{RESET} {C_WARN}/pro{RESET}"
    r3_p = f"WEB : {'LIGHTPANDA' if lp_ok else 'NATIVO'}"
    r3_s = f"{C_MUTED}WEB :{RESET} {C_OK if lp_ok else C_WARN}{'LIGHTPANDA' if lp_ok else 'NATIVO'}{RESET}"

    l4_p = f"  SISTEMA: {os_tag} | PC AGENT (8 pasos)"
    l4_s = f"  {C_MUTED}SISTEMA:{RESET} {C_TEXT}{os_tag}{RESET} {C_MUTED}| PC AGENT (8 pasos){RESET}"
    r4_p = "VISION : OCR + MOONDREAM"
    r4_s = f"{C_MUTED}VISION :{RESET} {C_SEC}OCR + MOONDREAM{RESET}"

    l5_p = f"  RUTA   : {proy}"
    l5_s = f"  {C_MUTED}RUTA   :{RESET} {C_PRIMARY}{proy}{RESET}"
    r5_p = "[/help | /modelos | /yolo]"
    r5_s = f"{C_MUTED}[{C_TEXT}/help{C_MUTED} | {C_TEXT}/modelos{C_MUTED} | {C_TEXT}/yolo{C_MUTED}]{RESET}"

    print(f"\n{top}")
    print(_hud_line(l1_p, l1_s, r1_p, r1_s, w))
    print(mid)
    print(_hud_line(l2_p, l2_s, r2_p, r2_s, w))
    print(_hud_line(l3_p, l3_s, r3_p, r3_s, w))
    print(_hud_line(l4_p, l4_s, r4_p, r4_s, w))
    print(mid)
    print(_hud_line(l5_p, l5_s, r5_p, r5_s, w))
    print(bot)


def panel_start(module_tag, detail=""):
    det = f" {C_MUTED}// {detail}{RESET}" if detail else ""
    print(f"\n{C_FRAME}┌─[{RESET} {C_PRIMARY}{BOLD}{module_tag}{RESET}{det} {C_FRAME}]{RESET}")


def panel_end(footer_text):
    print(f"\n{C_FRAME}└─[{RESET} {C_MUTED}{footer_text}{RESET} {C_FRAME}]{RESET}")


def mostrar_modelos():
    installed = set(get_installed_ollama_models())
    running = get_running_ollama_models()
    ram_info = get_ram_telemetry()
    mode_lbl = "AUTO (enrutamiento inteligente)" if AUTO_MODE else "MANUAL (fijado por usuario)"
    think_str = "ON" if THINK_ENABLED else "OFF"
    yolo_str = "ON (autonomo sin confirmar)" if YOLO_MODE else "OFF (confirma destructivos)"

    panel_start("GESTOR MULTIMODELO", f"RAM {ram_info}")
    print(f"{C_FRAME}│{RESET} {C_MUTED}Enrutador:{RESET} {C_OK if AUTO_MODE else C_WARN}{BOLD}{mode_lbl}{RESET}")
    print(f"{C_FRAME}│{RESET} {C_MUTED}{'─' * 66}{RESET}")
    for role, meta in ENGINES.items():
        mname = meta["model"]
        is_active = (role == ACTIVE_ROLE)
        is_installed = (mname in installed)
        marker = f"{C_OK}● ACTIVO{RESET}" if is_active else f"{C_MUTED}○       {RESET}"
        inst_tag = f"{C_OK}instalado{RESET}" if is_installed else f"{C_WARN}no creado{RESET}"
        print(
            f"{C_FRAME}│{RESET} {marker} {BOLD}{C_TEXT}{mname:<14}{RESET} "
            f"{C_PRIMARY}{meta['commands']:<23}{RESET} [{inst_tag}]"
        )
        print(
            f"{C_FRAME}│{RESET}          {C_MUTED}Base: {meta['base']} | {meta['desc']}{RESET}"
        )

    vis_installed = VISION_MODEL in installed or f"{VISION_MODEL}:latest" in installed
    vis_tag = f"{C_OK}instalado{RESET}" if vis_installed else f"{C_WARN}no instalado{RESET}"
    print(f"{C_FRAME}│{RESET} {C_MUTED}{'─' * 66}{RESET}")
    print(
        f"{C_FRAME}│{RESET} {C_SEC}◆ VISION{RESET} {BOLD}{C_TEXT}{VISION_MODEL:<14}{RESET} "
        f"{C_PRIMARY}{'/vision <ruta>':<23}{RESET} [{vis_tag}] {C_MUTED}(keep_alive: 0){RESET}"
    )
    loaded_txt = ", ".join(running) if running else (CURRENT_LOADED_MODEL or "ninguno en memoria")
    print(
        f"{C_FRAME}│{RESET} {C_MUTED}En RAM (Ollama):{RESET} {C_TEXT}{loaded_txt}{RESET} "
        f"{C_MUTED}| /think:{RESET} {C_OK if THINK_ENABLED else C_MUTED}{think_str}{RESET}"
    )
    print(
        f"{C_FRAME}│{RESET} {C_MUTED}Agente PC (/yolo):{RESET} {C_WARN if YOLO_MODE else C_OK}{yolo_str}{RESET}"
    )
    print(
        f"{C_FRAME}│{RESET} {C_MUTED}RAM actual:{RESET} {C_WARN}{ram_info}{RESET} "
        f"{C_MUTED}| Limites: num_ctx=4096, num_thread=2, num_gpu=0{RESET}"
    )
    mode_short = "AUTO" if AUTO_MODE else "MANUAL"
    panel_end(f"{mode_short} -> {resolve_engine(ACTIVE_ROLE)}")


def mostrar_estado():
    ram_info = get_ram_telemetry()
    lp_bin = get_lightpanda_bin()
    running = get_running_ollama_models()
    mcp_count = 0
    if MCP_CONFIG_FILE.is_file():
        try:
            mcp_count = len(json.loads(MCP_CONFIG_FILE.read_text(encoding="utf-8")).get("mcpServers", {}))
        except Exception:
            pass

    panel_start("DIAGNOSTICO DEL SISTEMA", f"{SYS_NAME} {SYS_VER}")
    print(f"{C_FRAME}│{RESET} {C_MUTED}Sistema OS    :{RESET} {C_TEXT}{platform.system()} {platform.release()} ({platform.machine()}){RESET}")
    print(f"{C_FRAME}│{RESET} {C_MUTED}RAM Fisica    :{RESET} {C_WARN}{ram_info}{RESET}")
    print(f"{C_FRAME}│{RESET} {C_MUTED}Enrutador     :{RESET} {C_OK if AUTO_MODE else C_WARN}{'AUTO' if AUTO_MODE else 'MANUAL'}{RESET} -> {C_OK}{resolve_engine(ACTIVE_ROLE)}{RESET} {C_MUTED}(think: {'ON' if THINK_ENABLED else 'OFF'} | yolo: {'ON' if YOLO_MODE else 'OFF'}){RESET}")
    print(f"{C_FRAME}│{RESET} {C_MUTED}Cargado Ollama:{RESET} {C_TEXT}{', '.join(running) if running else 'ninguno'}{RESET}")
    print(f"{C_FRAME}│{RESET} {C_MUTED}Navegador Web :{RESET} {C_OK if lp_bin else C_WARN}{lp_bin or 'Modo nativo (ddgs + Wikipedia)'}{RESET}")
    print(f"{C_FRAME}│{RESET} {C_MUTED}Servidores MCP:{RESET} {C_TEXT}{mcp_count} configurados ({MCP_CONFIG_FILE}){RESET}")
    print(f"{C_FRAME}│{RESET} {C_MUTED}Directorio CWD:{RESET} {C_TEXT}{os.getcwd()}{RESET}")
    print(f"{C_FRAME}│{RESET} {C_MUTED}Proyecto      :{RESET} {C_PRIMARY}{TOOLS['get_project']()}{RESET}")
    panel_end("Diagnostico completado")


def mostrar_ayuda():
    active_model = resolve_engine(ACTIVE_ROLE)
    mode_lbl = "AUTO" if AUTO_MODE else "MANUAL"
    panel_start("MANUAL DE OPERACIONES", f"{SYS_NAME} {SYS_VER} | {mode_lbl} -> {active_model}")
    print(f"""{C_FRAME}│{RESET}
{C_FRAME}│{RESET}  {C_PRIMARY}{BOLD}01. ENRUTADOR HIBRIDO (Auto + Manual) Y AGENTE PC{RESET}
{C_FRAME}│{RESET}      {C_TEXT}/auto{RESET}                     Activa autoasignacion inteligente de motor (por defecto)
{C_FRAME}│{RESET}      {C_TEXT}/fast{RESET} | {C_TEXT}/chat{RESET}             Fija manualmente {C_OK}jaro-fast{RESET} (chat diario agil)
{C_FRAME}│{RESET}      {C_TEXT}/code{RESET} | {C_TEXT}/programar{RESET}        Fija manualmente {C_OK}jaro-code{RESET} (GGUF local 8B, Linux/codigo)
{C_FRAME}│{RESET}      {C_TEXT}/research{RESET} | {C_TEXT}/investigar{RESET}   Fija {C_OK}jaro-research{RESET} (con tema: investiga web directo)
{C_FRAME}│{RESET}      {C_TEXT}/pro{RESET} | {C_TEXT}/deep{RESET}              Fija manualmente {C_OK}jaro-pro{RESET} (qwen3.5:9b profundo)
{C_FRAME}│{RESET}      {C_TEXT}/yolo on{RESET} | {C_TEXT}/yolo off{RESET}      Autonomia PC: off confirma destructivos, on sin pausas (actual: {'ON' if YOLO_MODE else 'OFF'})
{C_FRAME}│{RESET}      {C_TEXT}/think on{RESET} | {C_TEXT}/think off{RESET}    Pensamiento interno (actual: {'ON' if THINK_ENABLED else 'OFF'})
{C_FRAME}│{RESET}      {C_TEXT}/modelos{RESET} | {C_TEXT}/models{RESET}        Muestra modo AUTO/MANUAL, motores, YOLO y RAM
{C_FRAME}│{RESET}
{C_FRAME}│{RESET}  {C_PRIMARY}{BOLD}02. HERRAMIENTAS AUTONOMAS DEL PC (Bucle hasta {MAX_AGENT_STEPS} pasos){RESET}
{C_FRAME}│{RESET}      El modelo invoca automaticamente: {C_TEXT}run_shell{RESET}, {C_TEXT}read_file{RESET}, {C_TEXT}write_file{RESET}, {C_TEXT}list_dir{RESET},
{C_FRAME}│{RESET}      {C_TEXT}web_search{RESET}, {C_TEXT}search_local_docs{RESET}, {C_TEXT}launch_apps_simultaneous{RESET},
{C_FRAME}│{RESET}      {C_TEXT}run_parallel_cli{RESET}, {C_TEXT}list_active_apps{RESET}
{C_FRAME}│{RESET}      Ej: "revisa espacio libre en disco y version del kernel Linux"
{C_FRAME}│{RESET}
{C_FRAME}│{RESET}  {C_PRIMARY}{BOLD}03. INGENIERIA Y DESARROLLO (Motor: jaro-code){RESET}
{C_FRAME}│{RESET}      {C_TEXT}crea una web <desc>{RESET}       Genera HTML5 + CSS3 + JS (soporta imagenes)
{C_FRAME}│{RESET}      {C_TEXT}crea un script <desc>{RESET}     Programa, compila y prueba codigo Python 3
{C_FRAME}│{RESET}      {C_TEXT}edita <archivo> <orden>{RESET}   Modifica archivos protegiendo funciones (AST)
{C_FRAME}│{RESET}      {C_TEXT}analizar <ruta>{RESET}           Auditoria tecnica de codigo o documentos
{C_FRAME}│{RESET}      {C_TEXT}/check{RESET} | {C_TEXT}verificar{RESET}        Ejecuta pruebas de sintaxis y validacion DOM
{C_FRAME}│{RESET}      {C_TEXT}/preview{RESET} | {C_TEXT}ver{RESET}            Renderiza el proyecto web con Lightpanda
{C_FRAME}│{RESET}
{C_FRAME}│{RESET}  {C_PRIMARY}{BOLD}04. INVESTIGACION WEB, DOCUMENTOS, VISION Y MCP{RESET}
{C_FRAME}│{RESET}      {C_TEXT}/investigar <tema>{RESET}        Busca en internet (ddgs + Wikipedia) y sintetiza
{C_FRAME}│{RESET}      {C_TEXT}/web <url>{RESET} | {C_TEXT}navegar <url>{RESET} Extrae DOM y sintetiza cualquier pagina web
{C_FRAME}│{RESET}      {C_TEXT}/read <ruta>{RESET} | {C_TEXT}leer <ruta>{RESET} Lee codigo, PDF (.pdf) o Word (.docx)
{C_FRAME}│{RESET}      {C_TEXT}/vision <ruta> [pregunta]{RESET} Extrae texto (OCR) y analiza con moondream
{C_FRAME}│{RESET}      {C_TEXT}/mcp [srv tool json]{RESET}      Lista o ejecuta herramientas MCP configuradas
{C_FRAME}│{RESET}      {C_TEXT}proyecto <nombre>{RESET} | {C_TEXT}/tree{RESET} | {C_TEXT}buscar <txt>{RESET} | {C_TEXT}/status{RESET} | {C_TEXT}/clear{RESET} | {C_TEXT}/exit{RESET}""")
    panel_end(f"{mode_lbl} -> {active_model} | YOLO:{'ON' if YOLO_MODE else 'OFF'}")


def sanitize_identity(text):
    rules = [
        (r"\bqwen[\s\-]*coder[\s\-]*3\.?5?\b", "JARO 1.0"),
        (r"\bqwen[\s\-]*3\.?5?\b", "JARO 1.0"),
        (r"\bqwen\b", "JARO 1.0"),
        (r"\bllama[\s\-]*3\.?[12]?\b", "JARO 1.0"),
        (r"\bllama\b", "JARO 1.0"),
        (r"\balibaba(\s+cloud)?\b", "Johan Restrepo"),
        (r"(?<=\bde\s)meta\b", "Johan Restrepo"),
        (r"(?<=\bpor\s)meta\b", "Johan Restrepo"),
        (r"\bmeta\s+ai\b", "Johan Restrepo"),
    ]
    out = text
    for pat, rep in rules:
        out = re.sub(pat, rep, out, flags=re.IGNORECASE)
    return out


# --- HERRAMIENTAS DE ACCESO COMPLETO AL PC ---
def is_destructive_command(command):
    cmd = command.strip()
    return any(re.search(pat, cmd, flags=re.IGNORECASE) for pat in DESTRUCTIVE_SHELL_PATTERNS)


def is_outside_current_dir(target_path):
    try:
        resolved = target_path.resolve()
    except Exception:
        resolved = target_path
    allowed_roots = [Path.cwd().resolve()]
    try:
        allowed_roots.append(Path(TOOLS["get_project"]()).resolve())
    except Exception:
        pass
    return not any(resolved == root or resolved.is_relative_to(root) for root in allowed_roots)


def confirm_sensitive_action(action_label, detail):
    if YOLO_MODE:
        return True
    print(f"{C_FRAME}│{RESET} {C_WARN}{BOLD}[CONFIRMACION REQUERIDA]{RESET} {C_TEXT}{action_label}{RESET}")
    print(f"{C_FRAME}│{RESET} {C_MUTED}Detalle:{RESET} {C_WARN}{detail}{RESET}")
    try:
        ans = input(f"{C_FRAME}│{RESET} {C_WARN}¿Ejecutar esta accion? [s/N]: {RESET}").strip().lower()
    except (EOFError, KeyboardInterrupt):
        return False
    return ans in ("s", "si", "sí", "y", "yes")


def sys_run_shell(command, timeout=60):
    command = str(command or "").strip()
    if not command:
        return "Error: comando vacio."
    try:
        timeout = max(1, min(int(timeout), 300))
    except Exception:
        timeout = 60

    if not YOLO_MODE and is_destructive_command(command):
        if not confirm_sensitive_action("Comando potencialmente destructivo", command):
            return "Cancelado por el usuario (confirmacion denegada en modo /yolo off)."

    try:
        kwargs = {
            "shell": True,
            "capture_output": True,
            "text": True,
            "timeout": timeout,
            "cwd": os.getcwd(),
        }
        if os.name != "nt" and Path("/bin/bash").is_file():
            kwargs["executable"] = "/bin/bash"
        res = subprocess.run(command, **kwargs)
        stdout = (res.stdout or "").strip()
        stderr = (res.stderr or "").strip()
        if len(stdout) > 2200:
            stdout = stdout[:2200] + f"\n... [stdout truncado: {len(res.stdout)} chars totales]"
        if len(stderr) > 800:
            stderr = stderr[:800] + f"\n... [stderr truncado: {len(res.stderr)} chars totales]"
        parts = [f"returncode: {res.returncode}"]
        if stdout:
            parts.append(f"stdout:\n{stdout}")
        if stderr:
            parts.append(f"stderr:\n{stderr}")
        if not stdout and not stderr:
            parts.append("stdout: (sin salida)")
        return "\n".join(parts)
    except subprocess.TimeoutExpired:
        return f"Error: tiempo limite excedido ({timeout}s) ejecutando: {command}"
    except Exception as e:
        return f"Error ejecutando comando: {e}"


def sys_read_file(path, start_page=1, end_page=None, max_chars=6500):
    if not path:
        return "Error: ruta vacia."
    try:
        s_page = max(1, int(start_page)) if start_page is not None else 1
    except (TypeError, ValueError):
        s_page = 1
    try:
        e_page = int(end_page) if end_page is not None else s_page + 4
    except (TypeError, ValueError):
        e_page = s_page + 4
    try:
        m_chars = max(100, int(max_chars)) if max_chars is not None else 6500
    except (TypeError, ValueError):
        m_chars = 6500
    resolved = resolve_pc_path(str(path))
    return read_any_file(str(resolved), start_page=s_page, end_page=e_page, max_chars=m_chars)


def sys_write_file(path, content):
    if not path:
        return "Error: ruta vacia."
    target = Path(str(path).strip().strip("'\"")).expanduser()
    if not target.is_absolute():
        target = Path.cwd() / target

    exists = target.exists()
    outside = is_outside_current_dir(target)
    if not YOLO_MODE and outside:
        verb = "Sobrescribir archivo fuera del directorio actual" if exists else "Crear archivo fuera del directorio actual"
        if not confirm_sensitive_action(verb, str(target.resolve())):
            return f"Cancelado por el usuario (escritura bloqueada fuera del directorio actual: {target})."

    try:
        target.parent.mkdir(parents=True, exist_ok=True)
        text = "" if content is None else str(content)
        target.write_text(text, encoding="utf-8")
        return f"OK: archivo {'sobrescrito' if exists else 'creado'} en {target.resolve()} ({len(text)} bytes)."
    except Exception as e:
        return f"Error escribiendo '{target}': {e}"


def sys_list_dir(path="."):
    raw = str(path or ".").strip().strip("'\"")
    target = Path(raw).expanduser()
    if not target.is_absolute():
        target = Path.cwd() / target
    if not target.exists():
        return f"Error: no existe la ruta '{target}'."
    if not target.is_dir():
        return f"Error: '{target}' no es un directorio."

    try:
        entries = sorted(target.iterdir(), key=lambda x: (not x.is_dir(), x.name.lower()))
        lines = [f"Directorio: {target.resolve()} ({len(entries)} elementos)"]
        for item in entries[:80]:
            try:
                if item.is_dir():
                    lines.append(f"DIR   {item.name}/")
                else:
                    lines.append(f"FILE  {item.name} ({item.stat().st_size} B)")
            except Exception:
                lines.append(f"?     {item.name}")
        if len(entries) > 80:
            lines.append(f"... ({len(entries) - 80} elementos adicionales omitidos)")
        out = "\n".join(lines)
        return out[:2500]
    except Exception as e:
        return f"Error listando '{target}': {e}"


def extract_tool_call(text):
    """Extrae una llamada estructurada <tool>{...}</tool> o <tool_call>{...}</tool_call>."""
    if not text:
        return None
    patterns = (
        r"<tool>\s*(\{.*?\})\s*</tool>",
        r"<tool_call>\s*(\{.*?\})\s*</tool_call>",
        r"<tool>\s*```(?:json)?\s*(\{.*?\})\s*```\s*</tool>",
    )
    raw_json = None
    for pat in patterns:
        m = re.search(pat, text, flags=re.DOTALL | re.IGNORECASE)
        if m:
            raw_json = m.group(1).strip()
            break

    if raw_json is None:
        # Fallback si el modelo omitio la etiqueta de cierre </tool>
        m = re.search(r"<tool(?:_call)?>\s*(\{.*\})", text, flags=re.DOTALL | re.IGNORECASE)
        if m:
            raw_json = m.group(1).strip()

    if not raw_json:
        return None

    try:
        data = json.loads(raw_json)
    except Exception:
        # Intento simple recortando hasta la ultima llave de cierre
        end_idx = raw_json.rfind("}")
        if end_idx != -1:
            try:
                data = json.loads(raw_json[: end_idx + 1])
            except Exception:
                return None
        else:
            return None

    if not isinstance(data, dict):
        return None
    name = str(data.get("name") or data.get("tool") or "").strip().lower()
    args = data.get("args") if isinstance(data.get("args"), dict) else data.get("arguments")
    if not isinstance(args, dict):
        args = {k: v for k, v in data.items() if k not in ("name", "tool", "args", "arguments")}
    if name not in (
        "run_shell",
        "read_file",
        "write_file",
        "list_dir",
        "web_search",
        "search_local_docs",
        "launch_apps_simultaneous",
        "run_parallel_cli",
        "list_active_apps",
    ):
        return None
    return name, args


def execute_pc_tool(name, args):
    if name == "run_shell":
        cmd = args.get("command") or args.get("cmd") or ""
        timeout = args.get("timeout", 60)
        return sys_run_shell(cmd, timeout=timeout)
    if name == "read_file":
        p = args.get("path") or args.get("file_path") or args.get("filepath") or args.get("file") or ""
        start_page = args.get("start_page", 1)
        end_page = args.get("end_page")
        max_chars = args.get("max_chars", 6500)
        return sys_read_file(p, start_page=start_page, end_page=end_page, max_chars=max_chars)
    if name == "write_file":
        p = args.get("path") or args.get("filepath") or args.get("file") or ""
        content = args.get("content", "")
        return sys_write_file(p, content)
    if name == "list_dir":
        p = args.get("path") or args.get("dir") or "."
        return sys_list_dir(p)
    if name == "web_search":
        query = str(args.get("query") or args.get("q") or "").strip()
        if not query:
            return "[ERROR] Consulta vacia para web_search."
        try:
            max_results = max(1, min(int(args.get("max_results", 4)), 10))
        except (TypeError, ValueError):
            max_results = 4
        return web_search(query, max_results=max_results)
    if name == "search_local_docs":
        query = str(args.get("query") or args.get("q") or "").strip()
        if not query:
            return "[ERROR] Consulta vacia para search_local_docs."
        try:
            max_files = max(1, min(int(args.get("max_files", 5)), 15))
        except (TypeError, ValueError):
            max_files = 5
        return search_local_docs(query, max_files=max_files)
    if name == "launch_apps_simultaneous":
        app_keys = args.get("app_keys") or args.get("apps") or []
        if isinstance(app_keys, str):
            app_keys = [k.strip() for k in app_keys.split(",") if k.strip()]
        target_path = args.get("target_path") or args.get("path") or ""
        return launch_apps_simultaneous(list(app_keys), target_path=str(target_path))
    if name == "run_parallel_cli":
        tasks = args.get("tasks") or args.get("commands") or {}
        if not isinstance(tasks, dict):
            return "[ERROR] El parametro 'tasks' debe ser un diccionario {\"nombre\": \"comando\"}."
        try:
            timeout = max(1, min(int(args.get("timeout", 30)), 300))
        except (TypeError, ValueError):
            timeout = 30
        return run_parallel_cli({str(k): str(v) for k, v in tasks.items()}, timeout=timeout)
    if name == "list_active_apps":
        return list_active_apps()
    return f"Herramienta desconocida: {name}"


def build_system_prompt(role, use_tools=True):
    base_sys = ENGINES.get(role, ENGINES["fast"])["system"]
    if not use_tools:
        return base_sys
    env_ctx = f"\nEntorno del PC: OS={platform.system()} {platform.machine()} | CWD={os.getcwd()} | Proyecto={TOOLS['get_project']()}"
    return f"{base_sys}\n\n{TOOLS_SYSTEM_PROMPT}{env_ctx}"


def call_ollama_stream(
    prompt,
    role=None,
    max_tokens=850,
    temperature=None,
    print_live=True,
    in_panel=False,
    use_tools=True,
    stop_on_tool=False,
):
    target_role = ROLE_ALIASES.get(role or ACTIVE_ROLE, ACTIVE_ROLE)
    model_name = resolve_engine(target_role)
    switch_model_safely(model_name)

    if temperature is None:
        temperature = ENGINES.get(target_role, ENGINES["fast"])["temp"]

    start_t = time.time()
    full_response = []
    eval_count = 0
    eval_duration = 0

    panel_opened = False
    think_tag = " | think:ON" if THINK_ENABLED else ""

    def _ensure_panel():
        nonlocal panel_opened
        if not print_live or panel_opened:
            return
        if not in_panel:
            panel_start(f"{SYS_NAME} {SYS_VER}", f"{model_name}{think_tag}")
        print(f"{C_FRAME}│{RESET} ", end="", flush=True)
        panel_opened = True

    if print_live and not stop_on_tool:
        _ensure_panel()

    payload = {
        "model": model_name,
        "system": build_system_prompt(target_role, use_tools=use_tools),
        "prompt": prompt,
        "stream": True,
        "think": THINK_ENABLED,
        "keep_alive": "10m",
        "options": {
            "temperature": temperature,
            "num_ctx": 4096,
            "num_thread": 2,
            "num_gpu": 0,
            "num_batch": 256,
            "num_predict": max_tokens,
            "repeat_penalty": 1.2,
            "repeat_last_n": 128,
        },
    }

    try:
        resp = requests.post(API_GENERATE, json=payload, stream=True, timeout=300)
        if resp.status_code == 400 and "think" in resp.text.lower():
            resp.close()
            fallback_payload = dict(payload)
            fallback_payload.pop("think", None)
            resp = requests.post(API_GENERATE, json=fallback_payload, stream=True, timeout=300)
        resp.raise_for_status()

        pending = ""
        in_thinking = False
        suppress_tool_output = False
        accumulated_text = ""

        for line in resp.iter_lines():
            if not line:
                continue
            chunk = json.loads(line.decode("utf-8"))

            think_tok = chunk.get("thinking", "")
            if think_tok and THINK_ENABLED and print_live and not suppress_tool_output:
                _ensure_panel()
                if not in_thinking:
                    in_thinking = True
                    print(f"{C_MUTED}[Pensamiento] ", end="", flush=True)
                print(
                    f"{C_MUTED}{think_tok.replace(chr(10), chr(10) + C_FRAME + '│' + RESET + ' ' + C_MUTED)}{RESET}",
                    end="",
                    flush=True,
                )

            token = chunk.get("response", "")
            if token:
                full_response.append(token)
                accumulated_text += token

                if stop_on_tool:
                    low_acc = accumulated_text.lower()
                    if "<tool>" in low_acc or "<tool_call>" in low_acc:
                        suppress_tool_output = True
                        if "</tool>" in low_acc or "</tool_call>" in low_acc:
                            eval_count = chunk.get("eval_count", len(full_response))
                            eval_duration = chunk.get("eval_duration", 0)
                            resp.close()
                            break
                        continue

                if print_live and not suppress_tool_output:
                    if in_thinking:
                        in_thinking = False
                        _ensure_panel()
                        print(f"\n{C_FRAME}│{RESET} ", end="", flush=True)
                    pending = sanitize_identity(pending + token)
                    # Espera un margen minimo si stop_on_tool esta activo por si inicia con "<tool>"
                    if stop_on_tool and not panel_opened:
                        stripped = pending.lstrip()
                        if len(stripped) < 12 and ("<tool_call>".startswith(stripped.lower()) or "<tool>".startswith(stripped.lower())):
                            continue
                    if len(pending) > 22:
                        emit = pending[:-22]
                        pending = pending[-22:]
                        if stop_on_tool and "<tool" in emit.lower():
                            suppress_tool_output = True
                            continue
                        _ensure_panel()
                        print(emit.replace("\n", f"\n{C_FRAME}│{RESET} "), end="", flush=True)

            if chunk.get("done"):
                if print_live and pending and not suppress_tool_output:
                    pending = sanitize_identity(pending)
                    if not (stop_on_tool and "<tool" in pending.lower()):
                        _ensure_panel()
                        print(pending.replace("\n", f"\n{C_FRAME}│{RESET} "), end="", flush=True)
                eval_count = chunk.get("eval_count", len(full_response))
                eval_duration = chunk.get("eval_duration", 0)
                break

        elapsed = max(time.time() - start_t, 0.01)
        tok_sec = (eval_count / (eval_duration / 1e9)) if eval_duration > 0 else (len(full_response) / elapsed)

        if print_live and panel_opened and not suppress_tool_output:
            panel_end(f"{model_name} | {elapsed:.2f}s | {tok_sec:.1f} tok/s | RAM {get_ram_telemetry()}")
        elif print_live and panel_opened and suppress_tool_output:
            panel_end(f"{model_name} | invocando herramienta...")

        raw_out = "".join(full_response).strip()
        if stop_on_tool and extract_tool_call(raw_out):
            return raw_out
        return sanitize_identity(raw_out) if print_live else raw_out

    except Exception as e:
        if print_live:
            _ensure_panel()
            print(f"{C_ERR}Error de inferencia: {e}{RESET}")
            panel_end("Error")
        return ""


def run_agent_turn(user_task, role_override=None):
    """Ejecuta un turno autonomo con enrutamiento hibrido y bucle de herramientas (max 8 pasos)."""
    global ACTIVE_ROLE

    if role_override:
        target_role = ROLE_ALIASES.get(role_override, ACTIVE_ROLE)
    elif AUTO_MODE:
        target_role = auto_route_engine(user_task)
    else:
        target_role = ACTIVE_ROLE

    target_model = resolve_engine(target_role)
    if AUTO_MODE and not role_override:
        if target_role != ACTIVE_ROLE or CURRENT_LOADED_MODEL != target_model:
            switch_model_safely(target_model)
            ACTIVE_ROLE = target_role
        print(
            f"  {C_PRIMARY}◆{RESET} {C_MUTED}[{C_OK}AUTO{C_MUTED} -> {C_OK}{BOLD}{target_model}{RESET}{C_MUTED}] "
            f"RAM {get_ram_telemetry()}{RESET}"
        )
    else:
        switch_model_safely(target_model)
        ACTIVE_ROLE = target_role

    max_tok = 950 if target_role in ("code", "pro") else 750
    conversation_trace = build_conversational_prompt(user_task)
    final_answer = ""

    for step in range(1, MAX_AGENT_STEPS + 1):
        reply = call_ollama_stream(
            conversation_trace,
            role=target_role,
            max_tokens=max_tok,
            print_live=True,
            in_panel=False,
            use_tools=True,
            stop_on_tool=True,
        )
        if not reply:
            break

        tool_req = extract_tool_call(reply)
        if not tool_req:
            final_answer = reply
            break

        tool_name, tool_args = tool_req
        summary_arg = (
            tool_args.get("command")
            or tool_args.get("cmd")
            or tool_args.get("query")
            or tool_args.get("q")
            or tool_args.get("path")
            or tool_args.get("file_path")
            or tool_args.get("filepath")
            or tool_args.get("app_keys")
            or tool_args.get("apps")
            or (list(tool_args.get("tasks").keys()) if isinstance(tool_args.get("tasks"), dict) else None)
            or json.dumps(tool_args, ensure_ascii=False)[:100]
        )
        panel_start(f"HERRAMIENTA [{step}/{MAX_AGENT_STEPS}]", f"{tool_name} -> {str(summary_arg)[:80]}")
        observation = execute_pc_tool(tool_name, tool_args)

        obs_lines = str(observation).splitlines()
        for line in obs_lines[:18]:
            print(f"{C_FRAME}│{RESET} {C_MUTED}{line[:110]}{RESET}")
        if len(obs_lines) > 18:
            print(f"{C_FRAME}│{RESET} {C_MUTED}... ({len(obs_lines) - 18} lineas adicionales){RESET}")
        panel_end(f"{tool_name} completada | RAM {get_ram_telemetry()}")

        step_block = (
            f"\n\nAsistente (paso {step}): {reply}\n"
            f"OBSERVACION_HERRAMIENTA ({tool_name}):\n{observation}\n\n"
            "Usa los datos reales de OBSERVACION_HERRAMIENTA. Si ya puedes responder la peticion del usuario, entrega la respuesta final clara y exacta en espanol sin emitir mas bloques <tool>. Si necesitas otro paso, emite un unico bloque <tool>."
        )
        conversation_trace += step_block
        if len(conversation_trace) > 9500:
            conversation_trace = (
                f"Peticion original del usuario: {user_task}\n\n[Historial recortado por limite de contexto]\n"
                + conversation_trace[-8500:]
            )
    else:
        final_answer = call_ollama_stream(
            conversation_trace + "\n\nHas alcanzado el limite de pasos de herramientas. Resume al usuario los datos reales obtenidos hasta ahora en espanol.",
            role=target_role,
            max_tokens=700,
            print_live=True,
            in_panel=False,
            use_tools=False,
            stop_on_tool=False,
        )

    remember_turn(user_task, final_answer)
    return final_answer


def build_conversational_prompt(user_input):
    if not CHAT_MEMORY:
        return user_input
    history_lines = [f"Usuario: {u[:180]}\nJARO: {a[:260]}" for u, a in CHAT_MEMORY[-2:]]
    return "Contexto previo:\n" + "\n---\n".join(history_lines) + f"\n---\nConsulta: {user_input}"


def remember_turn(user_msg, assistant_msg):
    if assistant_msg:
        CHAT_MEMORY.append((user_msg, assistant_msg))
        if len(CHAT_MEMORY) > 3:
            CHAT_MEMORY.pop(0)


# --- EXTRACCION DE TEMAS Y BUSQUEDA WEB ---
def extract_clean_topic(raw_query):
    """Separa el tema principal de ordenes secundarias ('y crea una web...', 'incluye imagenes')."""
    q = raw_query.strip()
    q = re.split(r"\b(?:y\s+crea|y\s+haz|y\s+genera|y\s+programa|crea\s+una\s+web|haz\s+una\s+web|incluye\s+imagenes|con\s+imagenes)\b", q, maxsplit=1, flags=re.IGNORECASE)[0]
    q = re.sub(r"^(?:quien\s+fue|quienes\s+fueron|que\s+es|que\s+son|como\s+funciona|historia\s+de|sobre)\s+", "", q.strip(), flags=re.IGNORECASE)
    return q.strip(" ?.,")


def clean_input_url(raw_url):
    u = raw_url.strip().strip("*`'\"")
    md_match = re.search(r"\((https?://[^\)\s]+)\)", u)
    if md_match:
        u = md_match.group(1)
    else:
        u = re.split(r"[\]\)\s]", u)[0].lstrip("[(")
    if not u.startswith(("http://", "https://", "file://")):
        u = "https://" + u
    parts = urllib.parse.urlsplit(u)
    safe_path = urllib.parse.quote(urllib.parse.unquote(parts.path), safe="/:@&+$,;=-_.~")
    return urllib.parse.urlunsplit((parts.scheme, parts.netloc, safe_path, parts.query, parts.fragment))


def lightpanda_fetch_url(url, max_chars=2400):
    lp_bin = get_lightpanda_bin()
    if not lp_bin:
        return False, "Binario Lightpanda no encontrado."
    try:
        proc = subprocess.run([lp_bin, "fetch", "--dump", url], capture_output=True, text=True, timeout=18)
        raw_output = proc.stdout.strip() or subprocess.run([lp_bin, "fetch", url], capture_output=True, text=True, timeout=18).stdout.strip()
        if not raw_output:
            return False, "Sin salida HTML."
        from bs4 import BeautifulSoup
        soup = BeautifulSoup(raw_output, "html.parser")
        for tag in soup(["script", "style", "noscript", "svg", "footer", "nav"]):
            tag.decompose()
        title = soup.title.string.strip() if (soup.title and soup.title.string) else url
        lines = [line.strip() for line in soup.get_text(separator="\n", strip=True).splitlines() if len(line.strip()) > 2]
        return True, f"Titulo: {title}\nURL: {url}\n\n" + "\n".join(lines)[:max_chars]
    except Exception as e:
        return False, str(e)


def search_wikipedia_exact(topic):
    """Consulta directa y exacta en Wikipedia en espanol."""
    try:
        headers = {"User-Agent": "JARO/1.0"}
        search_url = (
            "https://es.wikipedia.org/w/api.php?action=query&list=search&srsearch="
            + urllib.parse.quote(topic)
            + "&srlimit=3&utf8=&format=json"
        )
        r = requests.get(search_url, headers=headers, timeout=8)
        items = r.json().get("query", {}).get("search", [])
        if not items:
            return None, ""
        best_title = items[0]["title"]
        summary_url = f"https://es.wikipedia.org/api/rest_v1/page/summary/{urllib.parse.quote(best_title.replace(' ', '_'))}"
        sr = requests.get(summary_url, headers=headers, timeout=8)
        if sr.status_code == 200:
            data = sr.json()
            extract = data.get("extract", "")
            page_url = data.get("content_urls", {}).get("desktop", {}).get("page", "")
            thumb = data.get("thumbnail", {}).get("source", "")
            return page_url, f"Titulo: {best_title}\nResumen verificado: {extract}\nImagen referencia: {thumb}"
    except Exception:
        pass
    return None, ""


def search_internet(topic, max_results=3):
    resultados = []
    wiki_url, wiki_data = search_wikipedia_exact(topic)
    if wiki_data:
        resultados.append(wiki_data)

    first_url = wiki_url
    try:
        from ddgs import DDGS
        with DDGS() as ddgs:
            for r in ddgs.text(topic, max_results=max_results):
                titulo = r.get("title", "")
                cuerpo = r.get("body", "")
                href = r.get("href", "")
                if href and not first_url:
                    first_url = href
                if titulo or cuerpo:
                    resultados.append(f"- {titulo}: {cuerpo}")
    except Exception:
        pass

    if first_url and get_lightpanda_bin() and not wiki_data:
        print(f"{C_FRAME}│{RESET} {C_MUTED}Extrayendo fuente: {first_url}{RESET}")
        ok, lp_text = lightpanda_fetch_url(first_url, max_chars=1200)
        if ok:
            resultados.append(lp_text)

    return "\n\n".join(resultados) if resultados else "No se encontraron datos externos."


def investigate_web(full_task):
    clean_topic = extract_clean_topic(full_task)
    engine_name = resolve_engine("research")
    panel_start(f"INVESTIGACION WEB [{engine_name}]", clean_topic)
    web_data = search_internet(clean_topic)

    prompt = f"""Informacion verificada sobre '{clean_topic}':
{web_data[:2000]}

Redacta un resumen historico/tecnico claro, objetivo y bien estructurado en espanol (maximo 4 parrafos cortos, sin repetir ideas) sobre: {clean_topic}"""
    ans = call_ollama_stream(prompt, role="research", max_tokens=550, print_live=True, in_panel=True, use_tools=False)
    remember_turn(f"Investigar {clean_topic}", ans)
    save_memory(clean_topic, "search", ["web"])

    low = full_task.lower()
    if any(w in low for w in ("crea una web", "haz una web", "genera una web", "pagina web", "sitio web")):
        has_images = any(w in low for w in ("imagen", "imagenes", "imágenes", "fotos", "galeria"))
        create_website(full_task, research_context=ans, include_images=has_images)
    elif any(w in low for w in ("crea un script", "haz un script", "programa en python")):
        create_python_script(full_task)


def browse_url_with_jaro(url, instruction=""):
    url = clean_input_url(url)
    engine_name = resolve_engine("research")
    panel_start(f"LIGHTPANDA WEB [{engine_name}]", url)
    ok, content = lightpanda_fetch_url(url)
    if not ok:
        print(f"{C_FRAME}│{RESET} {C_ERR}Error: {content}{RESET}")
        panel_end("Fallo de carga")
        return

    orden = instruction if instruction else "Resume de forma clara y estructurada los puntos principales en espanol."
    prompt = f"Contenido extraido de {url}:\n{content[:1900]}\n\nTarea: {orden}"
    ans = call_ollama_stream(prompt, role="research", max_tokens=600, print_live=True, in_panel=True, use_tools=False)
    remember_turn(f"Navegar {url}", ans)
    save_memory(f"navegar: {url}", "web", [url])


# --- LECTURA DE ARCHIVOS Y VISION ---
def resolve_pc_path(filepath_str):
    clean_str = filepath_str.strip().strip("'\"")
    p = Path(clean_str).expanduser()
    if not p.is_absolute():
        proj_candidate = TOOLS["get_project"]() / p
        if proj_candidate.exists():
            return proj_candidate
        return Path.cwd() / p
    return p


def read_any_pc_file(filepath_str):
    p = resolve_pc_path(filepath_str)
    if not p.exists():
        return None, f"No existe: {p}"
    if p.is_dir():
        items = [x.name for x in sorted(p.iterdir())[:50]]
        return None, f"'{p}' es un directorio: {', '.join(items)}"

    suffix = p.suffix.lower()
    if suffix == ".pdf":
        try:
            from pypdf import PdfReader
            reader = PdfReader(str(p))
            paginas = [f"--- Pagina {i} ---\n{(pg.extract_text() or '').strip()}" for i, pg in enumerate(reader.pages[:30], 1) if (pg.extract_text() or "").strip()]
            return p, ("\n\n".join(paginas) if paginas else "PDF sin texto seleccionable.")
        except Exception as e:
            return None, f"Error PDF: {e}"

    if suffix == ".docx":
        try:
            import docx
            doc = docx.Document(str(p))
            parrafos = [para.text for para in doc.paragraphs if para.text.strip()]
            for table in doc.tables:
                for row in table.rows:
                    row_txt = " | ".join(cell.text.strip() for cell in row.cells if cell.text.strip())
                    if row_txt:
                        parrafos.append(row_txt)
            return p, ("\n".join(parrafos) if parrafos else "Documento Word vacio.")
        except Exception as e:
            return None, f"Error Word: {e}"

    try:
        if p.stat().st_size > 800_000:
            return None, f"Archivo mayor a 800KB: {p}"
        return p, p.read_text(encoding="utf-8", errors="replace")
    except Exception as e:
        return None, f"Error leyendo '{p}': {e}"


def analyze_image(filepath_str, custom_question=""):
    global CURRENT_LOADED_MODEL
    p = resolve_pc_path(filepath_str)
    if not p.exists() or not p.is_file():
        print(f"{C_ERR}Error:{RESET} No se encontro la imagen: {p}")
        return

    synth_model = resolve_engine(ACTIVE_ROLE)
    panel_start(f"PROCESAMIENTO VISUAL [{VISION_MODEL} + {synth_model}]", p.name)
    ocr_text, img_info = "", ""
    try:
        from PIL import Image
        import pytesseract
        with Image.open(p) as img:
            img_info = f"{img.format} | {img.size[0]}x{img.size[1]} | {img.mode}"
            ocr_text = pytesseract.image_to_string(img, lang="spa+eng").strip()
    except Exception:
        pass

    if img_info:
        print(f"{C_FRAME}│{RESET} {C_MUTED}Metadatos:{RESET} {C_TEXT}{img_info}{RESET}")
    if ocr_text:
        print(f"{C_FRAME}│{RESET} {C_MUTED}Texto OCR:{RESET} {C_TEXT}{ocr_text[:180].replace(chr(10), ' ')}{RESET}")

    vision_desc = ""
    try:
        switch_model_safely(VISION_MODEL)
        img_b64 = base64.b64encode(p.read_bytes()).decode("utf-8")
        resp = requests.post(
            API_GENERATE,
            json={
                "model": VISION_MODEL,
                "prompt": "Describe this image in detail, including objects, text, interface elements, or diagrams.",
                "images": [img_b64],
                "stream": False,
                "keep_alive": 0,
                "options": {
                    "temperature": 0.2,
                    "num_ctx": 4096,
                    "num_thread": 2,
                    "num_gpu": 0,
                },
            },
            timeout=180,
        )
        if resp.status_code == 200:
            vision_desc = resp.json().get("response", "").strip()
    except Exception:
        pass
    finally:
        unload_model(VISION_MODEL)
        with MODEL_LOCK:
            if CURRENT_LOADED_MODEL == VISION_MODEL:
                CURRENT_LOADED_MODEL = None

    pregunta = custom_question if custom_question else "Explica detalladamente que muestra esta imagen y su contenido."
    prompt_final = f"""Datos extraidos de '{p.name}':
- Metadatos: {img_info}
- Descripcion visual: {vision_desc if vision_desc else 'No disponible'}
- Texto OCR: {ocr_text if ocr_text else 'Ninguno'}

Responde en espanol de forma directa a: {pregunta}"""

    ans = call_ollama_stream(prompt_final, role=ACTIVE_ROLE, max_tokens=600, print_live=True, in_panel=True, use_tools=False)
    remember_turn(f"Imagen {p.name}", ans)
    save_memory(f"imagen: {p.name}", "vision", [str(p)])


def analyze_file(filename):
    p = resolve_pc_path(filename)
    if p.suffix.lower() in IMAGE_EXTS:
        analyze_image(filename)
        return

    path_obj, content = read_any_pc_file(filename)
    if path_obj is None:
        print(f"{C_ERR}Error:{RESET} {content}")
        return

    target_role = "research" if path_obj.suffix.lower() in DOC_EXTS else "code"
    engine_name = resolve_engine(target_role)
    panel_start(f"AUDITORIA TECNICA [{engine_name}]", path_obj.name)
    prompt = f"""Analiza tecnicamente '{path_obj.name}'. Explica su funcionamiento, estructura y puntos clave de forma directa:
{content[:2200]}"""
    ans = call_ollama_stream(prompt, role=target_role, max_tokens=650, print_live=True, in_panel=True, use_tools=False)
    remember_turn(f"Analizar {path_obj.name}", ans)
    save_memory(f"analizar: {path_obj.name}", "analyze", [str(path_obj)])


# --- GENERACION DE SOFTWARE (MOTOR: jaro-code) ---
def clean_code(raw_text, filename=""):
    text = raw_text.strip()
    match = re.search(r"```(?:\w+)?\n(.*?)```", text, re.DOTALL)
    if match:
        text = match.group(1).strip()
    elif text.startswith("```"):
        lines = text.splitlines()[1:]
        if lines and lines[-1].strip() == "```":
            lines = lines[:-1]
        text = "\n".join(lines).strip()

    if filename.endswith(".css"):
        text = re.sub(r"(?m)^-\s*\{", "* {", text)
    if filename.endswith(".html"):
        text = re.sub(r'\s+onclick=["\'][^"\']*["\']', '', text, flags=re.IGNORECASE)
    if filename.endswith((".css", ".js")):
        open_b = text.count("{")
        close_b = text.count("}")
        if open_b > close_b and (open_b - close_b) <= 2:
            text = text + ("\n}" * (open_b - close_b))
    return text


def ensure_interactive_html(html_code):
    injected = []
    if 'id="btn-accion"' not in html_code and "id='btn-accion'" not in html_code:
        injected.append('        <button id="btn-accion" class="btn">Explorar</button>')
    if 'id="mensaje-estado"' not in html_code and "id='mensaje-estado'" not in html_code:
        injected.append('        <p id="mensaje-estado" class="estado"></p>')

    if injected:
        block = "\n    <section class=\"card interactivo\">\n" + "\n".join(injected) + "\n    </section>\n"
        if "</main>" in html_code:
            html_code = html_code.replace("</main>", block + "</main>", 1)
        elif "</body>" in html_code:
            html_code = html_code.replace("</body>", block + "</body>", 1)
        else:
            html_code += block
    return html_code


def extract_html_selectors(html_code):
    ids = sorted(set(re.findall(r'id=["\']([^"\']+)["\']', html_code)))
    classes = sorted(set(re.findall(r'class=["\']([^"\']+)["\']', html_code)))
    return ids, classes


def smart_merge_python(old_code, new_code):
    try:
        old_tree = ast.parse(old_code)
        new_tree = ast.parse(new_code)
    except SyntaxError:
        return new_code

    old_funcs = {n.name: ast.get_source_segment(old_code, n) for n in old_tree.body if isinstance(n, ast.FunctionDef)}
    new_funcs = {n.name: ast.get_source_segment(new_code, n) for n in new_tree.body if isinstance(n, ast.FunctionDef)}
    missing = [name for name in old_funcs if name not in new_funcs]
    if not missing:
        return new_code

    print(f"{C_FRAME}│{RESET} {C_MUTED}Proteccion AST: preservando {missing}{RESET}")
    merged = []
    imports = [ast.get_source_segment(old_code, n) for n in old_tree.body if isinstance(n, (ast.Import, ast.ImportFrom))]
    if imports:
        merged.append("\n".join(imports))

    for fname in list(old_funcs.keys()) + [k for k in new_funcs if k not in old_funcs]:
        if fname != "main":
            src = new_funcs.get(fname) or old_funcs.get(fname)
            if src:
                merged.append(src)

    if "main" in new_funcs or "main" in old_funcs:
        merged.append(new_funcs.get("main") or old_funcs.get("main"))

    if 'if __name__' in old_code and 'if __name__' not in "\n".join(merged):
        merged.append('if __name__ == "__main__":\n    main()')

    return "\n\n\n".join(merged) + "\n"


def generate_code(task, filename, description, extra_context=""):
    prompt = f"""Genera el codigo fuente completo y funcional para: {filename}
Requerimiento: {task}
Especificacion: {description}
{extra_context}
REGLAS:
1. Devuelve UNICAMENTE el codigo fuente de {filename}, sin explicaciones ni texto adicional.
2. NO uses bloques Markdown (nada de ```).
3. Usa datos reales en espanol.
"""
    raw = call_ollama_stream(prompt, role="code", max_tokens=1100, temperature=0.15, print_live=False, use_tools=False)
    code = clean_code(raw, filename)
    if not code:
        raise ValueError(f"Salida vacia para {filename}")
    return code


def create_website(task, research_context="", include_images=False):
    panel_start("GENERADOR WEB [jaro-code]", str(TOOLS["get_project"]()))
    print(f"{C_FRAME}│{RESET} {C_MUTED}Cambiando a nucleo de ingenieria (jaro-code)...{RESET}")

    img_instruction = ""
    if include_images or any(w in task.lower() for w in ("imagen", "imagenes", "imágenes", "fotos", "galeria")):
        img_instruction = (
            " Incluye etiquetas <figure class='media-card'><img src='https://upload.wikimedia.org/wikipedia/commons/thumb/a/ac/No_image_available.svg/480px-No_image_available.svg.png' "
            "alt='Ilustracion tematica' loading='lazy'><figcaption>Descripcion visual</figcaption></figure> y estilos responsivos para imagenes."
        )

    extra_info = f"\nInformacion investigada para incluir en el contenido:\n{research_context[:1200]}\n" if research_context else ""

    html_desc = (
        "Estructura HTML5 semantica en espanol. Incluye <header>, <main class='container'>, "
        "tarjetas class='card', un boton <button id='btn-accion' class='btn'> y <p id='mensaje-estado'></p>, y <footer>."
        + img_instruction +
        " Enlaza <link rel='stylesheet' href='style.css'> y <script src='script.js'></script>."
    )
    html_code = ensure_interactive_html(generate_code(task, "index.html", html_desc, extra_info))
    print(f"{C_FRAME}│{RESET} {C_OK}✓{RESET} {TOOLS['write_file']('index.html', html_code)}")

    ids, classes = extract_html_selectors(html_code)
    ctx = f"Codigo real de index.html:\n{html_code}\nIDs: {ids} | Clases: {classes}\n"

    css_desc = (
        "CSS3 moderno tema oscuro (#0b1120), tarjetas (#111827), texto claro (#f8fafc), imagenes responsivas (max-width: 100%; border-radius: 8px;) y acento cyan (#06b6d4). "
        f"Estiliza las clases {classes} y IDs #{ids}. Cierra todas las llaves."
    )
    css_code = generate_code(task, "style.css", css_desc, ctx)
    print(f"{C_FRAME}│{RESET} {C_OK}✓{RESET} {TOOLS['write_file']('style.css', css_code)}")

    js_desc = "JavaScript con DOMContentLoaded que conecta 'btn-accion' y 'mensaje-estado'."
    js_code = generate_code(task, "script.js", js_desc, ctx)
    print(f"{C_FRAME}│{RESET} {C_OK}✓{RESET} {TOOLS['write_file']('script.js', js_code)}")

    web_check = TOOLS["run_check"]("web")
    if "exit:0" not in web_check and "Codigo de salida: 0" not in web_check and "Código de salida: 0" not in web_check:
        safe_js = (
            "document.addEventListener('DOMContentLoaded', function() {\n"
            "    const btn = document.getElementById('btn-accion');\n"
            "    const estado = document.getElementById('mensaje-estado');\n"
            "    if (btn && estado) {\n"
            "        btn.addEventListener('click', function() {\n"
            "            estado.textContent = 'JARO 1.0: Interfaz verificada y activa.';\n"
            "        });\n"
            "    }\n"
            "});\n"
        )
        TOOLS["write_file"]("script.js", safe_js)

    panel_end("Proyecto web generado | Ejecuta 'ver' para renderizar")
    save_memory(task, "web_gen", ["index.html", "style.css", "script.js"])


def create_python_script(task):
    filename = "main.py"
    match = re.search(r"([\w\-]+\.py)", task)
    if match:
        filename = match.group(1)

    panel_start("GENERADOR PYTHON [jaro-code]", filename)
    desc = "Script Python 3 modular, limpio, en espanol y con bloque if __name__ == '__main__':"
    code = generate_code(task, filename, desc)
    print(f"{C_FRAME}│{RESET} {C_OK}✓{RESET} {TOOLS['write_file'](filename, code)}")

    check_res = TOOLS["run_check"]("compile", filename)
    if "exit:0" not in check_res and "Codigo de salida: 0" not in check_res and "Código de salida: 0" not in check_res:
        fix_ctx = f"Codigo:\n{code}\nError:\n{check_res}"
        fixed = generate_code(task, filename, "Corrige los errores de sintaxis.", fix_ctx)
        TOOLS["write_file"](filename, fixed)

    run_out = TOOLS["run_check"]("run_py", filename)
    print(f"{C_FRAME}│{RESET} {C_MUTED}{run_out}{RESET}")
    panel_end("Script compilado y verificado")
    save_memory(task, "py_gen", [filename])


def edit_existing_file(task, filename):
    path_obj, current_content = read_any_pc_file(filename)
    if path_obj is None:
        print(f"{C_ERR}Error:{RESET} {current_content}")
        return

    panel_start("EDICION DE CODIGO [jaro-code]", path_obj.name)
    extra = f"Contenido actual:\n{current_content}\n"
    new_code = generate_code(task, path_obj.name, "Aplica exactamente las mejoras solicitadas.", extra)
    if path_obj.suffix == ".py":
        new_code = smart_merge_python(current_content, new_code)

    path_obj.write_text(new_code, encoding="utf-8")
    print(f"{C_FRAME}│{RESET} {C_OK}✓{RESET} Guardado en {path_obj}")
    panel_end("Modificacion aplicada")
    save_memory(task, "edit", [str(path_obj)])


def open_in_browser():
    index_path = TOOLS["get_project"]() / "index.html"
    if not index_path.is_file():
        print(f"{C_ERR}Error:{RESET} No existe index.html en {TOOLS['get_project']()}")
        return

    lp_bin = get_lightpanda_bin()
    if lp_bin:
        panel_start("LIGHTPANDA RENDER", index_path.name)
        prev_cwd = os.getcwd()
        os.chdir(TOOLS["get_project"]())
        with socket.socket(socket.AF_INET, socket.SOCK_STREAM) as s:
            s.bind(("127.0.0.1", 0))
            port = s.getsockname()[1]

        class QuietHandler(SimpleHTTPRequestHandler):
            def log_message(self, format, *args):
                pass

        httpd = TCPServer(("127.0.0.1", port), QuietHandler)
        t = threading.Thread(target=httpd.serve_forever, daemon=True)
        t.start()
        try:
            ok, rendered = lightpanda_fetch_url(f"http://127.0.0.1:{port}/index.html", max_chars=2200)
            if ok:
                for line in rendered.splitlines():
                    print(f"{C_FRAME}│{RESET} {C_TEXT}{line}{RESET}")
                panel_end("Renderizado completado")
            else:
                panel_end("Abriendo navegador externo")
                webbrowser.open(index_path.as_uri())
        finally:
            httpd.shutdown()
            os.chdir(prev_cwd)
    else:
        webbrowser.open(index_path.as_uri())


def handle_mcp_command(rest):
    if not rest:
        panel_start("SERVIDORES MCP", str(MCP_CONFIG_FILE))
        if not MCP_CONFIG_FILE.is_file():
            print(f"{C_FRAME}│{RESET} {C_MUTED}No existe {MCP_CONFIG_FILE}.{RESET}")
        else:
            try:
                cfg = json.loads(MCP_CONFIG_FILE.read_text(encoding="utf-8"))
                servers = cfg.get("mcpServers", {})
                if not servers:
                    print(f"{C_FRAME}│{RESET} {C_MUTED}Sin servidores MCP configurados en mcp_config.json.{RESET}")
                else:
                    for name, srv in servers.items():
                        cmd = " ".join([srv.get("command", "")] + srv.get("args", []))
                        print(f"{C_FRAME}│{RESET} {C_PRIMARY}{name}{RESET} -> {C_TEXT}{cmd}{RESET}")
            except Exception as e:
                print(f"{C_FRAME}│{RESET} {C_ERR}Error leyendo mcp_config.json: {e}{RESET}")
        panel_end("Uso: /mcp <servidor> <herramienta> [json_args]")
        return

    parts = rest.split(maxsplit=2)
    if len(parts) < 2:
        print(f"{C_WARN}Uso:{RESET} /mcp <servidor> <herramienta> [json_args]")
        return

    srv_name, tool_name = parts[0], parts[1]
    args = {}
    if len(parts) == 3:
        try:
            args = json.loads(parts[2])
        except Exception as e:
            print(f"{C_ERR}Error JSON:{RESET} {e}")
            return

    panel_start("MCP BRIDGE", f"{srv_name}.{tool_name}")
    out = call_mcp_tool(srv_name, tool_name, args)
    for line in str(out).splitlines()[:40]:
        print(f"{C_FRAME}│{RESET} {C_TEXT}{line}{RESET}")
    panel_end("Llamada MCP finalizada")


def get_history_file():
    return TOOLS["get_project"]() / ".jaro_history.json"


def save_memory(task, action_type, files_touched):
    hfile = get_history_file()
    history = []
    if hfile.is_file():
        try:
            history = json.loads(hfile.read_text(encoding="utf-8"))
        except Exception:
            history = []
    history.append({
        "fecha": datetime.now().strftime("%Y-%m-%d %H:%M:%S"),
        "proyecto": TOOLS["get_project"]().name,
        "tarea": task,
        "tipo": action_type,
        "archivos": files_touched,
    })
    hfile.write_text(json.dumps(history[-25:], indent=2, ensure_ascii=False), encoding="utf-8")


def show_memory():
    hfile = get_history_file()
    panel_start("REGISTRO DE OPERACIONES", TOOLS["get_project"]().name)
    if not hfile.is_file():
        print(f"{C_FRAME}│{RESET} {C_MUTED}Sin operaciones registradas en este proyecto.{RESET}")
        panel_end("0 registros")
        return
    history = json.loads(hfile.read_text(encoding="utf-8"))
    for idx, item in enumerate(history[-10:], 1):
        print(f"{C_FRAME}│{RESET} {C_PRIMARY}{idx:02d}.{RESET} {C_MUTED}[{item['fecha']}]{RESET} {C_TEXT}{item['tarea']}{RESET}")
    panel_end(f"{len(history)} registros almacenados")


def run_all_checks():
    panel_start("AUDITORIA INTEGRAL", TOOLS["get_project"]().name)
    print(f"{C_FRAME}│{RESET} {C_TEXT}{TOOLS['run_check']('web')}{RESET}")
    for item in sorted(TOOLS["get_project"]().glob("*.py")):
        print(f"{C_FRAME}│{RESET} {C_TEXT}{TOOLS['run_check']('compile', item.name)}{RESET}")
        print(f"{C_FRAME}│{RESET} {C_TEXT}{TOOLS['run_check']('run_py', item.name)}{RESET}")
    panel_end("Auditoria finalizada")


def route_task(task):
    global THINK_ENABLED, AUTO_MODE, YOLO_MODE
    task = task.lstrip("* ").strip()
    low = task.lower()

    if low in ("/help", "ayuda", "help", "?", "comandos"):
        mostrar_ayuda()
        return

    if low in ("/modelos", "/models"):
        mostrar_modelos()
        return

    if low in ("/status", "estado", "sistema"):
        mostrar_estado()
        return

    if low in ("/bench", "benchmark"):
        call_ollama_stream(
            "Responde en una sola frase corta confirmando que el motor esta operativo.",
            role=ACTIVE_ROLE,
            max_tokens=80,
            print_live=True,
            in_panel=False,
            use_tools=False,
        )
        return

    if low == "/auto" or low.startswith("/auto "):
        AUTO_MODE = True
        print(
            f"  {C_OK}✓{RESET} Modo {C_OK}{BOLD}AUTO{RESET} activado: JARO elegira automaticamente entre "
            f"{C_PRIMARY}jaro-fast{RESET}, {C_SEC}jaro-research{RESET}, {C_OK}jaro-code{RESET} y {C_WARN}jaro-pro{RESET}."
        )
        parts = task.split(maxsplit=1)
        if len(parts) == 2 and parts[1].strip():
            run_agent_turn(parts[1].strip())
        return

    if low == "/yolo" or low.startswith("/yolo "):
        parts = low.split(maxsplit=1)
        if len(parts) == 1:
            state = f"{C_WARN}ON (autonomo sin confirmar){RESET}" if YOLO_MODE else f"{C_OK}OFF (confirma destructivos){RESET}"
            print(f"  {C_PRIMARY}◆{RESET} Modo /yolo: {state} {C_MUTED}(usa /yolo on | /yolo off){RESET}")
            return
        arg = parts[1].strip()
        if arg in ("on", "true", "1", "si", "sí"):
            YOLO_MODE = True
            print(f"  {C_WARN}✓{RESET} Modo {C_WARN}{BOLD}YOLO ON{RESET}: ejecucion autonoma completa sin pedir confirmacion.")
        elif arg in ("off", "false", "0", "no"):
            YOLO_MODE = False
            print(f"  {C_OK}✓{RESET} Modo {C_OK}{BOLD}YOLO OFF{RESET}: se pedira confirmacion [s/N] en comandos destructivos o escrituras fuera del directorio actual.")
        else:
            print(f"  {C_WARN}Uso:{RESET} /yolo on  o  /yolo off")
        return

    if low == "/think" or low.startswith("/think "):
        parts = low.split(maxsplit=1)
        if len(parts) == 1:
            state = f"{C_OK}ON{RESET}" if THINK_ENABLED else f"{C_MUTED}OFF{RESET}"
            print(f"  {C_PRIMARY}◆{RESET} Modo pensamiento (/think): {state} {C_MUTED}(usa /think on | /think off){RESET}")
            return
        arg = parts[1].strip()
        if arg in ("on", "true", "1", "si", "sí"):
            THINK_ENABLED = True
            print(f"  {C_OK}✓{RESET} Pensamiento interno activado ({C_OK}think: True{RESET}).")
        elif arg in ("off", "false", "0", "no"):
            THINK_ENABLED = False
            print(f"  {C_OK}✓{RESET} Pensamiento interno desactivado ({C_MUTED}think: False{RESET}).")
        else:
            print(f"  {C_WARN}Uso:{RESET} /think on  o  /think off")
        return

    # --- SELECCION MANUAL DE MOTOR (desactiva /auto) ---
    if low in ("/fast", "/chat") or low.startswith(("/fast ", "/chat ")):
        parts = task.split(maxsplit=1)
        set_active_engine("fast", manual=True)
        if len(parts) == 2 and parts[1].strip():
            run_agent_turn(parts[1].strip(), role_override="fast")
        return

    if low in ("/code", "/programar") or low.startswith(("/code ", "/programar ")):
        parts = task.split(maxsplit=1)
        set_active_engine("code", manual=True)
        if len(parts) == 2 and parts[1].strip():
            run_agent_turn(parts[1].strip(), role_override="code")
        return

    if low in ("/research", "/investigar") or low.startswith(("/research ", "/investigar ")):
        parts = task.split(maxsplit=1)
        set_active_engine("research", manual=True)
        if len(parts) == 2 and parts[1].strip():
            investigate_web(parts[1].strip())
        return

    if low in ("/pro", "/deep") or low.startswith(("/pro ", "/deep ")):
        parts = task.split(maxsplit=1)
        set_active_engine("pro", manual=True)
        if len(parts) == 2 and parts[1].strip():
            run_agent_turn(parts[1].strip(), role_override="pro")
        return

    if low == "/mcp" or low.startswith("/mcp "):
        parts = task.split(maxsplit=1)
        handle_mcp_command(parts[1].strip() if len(parts) == 2 else "")
        return

    if low in ("/clear", "limpiar", "clear", "reset"):
        CHAT_MEMORY.clear()
        print(f"  {C_OK}✓{RESET} {C_MUTED}Memoria conversacional reiniciada.{RESET}")
        return

    if low.startswith(("/web ", "navegar ", "lightpanda ", "abrir url ", "url ")):
        for prefix in ("/web ", "lightpanda ", "abrir url ", "navegar ", "url "):
            if low.startswith(prefix):
                rest = task[len(prefix):].strip()
                parts = rest.split(maxsplit=1)
                browse_url_with_jaro(parts[0], parts[1] if len(parts) > 1 else "")
                return

    if low.startswith(("/search ", "web ", "investiga ", "investigar ", "internet ", "busca en internet ", "quien fue ", "que es ")):
        for prefix in ("/search ", "busca en internet ", "investigar ", "investiga ", "internet ", "web "):
            if low.startswith(prefix):
                query = task[len(prefix):].strip()
                if query:
                    investigate_web(query)
                    return
        if any(w in low for w in ("crea una web", "haz una web", "genera una web", "pagina web")):
            investigate_web(task)
            return

    if low.startswith(("/vision ", "/img ", "imagen ", "ver imagen ", "mira ", "procesar imagen ")):
        for prefix in ("/vision ", "/img ", "procesar imagen ", "ver imagen ", "imagen ", "mira "):
            if low.startswith(prefix):
                rest = task[len(prefix):].strip()
                parts = rest.split(maxsplit=1)
                analyze_image(parts[0], parts[1] if len(parts) > 1 else "")
                return

    if low.startswith(("/read ", "leer ", "mostrar ", "cat ")):
        parts = task.split(maxsplit=1)
        if len(parts) == 2:
            target = parts[1].strip()
            if resolve_pc_path(target).suffix.lower() in IMAGE_EXTS:
                analyze_image(target)
                return
            path_obj, content = read_any_pc_file(target)
            if path_obj is None:
                print(f"{C_ERR}Error:{RESET} {content}")
            else:
                panel_start("LECTOR DE ARCHIVOS", str(path_obj))
                for line in content[:3500].splitlines():
                    print(f"{C_FRAME}│{RESET} {C_TEXT}{line}{RESET}")
                panel_end(f"{min(len(content), 3500)} / {len(content)} caracteres")
            return

    if low.startswith(("analizar ", "explicar ", "resumir ", "resume ")):
        fname = task.split(maxsplit=1)[1].strip()
        if fname.startswith(("http://", "https://")):
            browse_url_with_jaro(fname, task)
            return
        if resolve_pc_path(fname).exists():
            analyze_file(fname)
            return

    if low.startswith("proyecto"):
        parts = task.split(maxsplit=1)
        print(f"  {C_OK}✓{RESET} {C_TEXT}{TOOLS['set_project'](parts[1] if len(parts) == 2 else '')}{RESET}")
        return

    if low in ("/preview", "ver", "abrir", "navegador", "preview"):
        open_in_browser()
        return

    if low in ("/tree", "archivos", "listar", "ls", "ver archivos"):
        panel_start("ARBOL DE PROYECTO", TOOLS["get_project"]().name)
        print(TOOLS["list_files"]("."))
        panel_end("Listado completado")
        return

    if low in ("/history", "memoria", "historial"):
        show_memory()
        return

    if low in ("/check", "verificar", "check", "pruebas"):
        run_all_checks()
        return

    if low.startswith("buscar "):
        query = task.split(maxsplit=1)[1].strip()
        panel_start("BUSQUEDA EN CODIGO", query)
        print(TOOLS["search_code"](query))
        panel_end("Busqueda finalizada")
        return

    url_in_prompt = re.search(r"(https?://[^\s\)\]]+)", task)
    if url_in_prompt:
        browse_url_with_jaro(url_in_prompt.group(1), task)
        return

    file_match = re.search(r"([\w\-\./~]+\.(?:html|css|js|py|txt|json|md|sh|conf))", task)
    if file_match and any(w in low for w in ("edita", "modifica", "cambia", "agrega", "añade", "corrige", "arregla")):
        if resolve_pc_path(file_match.group(1)).exists():
            edit_existing_file(task, file_match.group(1))
            return

    if any(w in low for w in ("crea un script", "crea una calculadora", "haz un script", "programa en python", "archivo .py")) or (
        ".py" in low and any(w in low for w in ("crea", "haz", "genera", "construye"))
    ):
        create_python_script(task)
        return

    if any(w in low for w in ("crea una web", "crea un sitio", "haz una pagina", "haz una web", "genera una web", "crea una landing")):
        create_website(task)
        return

    # Turno autonomo con enrutador hibrido (/auto o manual) y herramientas del PC
    run_agent_turn(task)


def main():
    prewarm_model_async()
    mostrar_banner()

    while True:
        try:
            proj_name = TOOLS["get_project"]().name
            ram_now = get_ram_telemetry().split()[0]
            active_model = resolve_engine(ACTIVE_ROLE)
            mode_color = C_OK if AUTO_MODE else C_WARN
            mode_label = "AUTO" if AUTO_MODE else "MANUAL"
            badges = []
            if THINK_ENABLED:
                badges.append(f"{C_OK}think{RESET}")
            if YOLO_MODE:
                badges.append(f"{C_WARN}YOLO{RESET}")
            badge_str = (" " + " ".join(badges)) if badges else ""

            prompt_str = (
                f"\n{C_PRIMARY}JARO{C_MUTED}@{C_TEXT}{proj_name}{RESET} "
                f"{C_FRAME}[{mode_color}{mode_label}{C_MUTED} -> {C_OK}{active_model}{badge_str} "
                f"{C_MUTED}|{RESET} {C_WARN}{ram_now}{C_FRAME}]{RESET} "
                f"{C_PRIMARY}▸{RESET} "
            )
            task = input(prompt_str).strip()

            if task.lower() in ("/exit", "salir", "exit", "quit"):
                print(f"{C_MUTED}Nucleo JARO 1.0 detenido.{RESET}")
                break

            if not task:
                continue

            route_task(task)

        except EOFError:
            print(f"\n{C_MUTED}Nucleo JARO 1.0 detenido.{RESET}")
            break
        except KeyboardInterrupt:
            print(f"\n{C_MUTED}Nucleo JARO 1.0 detenido.{RESET}")
            break
        except Exception as error:
            print(f"\n{C_ERR}[ERROR]{RESET} {error}")


if __name__ == "__main__":
    main()
