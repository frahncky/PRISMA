#include "json_flat.h"

#include <cstdio>
#include <cstdlib>
#include <cstring>

namespace c6 {

size_t Json::ws(size_t i) const {
  while (i < n_ && (s_[i] == ' ' || s_[i] == '\t' || s_[i] == '\r' || s_[i] == '\n')) ++i;
  return i;
}

size_t Json::skipString(size_t i) const {
  if (i >= n_ || s_[i] != '"') return npos;
  for (++i; i < n_; ++i) {
    const unsigned char c = static_cast<unsigned char>(s_[i]);
    if (c == '"') return i + 1;
    if (c < 0x20) return npos;
    if (c == '\\') ++i;
  }
  return npos;
}

size_t Json::skipValue(size_t i) const {
  if (i >= n_) return npos;
  const char c = s_[i];
  if (c == '"') return skipString(i);
  if (c == '{' || c == '[') {
    int depth = 0;
    while (i < n_) {
      const char k = s_[i];
      if (k == '"') {
        i = skipString(i);
        if (i == npos) return npos;
        continue;
      }
      if (k == '{' || k == '[') ++depth;
      else if (k == '}' || k == ']') {
        if (--depth == 0) return i + 1;
      }
      ++i;
    }
    return npos;
  }
  static const char *const lits[] = {"true", "false", "null"};
  for (const char *lit : lits) {
    const size_t m = std::strlen(lit);
    if (n_ - i >= m && std::strncmp(s_ + i, lit, m) == 0) return i + m;
  }
  if (c == '-' || (c >= '0' && c <= '9')) {
    while (i < n_ && std::strchr("+-.eE0123456789", s_[i]) && s_[i] != '\0') ++i;
    return i;
  }
  return npos;
}

// Percorre o objeto; para no campo key (se não for nulo) e devolve o valor em [vs, ve).
// end: índice logo depois do '}' de fechamento (só quando percorre tudo).
bool Json::walk(const char *key, size_t &vs, size_t &ve, size_t &end) const {
  size_t i = ws(0);
  if (i >= n_ || s_[i] != '{') return false;
  i = ws(i + 1);
  if (i < n_ && s_[i] == '}') {
    end = i + 1;
    return key == nullptr;
  }
  const size_t klen = key ? std::strlen(key) : 0;
  while (i < n_) {
    const size_t ks = i + 1;
    const size_t ka = skipString(i);
    if (ka == npos) return false;
    i = ws(ka);
    if (i >= n_ || s_[i] != ':') return false;
    i = ws(i + 1);
    const size_t a = i, b = skipValue(i);
    if (b == npos) return false;
    if (key && ka - 1 - ks == klen && std::strncmp(s_ + ks, key, klen) == 0) {
      vs = a;
      ve = b;
      return true;
    }
    i = ws(b);
    if (i < n_ && s_[i] == ',') {
      i = ws(i + 1);
      continue;
    }
    if (i < n_ && s_[i] == '}') {
      end = i + 1;
      return key == nullptr;
    }
    return false;
  }
  return false;
}

bool Json::find(const char *key, size_t &vs, size_t &ve) const {
  size_t end = 0;
  return walk(key, vs, ve, end);
}

bool Json::valid() const {
  size_t vs = 0, ve = 0, end = 0;
  return walk(nullptr, vs, ve, end) && ws(end) == n_;
}

bool Json::has(const char *key) const {
  size_t vs, ve;
  return find(key, vs, ve);
}

static int hex4(const char *p) {
  int v = 0;
  for (int k = 0; k < 4; ++k) {
    const char c = p[k];
    v <<= 4;
    if (c >= '0' && c <= '9') v |= c - '0';
    else if (c >= 'a' && c <= 'f') v |= c - 'a' + 10;
    else if (c >= 'A' && c <= 'F') v |= c - 'A' + 10;
    else return -1;
  }
  return v;
}

bool Json::str(const char *key, char *out, size_t cap) const {
  size_t vs, ve;
  if (!cap || !find(key, vs, ve) || s_[vs] != '"') return false;
  size_t o = 0;
  auto put = [&](unsigned char c) {
    if (o + 1 >= cap) return false;
    out[o++] = static_cast<char>(c);
    return true;
  };
  for (size_t i = vs + 1; i + 1 < ve; ++i) {
    unsigned char c = static_cast<unsigned char>(s_[i]);
    if (c != '\\') {
      if (!put(c)) return false;
      continue;
    }
    c = static_cast<unsigned char>(s_[++i]);
    const char *simples = "\"\\/bfnrt", *valor = "\"\\/\b\f\n\r\t";
    const char *k = std::strchr(simples, c);
    if (k && c) {
      if (!put(static_cast<unsigned char>(valor[k - simples]))) return false;
      continue;
    }
    if (c != 'u' || i + 6 > ve) return false;  // 4 dígitos antes do '"' de fechamento
    long cp = hex4(s_ + i + 1);
    if (cp < 0) return false;
    i += 4;
    if (cp >= 0xD800 && cp <= 0xDBFF && i + 8 <= ve && s_[i + 1] == '\\' && s_[i + 2] == 'u') {
      const int lo = hex4(s_ + i + 3);
      if (lo >= 0xDC00 && lo <= 0xDFFF) {
        cp = 0x10000 + ((cp - 0xD800) << 10) + (lo - 0xDC00);
        i += 6;
      }
    }
    if (cp >= 0xD800 && cp <= 0xDFFF) cp = '?';  // metade de par solta
    bool ok;
    if (cp < 0x80) ok = put(static_cast<unsigned char>(cp));
    else if (cp < 0x800) ok = put(0xC0 | (cp >> 6)) && put(0x80 | (cp & 0x3F));
    else if (cp < 0x10000) ok = put(0xE0 | (cp >> 12)) && put(0x80 | ((cp >> 6) & 0x3F)) && put(0x80 | (cp & 0x3F));
    else ok = put(0xF0 | (cp >> 18)) && put(0x80 | ((cp >> 12) & 0x3F)) && put(0x80 | ((cp >> 6) & 0x3F)) &&
              put(0x80 | (cp & 0x3F));
    if (!ok) return false;
  }
  out[o] = '\0';
  return true;
}

bool Json::num(const char *key, double &out) const {
  size_t vs, ve;
  if (!find(key, vs, ve)) return false;
  const char c = s_[vs];
  if (c != '-' && (c < '0' || c > '9')) return false;
  char tmp[40];
  if (ve - vs >= sizeof tmp) return false;
  std::memcpy(tmp, s_ + vs, ve - vs);
  tmp[ve - vs] = '\0';
  char *end = nullptr;
  out = std::strtod(tmp, &end);
  return end && *end == '\0';
}

bool Json::boolean(const char *key, bool &out) const {
  size_t vs, ve;
  if (!find(key, vs, ve)) return false;
  if (ve - vs == 4 && std::strncmp(s_ + vs, "true", 4) == 0) out = true;
  else if (ve - vs == 5 && std::strncmp(s_ + vs, "false", 5) == 0) out = false;
  else return false;
  return true;
}

size_t jsonQuote(const char *s, char *out, size_t cap) {
  size_t o = 0;
  auto put = [&](char c) {
    if (o + 1 >= cap) return false;
    out[o++] = c;
    return true;
  };
  if (!put('"')) return 0;
  for (; *s; ++s) {
    const unsigned char c = static_cast<unsigned char>(*s);
    bool ok;
    if (c == '"' || c == '\\') ok = put('\\') && put(static_cast<char>(c));
    else if (c == '\n') ok = put('\\') && put('n');
    else if (c == '\r') ok = put('\\') && put('r');
    else if (c == '\t') ok = put('\\') && put('t');
    else if (c < 0x20) {
      char u[7];
      std::snprintf(u, sizeof u, "\\u%04X", c);
      ok = true;
      for (const char *p = u; *p && ok; ++p) ok = put(*p);
    } else ok = put(static_cast<char>(c));
    if (!ok) return 0;
  }
  if (!put('"')) return 0;
  out[o] = '\0';
  return o;
}

}  // namespace c6
