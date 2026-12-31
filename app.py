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

def montar_16_bits(pos, px):
    r, g, b = int(px["r"]), int(px["g"]), int(px["b"])
    r1, r2 = r & 1, (r >> 1) & 1
    g1, g2 = g & 1, (g >> 1) & 1
    b1, b2 = b & 1, (b >> 1) & 1

    bits_lsb = [
        (pos >> 0) & 1,
        (pos >> 1) & 1,
        (pos >> 2) & 1,
        (pos >> 3) & 1,
        (pos >> 4) & 1,
        (pos >> 5) & 1,
        (pos >> 6) & 1,
        (pos >> 7) & 1,
        r1,
        r2,
        g1,
        g2,
        b1,
        b2,
        1,
        1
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
        "index": 0,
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

    if pos >= 256:
        return jsonify({"value": "0000000000000000"})

    registro["index"] += 1
    px = registro["pixels"][pos]
    return jsonify({"value": montar_16_bits(pos, px)})
