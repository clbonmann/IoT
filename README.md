# Projeto IoT - Estação Meteorológica (ESP32 + ESP8266 + BeagleBone)

- ESP32 e ESP8266 publicam dados de temperatura, umidade e chuva em MQTT.
- BeagleBone roda:
  - Mosquitto (broker local)
  - `aggregador_iot.py` (agregação, cálculo de sensação térmica, gravação em SQLite)
  - `tb_bridge.py` (bridge para ThingsBoard)
  - `projeto_iot_bridge.py` (bridge para broker público de graduação)

Arquivos principais:
- `aggregador_iot.py` — recebe sensores/sensors/*, agrega, grava no banco e publica em `estacao/leituras`
- `tb_bridge.py` — `estacao/leituras` → ThingsBoard
- `projeto_iot_bridge.py` — `estacao/leituras` → broker público (`graduacao/iot/GRUPO_N/...`)
- `systemd/*.service` — arquivos de serviço para systemd

Configs sensiveis (tokens, senhas, etc.) ficam em `iot_config.cfg` (não versionado).
# IoT
