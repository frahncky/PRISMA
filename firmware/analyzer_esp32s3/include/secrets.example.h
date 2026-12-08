#pragma once
// COPIAR PARA include/secrets.h (não versionar). Sem este arquivo o Wi-Fi fica
// desligado e o ANALYZER fala só pela USB.
// Wi-Fi somente como estação, sem AP aberto. Com ele, o app conecta em
// prisma.local:3333 ("Gateway na rede…"). Sem autenticação: use só em LAN confiável.
#define PRISMA_WIFI_SSID "SEU_WIFI"
#define PRISMA_WIFI_PASSWORD "SENHA_DO_WIFI"
// #define PRISMA_HOSTNAME "prisma"
// #define PRISMA_TCP_PORT 3333

// MQTT (opcional, firmware 0.14): publica as medições em <prefixo>/<série>/...
// (ver docs/analyzer/protocolo.md, "Publicação MQTT"). Só publica, não assina nada.
// mqtts:// verifica o servidor: pela CA abaixo ou, sem ela, pelas CAs públicas do ESP-IDF.
// mqtt:// (sem TLS) manda usuário e senha às claras: só em LAN confiável.
// #define PRISMA_MQTT_URI "mqtts://broker.exemplo.com:8883"
// #define PRISMA_MQTT_USER "analyzer"
// #define PRISMA_MQTT_PASSWORD "SENHA_DO_BROKER"
// #define PRISMA_MQTT_CA "-----BEGIN CERTIFICATE-----
...
-----END CERTIFICATE-----
"
// #define PRISMA_MQTT_PREFIX "prisma"
// #define PRISMA_MQTT_WINDOWS 1     // pq_window, 5 por segundo (QoS 0)
// #define PRISMA_MQTT_AGG3S 1       // pq_agg de 3 s, com harmônicas (~4 KB cada, QoS 0)
// #define PRISMA_MQTT_SLOW_S 60     // status e pq_selftest: no máximo 1 a cada N s
// #define PRISMA_MQTT_OUTBOX_KB 64  // fila enquanto a rede cai
