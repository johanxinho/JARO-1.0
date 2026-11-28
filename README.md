# JARO 1.0

![Python](https://img.shields.io/badge/Python-3.9%2B-3776AB?style=for-the-badge&logo=python&logoColor=white)
![Linux](https://img.shields.io/badge/Linux-Mint%20%7C%20Ubuntu%20%7C%20Debian-FCC624?style=for-the-badge&logo=linux&logoColor=black)
![Windows](https://img.shields.io/badge/Windows-10%20%7C%2011-0078D6?style=for-the-badge&logo=windows&logoColor=white)
![RAM](https://img.shields.io/badge/Hardware-9.70%20GiB%20RAM%20%7C%20Dual--Core%20CPU-10B981?style=for-the-badge)
![License](https://img.shields.io/badge/License-MIT-06B6D4?style=for-the-badge)

**JARO 1.0** es un sistema de inteligencia artificial autónomo, multimodelo, multimodal y 100% local desarrollado por **Johan Restrepo**. Está optimizado para equipos con **9.70 GiB de RAM y CPU dual-core** (`num_ctx: 4096`, `num_thread: 2`, `num_gpu: 0`), combinando intercambio seguro de motores en RAM (`keep_alive: 0`) para ejecutar chat rápido, investigación web, programación, análisis documental, visión artificial y herramientas MCP sin depender de la nube.

---

## Arquitectura Multimodelo

JARO 1.0 opera bajo una arquitectura de **motores especializados intercambiables por comandos** con descarga inmediata del modelo previo (`{"model": modelo_anterior, "keep_alive": 0}`) antes de cargar el siguiente, evitando swap en CPU:

```text
┌────────────────────────────────────────────────────────────────────────┐
│                       JARO 1.0 // KERNEL HUD (CLI)                     │
│     Motor Activo · /think on|off · Telemetría RAM · Streaming tok/s    │
└────────────────────────────────────┬───────────────────────────────────┘
                                     │
                                     ▼
┌────────────────────────────────────────────────────────────────────────┐
│                    ORQUESTADOR Y ENRUTADOR (agent.py)                  │
│   Comandos /fast /research /code /pro · Gestión RAM (keep_alive: 0)    │
└───┬────────────────────────────────┼───────────────────────────────┬───┘
    │                                │                               │
    ▼                                ▼                               ▼
┌─────────────────────────┐  ┌────────────────────┐  ┌───────────────────┐
│  NÚCLEO MULTIMODELO     │  │  SANDBOX & CÓDIGO  │  │  WEB, DOCS & MCP  │
│  (Ollama Local 2T CPU)  │  │     (tools.py)     │  │                   │
├─────────────────────────┤  ├────────────────────┤  ├───────────────────┤
│ • jaro-fast (4B ablit.) │  │ • Protección AST   │  │ • ddgs + Wiki     │
│ • jaro-research (4B)    │  │ • Validación DOM   │  │ • Lightpanda      │
│ • jaro-code (8B GGUF)   │  │ • Compilador Py3   │  │ • PyPDF / DOCX    │
│ • jaro-pro (qwen3.5:9b) │  │ • Workspace aislado│  │ • OCR + moondream │
│ • moondream (Visión)    │  │                    │  │ • mcp_bridge.py   │
└─────────────────────────┘  └────────────────────┘  └───────────────────┘
```

### Motores Configurados (`num_ctx: 4096`, `num_thread: 2`, `num_gpu: 0`)

| Motor | Modelfile | Modelo Base | Comando | Especialidad |
| :--- | :--- | :--- | :--- | :--- |
| **`jaro-fast`** *(por defecto)* | `Modelfile.fast` | `huihui_ai/qwen3.5-abliterated:4B` | `/fast` · `/chat` | Arranque rápido y chat diario ágil. |
| **`jaro-research`** | `Modelfile.research` | `huihui_ai/qwen3.5-abliterated:4B` | `/research` · `/investigar` | Búsquedas web (`ddgs`), PDFs, Word y síntesis documental. |
| **`jaro-code`** | `Modelfile.code` | `/home/johanxinho/modelos_gguf/Qwen3-8B-abliterated.Q5_K_M.gguf` | `/code` · `/programar` | Programación, terminal Linux, Python, web y depuración. |
| **`jaro-pro`** | `Modelfile.pro` | `qwen3.5:9b` | `/pro` · `/deep` | Razonamiento profundo, arquitectura y problemas complejos. |
| **`moondream`** | *(Ollama)* | `moondream:latest` | `/vision` · `/img` | Análisis visual con `keep_alive: 0` (descarga inmediata). |

### Gestión de Memoria RAM y Timeouts
- **Exclusión mutua en RAM:** al cambiar entre motores (manual o automáticamente en herramientas), JARO envía `{"model": modelo_anterior, "keep_alive": 0}` a `/api/generate` antes de cargar el nuevo modelo para evitar swap.
- **Visión sin retención:** `analyze_image()` ejecuta `moondream` con `"keep_alive": 0` y libera memoria inmediatamente al finalizar.
- **Timeouts adaptados a CPU dual-core:** `timeout=300` en `call_ollama_stream()` y `timeout=120` en `prewarm_model_async()`.
- **Control de pensamiento:** `/think off` por defecto para máxima velocidad; `/think on` activa `"think": True` cuando se requiere ver razonamiento paso a paso.

---

## Catálogo Completo de Comandos

### 1. Cambio de Motor y Razonamiento
| Comando | Alias | Descripción |
| :--- | :--- | :--- |
| `/fast` | `/chat` | Cambia al motor `jaro-fast` (acepta consulta directa: `/fast <pregunta>`). |
| `/code` | `/programar` | Cambia al motor `jaro-code` desde el GGUF local 8B (`/code <consulta>`). |
| `/research` | `/investigar` | Cambia a `jaro-research`; si incluye texto (`/investigar <tema>`), ejecuta investigación web directa. |
| `/pro` | `/deep` | Cambia al motor `jaro-pro` (`qwen3.5:9b`) para razonamiento profundo. |
| `/think on` | `/think off` | Activa o desactiva `"think": True/False` en las llamadas a Ollama (por defecto `off`). |
| `/modelos` | `/models` | Lista todos los motores, indica el motor activo, estado instalado y uso actual de RAM. |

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
| `/status` | `estado`, `sistema` | Muestra diagnóstico de sistema operativo, RAM, motor activo, MCP y rutas. |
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
