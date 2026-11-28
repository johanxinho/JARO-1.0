# JARO 1.0

![Python](https://img.shields.io/badge/Python-3.9%2B-3776AB?style=for-the-badge&logo=python&logoColor=white)
![Linux](https://img.shields.io/badge/Linux-Mint%20%7C%20Ubuntu%20%7C%20Debian-FCC624?style=for-the-badge&logo=linux&logoColor=black)
![Windows](https://img.shields.io/badge/Windows-10%20%7C%2011-0078D6?style=for-the-badge&logo=windows&logoColor=white)
![RAM](https://img.shields.io/badge/Hardware-9.70%20GiB%20RAM%20%7C%20Dual--Core%20CPU-10B981?style=for-the-badge)
![License](https://img.shields.io/badge/License-MIT-06B6D4?style=for-the-badge)

**JARO 1.0** es un sistema de inteligencia artificial autónomo, multimodelo, multimodal y 100% local desarrollado por **Johan Restrepo**. Está optimizado para equipos con **9.70 GiB de RAM y CPU dual-core** (`num_ctx: 4096`, `num_thread: 2`, `num_gpu: 0`), combinando **enrutamiento híbrido (`/auto` + fijación manual)**, descarga segura de RAM (`keep_alive: 0`) y **acceso real al PC** (terminal Bash y sistema de archivos con control `/yolo on|off`).

---

## Arquitectura Híbrida y Agente PC

JARO 1.0 arranca en modo **`/auto`** (sin cargar un segundo LLM para enrutar) y decide en milisegundos el motor óptimo mediante `auto_route_engine()`, descargando siempre el modelo anterior (`{"model": modelo_anterior, "keep_alive": 0}`) antes de cargar el siguiente:

```text
┌────────────────────────────────────────────────────────────────────────┐
│                       JARO 1.0 // KERNEL HUD (CLI)                     │
│  [AUTO -> jaro-fast] / [MANUAL -> jaro-code] · /yolo · /think · RAM    │
└────────────────────────────────────┬───────────────────────────────────┘
                                     │
                                     ▼
┌────────────────────────────────────────────────────────────────────────┐
│         ENRUTADOR HÍBRIDO + BUCLE AGÉNTICO (agent.py, max 8 pasos)     │
│  auto_route_engine() · switch_model_safely(keep_alive:0) · <tool> JSON │
└───┬────────────────────────────────┼───────────────────────────────┬───┘
    │                                │                               │
    ▼                                ▼                               ▼
┌─────────────────────────┐  ┌────────────────────┐  ┌───────────────────┐
│  NÚCLEO MULTIMODELO     │  │  ACCESO AL PC      │  │  WEB, DOCS & MCP  │
│  (Ollama Local 2T CPU)  │  │  (/yolo on|off)    │  │                   │
├─────────────────────────┤  ├────────────────────┤  ├───────────────────┤
│ • jaro-fast (4B ablit.) │  │ • run_shell (Bash) │  │ • ddgs + Wiki     │
│ • jaro-research (4B)    │  │ • read_file (PC)   │  │ • Lightpanda      │
│ • jaro-code (8B GGUF)   │  │ • write_file (PC)  │  │ • PyPDF / DOCX    │
│ • jaro-pro (qwen3.5:9b) │  │ • list_dir (PC)    │  │ • OCR + moondream │
│ • moondream (Visión)    │  │ • Protección AST   │  │ • mcp_bridge.py   │
└─────────────────────────┘  └────────────────────┘  └───────────────────┘
```

### Motores Configurados (`num_ctx: 4096`, `num_thread: 2`, `num_gpu: 0`)

| Motor | Modelfile | Modelo Base | Fijación Manual | Auto-enrutamiento (`/auto`) |
| :--- | :--- | :--- | :--- | :--- |
| **`jaro-fast`** *(inicio)* | `Modelfile.fast` | `huihui_ai/qwen3.5-abliterated:4B` | `/fast` · `/chat` | Conversación general, preguntas cortas y tareas rápidas. |
| **`jaro-research`** | `Modelfile.research` | `huihui_ai/qwen3.5-abliterated:4B` | `/research` · `/investigar` | Investigación, noticias, búsquedas web, PDFs y Word. |
| **`jaro-code`** | `Modelfile.code` | `/home/johanxinho/modelos_gguf/Qwen3-8B-abliterated.Q5_K_M.gguf` | `/code` · `/programar` | Programación, scripts, debugging, comandos Linux, Git y archivos. |
| **`jaro-pro`** | `Modelfile.pro` | `qwen3.5:9b` | `/pro` · `/deep` | Razonamiento profundo, arquitectura, matemáticas complejas y análisis a fondo. |
| **`moondream`** | *(Ollama)* | `moondream:latest` | `/vision` · `/img` | Análisis visual con `keep_alive: 0` (descarga inmediata). |

### Acceso Autónomo al PC y Seguridad (`/yolo on|off`)
- **Bucle agéntico (hasta 8 pasos por turno):** los cuatro motores reciben en su prompt de sistema las instrucciones de invocación `<tool>{"name": "...", "args": {...}}</tool>` para operar sobre el sistema:
  - `run_shell(command, timeout=60)`: ejecuta comandos Bash reales y devuelve `returncode`, `stdout` y `stderr`.
  - `read_file(path)`: lee archivos del sistema (código, texto, PDF, Word) con límite seguro de caracteres para `num_ctx: 4096`.
  - `write_file(path, content)`: crea o sobrescribe archivos en rutas permitidas por el usuario.
  - `list_dir(path)`: lista archivos y directorios.
- **`/yolo off` *(por defecto)*:** ejecuta consultas y comandos de lectura automáticamente, pero solicita confirmación **`[s/N]`** antes de comandos destructivos (`rm`, `sudo`, `chmod`, `chown`, `dd`, `mkfs`, `kill`, `reboot`, `shutdown`) o escrituras fuera del directorio actual.
- **`/yolo on`:** ejecución 100% autónoma sin pedir confirmación.

### Gestión de Memoria RAM y Timeouts
- **Exclusión mutua en RAM:** al cambiar de motor (en modo `/auto` o manual), `switch_model_safely()` envía `{"model": modelo_anterior, "keep_alive": 0}` a `/api/generate` antes de cargar el nuevo modelo para evitar swap.
- **Visión sin retención:** `analyze_image()` ejecuta `moondream` con `"keep_alive": 0` y libera memoria inmediatamente.
- **Timeouts:** `timeout=300` en `call_ollama_stream()` y `timeout=120` en `prewarm_model_async()`.

---

## Catálogo Completo de Comandos

### 1. Enrutador Híbrido, Autonomía PC y Razonamiento
| Comando | Alias | Descripción |
| :--- | :--- | :--- |
| `/auto` | — | Activa el modo automático (activo por defecto): elige el motor según la consulta. |
| `/fast` | `/chat` | Desactiva `/auto` y fija manualmente `jaro-fast` (acepta consulta: `/fast <texto>`). |
| `/code` | `/programar` | Desactiva `/auto` y fija manualmente `jaro-code` desde el GGUF local 8B. |
| `/research` | `/investigar` | Desactiva `/auto` y fija `jaro-research`; con tema (`/investigar <tema>`), investiga en web. |
| `/pro` | `/deep` | Desactiva `/auto` y fija manualmente `jaro-pro` (`qwen3.5:9b`). |
| `/yolo on` | `/yolo off` | Activa/desactiva ejecución autónoma sin confirmación (por defecto `off`). |
| `/think on` | `/think off` | Activa/desactiva `"think": True/False` en Ollama (por defecto `off`). |
| `/modelos` | `/models` | Muestra modo `AUTO`/`MANUAL`, motores, estado `/yolo`, `/think` y RAM actual. |

### 2. Ingeniería y Desarrollo (`jaro-code`)
| Comando | Alias | Descripción |
| :--- | :--- | :--- |
| `crea una web <descripción>` | `haz una web` | Genera `index.html`, `style.css` y `script.js` con selectores DOM sincronizados. |
| `crea un script <descripción>` | `programa en python` | Genera, compila (`py_compile`) y verifica la ejecución de un script en Python 3. |
| `edita <archivo> <instrucción>` | `modifica`, `corrige` | Edita archivos existentes protegiendo funciones previas mediante análisis **AST**. |
| `analizar <ruta_archivo>` | `explicar` | Auditoría técnica de código (`jaro-code`) o documentos (`jaro-research`). |
| `/check` | `verificar`, `pruebas` | Ejecuta pruebas de sintaxis Python y validación de estructura DOM en el proyecto. |
| `/preview` | `ver`, `abrir` | Levanta un servidor HTTP local temporal y renderiza la web con **Lightpanda**. |

### 3. Investigación Web, Documentos y Visión Artificial
| Comando | Alias | Descripción |
| :--- | :--- | :--- |
| `/investigar <tema>` | `investiga`, `/search` | Consulta `ddgs` + Wikipedia y sintetiza con `jaro-research`. |
| `investiga <tema> y crea una web` | — | Encadena `jaro-research` (investigación) y `jaro-code` (generación web). |
| `/web <url>` | `navegar <url>` | Renderiza cualquier URL mediante Lightpanda y resume su contenido con `jaro-research`. |
| `/read <ruta>` | `leer <ruta>` | Extrae texto de código fuente, documentos PDF (`.pdf`) o Word (`.docx`). |
| `/vision <ruta> [pregunta]` | `/img`, `imagen` | Extrae metadatos, lee texto (OCR) y analiza imágenes con `moondream` (`keep_alive: 0`). |

### 4. MCP, Proyectos y Control del Sistema
| Comando | Alias | Descripción |
| :--- | :--- | :--- |
| `/mcp [servidor herramienta json]` | — | Lista servidores MCP en `mcp_config.json` o invoca una herramienta MCP. |
| `proyecto <nombre>` | — | Crea o cambia la carpeta de trabajo activa dentro de `workspace/`. |
| `/tree` | `archivos`, `ls` | Lista los archivos y tamaños del proyecto activo. |
| `buscar <texto>` | — | Busca cadenas de texto dentro de todos los archivos del proyecto actual. |
| `/status` | `estado`, `sistema` | Muestra diagnóstico de OS, RAM, modo `AUTO`/`MANUAL`, `/yolo`, MCP y rutas. |
| `/bench` | `benchmark` | Ejecuta una prueba rápida de latencia y `tokens/segundo` con el motor activo. |
| `/history` | `memoria`, `historial` | Muestra el registro persistente de operaciones realizadas en el proyecto. |
| `/clear` | `limpiar`, `reset` | Reinicia la memoria conversacional de corto plazo. |
| `/help` | `ayuda`, `?` | Despliega el manual de operaciones dentro de la terminal HUD. |
| `/exit` | `salir`, `quit` | Detiene el núcleo de JARO 1.0 y cierra la sesión. |

---

## Instalación Multiplataforma

### Requisitos Previos
1. **Python 3.9** o superior.
2. **Ollama** instalado y ejecutándose ([ollama.com](https://ollama.com)).
3. Archivo GGUF local para programación en `/home/johanxinho/modelos_gguf/Qwen3-8B-abliterated.Q5_K_M.gguf` (o ajustar `FROM` en `Modelfile.code`).
4. *(Opcional)* **Lightpanda** para renderizado web con JavaScript y **Tesseract OCR** (`tesseract-ocr-spa`) para lectura de texto en imágenes.

### Linux (Ubuntu / Linux Mint / Debian)
```bash
git clone https://github.com/johanxinho/JARO-1.0.git
cd JARO-1.0
chmod +x install.sh
./install.sh
```
Inicia el sistema desde cualquier directorio ejecutando:
```bash
jaro
```

### Windows 10 / 11
1. Clona el repositorio o descárgalo desde **Code -> Download ZIP** y descomprímelo.
2. Ajusta la ruta del GGUF local en `Modelfile.code` si corresponde.
3. Haz doble clic en **`install.bat`** para instalar dependencias y compilar los motores.
4. Ejecuta **`jaro.bat`** para iniciar la terminal HUD.

---

## Licencia

Distribuido bajo la **Licencia MIT**. Consulta el archivo [`LICENSE`](LICENSE) para más detalles.  
Desarrollado por **Johan Restrepo**.
