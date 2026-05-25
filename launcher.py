"""
Ponto de entrada principal.
Inicia o servidor Flask em background e abre a interface 
em uma janela de aplicativo nativo usando pywebview.
"""

import sys
import os
import threading
import time
import webview

# ── Caminhos para funcionar tanto em .py quanto como .exe ──────────────────
if getattr(sys, 'frozen', False):
    # Rodando como executavel PyInstaller
    BASE_DIR = sys._MEIPASS                          # arquivos empacotados
    APP_DIR  = os.path.dirname(sys.executable)       # pasta do .exe
else:
    BASE_DIR = os.path.dirname(os.path.abspath(__file__))
    APP_DIR  = BASE_DIR

# Informa ao app.py e whatsapp_sender.py onde estao os recursos
os.environ['TEMPLATE_DIR'] = os.path.join(BASE_DIR, 'templates')
os.environ['APP_DIR']      = APP_DIR

# ── Importa o Flask app (apos definir as variaveis de ambiente) ─────────────
from app import app, sender

def start_flask():
    app.run(host='127.0.0.1', port=5000, debug=False, use_reloader=False, threaded=True)

def wait_for_flask(host='127.0.0.1', port=5000, timeout=15):
    """Aguarda o Flask subir antes de abrir a janela."""
    import socket
    deadline = time.time() + timeout
    while time.time() < deadline:
        try:
            with socket.create_connection((host, port), timeout=0.5):
                return True
        except OSError:
            time.sleep(0.1)
    return False

def main():
    # Inicia Flask em thread daemon
    flask_thread = threading.Thread(target=start_flask, daemon=True)
    flask_thread.start()

    # Aguarda Flask estar pronto antes de abrir a janela
    wait_for_flask()

    # Cria janela nativa (webview bloqueia ate a janela fechar)
    webview.create_window(
        'Disparador de Promocoes', 
        'http://127.0.0.1:5000', 
        width=1280, 
        height=800,
        min_size=(900, 600),
        background_color='#0d1117'
    )
    
    # Inicia a interface desktop
    try:
        webview.start(gui='edgechromium')
    except Exception as e:
        print("Erro ao iniciar interface nativa:", e)
        # Se falhar (ex: rodando fora do instalador sem WebView2), tenta o padrão
        webview.start()
    
    # Ao fechar a janela, encerrar dependencias
    sender.close()
    os._exit(0)

if __name__ == '__main__':
    main()
