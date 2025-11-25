#!/usr/bin/env python3
import json
import sqlite3
from datetime import datetime
import paho.mqtt.client as mqtt

# ========== CONFIG MQTT LOCAL ==========
BROKER_LOCAL = "192.168.10.106"
PORT_LOCAL   = 1883

TOPIC_TEMP   = "sensors/temperatura"
TOPIC_UMID   = "sensors/umidade"
TOPIC_CHUVA  = "sensors/chuva"

TOPIC_SAIDA  = "estacao/leituras"

# ========== CONFIG BANCO ==========
DB_PATH = "/home/debian/iot_estacao.db"

# ========== CONFIG GRUPO (TOPICOS PROFESSOR) ==========
CONFIG_PATH = "/home/debian/iot_config.cfg"

def load_grupo_n():
    grupo = "Grupo_desconhecido"
    try:
        with open(CONFIG_PATH, "r") as f:
            for line in f:
                line = line.strip()
                if not line or line.startswith("#"):
                    continue
                if line.startswith("GRUPO_N"):
                    _, value = line.split("=", 1)
                    grupo = value.strip()
                    break
    except FileNotFoundError:
        print("Arquivo de config nao encontrado, usando Grupo_desconhecido")
    return grupo

GRUPO_N = load_grupo_n()
TOPIC_TEMP_PROF = f"graduacao/iot/{GRUPO_N}/temperatura"
TOPIC_UMID_PROF = f"graduacao/iot/{GRUPO_N}/umidade"

# ========== ESTADO DAS ULTIMAS LEITURAS ==========
dados = {
    "temperatura": None,
    "umidade": None,
    "chuva_raw": None,
}

# ========== FUNCOES AUXILIARES ==========
def nivel_chuva(valor):
    if valor is None:
        return None
    v = int(valor)
    if v > 900:
        return 1  # Tempo bom
    elif v > 500:
        return 2  # Chuva fraca
    else:
        return 3  # Chuva forte

def sensacao_termica(temp_c, umid):
    if temp_c is None or umid is None:
        return None
    t_f = temp_c * 9.0 / 5.0 + 32.0
    rh = umid
    hi_f = (-42.379 + 2.04901523 * t_f + 10.14333127 * rh
            - 0.22475541 * t_f * rh - 6.83783e-3 * t_f * t_f
            - 5.481717e-2 * rh * rh + 1.22874e-3 * t_f * t_f * rh
            + 8.5282e-4 * t_f * rh * rh - 1.99e-6 * t_f * t_f * rh * rh)
    hi_c = (hi_f - 32.0) * 5.0 / 9.0
    return hi_c

def init_db():
    print("Inicializando banco em:", DB_PATH)
    conn = sqlite3.connect(DB_PATH)
    cur = conn.cursor()
    cur.execute("""
        CREATE TABLE IF NOT EXISTS leituras (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            timestamp_utc TEXT NOT NULL,
            temperatura REAL,
            umidade REAL,
            chuva_raw INTEGER,
            chuva_nivel INTEGER,
            sensacao_termica REAL
        )
    """)
    conn.commit()
    conn.close()
    print("Banco pronto.")

def grava_no_banco(temperatura, umidade, chuva_raw, chuva_nivel, sensacao):
    ts = datetime.utcnow().isoformat() + "Z"
    conn = sqlite3.connect(DB_PATH)
    cur = conn.cursor()
    cur.execute("""
        INSERT INTO leituras
            (timestamp_utc, temperatura, umidade, chuva_raw, chuva_nivel, sensacao_termica)
        VALUES (?, ?, ?, ?, ?, ?)
    """, (ts, temperatura, umidade, chuva_raw, chuva_nivel, sensacao))
    conn.commit()
    conn.close()
    print("Gravou no banco ID novo em", ts)
    return ts

# ========== MQTT CALLBACKS ==========
def on_connect(client, userdata, flags, rc):
    print("Conectado ao broker local, rc =", rc)
    print("Assinando topicos:", TOPIC_TEMP, TOPIC_UMID, TOPIC_CHUVA)
    client.subscribe([
        (TOPIC_TEMP, 0),
        (TOPIC_UMID, 0),
        (TOPIC_CHUVA, 0),
    ])

def on_message(client, userdata, msg):
    global dados

    payload_str = msg.payload.decode()
    print(f"Mensagem recebida: topic={msg.topic}, payload={payload_str}")

    try:
        valor = float(payload_str)
    except ValueError:
        print("Valor invalido, ignorando:", payload_str)
        return

    if msg.topic == TOPIC_TEMP:
        dados["temperatura"] = valor
    elif msg.topic == TOPIC_UMID:
        dados["umidade"] = valor
    elif msg.topic == TOPIC_CHUVA:
        dados["chuva_raw"] = int(valor)

    print("Estado atual:", dados)

    # Gera registro NOVO APENAS quando chega NOVA TEMPERATURA
    if msg.topic != TOPIC_TEMP:
        return

    if dados["temperatura"] is None or dados["umidade"] is None or dados["chuva_raw"] is None:
        print("Ainda faltam dados para agregacao. Ignorando por enquanto.")
        return

    chuva_nivel = nivel_chuva(dados["chuva_raw"])
# Calcula sensacao termica
    st = sensacao_termica(dados["temperatura"], dados["umidade"])
    if st is not None:
      st = round(st, 2)

    ts = datetime.utcnow().isoformat() + "Z"

    payload = {
        "temperatura": dados["temperatura"],
        "umidade": dados["umidade"],
        "chuva_raw": dados["chuva_raw"],
        "chuva_nivel": chuva_nivel,
        "sensacao_termica": st,
        "timestamp": ts,
    }

    js = json.dumps(payload)
    print("Agregado:", js)

    # 1) Publica JSON agregado
    client.publish(TOPIC_SAIDA, js, retain=True)

    # 2) Publica topicos do professor
#    client.publish(TOPIC_TEMP_PROF, f"{dados['temperatura']:.2f}")
#    client.publish(TOPIC_UMID_PROF, f"{dados['umidade']:.2f}")
#    print("Publicado para professor em:", TOPIC_TEMP_PROF, "e", TOPIC_UMID_PROF)

    # 3) Grava no banco
    grava_no_banco(
        dados["temperatura"],
        dados["umidade"],
        dados["chuva_raw"],
        chuva_nivel,
        st
    )

def main():
    print("==== INICIANDO AGREGADOR IoT ====")
    print("GRUPO_N configurado como:", GRUPO_N)
    print("Tópico professor temperatura:", TOPIC_TEMP_PROF)
    print("Tópico professor umidade:", TOPIC_UMID_PROF)

    init_db()

    client = mqtt.Client(client_id="AGREGADOR_IOT")
    client.on_connect = on_connect
    client.on_message = on_message

    print("Conectando ao broker MQTT local:", BROKER_LOCAL, PORT_LOCAL)
    client.connect(BROKER_LOCAL, PORT_LOCAL, 60)
    client.loop_forever()

if __name__ == "__main__":
    main()
