import json
import os
import shlex
import shutil
import subprocess
from concurrent.futures import ThreadPoolExecutor, as_completed
from pathlib import Path

try:
    from pypdf import PdfReader
except ImportError:
    PdfReader = None

try:
    import docx
except ImportError:
    docx = None

CONFIG_PATH = Path.home() / "JohanAI" / "apps_config.json"
ACTIVE_PROCS = {}


def _load_apps_config() -> dict:
    if CONFIG_PATH.is_file():
        try:
            return json.loads(CONFIG_PATH.read_text(encoding="utf-8"))
        except Exception:
            return {}
    return {}


def _resolve_binary(bin_name: str) -> str | None:
    expanded = os.path.expanduser(bin_name)
    if os.path.isfile(expanded) and os.access(expanded, os.X_OK):
        return expanded
    return shutil.which(bin_name)


def read_any_file(file_path: str, start_page: int = 1, end_page: int = 5, max_chars: int = 6500) -> str:
    """Lee cualquier ruta local (.pdf, .docx, codigo o texto) con control de paginas."""
    p = Path(os.path.expanduser(file_path)).resolve()
    if not p.exists():
        return f"[ERROR] No existe la ruta: {p}"
    if p.is_dir():
        items = [f"{'[DIR]' if x.is_dir() else '[FILE]'} {x.name}" for x in sorted(p.iterdir())[:50]]
        return f"[DIRECTORIO] Contenido de {p}:\n" + "\n".join(items)

    ext = p.suffix.lower()
    try:
        if ext == ".pdf":
            if PdfReader is None:
                return "[ERROR] Falta pypdf. Instalalo con: pip install pypdf"
            reader = PdfReader(str(p))
            total = len(reader.pages)
            s_idx = max(0, int(start_page) - 1)
            e_idx = min(total, max(s_idx + 1, int(end_page)))
            out = [f"[PDF: {p.name} | Mostrando paginas {s_idx + 1}-{e_idx} de {total}]"]
            for idx in range(s_idx, e_idx):
                txt = (reader.pages[idx].extract_text() or "").strip()
                out.append(f"\n--- Pagina {idx + 1} ---\n{txt if txt else '(Pagina sin texto seleccionable)'}")
            return "\n".join(out)[:max_chars]

        if ext == ".docx":
            if docx is None:
                return "[ERROR] Falta python-docx. Instalalo con: pip install python-docx"
            document = docx.Document(str(p))
            text = "\n".join(par.text for par in document.paragraphs if par.text.strip())
            return f"[DOCX: {p.name}]\n{text[:max_chars]}"

        raw = p.read_text(encoding="utf-8", errors="replace")
        return f"[ARCHIVO: {p.name}]\n{raw[:max_chars]}"

    except Exception as e:
        return f"[ERROR] Fallo leyendo {p}: {e}"


def launch_apps_simultaneous(app_keys: list[str], target_path: str = "") -> str:
    """Lanza varias aplicaciones registradas en paralelo sin bloquear JARO."""
    cfg = _load_apps_config()
    resolved_target = str(Path(os.path.expanduser(target_path)).resolve()) if target_path else ""
    results = []

    for key in app_keys:
        entry = cfg.get(key.lower())
        bin_spec = entry["bin"] if entry else key
        bin_path = _resolve_binary(bin_spec)

        if not bin_path:
            results.append(f"- {key}: [NO ENCONTRADO] Revisa la ruta en ~/JohanAI/apps_config.json (actual: '{bin_spec}').")
            continue

        cmd = [bin_path] + (entry.get("args_default", []) if entry else [])
        if resolved_target:
            cmd.append(resolved_target)

        try:
            proc = subprocess.Popen(
                cmd,
                stdout=subprocess.DEVNULL,
                stderr=subprocess.DEVNULL,
                start_new_session=True,
            )
            ACTIVE_PROCS[key] = {"pid": proc.pid, "cmd": " ".join(cmd)}
            results.append(f"- {key}: [INICIADO EN SIMULTANEO] PID={proc.pid} | Comando: {' '.join(cmd)}")
        except Exception as e:
            results.append(f"- {key}: [ERROR AL LANZAR] {e}")

    return "[ORQUESTADOR MULTI-APP]\n" + "\n".join(results)


def run_parallel_cli(tasks: dict[str, str], timeout: int = 30) -> str:
    """Ejecuta comandos CLI de dos o mas herramientas al mismo tiempo y combina sus salidas."""
    if not tasks:
        return "[ERROR] No se recibieron tareas paralelas."

    def _worker(name: str, command: str) -> tuple[str, str]:
        try:
            proc = subprocess.run(
                shlex.split(command),
                capture_output=True,
                text=True,
                timeout=timeout,
            )
            output = (proc.stdout or proc.stderr or "(Sin salida)").strip()
            return name, f"[rc={proc.returncode}]\n{output[:3000]}"
        except subprocess.TimeoutExpired:
            return name, f"[TIMEOUT] Supero {timeout}s."
        except Exception as e:
            return name, f"[ERROR] {e}"

    combined = ["[EJECUCION PARALELA COMPLETADA]"]
    with ThreadPoolExecutor(max_workers=2) as pool:
        futures = [pool.submit(_worker, k, v) for k, v in tasks.items()]
        for fut in as_completed(futures):
            tool_name, out = fut.result()
            combined.append(f"\n=== Herramienta: {tool_name} ===\n{out}")

    return "\n".join(combined)


def list_active_apps() -> str:
    """Lista el estado de las apps configuradas y procesos activos lanzados por JARO."""
    cfg = _load_apps_config()
    lines = ["[ESTADO DE APLICACIONES INTEGRADAS]"]
    for key, info in cfg.items():
        path = _resolve_binary(info.get("bin", ""))
        status = f"Disponible ({path})" if path else f"No encontrada ('{info.get('bin')}')"
        lines.append(f"- {key}: {status} — {info.get('descripcion', '')}")

    if ACTIVE_PROCS:
        lines.append("\n[PROCESOS LANZADOS EN ESTA SESION]")
        for key, pinfo in ACTIVE_PROCS.items():
            lines.append(f"- {key}: PID {pinfo['pid']} ({pinfo['cmd']})")
    return "\n".join(lines)
