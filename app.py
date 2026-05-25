import csv
import io
import re
import threading

import os

from flask import Flask, render_template, request, jsonify

from whatsapp_sender import WhatsAppSender

# Suporta execucao normal e como executavel PyInstaller
_template_dir = os.environ.get('TEMPLATE_DIR', os.path.join(os.path.dirname(os.path.abspath(__file__)), 'templates'))
app = Flask(__name__, template_folder=_template_dir)
app.secret_key = 'promo-sender-secret-2024'

sender = WhatsAppSender()


# ---------------------------------------------------------------------------
# CSV parsing
# ---------------------------------------------------------------------------

def extract_phone(row: dict) -> str | None:
    """Try to get a WhatsApp-compatible phone number from a CSV row."""
    candidates = [
        row.get('Phone', ''),
        row.get('Default Address Phone', ''),
    ]
    for val in candidates:
        cleaned = re.sub(r'\D', '', val.strip())
        if len(cleaned) >= 8:
            return cleaned

    # Extract from Note field: "WhatsApp: 5511940241309"
    note = row.get('Note', '')
    match = re.search(r'WhatsApp[:\s]+(\d[\d\s\-().]+)', note, re.IGNORECASE)
    if match:
        cleaned = re.sub(r'\D', '', match.group(1))
        if len(cleaned) >= 8:
            return cleaned

    return None


def parse_csv(content: str) -> list[dict]:
    customers = []
    try:
        reader = csv.DictReader(io.StringIO(content))
        for row in reader:
            first = row.get('First Name', '').strip()
            last = row.get('Last Name', '').strip()
            name = f"{first} {last}".strip() or 'Sem nome'
            email = row.get('Email', '').strip()
            phone = extract_phone(row)
            cid = row.get('Customer ID', '').strip().lstrip("'")

            customers.append({
                'id': cid,
                'name': name,
                'email': email,
                'phone': phone or '',
                'has_phone': phone is not None,
            })
    except Exception as e:
        return []
    return customers


# ---------------------------------------------------------------------------
# Routes
# ---------------------------------------------------------------------------

import json

def get_clients_file_path():
    app_dir = os.environ.get('APP_DIR', os.path.dirname(os.path.abspath(__file__)))
    return os.path.join(app_dir, 'clientes.json')


def normalize_customer(customer: dict) -> dict:
    phone = re.sub(r'\D', '', str(customer.get('phone', '')).strip())
    return {
        'id': str(customer.get('id', '')).strip(),
        'name': str(customer.get('name', '')).strip() or 'Sem nome',
        'email': str(customer.get('email', '')).strip(),
        'phone': phone,
        'has_phone': len(phone) >= 8,
    }


def save_customers_file(customers: list[dict]) -> None:
    with open(get_clients_file_path(), 'w', encoding='utf-8') as f:
        json.dump(customers, f, ensure_ascii=False)

@app.route('/')
def index():
    return render_template('index.html')

@app.route('/clientes', methods=['GET'])
def get_customers():
    path = get_clients_file_path()
    if os.path.exists(path):
        try:
            with open(path, 'r', encoding='utf-8') as f:
                customers = json.load(f)
            return jsonify({'customers': customers, 'total': len(customers)})
        except Exception:
            pass
    return jsonify({'customers': [], 'total': 0})

@app.route('/upload', methods=['POST'])
def upload_csv():
    if 'file' not in request.files:
        return jsonify({'error': 'Nenhum arquivo enviado'}), 400

    file = request.files['file']
    if not file.filename:
        return jsonify({'error': 'Arquivo sem nome'}), 400

    try:
        content = file.read().decode('utf-8-sig')
    except UnicodeDecodeError:
        try:
            file.seek(0)
            content = file.read().decode('latin-1')
        except Exception:
            return jsonify({'error': 'Nao foi possivel ler o arquivo'}), 400

    customers = parse_csv(content)
    if not customers:
        return jsonify({'error': 'Nenhum cliente encontrado no CSV'}), 400

    try:
        save_customers_file(customers)
    except Exception:
        pass

    return jsonify({'customers': customers, 'total': len(customers)})


@app.route('/clientes', methods=['POST'])
def save_customers():
    data = request.get_json(force=True)
    customers = data.get('customers', [])

    if not isinstance(customers, list):
        return jsonify({'error': 'Lista de clientes invalida'}), 400

    normalized = [normalize_customer(customer) for customer in customers]

    try:
        save_customers_file(normalized)
    except Exception as exc:
        return jsonify({'error': f'Nao foi possivel salvar os clientes: {exc}'}), 500

    return jsonify({'status': 'saved', 'customers': normalized, 'total': len(normalized)})


@app.route('/send', methods=['POST'])
def send_messages():
    if sender.get_status()['running']:
        return jsonify({'error': 'Envio ja em andamento'}), 409

    data = request.get_json(force=True)
    customers = data.get('customers', [])
    message = data.get('message', '').strip()
    include_email = data.get('includeEmail', True)
    email_text = data.get('emailText', 'Verifique seu e-mail ({email}) para aceitar nosso convite no nosso site.')
    image_base64 = data.get('imageBase64')
    send_method = data.get('sendMethod', 'desktop')

    if not customers:
        return jsonify({'error': 'Nenhum cliente selecionado'}), 400
    if not message:
        return jsonify({'error': 'Mensagem nao pode estar vazia'}), 400

    thread = threading.Thread(
        target=sender.send_bulk,
        args=(customers, message, include_email, email_text, send_method, image_base64),
        daemon=True,
    )
    thread.start()

    return jsonify({'status': 'started', 'total': len(customers)})


@app.route('/stop', methods=['POST'])
def stop_sending():
    sender.stop()
    return jsonify({'status': 'stopping'})


@app.route('/status')
def get_status():
    return jsonify(sender.get_status())


if __name__ == '__main__':
    import webbrowser
    webbrowser.open('http://localhost:5000')
    app.run(debug=False, port=5000)
