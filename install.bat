@echo off
title Instalador Oficial JARO 1.0 Multimodelo (Windows)
set "BASE_DIR=%~dp0"
echo === Instalador Oficial JARO 1.0 Multimodelo (Windows) ===

where ollama >nul 2>nul
if %errorlevel% neq 0 (
    echo [ERROR] Ollama no esta instalado. Descargalo en https://ollama.com
    pause
    exit /b 1
)

pip install -r "%BASE_DIR%requirements.txt"

echo [1/3] Descargando modelos base en Ollama...
ollama pull huihui_ai/qwen3.5-abliterated:4B
ollama pull qwen3.5:9b
ollama pull moondream

echo [2/3] Construyendo motores JARO (num_ctx=4096, num_thread=2, num_gpu=0)...
ollama create jaro-fast -f "%BASE_DIR%Modelfile.fast"
ollama create jaro-research -f "%BASE_DIR%Modelfile.research"
ollama create jaro-pro -f "%BASE_DIR%Modelfile.pro"
ollama create jaro-code -f "%BASE_DIR%Modelfile.code"
if %errorlevel% neq 0 (
    echo [AVISO] No se pudo construir jaro-code. Verifica la ruta del GGUF local en Modelfile.code.
)

echo [3/3] Generando lanzador jaro.bat...
echo @echo off > "%BASE_DIR%jaro.bat"
echo python "%BASE_DIR%code\agent.py" %%* >> "%BASE_DIR%jaro.bat"

echo [OK] Instalacion completada. Ejecuta jaro.bat para iniciar (motor inicial: jaro-fast).
pause
