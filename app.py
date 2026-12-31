import os
import time
from flask import Flask, render_template, request, jsonify

app = Flask("app")

STORAGE = {}
EXPIRATION_SECONDS = 1800

def cleanup_old_images():
    now = time.time()
    expired = [sid for sid, data in STORAGE.items() if now - data["time"] > EXPIRATION_SECONDS]
    for sid in expired:
        del STORAGE[sid]

def montar_16_bits(pos, px, reset_bit=0):
    r, g, b = int(px["r"]), int(px["g"]), int(px["b"])
    r1, r2 = r & 1, (r >> 1) & 1
    g1, g2 = g & 1, (g >> 1) & 1
    b1, b2 = b & 1, (b >> 1) & 1

    # Da direita (Bit 0) para a esquerda (Bit 15):
    # Bits 0..5 (6 pinos da direita): Cores RGB
    # Bit 6: Clock / Set Enabled (1)
    # Bit 7: Reset (0 durante o desenho, 1 só no começo)
    # Bits 8..15 (8 pinos da esquerda): Cursor Pos In (0 a 255)
    bits_lsb = [
        b1,              # Bit 0: B1
        g1,              # Bit 1: G1
        r1,              # Bit 2: R1
        b2,              # Bit 3: B2
        g2,              # Bit 4: G2
        r2,              # Bit 5: R2
        1,               # Bit 6: Set Enabled / Clock
        reset_bit,       # Bit 7: Reset
        (pos >> 0) & 1,  # Bit 8: Cursor Pos 1
        (pos >> 1) & 1,  # Bit 9: Cursor Pos 2
        (pos >> 2) & 1,  # Bit 10: Cursor Pos 4
        (pos >> 3) & 1,  # Bit 11: Cursor Pos 8
        (pos >> 4) & 1,  # Bit 12: Cursor Pos 16
        (pos >> 5) & 1,  # Bit 13: Cursor Pos 32
        (pos >> 6) & 1,  # Bit 14: Cursor Pos 64
        (pos >> 7) & 1   # Bit 15: Cursor Pos 128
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
        "index": -1,
        "time": time.time(),
    }
    return jsonify({"ok": True, "sid": sid})

@app.route("/pixel", methods=["GET", "POST"])
def pixel_route():
    return processar_requisicao_roblox()

def processar_requisicao_roblox():
    sid = (
        request.headers.get("Password")
        or request.args.get("sid")
        or request.form.get("sid")
        or ""
    ).strip()

    if not sid or sid not in STORAGE:
        return jsonify({"value": "0000000000000000"})

    registro = STORAGE[sid]
    pos = registro["index"]

    if pos == -1:
        registro["index"] = 0
        # Manda 1 apenas no Bit 7 (Reset) antes de começar a desenhar
        return jsonify({"value": "0000000010000000"})

    if pos >= 256:
        return jsonify({"value": "0000000000000000"})

    registro["index"] += 1
    px = registro["pixels"][pos]
    return jsonify({"value": montar_16_bits(pos, px, reset_bit=0)})
