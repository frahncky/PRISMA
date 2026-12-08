// Roteamento MQTT do firmware do ANALYZER (lib/iot), no PC.
//
//   mqtt_check [windows=1] [agg3s=1] [slow=60000] [step=200] < linhas
//
// Lê da entrada padrão as linhas JSON que o firmware manda (de acq_check, por exemplo),
// separa pelo mesmo iot::forEachLine do aparelho, com um relógio falso que anda `step` ms
// por linha, e imprime uma linha por mensagem: "<tópico> <qos> <retido> <bytes>" ou "- <tipo>".
//   mqtt_check topic   imprime o tópico montado e os casos que não cabem.
#include <cstdio>
#include <cstdlib>
#include <cstring>
#include <string>
#include <vector>

#include "mqtt_route.h"

int main(int argc, char **argv) {
  if (argc > 1 && !strcmp(argv[1], "topic")) {
    char out[64];
    printf("%zu %s\n", iot::topic("prisma", "A1B2C3D4E5F6", "agg/10min", out, sizeof out), out);
    char small[16];
    printf("%zu\n", iot::topic("prisma", "A1B2C3D4E5F6", "agg/10min", small, sizeof small));
    return 0;
  }
  iot::Options o;
  uint32_t step = 200;
  for (int i = 1; i < argc; ++i) {
    if (!strncmp(argv[i], "windows=", 8)) o.windows = atoi(argv[i] + 8) != 0;
    else if (!strncmp(argv[i], "agg3s=", 6)) o.agg3s = atoi(argv[i] + 6) != 0;
    else if (!strncmp(argv[i], "slow=", 5)) o.slowPeriodMs = strtoul(argv[i] + 5, nullptr, 10);
    else if (!strncmp(argv[i], "step=", 5)) step = strtoul(argv[i] + 5, nullptr, 10);
  }
  std::vector<uint8_t> in;
  int c;
  while ((c = getchar()) != EOF) in.push_back(static_cast<uint8_t>(c));
  const size_t size = in.size();
  in.push_back(0);  // strstr abaixo
  iot::Router router(o);
  uint32_t now = 0;
  char topic[96];
  iot::forEachLine(in.data(), size, [&](const char *line, size_t len) {
    now += step;
    iot::Route r;
    if (router.route(line, len, now, r)) {
      iot::topic("prisma", "A1B2C3D4E5F6", r.suffix, topic, sizeof topic);
      printf("%s %u %d %zu\n", topic, r.qos, r.retain ? 1 : 0, iot::payloadLen(line, len));
    } else {
      const char *t = strstr(line, "\"type\":\"");
      std::string type = t && t < line + len ? std::string(t + 8, strcspn(t + 8, "\"")) : std::string("?");
      printf("- %s\n", type.c_str());
    }
  });
  return 0;
}
