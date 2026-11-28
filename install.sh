#!/usr/bin/env bash
set -e

SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
LOCAL_CODE_GGUF="/home/johanxinho/modelos_gguf/Qwen3-8B-abliterated.Q5_K_M.gguf"

echo "=== Instalador Oficial JARO 1.0 Multimodelo (Linux) ==="

if ! command -v ollama &> /dev/null; then
    echo "[ERROR] Ollama no esta instalado. Instalalo en https://ollama.com"
    exit 1
fi

pip3 install -r "$SCRIPT_DIR/requirements.txt" --break-system-packages 2>/dev/null || pip3 install -r "$SCRIPT_DIR/requirements.txt"

echo "[1/3] Descargando modelos base en Ollama..."
ollama pull huihui_ai/qwen3.5-abliterated:4B
ollama pull qwen3.5:9b
ollama pull moondream

echo "[2/3] Construyendo motores JARO (num_ctx=4096, num_thread=2, num_gpu=0)..."
ollama create jaro-fast -f "$SCRIPT_DIR/Modelfile.fast"
ollama create jaro-research -f "$SCRIPT_DIR/Modelfile.research"
ollama create jaro-pro -f "$SCRIPT_DIR/Modelfile.pro"

if [ -f "$LOCAL_CODE_GGUF" ]; then
    ollama create jaro-code -f "$SCRIPT_DIR/Modelfile.code"
else
    echo "[AVISO] No se encontro el GGUF local en $LOCAL_CODE_GGUF."
    echo "        Descargalo o ajusta FROM en Modelfile.code y ejecuta:"
    echo "        ollama create jaro-code -f \"$SCRIPT_DIR/Modelfile.code\""
fi

echo "[3/3] Instalando lanzador global ~/.local/bin/jaro..."
mkdir -p ~/.local/bin
printf "#!/usr/bin/env bash\npython3 \"%s/code/agent.py\" \"\$@\"\n" "$SCRIPT_DIR" > ~/.local/bin/jaro
chmod +x ~/.local/bin/jaro

echo "[OK] Instalacion completada. Ejecuta 'jaro' en tu terminal (motor inicial: jaro-fast)."
