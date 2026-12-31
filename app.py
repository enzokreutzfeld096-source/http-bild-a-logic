import os
import time
from flask import Flask, render_template, request, jsonify

app = Flask(__name__)

STORAGE = {}
EXPIRATION_SECONDS = 1800  # 30 minutos

def cleanup_old_images():
    now = time.time()
    expired = [sid for sid, data in STORAGE.items() if now - data["time"] > EXPIRATION_SECONDS]
    for sid in expired:
        del STORAGE[sid]

def extrair_posicao_do_jogo(req):
    # O Transmissor HTTP envia {"value": "00100110"} via form-urlencoded ou JSON
    val = req.form.get("value") or req.args.get("value")
    if not val:
        body = req.get_json(silent=True) or {}
        val = body.get("value")

    if val is not None:
        s = str(val).strip()
        # Se vier como string binária de 8 ou 16 bits (ex: "00100110")
        if s and all(c in "01" for c in s):
            return int(s[-8:], 2)
        try:
            return max(0, min(255, int(s)))
        except ValueError:
            pass
    return 0

def montar_resposta_cor(px):
    r, g, b = int(px["r"]), int(px["g"]), int(px["b"])
    r1, r2 = r & 1, (r >> 1) & 1
    g1, g2 = g & 1, (g >> 1) & 1
    b1, b2 = b & 1, (b >> 1) & 1

    # Coloca os 6 bits de cor nos bits mais altos (lado esquerdo, onde o seu circuito lê)
    # e mantém o pulso de clock ativo
    bits_lsb = [
        0, 0, 0, 0, 0, 0, 0, 0,
        1,   # Bit 8: Pulso / Ativo
        b1,  # Bit 9
        b2,  # Bit 10
        g1,  # Bit 11
        g2,  # Bit 12
        r1,  # Bit 13
        r2,  # Bit 14
        1    # Bit 15: Clock / Escrita
    ]
    return "".join(str(bit) for bit in bits_lsb)[::-1]

@app.route("/", methods=["GET", "POST"])
def home():
    if request.method == "POST" or "Roblox" in request.headers.get("User-Agent", ""):
        return processar_requisicao_roblox()
    return render_template("index.html")

@app.route("/upload", methods=["POST"])
def upload():
    cleanup_old_images()
    data = request.get_json(silent=True)
    if not data or "sid" not in data or "pixels" not in data:
        return jsonify({"ok": False, "error": "Dados inválidos"}), 400

    sid = str(data["sid"]).strip()
    pixels = data["pixels"]

    if not sid or len(pixels) != 256:
        return jsonify({"ok": False, "error": "SID inválido ou tamanho incorreto"}), 400

    STORAGE[sid] = {
        "pixels": pixels,
        "time": time.time(),
    }
    return jsonify({"ok": True, "sid": sid})

@app.route("/pixel", methods=["GET", "POST"])
def pixel_route():
    return processar_requisicao_roblox()

def processar_requisicao_roblox():
    # Lê o SID tanto do cabeçalho "Password" (padrão do jogo!) quanto da URL ?sid=
    sid = (
        request.headers.get("Password")
        or request.args.get("sid")
        or request.form.get("sid")
        or ""
    ).strip()

    if not sid or sid not in STORAGE:
        return jsonify({"value": "0000000000000000"})

    pos = extrair_posicao_do_jogo(request)
    px = STORAGE[sid]["pixels"][pos]
    return jsonify({"value": montar_resposta_cor(px)})

if __name__ == "__main__":
    port = int(os.environ.get("PORT", 10000))
    app.run(host="0.0.0.0", port=port)
