#pragma once
// COPIAR PARA include/secrets.h (não versionar). Sem este arquivo o Wi-Fi fica
// desligado e o ANALYZER fala só pela USB.
// Wi-Fi somente como estação, sem AP aberto. Com ele, o app conecta em
// prisma.local:3333 ("Gateway na rede…"). Sem autenticação: use só em LAN confiável.
#define PRISMA_WIFI_SSID "SEU_WIFI"
#define PRISMA_WIFI_PASSWORD "SENHA_DO_WIFI"
// #define PRISMA_HOSTNAME "prisma"
// #define PRISMA_TCP_PORT 3333
