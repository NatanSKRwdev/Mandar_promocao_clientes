@echo off
setlocal

set "ROOT=%~dp0"
cd /d "%ROOT%"

set "NODE_PORTABLE_VERSION=v20.19.0"
set "NODE_PORTABLE_ZIP=assets\node-%NODE_PORTABLE_VERSION%-win-x64.zip"
set "NODE_PORTABLE_URL=https://nodejs.org/dist/%NODE_PORTABLE_VERSION%/node-%NODE_PORTABLE_VERSION%-win-x64.zip"
set "NODE_PORTABLE_DIR=runtime\node"
set "PUPPETEER_RUNTIME_DIR=runtime\chrome"
set "NODE_CMD=node"
set "NPM_CMD=npm"

echo ============================================
echo  Disparador de Promocoes - Gerador de .exe
echo ============================================
echo.

echo [1/6] Verificando Node.js para o build...
node --version > nul 2>&1
if %errorlevel% neq 0 (
    if exist "%NODE_PORTABLE_DIR%\node.exe" (
        set "NODE_CMD=%NODE_PORTABLE_DIR%\node.exe"
        set "NPM_CMD=%NODE_PORTABLE_DIR%\npm.cmd"
        echo Node.js global nao encontrado. Usando runtime local.
    ) else (
        echo Node.js global nao encontrado. O build vai baixar e preparar um runtime local.
    )
) else (
    echo Node.js global encontrado.
)

echo.
echo [2/6] Baixando runtimes necessarios para o instalador...
if not exist "assets" mkdir "assets"
if not exist "runtime" mkdir "runtime"

if not exist "assets\MicrosoftEdgeWebview2Setup.exe" (
    powershell -NoProfile -ExecutionPolicy Bypass -Command "Invoke-WebRequest -Uri 'https://go.microsoft.com/fwlink/p/?LinkId=2124703' -OutFile 'assets\\MicrosoftEdgeWebview2Setup.exe'"
    if errorlevel 1 goto :build_error
)

if not exist "%NODE_PORTABLE_ZIP%" (
    powershell -NoProfile -ExecutionPolicy Bypass -Command "Invoke-WebRequest -Uri '%NODE_PORTABLE_URL%' -OutFile '%NODE_PORTABLE_ZIP%'"
    if errorlevel 1 goto :build_error
)

echo.
echo [3/6] Preparando Node.js portatil...
powershell -NoProfile -ExecutionPolicy Bypass -Command ^
    "$dest = Join-Path (Get-Location) '%NODE_PORTABLE_DIR%';" ^
    "$zip = Join-Path (Get-Location) '%NODE_PORTABLE_ZIP%';" ^
    "if (Test-Path $dest) { Remove-Item -LiteralPath $dest -Recurse -Force };" ^
    "New-Item -ItemType Directory -Path $dest | Out-Null;" ^
    "$tmp = Join-Path $env:TEMP ('node-portable-' + [guid]::NewGuid().ToString());" ^
    "Expand-Archive -LiteralPath $zip -DestinationPath $tmp -Force;" ^
    "$inner = Get-ChildItem -LiteralPath $tmp | Select-Object -First 1;" ^
    "Copy-Item -Path (Join-Path $inner.FullName '*') -Destination $dest -Recurse -Force;" ^
    "Remove-Item -LiteralPath $tmp -Recurse -Force"
if errorlevel 1 goto :build_error

echo.
echo [4/6] Instalando dependencias Python...
python -m pip install flask Pillow pywebview pyinstaller
if %errorlevel% neq 0 goto :build_error

echo.
echo [5/6] Instalando dependencias Node.js e empacotando navegador...
pushd wa_sender
call "%NPM_CMD%" install
if %errorlevel% neq 0 (
    popd
    goto :build_error
)

powershell -NoProfile -ExecutionPolicy Bypass -Command ^
    "$runtimeDir = Join-Path (Resolve-Path '..').Path '%PUPPETEER_RUNTIME_DIR%';" ^
    "if (Test-Path $runtimeDir) { Remove-Item -LiteralPath $runtimeDir -Recurse -Force };" ^
    "New-Item -ItemType Directory -Path $runtimeDir | Out-Null;" ^
    "$chromePath = & (Join-Path (Resolve-Path '..').Path '%NODE_CMD%') -e \"const p=require('puppeteer'); console.log(p.executablePath());\";" ^
    "if (-not $chromePath) { throw 'Nao foi possivel localizar o Chrome do Puppeteer.' };" ^
    "$chromePath = $chromePath.Trim();" ^
    "$chromeDir = Split-Path -Parent $chromePath;" ^
    "Copy-Item -Path (Join-Path $chromeDir '*') -Destination $runtimeDir -Recurse -Force"
if %errorlevel% neq 0 (
    popd
    goto :build_error
)
popd

echo.
echo [6/7] Gerando icone e executavel...
python create_icon.py
if %errorlevel% neq 0 goto :build_error

python -m PyInstaller ^
  --onefile ^
  --windowed ^
  --name "DisparadorDePromocoes" ^
  --icon "assets/icon.ico" ^
  --add-data "templates;templates" ^
  --hidden-import PIL._tkinter_finder ^
  --collect-all pywebview ^
  launcher.py

if %errorlevel% neq 0 goto :build_error

echo.
echo [7/7] Copiando arquivos de suporte para a pasta dist...
if not exist "dist\\wa_sender" mkdir "dist\\wa_sender"
if not exist "dist\\runtime" mkdir "dist\\runtime"

powershell -NoProfile -ExecutionPolicy Bypass -Command ^
    "$dist = Join-Path (Get-Location) 'dist';" ^
    "$sender = Join-Path $dist 'wa_sender';" ^
    "$runtime = Join-Path $dist 'runtime';" ^
    "if (Test-Path $sender) { Remove-Item -LiteralPath $sender -Recurse -Force };" ^
    "if (Test-Path $runtime) { Remove-Item -LiteralPath $runtime -Recurse -Force };" ^
    "Copy-Item -Path 'wa_sender' -Destination $dist -Recurse -Force;" ^
    "Copy-Item -Path 'runtime' -Destination $dist -Recurse -Force"
if %errorlevel% neq 0 goto :build_error

echo.
echo ============================================
echo  PRONTO!
echo.
echo  Executavel: dist\DisparadorDePromocoes.exe
echo  Pasta dist pronta para teste local com:
echo   - dist\wa_sender
echo   - dist\runtime
echo  Instalador agora leva:
echo   - WebView2 bootstrapper
echo   - Node.js portatil em runtime\node
echo   - Chromium do Puppeteer em runtime\chrome
echo ============================================
pause
exit /b 0

:build_error
echo.
echo ERRO durante o build/empacotamento.
pause
exit /b 1
