import json
import os
import subprocess
import tempfile
import threading
import time
from pathlib import Path


class WhatsAppSender:
    def __init__(self):
        self._lock = threading.Lock()
        self._process = None
        self._job_path = None
        self.status = {
            'running': False,
            'total': 0,
            'sent': 0,
            'failed': 0,
            'skipped': 0,
            'current_name': '',
            'current_index': 0,
            'errors': [],
            'logs': [],
            'waiting_qr': False,
            'qr_data_url': None,
            'elapsed_seconds': 0,
            'speed_per_min': 0,
            'eta_seconds': 0,
        }

    def _log(self, msg):
        with self._lock:
            self.status['logs'].append(msg)
            if len(self.status['logs']) > 300:
                self.status['logs'] = self.status['logs'][-300:]

    def _wa_sender_dir(self):
        """Retorna o caminho da pasta wa_sender (funciona em dev e no .exe)."""
        return self._find_companion_dir('wa_sender')

    def _wa_sender_script(self):
        return os.path.join(self._wa_sender_dir(), 'index.js')

    def _session_dir(self):
        app_dir = os.environ.get('APP_DIR', os.path.dirname(os.path.abspath(__file__)))
        return os.path.join(app_dir, 'wa_session')

    def _find_companion_dir(self, folder_name):
        app_dir = Path(os.environ.get('APP_DIR', os.path.dirname(os.path.abspath(__file__))))
        module_dir = Path(os.path.dirname(os.path.abspath(__file__)))
        candidates = [
            app_dir / folder_name,
            app_dir.parent / folder_name,
            module_dir / folder_name,
        ]

        for candidate in candidates:
            if candidate.exists():
                return str(candidate)

        return str(app_dir / folder_name)

    def _node_command(self):
        """Prefere o Node.js portatil empacotado com o app."""
        app_dir = Path(os.environ.get('APP_DIR', os.path.dirname(os.path.abspath(__file__))))
        candidates = [
            app_dir / 'runtime' / 'node' / 'node.exe',
            app_dir.parent / 'runtime' / 'node' / 'node.exe',
        ]
        for bundled in candidates:
            if bundled.exists():
                return str(bundled)
        return 'node'

    def _update_metrics(self, start_time):
        if not start_time:
            return

        elapsed = max(0.0, time.time() - start_time)
        processed = self.status['sent'] + self.status['failed'] + self.status['skipped']
        speed_per_sec = processed / elapsed if elapsed > 0 else 0.0
        remaining = self.status['total'] - processed
        eta = (remaining / speed_per_sec) if speed_per_sec > 0 else 0.0

        self.status['elapsed_seconds'] = elapsed
        self.status['speed_per_min'] = speed_per_sec * 60
        self.status['eta_seconds'] = eta

    def send_bulk(self, customers, message_template, include_email, email_text, send_method=None, image_base64=None):
        with self._lock:
            self.status = {
                'running': True,
                'total': len(customers),
                'sent': 0,
                'failed': 0,
                'skipped': 0,
                'current_name': '',
                'current_index': 0,
                'errors': [],
                'logs': [],
                'waiting_qr': False,
                'qr_data_url': None,
                'elapsed_seconds': 0,
                'speed_per_min': 0,
                'eta_seconds': 0,
            }
        start_time = None

        # Escreve o job em arquivo temporario
        job = {
            'customers': customers,
            'message': message_template,
            'includeEmail': include_email,
            'emailText': email_text,
            'imageBase64': image_base64,
            'sessionDir': self._session_dir(),
        }

        tmp = tempfile.NamedTemporaryFile(
            mode='w', suffix='.json', delete=False, encoding='utf-8'
        )
        json.dump(job, tmp, ensure_ascii=False)
        tmp.close()
        self._job_path = tmp.name

        # Remove arquivo de parada anterior se existir
        stop_file = self._job_path + '.stop'
        if os.path.exists(stop_file):
            os.remove(stop_file)

        script = self._wa_sender_script()

        try:
            if not os.path.exists(script):
                raise FileNotFoundError(f'Arquivo do sender nao encontrado: {script}')

            self._process = subprocess.Popen(
                [self._node_command(), script, self._job_path],
                stdout=subprocess.PIPE,
                stderr=subprocess.STDOUT,
                text=True,
                encoding='utf-8',
                errors='replace',
                bufsize=1,
                cwd=self._wa_sender_dir(),
            )

            for raw_line in self._process.stdout:
                raw_line = raw_line.strip()
                if not raw_line:
                    continue

                try:
                    evt = json.loads(raw_line)
                except json.JSONDecodeError:
                    self._log(raw_line)
                    continue

                t = evt.get('type', '')

                if t == 'log':
                    self._log(evt.get('msg', ''))

                elif t == 'qr':
                    with self._lock:
                        self.status['waiting_qr'] = True
                        self.status['qr_data_url'] = evt.get('dataUrl')

                elif t == 'ready':
                    with self._lock:
                        start_time = time.time()
                        self.status['waiting_qr'] = False
                        self.status['qr_data_url'] = None
                        self._update_metrics(start_time)
                    self._log('Conectado. Enviando mensagens...')

                elif t == 'sent':
                    with self._lock:
                        self.status['sent'] += 1
                        self.status['current_index'] = evt.get('index', 0) + 1
                        self.status['current_name'] = evt.get('name', '')
                        self._update_metrics(start_time)
                    self._log(f"  OK — {evt.get('name')}")

                elif t == 'failed':
                    err = evt.get('error', 'Erro desconhecido')
                    with self._lock:
                        self.status['failed'] += 1
                        self.status['current_index'] = evt.get('index', 0) + 1
                        self.status['current_name'] = evt.get('name', '')
                        self.status['errors'].append(f"{evt.get('name')}: {err}")
                        self._update_metrics(start_time)
                    self._log(f"  FALHOU — {evt.get('name')}: {err}")

                elif t == 'skipped':
                    with self._lock:
                        self.status['skipped'] += 1
                        self.status['current_index'] = evt.get('index', 0) + 1
                        self._update_metrics(start_time)
                    self._log(f"  Pulado — {evt.get('name')} (sem telefone)")

                elif t == 'done':
                    self._log('Processo concluido.')

                elif t == 'abort':
                    err = evt.get('error', '')
                    self._log(f'ERRO FATAL: {err}')
                    with self._lock:
                        self.status['errors'].append(err)

            self._process.wait()

        except FileNotFoundError as exc:
            self._log(f'ERRO: {exc}')
            with self._lock:
                self.status['errors'].append(str(exc))
        except Exception as e:
            self._log(f'Erro geral: {str(e)}')
        finally:
            # Limpeza
            try:
                os.remove(self._job_path)
            except Exception:
                pass
            if os.path.exists(stop_file):
                try:
                    os.remove(stop_file)
                except Exception:
                    pass
            with self._lock:
                self._update_metrics(start_time)
                self.status['running'] = False
                self.status['current_name'] = ''
                self.status['waiting_qr'] = False

    def stop(self):
        with self._lock:
            self.status['running'] = False
        # Cria arquivo de parada para o Node.js detectar
        if self._job_path:
            try:
                open(self._job_path + '.stop', 'w').close()
            except Exception:
                pass
        if self._process and self._process.poll() is None:
            try:
                self._process.terminate()
            except Exception:
                pass

    def get_status(self):
        with self._lock:
            return dict(self.status)

    def close(self):
        self.stop()
