# Disparador de Promocoes — Documentacao para IA

> **INSTRUCAO OBRIGATORIA:** Toda vez que uma IA modificar qualquer parte deste projeto, ela DEVE atualizar este arquivo refletindo o que mudou. Isso inclui novos arquivos, funcionalidades adicionadas, bugs corrigidos, dependencias alteradas e qualquer decisao de arquitetura. Este arquivo e a fonte de verdade do estado atual do projeto.
>
> **INSTRUCAO OBRIGATORIA DE ENTREGA:** Sempre que uma IA alterar o comportamento do app, interface, fluxo de envio, dependencias empacotadas, instalador ou qualquer parte que afete o uso final, ela DEVE tambem regenerar o executavel e o instalador (`dist\DisparadorDePromocoes.exe` e `InstaladorFinal\Instalador_Disparador_Promocoes.exe`) antes de encerrar o trabalho, salvo se houver bloqueio tecnico explicito.

---

## O que e este projeto

Aplicativo desktop para envio em massa de mensagens de promocao pelo WhatsApp. O usuario carrega uma lista de clientes via CSV, escreve a mensagem, opcionalmente inclui o e-mail do cliente ao final, e dispara para todos automaticamente via whatsapp-web.js (Node.js).

Desenvolvido para Windows. Roda como servidor Flask local, a interface abre em uma janela nativa (pywebview), e o executavel final e gerado com PyInstaller.

---

## Arquitetura

```
Mandar_promoção_clientes/
├── launcher.py              # Ponto de entrada do .exe — inicia Flask, aguarda subir, abre janela nativa
├── app.py                   # Servidor Flask — rotas HTTP, parsing de CSV, persistencia de clientes
├── whatsapp_sender.py       # Chama wa_sender/index.js como subprocesso e le o status via JSON lines
├── templates/
│   └── index.html           # Interface completa (HTML + CSS + JS vanilla, tema escuro)
├── wa_sender/
│   ├── index.js             # Script Node.js — envia mensagens via whatsapp-web.js
│   ├── package.json         # Dependencias Node.js (whatsapp-web.js, qrcode)
│   └── node_modules/        # Instalado via npm install (nao versionar)
├── assets/
│   ├── icon_base.png        # Imagem base do icone (3D estilo iOS, fornecida pelo usuario)
│   └── icon.ico             # Icone gerado (multi-resolucao: 16/32/48/64/128/256px)
├── testes/
│   ├── clientes_teste.csv   # 10 clientes com mesmo numero (testes unitarios)
│   └── clientes_teste2.csv  # 10 clientes alternando entre dois numeros
├── docker/
│   ├── Dockerfile           # Testa instalador em Windows Server Core limpo
│   ├── docker-compose.yml   # Orquestra o container de teste
│   ├── rodar_teste_docker.bat # Roda o teste com um clique
│   └── testar_sandbox.wsb   # Abre Windows Sandbox para testar o app completo (com GUI)
├── create_icon.py           # Gera assets/icon.ico a partir de assets/icon_base.png
├── build.bat                # Instala deps Python+Node e gera o .exe com PyInstaller
├── installer.iss            # Script Inno Setup para gerar instalador estilo "Next > Next"
├── instalar_e_rodar.bat     # Roda em modo desenvolvimento (sem gerar .exe)
├── requirements.txt         # Dependencias Python (referencia — build.bat e a fonte de verdade)
└── CLAUDE.md                # Este arquivo
```

Gerados em runtime (nao versionar):
```
dist/                    # .exe gerado pelo PyInstaller
Output/                  # Instalador .exe gerado pelo Inno Setup
wa_session/              # Sessao persistente do WhatsApp Web (whatsapp-web.js LocalAuth)
clientes.json            # Ultimo CSV processado (auto-carregado na proxima abertura)
*.spec                   # Spec file gerado pelo PyInstaller
__pycache__/             # Cache Python
```

---

## Fluxo da aplicacao

1. Usuario clica duas vezes no `.exe` (ou roda `python launcher.py`)
2. `launcher.py` define variaveis de ambiente (`TEMPLATE_DIR`, `APP_DIR`) antes de importar os outros modulos
3. Flask sobe em `127.0.0.1:5000` numa thread daemon
4. `launcher.py` aguarda o Flask estar pronto via socket antes de abrir a janela (evita race condition)
5. `pywebview` abre uma janela nativa do Windows apontando para `http://127.0.0.1:5000`
6. Ao fechar a janela, o programa encerra via `os._exit(0)`
7. Usuario carrega CSV (ou os clientes do ultimo CSV sao carregados automaticamente de `clientes.json`)
8. Usuario escreve a mensagem e clica em enviar
9. `whatsapp_sender.py` chama `node wa_sender/index.js` e le o status linha a linha via stdout JSON

---

## Rotas Flask (app.py)

| Metodo | Rota        | Descricao                                                          |
|--------|-------------|--------------------------------------------------------------------|
| GET    | `/`         | Serve o `index.html`                                               |
| GET    | `/clientes` | Retorna clientes salvos em `clientes.json` (persistencia entre sessoes) |
| POST   | `/clientes` | Salva manualmente a lista editada de clientes em `clientes.json`   |
| POST   | `/upload`   | Recebe CSV, parseia, salva em `clientes.json`, retorna lista JSON  |
| POST   | `/send`     | Inicia envio em background thread, retorna status                  |
| POST   | `/stop`     | Interrompe envio em andamento                                      |
| GET    | `/status`   | Retorna progresso atual (polling a cada 1.5s pelo JS)              |

---

## Parsing do CSV

O app aceita exports do Shopify (formato padrao). Extrai o telefone de tres lugares, nessa ordem de prioridade:

1. Coluna `Phone`
2. Coluna `Default Address Phone`
3. Campo `Note` com o padrao `WhatsApp: 5511940241309`

Campos lidos: `Customer ID`, `First Name`, `Last Name`, `Email`, `Phone`, `Default Address Phone`, `Note`.

O ultimo CSV processado e salvo em `clientes.json` ao lado do `.exe`. Na proxima abertura, o JS chama `/clientes` e recarrega a tabela automaticamente.

---

## Logica de envio (whatsapp_sender.py + wa_sender/index.js)

**Usa whatsapp-web.js (Node.js)** — conecta diretamente ao protocolo do WhatsApp Web sem abrir browser visivel. Cada mensagem leva ~1-2 segundos (apenas latencia de rede).

### Fluxo
1. Python escreve um `job.json` temporario com clientes e configuracoes
2. Python abre `node wa_sender/index.js job.json` como subprocesso
3. Node.js inicializa o cliente WhatsApp Web (puppeteer headless)
4. Se nao houver sessao salva: gera QR Code como data URL e envia para o Python via stdout JSON
5. Python atualiza o status; a interface exibe o QR em um modal para o usuario escanear
6. Apos autenticacao (ou sessao restaurada automaticamente), Node envia todas as mensagens
7. Para cada cliente: verifica se o numero existe no WhatsApp, envia, aguarda ~0.7s
8. Status e enviado linha a linha como JSON para o Python via stdout

### Comunicacao Python <-> Node (JSON lines no stdout)
| type      | campos extras                        | significado                        |
|-----------|--------------------------------------|------------------------------------|
| `log`     | `msg`                                | Linha de log para exibir           |
| `qr`      | `dataUrl`                            | QR Code como data URL (PNG base64) |
| `ready`   | —                                    | Conectado, iniciando envios        |
| `sent`    | `index`, `name`                      | Mensagem enviada com sucesso       |
| `failed`  | `index`, `name`, `error`             | Falha ao enviar                    |
| `skipped` | `index`, `name`                      | Pulado (sem telefone)              |
| `done`    | —                                    | Todos os clientes processados      |
| `abort`   | `error`                              | Erro fatal, processo encerrado     |

### Parada antecipada
Python cria um arquivo `job.json.stop` quando o usuario clica em Parar. O Node verifica sua existencia a cada 500ms e interrompe o loop.

### Sessao persistente
Salva em `wa_session/` ao lado do `.exe` via `LocalAuth` do whatsapp-web.js. O usuario so escaneia o QR uma vez. O slot de dispositivo conectado fica permanente no WhatsApp — ocupa 1 dos 4 slots do WhatsApp Business.

---

## Variaveis de ambiente internas

Definidas pelo `launcher.py` antes de qualquer import:

| Variavel       | Valor em dev                        | Valor no .exe                     |
|----------------|-------------------------------------|-----------------------------------|
| `TEMPLATE_DIR` | `<pasta do projeto>/templates`      | `sys._MEIPASS/templates`          |
| `APP_DIR`      | `<pasta do projeto>`                | `pasta onde o .exe esta salvo`    |

`APP_DIR` e usado por `app.py` para salvar/ler `clientes.json` e por `whatsapp_sender.py` para localizar `wa_sender/`.

---

## Dependencias reais (build.bat e a fonte de verdade)

### Python
| Pacote      | Uso                                                              |
|-------------|------------------------------------------------------------------|
| flask       | Servidor web local                                               |
| pywebview   | Janela nativa desktop (renderiza o Flask sem abrir o navegador)  |
| Pillow      | Processamento do icon_base.png para gerar icon.ico               |
| pyinstaller | Empacotamento em .exe                                            |

### Node.js (wa_sender/)
| Pacote           | Uso                                                        |
|------------------|------------------------------------------------------------|
| whatsapp-web.js  | Conexao direta ao protocolo WhatsApp Web (sem browser UI)  |
| qrcode           | Gera QR Code como data URL PNG para exibir na interface    |

> **Nota:** `requirements.txt` esta desatualizado. A referencia correta e o `build.bat`.
> O app final nao depende mais de Node.js instalado globalmente: o `build.bat` baixa um runtime portatil para `runtime/node/` e o instalador copia essa pasta junto do programa.
> O Chromium usado pelo Puppeteer tambem e empacotado em `runtime/chrome/`, evitando erro de `chrome.exe not found` em maquinas limpas/Sandbox.

---

## Geracao do executavel

Comando usado no `build.bat` (4 etapas):

```bat
:: 1. Verifica Node.js
node --version

:: 2. Instala dependencias Python
python -m pip install flask pyautogui Pillow pywebview pyinstaller

:: 3. Instala dependencias Node.js
cd wa_sender && npm install && cd ..

:: 4. Gera icone e empacota com PyInstaller
python create_icon.py
python -m PyInstaller ^
  --onefile --windowed ^
  --name "DisparadorDePromocoes" ^
  --icon "assets/icon.ico" ^
  --add-data "templates;templates" ^
  --hidden-import PIL._tkinter_finder ^
  --collect-all pywebview ^
  launcher.py
```

**Importante:** usar `python -m pip` e `python -m PyInstaller` em vez de `pip`/`pyinstaller` diretamente.

**Problema conhecido recorrente:** A instalacao do Python 3.12 perde o arquivo `tempfile.py` da stdlib. Solucao:
```powershell
Invoke-WebRequest -Uri 'https://raw.githubusercontent.com/python/cpython/3.12/Lib/tempfile.py' -OutFile 'C:/Users/NATAN/AppData/Local/Programs/Python/Python312/Lib/tempfile.py' -UseBasicParsing
```
Se o pip tambem estiver corrompido, reinstalar via `get-pip.py` baixado de `https://bootstrap.pypa.io/get-pip.py`.

---

## Instalador (installer.iss)

Script para **Inno Setup** que gera um instalador estilo "Next > Next > Finish":

- Instala o `.exe` em `Arquivos de Programas\DisparadorDePromocoes`
- Instala silenciosamente o motor `Microsoft Edge WebView2 Runtime` via `MicrosoftEdgeWebview2Setup.exe` se a maquina nao possuir, para garantir que nao exista fallback de renderizacao para o IE11 (mantendo o design/CSS)
- Copia de forma recursiva toda a pasta `wa_sender/` para o diretorio `{app}`, impedindo que o motor apresente o erro `MODULE_NOT_FOUND`
- Copia a pasta `runtime/` para `{app}`, levando junto o `node.exe` portatil e o Chromium do Puppeteer
- Cria atalho na area de trabalho e no menu Iniciar
- Cria entrada de desinstalacao no Painel de Controle
- Nao requer privilegios de administrador (`PrivilegesRequired=lowest`)
- O instalador gerado fica em `InstaladorFinal\Instalador_Disparador_Promocoes.exe` (movido de /Output para evitar conflito de lock com o Sandbox - Erro 32)
- Icone lido de `assets\icon.ico`

Para gerar via linha de comando (Inno Setup instalado em `AppData\Local`):
```bat
"C:\Users\NATAN\AppData\Local\Programs\Inno Setup 6\ISCC.exe" installer.iss
```

---

## Testes e ambiente virtual

### Docker (testa o instalador — sem GUI)
Roda em Windows Server Core limpo, instala o programa e verifica:
- Executavel instalado no caminho correto
- Atalho criado
- Runtime interno `runtime/node/node.exe` presente
- Runtime interno `runtime/chrome/chrome.exe` presente

```bat
docker\rodar_teste_docker.bat
```

O `docker-compose.yml` usa `isolation: process` (requer Windows containers no Docker Desktop).

### Windows Sandbox (testa o app completo — com GUI)
Abre um Windows limpo e isolado com:
- `C:\Instalador\` — instalador do programa
- `C:\Testes\` — CSVs de teste (`clientes_teste.csv` e `clientes_teste2.csv`)

```
docker\testar_sandbox.wsb  (duplo clique)
```

Requer Windows 11 Pro com o recurso "Windows Sandbox" habilitado:
```
dism /online /Enable-Feature /FeatureName:Containers-DisposableClientVM /All /NoRestart
```

**Checklist de validacao dentro do Sandbox apos instalar:**
- Confirmar `DisparadorDePromocoes.exe` em `C:\Users\WDAGUtilityAccount\AppData\Local\Programs\DisparadorDePromocoes`
- Confirmar `runtime\node\node.exe`
- Confirmar `runtime\chrome\chrome.exe`
- Abrir o programa e validar que a interface carrega sem depender de Node.js/Chrome instalados globalmente
- Carregar um CSV de `C:\Testes` e verificar que o fluxo de envio exibe o QR Code normalmente

---

## Interface (index.html)

- Tema escuro (variaveis CSS, sem framework externo)
- Layout em duas colunas: esquerda = tabela de clientes, direita = configuracao e envio
- **Auto-carregamento:** ao abrir, busca `/clientes` e recarrega o ultimo CSV automaticamente
- Toggle para ativar/desativar inclusao do e-mail na mensagem
- Campo editavel para o texto do e-mail (suporta `{email}` como placeholder)
- Texto principal da promocao agora aceita placeholders `{nome}`, `{email}` e `{telefone}`
- Chips clicaveis inserem placeholders direto no cursor do textarea
- Preview em tempo real da mensagem final
- Preview usa o primeiro cliente selecionado como exemplo e mostra imagem anexada quando houver
- Upload opcional de uma imagem unica por disparo, enviada como legenda junto da mensagem
- Barra de progresso com polling via `fetch('/status')` a cada 1.5s durante envio
- Progresso mostra velocidade (msg/min), tempo decorrido e ETA/conclusao
- Log linha a linha do envio com cores (verde = ok, vermelho = erro)
- Selecao individual ou em massa de clientes (com/sem telefone destacados)
- Campo de busca em tempo real por nome, e-mail ou telefone na lista de clientes
- A busca apenas filtra a visualizacao; clientes que somem da tabela por causa do filtro continuam selecionados normalmente
- Nome, e-mail e telefone podem ser editados diretamente na tabela; as alteracoes sao salvas automaticamente em `clientes.json`
- Clientes tambem podem ser criados manualmente pela interface, sem precisar importar CSV
- Importacao de CSV com lista ja carregada abre escolha entre substituir ou mesclar
- Duplicatas por telefone sao detectadas no merge/importacao/cadastro manual e resolvidas por modal
- Modal de QR Code aparece automaticamente quando necessario e some apos o scan

---

## Historico de mudancas

| Data       | Mudanca                                                                                    |
|------------|--------------------------------------------------------------------------------------------|
| 2026-04-01 | Criacao inicial — Flask + Selenium + interface dark mode                                   |
| 2026-04-01 | Adicionado launcher.py com icone na bandeja (pystray) para gerar .exe                     |
| 2026-04-01 | Corrigido path de templates e sessao Chrome para funcionar no .exe                         |
| 2026-04-01 | build.bat atualizado para usar `python -m pip` e `python -m PyInstaller`                  |
| 2026-04-01 | Adicionado icon_base.png 3D estilo iOS e create_icon.py para gerar o .ico a partir dele   |
| 2026-04-01 | Substituido pystray+webbrowser por pywebview — app abre em janela nativa, nao no navegador|
| 2026-04-01 | Adicionado clientes.json — persiste o ultimo CSV e auto-carrega na proxima abertura        |
| 2026-04-01 | Removido Selenium; envio refeito com pyautogui + deep links whatsapp:// e web.whatsapp.com |
| 2026-04-01 | Adicionado metodo de envio na UI (radio: Desktop vs Web) e aviso de "nao mexa no mouse"   |
| 2026-04-01 | Criado installer.iss (Inno Setup) para gerar instalador estilo Next>Next. Output em /Output|
| 2026-04-02 | CLAUDE.md reescrito do zero para refletir estado real do projeto apos multiplas mudancas  |
| 2026-04-02 | Substituido pyautogui/deep-links por whatsapp-web.js (Node.js) — envio direto via protocolo WA, ~1-2s por mensagem |
| 2026-04-02 | Adicionado wa_sender/ (index.js + package.json) e comunicacao Python<->Node via JSON lines no stdout |
| 2026-04-02 | QR Code exibido em modal na propria interface (data URL gerado pelo Node com pacote qrcode) |
| 2026-04-02 | Removido radio de metodo de envio da UI (nao e mais necessario com whatsapp-web.js) |
| 2026-04-02 | Pasta reorganizada: icones em assets/, CSVs de teste em testes/, lixo removido (icon2.ico, TesteDeIcone.exe, spec, build/) |
| 2026-04-02 | Adicionado docker/ com Dockerfile, docker-compose.yml, rodar_teste_docker.bat e testar_sandbox.wsb |
| 2026-04-02 | Inno Setup instalado automaticamente via PowerShell; instalador gerado em Output/ via ISCC.exe |
| 2026-04-02 | Corrigido race condition no launcher.py — agora aguarda Flask estar pronto via socket antes de abrir janela pywebview |
| 2026-04-02 | testar_sandbox.wsb atualizado para mapear testes/ como C:\Testes\ dentro do Sandbox |
| 2026-04-02 | build.bat atualizado para baixar o bootstrapper `MicrosoftEdgeWebview2Setup.exe` automaticamente |
| 2026-04-02 | installer.iss mapeia recursivamente `wa_sender\*`, embutindo seus modulos no instalador para abafar o `MODULE_NOT_FOUND` |
| 2026-04-02 | installer.iss roda `MicrosoftEdgeWebview2Setup.exe` silenciosamente, garantindo a renderizacao css modern sem fallback MSHTML |
| 2026-04-02 | launcher.py forcado para `webview.start(gui='edgechromium')` impedindo interface quebrada sem Dark Mode |
| 2026-04-02 | Diretorio do .exe de saida do Inno Setup alterado para `InstaladorFinal/` (evita conflito Erro 32 do Windows Sandbox) |
| 2026-04-02 | build.bat passou a empacotar `runtime/node/` (Node.js portatil) e `runtime/chrome/` (Chromium do Puppeteer) para o instalador ficar autossuficiente em maquinas limpas |
| 2026-04-02 | whatsapp_sender.py agora prioriza `runtime/node/node.exe`; wa_sender/index.js prioriza `runtime/chrome/chrome.exe`; docker/Dockerfile passou a validar esses runtimes internos |
| 2026-04-02 | build real executado com sucesso: runtime interno preparado, `.exe` regenerado via PyInstaller e instalador recompilado via Inno Setup |
| 2026-04-02 | Validado manualmente no Windows Sandbox que o instalador novo funciona corretamente sem Node.js/Chrome instalados globalmente |
| 2026-04-02 | Delay entre mensagens reduzido de 1.5s para 0.7s em `wa_sender/index.js`, mantendo a validacao `isRegisteredUser` como meio-termo entre velocidade e seguranca |
| 2026-04-02 | `templates/index.html` ganhou busca em tempo real na lista de clientes; a filtragem nao desfaz selecoes ja feitas e o envio usa o conjunto selecionado completo, inclusive itens ocultos pela busca |
| 2026-04-02 | Clientes passaram a ser editaveis direto na tabela; `app.py` ganhou `POST /clientes` para persistencia manual e a interface salva automaticamente nome, e-mail e telefone sem perder a selecao |
| 2026-04-02 | Interface ganhou formulario para criar clientes manualmente (nome, e-mail e telefone) sem depender de importacao CSV; novos clientes entram na lista e sao persistidos em `clientes.json` |
| 2026-04-02 | Mensagem principal passou a aceitar placeholders `{nome}`, `{email}` e `{telefone}`; a interface ganhou chips de insercao, preview contextual por cliente, upload opcional de imagem, merge de CSVs, resolucao manual de duplicatas e metricas de progresso com velocidade/ETA |
| 2026-04-02 | `whatsapp_sender.py` ficou mais robusto para achar `wa_sender/` e `runtime/` tanto ao lado do `.exe` quanto na pasta pai do projeto, e `build.bat` passou a copiar essas pastas para `dist/` para facilitar teste local do executavel |
| 2026-04-02 | Corrigido envio de imagem em `wa_sender/index.js`: a versao atual do `whatsapp-web.js` nao possui `MessageMedia.fromDataURL`, entao a midia agora e criada manualmente a partir do Data URL recebido da interface |
