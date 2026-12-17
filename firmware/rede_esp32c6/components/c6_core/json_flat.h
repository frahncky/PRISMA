#pragma once
// Leitura de campos de primeiro nível de um objeto JSON (uma linha), sem alocar e sem biblioteca:
// basta para a configuração e os comandos do P4 e para o "serial" do pq_info. Valores aninhados
// (objetos e listas) são pulados inteiros. Testado no PC (tests/rede_c6/c6_check.cpp).
#include <cstddef>

namespace c6 {

class Json {
 public:
  Json(const char *s, size_t n) : s_(s), n_(n) {}
  bool valid() const;                                     // um objeto bem formado, e nada depois dele
  bool has(const char *key) const;
  bool str(const char *key, char *out, size_t cap) const;  // false: ausente, não é string ou não cabe
  bool num(const char *key, double &out) const;
  bool boolean(const char *key, bool &out) const;

 private:
  static constexpr size_t npos = static_cast<size_t>(-1);
  size_t ws(size_t i) const;
  size_t skipString(size_t i) const;  // i no '"'; devolve o índice depois do '"' de fechamento
  size_t skipValue(size_t i) const;
  bool find(const char *key, size_t &vs, size_t &ve) const;
  bool walk(const char *key, size_t &vs, size_t &ve, size_t &end) const;
  const char *s_;
  size_t n_;
};

// Escreve s como string JSON, com as aspas, em out (terminada em zero). Devolve o tamanho, ou 0 se
// não couber. Aspas, barra invertida e controles são escapados; UTF-8 passa como está.
size_t jsonQuote(const char *s, char *out, size_t cap);

}  // namespace c6
