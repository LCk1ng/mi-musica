@echo off
rem Instala el motor de MusicaFV (Python + librerias) dentro de la carpeta del programa.
rem Lo ejecuta el instalador; no hace falta abrirlo a mano.
cd /d "%~dp0"
set "LOG=%~dp0preparar.log"
set "UV_CACHE_DIR=%~dp0cache\uv"
set "PY_URL=https://releases.astral.sh/github/python-build-standalone/releases/download/20261124/cpython-3.13.18%%2B20261124-x86_64-pc-windows-msvc-install_only_stripped.tar.gz"

echo Bajando Python... >"%LOG%"
if not exist "%~dp0python\python.exe" (
  curl.exe -fsSL -o "%~dp0python.tar.gz" "%PY_URL%" >>"%LOG%" 2>&1 || exit /b 1
  tar -xzf "%~dp0python.tar.gz" -C "%~dp0." >>"%LOG%" 2>&1 || exit /b 1
  del "%~dp0python.tar.gz"
)
echo Creando el entorno... >>"%LOG%"
if not exist "%~dp0.venv\Scripts\python.exe" (
  "%~dp0python\python.exe" -m venv "%~dp0.venv" >>"%LOG%" 2>&1 || exit /b 1
)
echo Instalando librerias... >>"%LOG%"
"%~dp0uv.exe" pip install --link-mode copy --python "%~dp0.venv\Scripts\python.exe" -r "%~dp0requirements.txt" >>"%LOG%" 2>&1 || exit /b 1
rmdir /s /q "%~dp0cache\uv" 2>nul
echo Listo >>"%LOG%"
exit /b 0
