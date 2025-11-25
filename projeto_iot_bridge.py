#!/usr/bin/env python3
import json
import paho.mqtt.client as mqtt

# ====== MQTT LOCAL (BeagleBone) ======
LOCAL_BROKER = "192.168.10.106"
LOCAL_PORT   = 1883
TOPIC_LOCAL  = "estacao/leituras"

# ====== MQTT REMOTO (BROKER PÚBLICO) ======
REMOTE_BROKER = "broker.emqx.io"
REMOTE_PORT   = 1883

# ====== CONFIG GRUPO N ======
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
        print("[BRIDGE] Arquivo de config nao encontrado, usando Grupo_desconhecido")
    return grupo

GRUPO_N = load_grupo_n()

TOPIC_TEMP_PROF = f"graduacao/iot/{GRUPO_N}/temperatura"
TOPIC_UMID_PROF = f"graduacao/iot/{GRUPO_N}/umidade"
TOPIC_CHUVA_PROF = f"graduacao/iot/{GRUPO_N}/chuva"
TOPIC_FEELS_PROF = f"graduacao/iot/{GRUPO_N}/sensacao_termica"

remote_connected = False
remote_client = None

# ---------- REMOTO ----------
def on_remote_connect(client, userdata, flags, rc):
    global remote_connected
    print(f"[BRIDGE] Conectado ao broker REMOTO {REMOTE_BROKER}:{REMOTE_PORT}, rc={rc}")
    remote_connected = (rc == 0)

def on_remote_disconnect(client, userdata, rc):
    global remote_connected
    print(f"[BRIDGE] Desconectado do broker REMOTO, rc={rc}")
    remote_connected = False

# ---------- LOCAL ----------
def on_local_connect(client, userdata, flags, rc):
    print(f"[BRIDGE] Conectado ao broker LOCAL {LOCAL_BROKER}:{LOCAL_PORT}, rc={rc}")
    print("[BRIDGE] Assinando topico local:", TOPIC_LOCAL)
    client.subscribe(TOPIC_LOCAL)

def on_local_message(client, userdata, msg):
    global remote_connected, remote_client

    payload = msg.payload.decode()
    print(f"[BRIDGE] Recebido LOCAL {msg.topic}: {payload}")

    if not remote_connected:
        print("[BRIDGE] REMOTO ainda não conectado, não enviando.")
        return

    try:
        data = json.loads(payload)
    except json.JSONDecodeError:
        print("[BRIDGE] JSON invalido, ignorando.")
        return

    temp = data.get("temperatura")
    umid = data.get("umidade")
    chuva = data.get("chuva_nivel")
    feels  = data.get("sensacao_termica")

    if temp is None or umid is None or chuva is None:
        print("[BRIDGE] Faltando temperatura, umidade ou chuva  no JSON, ignorando.")
        return

    try:
        temp_f = float(temp)
        umid_f = float(umid)
        chuva_f = float(chuva)
        feels_f = float(feels)
    except ValueError:
        print("[BRIDGE] Valores invalidos, ignorando.")
        return

    temp_msg = f"{temp_f:.2f}"
    umid_msg = f"{umid_f:.2f}"
    chuva_msg = f"{chuva_f:.2f}"
    feels_msg = f"{feels_f:.2f}"

    print(f"[BRIDGE] Enviando TEMP → {TOPIC_TEMP_PROF} = {temp_msg}")
    remote_client.publish(TOPIC_TEMP_PROF, temp_msg)

    print(f"[BRIDGE] Enviando UMID → {TOPIC_UMID_PROF} = {umid_msg}")
    remote_client.publish(TOPIC_UMID_PROF, umid_msg)

    print(f"[BRIDGE] Enviando CHUVA → {TOPIC_CHUVA_PROF} = {chuva_msg}")
    remote_client.publish(TOPIC_CHUVA_PROF, chuva_msg)

    print(f"[BRIDGE] Enviando SENSACAO → {TOPIC_FEELS_PROF} = {feels_msg}")
    remote_client.publish(TOPIC_FEELS_PROF, feels_msg)

# ---------- MAIN ----------
def main():
    global remote_client

    print("==== INICIANDO PROJETO_IOT_BRIDGE (IOT) ====")
    print("Grupo:", GRUPO_N)
    print("Tópicos remotos:", TOPIC_TEMP_PROF, TOPIC_UMID_PROF, TOPIC_CHUVA_PROF, TOPIC_FEELS_PROF)
    print(f"[BRIDGE] Broker remoto: {REMOTE_BROKER}:{REMOTE_PORT}")

    # REMOTO
    remote_client = mqtt.Client("BRIDGE_IOT_REMOTE")
    remote_client.on_connect = on_remote_connect
    remote_client.on_disconnect = on_remote_disconnect

    print(f"[BRIDGE] Conectando ao broker REMOTO: {REMOTE_BROKER}:{REMOTE_PORT}")
    try:
        rc = remote_client.connect(REMOTE_BROKER, REMOTE_PORT, 60)
        print("[BRIDGE] connect() remoto retornou rc =", rc)
    except Exception as e:
        print("[BRIDGE] ERRO ao conectar no broker REMOTO:", e)

    # LOCAL
    local_client = mqtt.Client("BRIDGE_IOT_LOCAL")
    local_client.on_connect = on_local_connect
    local_client.on_message = on_local_message

    print(f"[BRIDGE] Conectando ao broker LOCAL: {LOCAL_BROKER}:{LOCAL_PORT}")
    local_client.connect(LOCAL_BROKER, LOCAL_PORT, 60)

    remote_client.loop_start()
    local_client.loop_forever()

if __name__ == "__main__":
    main()
