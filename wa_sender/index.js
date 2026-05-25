/**
 * wa_sender/index.js
 * Envia mensagens WhatsApp em massa via whatsapp-web.js.
 * Comunica com o Python via JSON lines no stdout.
 *
 * Uso: node index.js <caminho_para_job.json>
 *
 * Formato do job.json:
 * {
 *   "customers": [{ "name", "phone", "email" }, ...],
 *   "message": "texto da promocao",
 *   "includeEmail": true,
 *   "emailText": "Verifique seu e-mail ({email})...",
 *   "sessionDir": "/caminho/para/wa_session"
 * }
 *
 * Linhas de saida (JSON):
 *   { "type": "log",     "msg": "..." }
 *   { "type": "qr",      "dataUrl": "data:image/png;base64,..." }
 *   { "type": "ready" }
 *   { "type": "sent",    "index": N, "name": "..." }
 *   { "type": "failed",  "index": N, "name": "...", "error": "..." }
 *   { "type": "skipped", "index": N, "name": "..." }
 *   { "type": "done" }
 *   { "type": "abort",   "error": "..." }
 */

const { Client, LocalAuth, MessageMedia } = require('whatsapp-web.js');
const QRCode = require('qrcode');
const fs = require('fs');
const path = require('path');

// ── Helpers ────────────────────────────────────────────────────────────────
function out(obj) {
    process.stdout.write(JSON.stringify(obj) + '\n');
}

function sleep(ms) {
    return new Promise(resolve => setTimeout(resolve, ms));
}

function applyTemplate(template, customer) {
    return String(template || '')
        .replace(/\{nome\}/gi, customer.name || 'Sem nome')
        .replace(/\{email\}/gi, customer.email || '')
        .replace(/\{telefone\}/gi, customer.phone || '');
}

function mediaFromDataUrl(dataUrl) {
    const match = String(dataUrl || '').match(/^data:([^;]+);base64,(.+)$/);
    if (!match) {
        throw new Error('Arquivo de mídia inválido. Selecione a imagem novamente.');
    }

    const [, mimetype, data] = match;
    const extension = (mimetype.split('/')[1] || 'bin').split('+')[0];
    const filename = `midia.${extension}`;
    return new MessageMedia(mimetype, data, filename);
}

function findBundledChrome() {
    const candidates = [
        process.env.PUPPETEER_EXECUTABLE_PATH,
        path.join(__dirname, '..', 'runtime', 'chrome', 'chrome.exe'),
        path.join(__dirname, '..', 'runtime', 'chrome', 'chrome-win64', 'chrome.exe'),
    ].filter(Boolean);

    for (const candidate of candidates) {
        if (fs.existsSync(candidate)) {
            return candidate;
        }
    }

    return undefined;
}

// ── Leitura do job ─────────────────────────────────────────────────────────
const jobPath = process.argv[2];
if (!jobPath) {
    out({ type: 'abort', error: 'Caminho do job.json nao fornecido.' });
    process.exit(1);
}

let job;
try {
    job = JSON.parse(fs.readFileSync(jobPath, 'utf8'));
} catch (e) {
    out({ type: 'abort', error: 'Erro ao ler job.json: ' + e.message });
    process.exit(1);
}

const { customers, message, includeEmail, emailText, imageBase64, sessionDir } = job;
let stopRequested = false;
const bundledChrome = findBundledChrome();

// Sinal de parada enviado pelo Python (cria um arquivo .stop)
const stopFile = jobPath + '.stop';
setInterval(() => {
    if (fs.existsSync(stopFile)) {
        stopRequested = true;
    }
}, 500);

// ── Cliente WhatsApp ────────────────────────────────────────────────────────
const client = new Client({
    authStrategy: new LocalAuth({
        dataPath: sessionDir || path.join(__dirname, '..', 'wa_session'),
    }),
    puppeteer: {
        headless: true,
        executablePath: bundledChrome,
        args: [
            '--no-sandbox',
            '--disable-setuid-sandbox',
            '--disable-dev-shm-usage',
            '--disable-gpu',
        ],
    },
});

client.on('qr', async (qr) => {
    try {
        const dataUrl = await QRCode.toDataURL(qr, { width: 300, margin: 2 });
        out({ type: 'qr', dataUrl });
        out({ type: 'log', msg: 'QR Code gerado. Aguardando leitura pelo celular...' });
    } catch (e) {
        out({ type: 'log', msg: 'Erro ao gerar QR: ' + e.message });
    }
});

client.on('authenticated', () => {
    out({ type: 'log', msg: 'Autenticado com sucesso.' });
});

client.on('auth_failure', (msg) => {
    out({ type: 'abort', error: 'Falha de autenticacao: ' + msg });
    process.exit(1);
});

client.on('ready', async () => {
    out({ type: 'ready' });
    out({ type: 'log', msg: 'Conectado ao WhatsApp. Iniciando envios...' });
    await sendAll();
    out({ type: 'done' });
    await client.destroy();
    process.exit(0);
});

client.on('disconnected', (reason) => {
    out({ type: 'abort', error: 'Desconectado: ' + reason });
    process.exit(1);
});

// ── Envio em massa ──────────────────────────────────────────────────────────
async function sendAll() {
    for (let i = 0; i < customers.length; i++) {
        if (stopRequested) {
            out({ type: 'log', msg: 'Envio interrompido pelo usuario.' });
            break;
        }

        const customer = customers[i];
        const phone = (customer.phone || '').trim();

        if (!phone) {
            out({ type: 'skipped', index: i, name: customer.name });
            continue;
        }

        // Monta mensagem final
        let msg = applyTemplate(message, customer);
        if (includeEmail && customer.email) {
            msg += '\n\n' + applyTemplate(emailText, customer);
        }

        // WhatsApp exige numero no formato: [codigo_pais][ddd][numero]@c.us
        // Para Brasil: remove qualquer prefixo +, espacos, tracoes
        const chatId = phone.replace(/\D/g, '') + '@c.us';

        out({ type: 'log', msg: `[${i + 1}/${customers.length}] Enviando para ${customer.name} (${phone})...` });

        try {
            // Verifica se o numero existe no WhatsApp
            const isRegistered = await client.isRegisteredUser(chatId);
            if (!isRegistered) {
                out({ type: 'failed', index: i, name: customer.name, error: 'Numero nao encontrado no WhatsApp' });
                continue;
            }

            if (imageBase64) {
                const media = mediaFromDataUrl(imageBase64);
                await client.sendMessage(chatId, media, { caption: msg });
            } else {
                await client.sendMessage(chatId, msg);
            }
            out({ type: 'sent', index: i, name: customer.name });

        } catch (e) {
            out({ type: 'failed', index: i, name: customer.name, error: e.message });
        }

        // Delay reduzido para acelerar o envio sem remover a validacao de numero.
        await sleep(700);
    }
}

// ── Inicializa ─────────────────────────────────────────────────────────────
if (bundledChrome) {
    out({ type: 'log', msg: 'Usando navegador interno do instalador.' });
} else {
    out({ type: 'log', msg: 'Usando navegador detectado pelo Puppeteer.' });
}
out({ type: 'log', msg: 'Iniciando cliente WhatsApp...' });
client.initialize();
