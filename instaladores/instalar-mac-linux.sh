#!/bin/sh
# Instalador de MusicaFV para Mac y Linux.
# Uso (en la Terminal):
#   curl -LsSf https://github.com/LCk1ng/mi-musica/releases/latest/download/instalar-mac-linux.sh | sh
set -eu

REPO="LCk1ng/mi-musica"
SO="$(uname -s)"
if [ "$SO" = "Darwin" ]; then
  DEST="$HOME/Library/Application Support/MusicaFV"
else
  DEST="$HOME/.local/share/MusicaFV"
fi

echo "==> Instalando MusicaFV en: $DEST"
mkdir -p "$DEST"

echo "==> Bajando el programa..."
curl -LsSf "https://codeload.github.com/$REPO/tar.gz/refs/heads/main" | tar -xz -C "$DEST" --strip-components=1

echo "==> Bajando uv (instala Python sin tocar el sistema)..."
curl -LsSf https://astral.sh/uv/install.sh | env UV_INSTALL_DIR="$DEST/bin" UV_NO_MODIFY_PATH=1 sh >/dev/null

echo "==> Instalando el motor (puede tardar unos minutos)..."
export UV_PYTHON_INSTALL_DIR="$DEST/python"
"$DEST/bin/uv" venv --seed --allow-existing --python 3.13 "$DEST/.venv"
"$DEST/bin/uv" pip install --python "$DEST/.venv/bin/python" -r "$DEST/requirements.txt"

if [ "$SO" = "Darwin" ]; then
  APP="$HOME/Applications/MusicaFV.app"
  mkdir -p "$APP/Contents/MacOS" "$APP/Contents/Resources"
  cp "$DEST/musicafv.icns" "$APP/Contents/Resources/musicafv.icns"
  cat > "$APP/Contents/MacOS/MusicaFV" <<LANZADOR
#!/bin/sh
cd "$DEST"
exec "$DEST/.venv/bin/python" "$DEST/app.py"
LANZADOR
  chmod +x "$APP/Contents/MacOS/MusicaFV"
  cat > "$APP/Contents/Info.plist" <<PLIST
<?xml version="1.0" encoding="UTF-8"?>
<!DOCTYPE plist PUBLIC "-//Apple//DTD PLIST 1.0//EN" "http://www.apple.com/DTDs/PropertyList-1.0.dtd">
<plist version="1.0"><dict>
  <key>CFBundleName</key><string>MusicaFV</string>
  <key>CFBundleIdentifier</key><string>io.github.lck1ng.musicafv</string>
  <key>CFBundleExecutable</key><string>MusicaFV</string>
  <key>CFBundleIconFile</key><string>musicafv</string>
  <key>CFBundlePackageType</key><string>APPL</string>
</dict></plist>
PLIST
  echo "==> Listo. Abre MusicaFV desde Launchpad o desde la carpeta Aplicaciones de tu usuario."
else
  mkdir -p "$HOME/.local/share/applications"
  cat > "$HOME/.local/share/applications/musicafv.desktop" <<DESKTOP
[Desktop Entry]
Type=Application
Name=MusicaFV
Comment=Musica y videos sin anuncios
Exec="$DEST/.venv/bin/python" "$DEST/app.py"
Path=$DEST
Icon=$DEST/static/marca/icono-app.png
Categories=AudioVideo;Audio;Player;
Terminal=false
DESKTOP
  echo "==> Listo. Busca MusicaFV en el menu de aplicaciones."
fi
