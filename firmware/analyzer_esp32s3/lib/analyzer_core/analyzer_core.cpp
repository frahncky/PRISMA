#include "analyzer_core.h"

#include <atomic>
#include <math.h>
#include <stdio.h>
#include <string.h>

// Cabeçalhos C89 compartilhados com a DEMOEM (firmware/include): funções static.
#pragma GCC diagnostic push
#pragma GCC diagnostic ignored "-Wunused-function"
#include "prisma_frame_stream.h"
#include "prisma_meter.h"
#include "prisma_command.h"
#pragma GCC diagnostic pop

namespace analyzer {
namespace {

constexpr unsigned kQueue = 4;     // janelas prontas aguardando envio (~4 s)
constexpr unsigned kBuffers = 2;   // rajadas: uma enchendo enquanto a outra sai
constexpr uint8_t kFree = 0, kFilling = 1, kReady = 2;

struct Burst {
  uint32_t seq;
  uint16_t n;
  uint8_t flags;
  uint16_t data[kMaxBurst * kChannels];
};

Config cfg;
prisma_meter meter;

// Fila de janelas: o produtor avança head, o consumidor avança tail.
prisma_meter_window queue[kQueue];
std::atomic<uint32_t> qHead{0}, qTail{0};

Burst bursts[kBuffers];
std::atomic<uint8_t> burstState[kBuffers];
int filling = -1;       // só o produtor
uint16_t fillPos = 0;   // só o produtor
uint32_t burstSeq = 0;  // só o produtor
uint32_t sinceBurst = 0;
std::atomic<uint8_t> burstEvery{1};

// Canais extras (PE–N, IN): somas da janela em andamento (produtor) e RMS AC da
// última janela fechada (lido pelo consumidor).
uint64_t exSum[kExtra], exSumsq[kExtra];
uint32_t exN = 0;
std::atomic<float> exRms[kExtra];

std::atomic<uint32_t> windows{0}, windowsDropped{0}, burstsSkipped{0}, samples{0};
uint32_t burstsSent = 0;  // só o consumidor
prisma_cmd_parser cmd;    // só o consumidor

void closeExtras() {
  for (unsigned k = 0; k < kExtra; ++k) {
    float rms = 0;
    if (exN) {
      const uint64_t n = exN;
      const uint64_t a = n * exSumsq[k], b = exSum[k] * exSum[k];  // n·Σx² ≥ (Σx)²; cabe em 64 bits até n ≈ 65 000
      rms = static_cast<float>(sqrt(static_cast<double>(a > b ? a - b : 0)) / static_cast<double>(n));
    }
    exRms[k].store(rms, std::memory_order_relaxed);
    exSum[k] = exSumsq[k] = 0;
  }
  exN = 0;
}

void armBurst() {
  const uint8_t every = burstEvery.load(std::memory_order_relaxed);
  if (!every || filling >= 0 || ++sinceBurst < every) return;
  for (unsigned b = 0; b < kBuffers; ++b) {
    if (burstState[b].load(std::memory_order_acquire) == kFree) {
      burstState[b].store(kFilling, std::memory_order_relaxed);
      bursts[b].seq = burstSeq++;
      bursts[b].n = cfg.burstSamples;
      bursts[b].flags = 0;
      filling = static_cast<int>(b);
      fillPos = 0;
      sinceBurst = 0;
      return;
    }
  }
  burstsSkipped.fetch_add(1, std::memory_order_relaxed);  // tenta de novo na próxima janela
}

void sendBurst(const Burst &b, PutByte put) {
  prisma_stream s;
  prisma_stream_begin_burst(&s, put, b.seq, cfg.fsMilliHz, b.n, 0x3FU, b.flags);
  const size_t words = static_cast<size_t>(b.n) * kChannels;
  for (size_t i = 0; i < words; ++i) prisma_stream_word(&s, b.data[i]);
  prisma_stream_end(&s);
}

void runCommand(PutByte put) {
  unsigned char data[18] = {};
  const uint8_t code = cmd.payload[1];
  const uint8_t args = prisma_cmd_args(&cmd);
  if (code == PRISMA_CMD_INFO && args == 0) {
    data[0] = 1;  // versão do protocolo de comandos
    data[1] = cfg.firmwareRev;
    data[2] = kChannels;
    data[3] = burstEvery.load(std::memory_order_relaxed);
    prisma_le32(&data[4], cfg.fsMilliHz);
    prisma_le16(&data[8], cfg.burstSamples);
    data[10] = 0xFF;  // sem autocalibração de hardware (não se aplica ao ADS131M04)
    data[11] = 0;     // erros de UART: não há UART
    prisma_le16(&data[12], cmd.errors);
    prisma_le32(&data[14], windows.load(std::memory_order_relaxed));
    prisma_cmd_reply(put, &cmd, PRISMA_REPLY_OK, data, 18);
  } else if (code == PRISMA_CMD_BURST && args == 1) {
    burstEvery.store(cmd.payload[2], std::memory_order_relaxed);
    data[0] = cmd.payload[2];
    prisma_cmd_reply(put, &cmd, PRISMA_REPLY_OK, data, 1);
  } else if (code == PRISMA_CMD_INFO || code == PRISMA_CMD_BURST) {
    prisma_cmd_reply(put, &cmd, PRISMA_REPLY_BAD_ARGS, data, 0);
  } else {
    prisma_cmd_reply(put, &cmd, PRISMA_REPLY_UNKNOWN, data, 0);  // inclui a autocalibração 0x03
  }
}

}  // namespace

void begin(const Config &config) {
  cfg = config;
  if (cfg.burstSamples < 2) cfg.burstSamples = 2;
  if (cfg.burstSamples > kMaxBurst) cfg.burstSamples = kMaxBurst;
  const uint32_t fs = cfg.fsMilliHz / 1000u;  // amostras por segundo
  // Janela de ~1 s (fecha no cruzamento de A); sem cruzamento, fecha em 1,25 s.
  prisma_meter_init(&meter, 6, fs, fs + fs / 4u, 256);
  qHead.store(0);
  qTail.store(0);
  for (unsigned b = 0; b < kBuffers; ++b) burstState[b].store(kFree);
  filling = -1;
  fillPos = 0;
  burstSeq = sinceBurst = 0;
  burstEvery.store(cfg.burstEvery);
  for (unsigned k = 0; k < kExtra; ++k) {
    exSum[k] = exSumsq[k] = 0;
    exRms[k].store(0);
  }
  exN = 0;
  windows.store(0);
  windowsDropped.store(0);
  burstsSkipped.store(0);
  samples.store(0);
  burstsSent = 0;
  prisma_cmd_init(&cmd);
}

void sample(const uint16_t x[kChannels], const uint16_t extra[kExtra], uint8_t flags) {
  samples.fetch_add(1, std::memory_order_relaxed);
  prisma_meter_sample(&meter, x, static_cast<unsigned char>(flags & 0x07u));
  if (meter.ready_flag) {
    // A amostra atual já abriu a janela nova: fecha a anterior aqui.
    const uint32_t head = qHead.load(std::memory_order_relaxed);
    if (head - qTail.load(std::memory_order_acquire) < kQueue) {
      queue[head % kQueue] = meter.ready;
      qHead.store(head + 1, std::memory_order_release);
    } else {
      windowsDropped.fetch_add(1, std::memory_order_relaxed);
    }
    meter.ready_flag = 0;
    windows.store(meter.windows, std::memory_order_relaxed);
    closeExtras();
    armBurst();
  }
  for (unsigned k = 0; k < kExtra; ++k) {
    const uint64_t v = extra[k];
    exSum[k] += v;
    exSumsq[k] += v * v;
  }
  ++exN;
  if (filling >= 0) {
    Burst &b = bursts[filling];
    memcpy(&b.data[static_cast<size_t>(fillPos) * kChannels], x, sizeof(uint16_t) * kChannels);
    b.flags = static_cast<uint8_t>(b.flags | (flags & 0x07u));
    if (++fillPos >= b.n) {
      burstState[filling].store(kReady, std::memory_order_release);
      filling = -1;
    }
  }
}

size_t poll(PutByte put) {
  size_t sent = 0;
  uint32_t tail = qTail.load(std::memory_order_relaxed);
  while (tail != qHead.load(std::memory_order_acquire)) {
    prisma_meter_send(&queue[tail % kQueue], 6, put, cfg.fsMilliHz);
    qTail.store(++tail, std::memory_order_release);
    ++sent;
  }
  for (;;) {  // rajadas prontas, na ordem de seq
    int pick = -1;
    for (unsigned b = 0; b < kBuffers; ++b) {
      if (burstState[b].load(std::memory_order_acquire) == kReady &&
          (pick < 0 || static_cast<int32_t>(bursts[b].seq - bursts[pick].seq) < 0)) {
        pick = static_cast<int>(b);
      }
    }
    if (pick < 0) break;
    sendBurst(bursts[pick], put);
    burstState[pick].store(kFree, std::memory_order_release);
    ++burstsSent;
    ++sent;
  }
  return sent;
}

void receive(uint8_t value, PutByte put) {
  if (prisma_cmd_feed(&cmd, value)) runCommand(put);
}

size_t statusLine(char *out, size_t capacity, uint32_t uptimeS) {
  const Stats s = stats();
  const int n = snprintf(out, capacity,
                         "{\"type\":\"status\",\"source\":\"PRISMA-ANALYZER\",\"adc\":{"
                         "\"vpe_rms_counts\":%.1f,\"in_rms_counts\":%.1f,\"windows\":%lu,"
                         "\"windows_dropped\":%lu,\"bursts_skipped\":%lu,\"cmd_errors\":%u,\"uptime_s\":%lu}}\r\n",
                         static_cast<double>(exRms[0].load()), static_cast<double>(exRms[1].load()),
                         static_cast<unsigned long>(s.windows), static_cast<unsigned long>(s.windowsDropped),
                         static_cast<unsigned long>(s.burstsSkipped), static_cast<unsigned>(s.commandErrors),
                         static_cast<unsigned long>(uptimeS));
  return n > 0 && static_cast<size_t>(n) < capacity ? static_cast<size_t>(n) : 0;
}

Stats stats() {
  Stats s;
  s.windows = windows.load(std::memory_order_relaxed);
  s.windowsDropped = windowsDropped.load(std::memory_order_relaxed);
  s.burstsSent = burstsSent;
  s.burstsSkipped = burstsSkipped.load(std::memory_order_relaxed);
  s.samples = samples.load(std::memory_order_relaxed);
  s.commandErrors = cmd.errors;
  s.burstEvery = burstEvery.load(std::memory_order_relaxed);
  return s;
}

}  // namespace analyzer
