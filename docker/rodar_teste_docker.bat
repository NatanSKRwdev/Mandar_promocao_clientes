@echo off
echo ============================================
echo  Teste do Instalador via Docker
echo  (testa instalacao — nao a interface grafica)
echo ============================================
echo.

cd /d "%~dp0.."

echo Construindo imagem e rodando testes...
docker compose -f docker/docker-compose.yml build --no-cache
if %errorlevel% neq 0 (
    echo.
    echo FALHOU na construcao da imagem.
    echo Verifique se o Docker esta em modo Windows containers.
    pause
    exit /b 1
)

docker compose -f docker/docker-compose.yml run --rm teste-instalador
if %errorlevel% neq 0 (
    echo.
    echo FALHOU — algum check nao passou.
    pause
    exit /b 1
)

echo.
echo ============================================
echo  TODOS OS CHECKS PASSARAM
echo  O instalador funciona em maquina limpa.
echo ============================================
pause
