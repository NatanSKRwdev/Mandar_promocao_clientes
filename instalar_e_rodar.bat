@echo off
echo Instalando dependencias Python...
python -m pip install flask pywebview Pillow

echo.
echo Instalando dependencias Node.js...
cd wa_sender && npm install && cd ..

echo.
echo Iniciando aplicativo (modo desenvolvimento)...
python launcher.py
