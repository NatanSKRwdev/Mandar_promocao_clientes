# Testa se o instalador funciona em uma maquina Windows limpa.
# NAO testa a interface grafica (pywebview) nem o WhatsApp - isso requer display.
# Para testar o app completo, use o Windows Sandbox (ver testar_sandbox.wsb).

FROM mcr.microsoft.com/windows/servercore:ltsc2022

SHELL ["powershell", "-Command", "$ErrorActionPreference = 'Stop'; $ProgressPreference = 'SilentlyContinue';"]

# 1. Copia o instalador
COPY InstaladorFinal/Instalador_Disparador_Promocoes.exe C:/install/setup.exe

# 2. Roda o instalador silenciosamente
RUN Write-Host '>>> Rodando instalador...' ; \
    Start-Process 'C:\install\setup.exe' \
        -ArgumentList '/VERYSILENT', '/SUPPRESSMSGBOXES', '/NORESTART' -Wait ; \
    Write-Host '>>> Instalador concluido.'

# 3. Verifica se os arquivos foram instalados corretamente
RUN $base = 'C:\Users\ContainerAdministrator\AppData\Local\Programs\DisparadorDePromocoes' ; \
    $exePath = Join-Path $base 'DisparadorDePromocoes.exe' ; \
    if (Test-Path $exePath) { \
        Write-Host '>>> OK: Executavel instalado em' $exePath ; \
    } else { \
        Write-Host '>>> FALHOU: Executavel nao encontrado!' ; \
        exit 1 \
    }

# 4. Verifica se o runtime interno foi instalado
RUN $base = 'C:\Users\ContainerAdministrator\AppData\Local\Programs\DisparadorDePromocoes' ; \
    $nodePath = Join-Path $base 'runtime\node\node.exe' ; \
    $chromePath = Join-Path $base 'runtime\chrome\chrome.exe' ; \
    if (-not (Test-Path $nodePath)) { Write-Host '>>> FALHOU: node.exe nao foi empacotado.' ; exit 1 } ; \
    if (-not (Test-Path $chromePath)) { Write-Host '>>> FALHOU: chrome.exe nao foi empacotado.' ; exit 1 } ; \
    Write-Host '>>> OK: runtimes internos encontrados.'

# 5. Verifica se o atalho da area de trabalho foi criado
RUN $shortcut = 'C:\Users\Public\Desktop\Disparador de Promocoes.lnk' ; \
    if (Test-Path $shortcut) { \
        Write-Host '>>> OK: Atalho criado na area de trabalho.' ; \
    } else { \
        Write-Host '>>> AVISO: Atalho nao encontrado em' $shortcut ; \
    }

# 6. Verifica se o Node.js interno responde
RUN Write-Host '>>> Verificando Node.js interno...' ; \
    $nodeVersion = & 'C:\Users\ContainerAdministrator\AppData\Local\Programs\DisparadorDePromocoes\runtime\node\node.exe' --version ; \
    Write-Host '>>> OK: Node.js interno disponivel:' $nodeVersion

CMD ["powershell", "-Command", "Write-Host 'Container de teste pronto. Todos os checks passaram.'"]
