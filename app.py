import os
import time
from flask import Flask, render_template, request, jsonify

app = Flask(__name__)

# Armazena as imagens na RAM: { "sid": {"pixels": [...], "index": 0, "time": timestamp} }
STORAGE = {}
EXPIRATION_SECONDS = 900  # 15 minutos


def cleanup_old_images():
    now = time.time()
    expired = [sid for sid, data in STORAGE.items() if now - data["time"] > EXPIRATION_SECONDS]
    for sid in expired:
        del STORAGE[sid]


def montar_16_bits(pos, px, clock_bit=1):
    """
    Monta uma string de 16 bits para o HTTP Transmitter do Build Logic:
    - Bits 0 a 7 (8 bits): Posição do pixel (0 a 255 -> X e Y)
    - Bits 8 a 13 (6 bits): Cores R1, R2, G1, G2, B1, B2
    - Bit 14 (1 bit): Pulso de Clock (1 quando tem pixel válido)
    - Bit 15 (1 bit): Reservado (0)
    """
    r, g, b = int(px["r"]), int(px["g"]), int(px["b"])
    r1, r2 = r & 1, (r >> 1) & 1
    g1, g2 = g & 1, (g >> 1) & 1
    b1, b2 = b & 1, (b >> 1) & 1

    # Constrói do bit 0 (LSB) até o bit 15 (MSB) e depois inverte para o formato padrão do jogo
    bits_lsb = [
        (pos >> 0) & 1,  # Bit 0: X1
        (pos >> 1) & 1,  # Bit 1: X2
        (pos >> 2) & 1,  # Bit 2: X4
        (pos >> 3) & 1,  # Bit 3: X8
        (pos >> 4) & 1,  # Bit 4: Y1
        (pos >> 5) & 1,  # Bit 5: Y2
        (pos >> 6) & 1,  # Bit 6: Y4
        (pos >> 7) & 1,  # Bit 7: Y8
        r1,              # Bit 8: Vermelho Fraco
        r2,              # Bit 9: Vermelho Forte
        g1,              # Bit 10: Verde Fraco
        g2,              # Bit 11: Verde Forte
        b1,              # Bit 12: Azul Fraco
        b2,              # Bit 13: Azul Forte
        clock_bit,       # Bit 14: Pulso de Clock / Escrita
        0                # Bit 15: Livre
    ]
    resposta_binaria = "".join(str(bit) for bit in bits_lsb)[::-1]
    return resposta_binaria


@app.route("/", methods=["GET", "POST"])
def home():
    # Se o Roblox acessar a raiz "/" com ?sid=XXXX, também funciona!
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
    body = request.get_json(silent=True) or {}
    sid = str(request.args.get("sid") or body.get("sid") or "").strip()

    if not sid or sid not in STORAGE:
        return jsonify({"value": "0000000000000000"})

    registro = STORAGE[sid]
    pixels = registro["pixels"]

    # Se o jogador mandar ?reset=1 ou body {"reset": 1}, reinicia a desenho do pixel 0
    if str(request.args.get("reset") or body.get("reset") or "") == "1":
        registro["index"] = 0

    # Permite pedir uma posição específica (?pos=10) OU avança automaticamente na fila (0 -> 255)
    pos_param = request.args.get("pos") if request.args.get("pos") is not None else body.get("pos")

    if pos_param is not None:
        pos = max(0, min(255, int(pos_param)))
    else:
        pos = registro["index"]
        if pos >= 256:
            # Terminou de desenhar os 256 pixels! Envia tudo 0 para parar o clock
            return jsonify({"value": "0000000000000000"})
        registro["index"] += 1

    px = pixels[pos]
    valor_16_bits = montar_16_bits(pos, px, clock_bit=1)
    return jsonify({"value": valor_16_bits})


if __name__ == "__main__":
    port = int(os.environ.get("PORT", 10000))
    app.run(host="0.0.0.0", port=port)
