#!/usr/bin/env python3
import paho.mqtt.client as mqtt

# ====== MQTT LOCAL (BeagleBone) ======
LOCAL_BROKER = "192.168.10.106"
LOCAL_PORT   = 1883
TOPIC_LOCAL  = "estacao/leituras"

# ====== THINGSBOARD CLOUD ======
TB_HOST  = "mqtt.thingsboard.cloud"
TB_PORT  = 1883
TB_TOKEN = "6u09udj608r7dhui0hgy"  # <-- seu token

tb_connected = False

# ---------- CALLBACKS TB ----------
def on_tb_connect(client, userdata, flags, rc):
    global tb_connected
    print("[TB] Conectado ao ThingsBoard CLOUD, rc =", rc)
    # rc == 0 é sucesso. Se for diferente, tem problema de token/host/porta.
    tb_connected = True

def on_tb_disconnect(client, userdata, rc):
    global tb_connected
    print("[TB] Desconectado do ThingsBoard, rc =", rc)
    tb_connected = False

# ---------- CALLBACKS LOCAL ----------
def on_local_connect(client, userdata, flags, rc):
    print("[LOCAL] Conectado ao broker local, rc =", rc)
    print("[LOCAL] Assinando tópico:", TOPIC_LOCAL)
    client.subscribe(TOPIC_LOCAL)

def on_local_message(client, userdata, msg):
    global tb_connected, tb_client
    payload = msg.payload.decode()
    print(f"[LOCAL] Recebido {msg.topic}: {payload}")

    if not tb_connected:
        print("[TB] Ainda não conectado, não enviou telemetria.")
        return

    tb_topic = "v1/devices/me/telemetry"
    print(f"[TB] Enviando para {tb_topic}: {payload}")
    tb_client.publish(tb_topic, payload)

# ---------- MAIN ----------
def main():
    global tb_client

    # Cliente ThingsBoard
    tb_client = mqtt.Client("TB_BRIDGE_CLIENT")
    tb_client.username_pw_set(TB_TOKEN)
    tb_client.on_connect = on_tb_connect
    tb_client.on_disconnect = on_tb_disconnect

    print("[TB] Conectando ao ThingsBoard em", TB_HOST, TB_PORT)
    tb_client.connect(TB_HOST, TB_PORT, 60)

    # Cliente Local
    local_client = mqtt.Client("LOCAL_SUB_BRIDGE")
    local_client.on_connect = on_local_connect
    local_client.on_message = on_local_message

    print("[LOCAL] Conectando ao broker local em", LOCAL_BROKER, LOCAL_PORT)
    local_client.connect(LOCAL_BROKER, LOCAL_PORT, 60)

    # Loop: TB em thread, local em loop principal
    tb_client.loop_start()
    local_client.loop_forever()

if __name__ == "__main__":
    main()
