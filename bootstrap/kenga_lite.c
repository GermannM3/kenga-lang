/* Kenga-lite bootstrap — C99 compiler+VM, no Rust.
 * feat: POSIX declarations for mkstemp/usleep under strict -std=c99 (CI).
 *
 * Dialect:
 *   fn / let / while / if-else / return / calls
 *   i64 / f64 arith + cmp (< > <= >= == !=) + && || ! (short-circuit) + i64 % + bitwise & | ^ ~ << >>
 *   println(expr); print(expr);  — with / without newline
 *   sleep_ms(n)             — wall-clock sleep, n >= 0
 *   "string" literals       — values (println, == / !=)
 *   i64 lists: [1,2,3], len(xs), push(xs, v), xs[i], xs[i] = v
 *   compound += -= *= /= on name / xs[i] / p.field
 *   round(x) / assert(c)    — f64→i64 / die if false
 *   nested/hetero lists, import "path", ord(s), s[i] char index
 *   str + str concat, forward fn calls, true/false
 *   for x in a..b / for x in a..b step k / for v in xs / break / continue
 *   comments: // line  and  slash-star block comments
 *   type annotations ignored: `let x: i64 =`, `fn f(a: i64) -> i64`, `ttl 5s`
 *   Tensor / tape / Prophet: Kenga lists (`ml_host` / `native_ml`), not C heaps
 *   load_ppm / load_wav: read_bytes CRT + Kenga parse
 *   Events: on "e"(x) { } / emit / pump / pending / listen
 *   now_ms() wall clock; to_str(x)
 *   structs: struct Point { x, y } / Point { x: 1, y: 2 } / p.x / p.x = v
 *   getenv / http_request / json_get / json_escape / url_encode / html_text
 *   slice / index_of / starts_with / split
 *
 * Usage:
 *   kenga-lite              # self-tests
 *   kenga-lite run file.kenga
 *   kenga-lite eval 'fn main(){ 2+3 }'
 */
#ifndef _POSIX_C_SOURCE
#define _POSIX_C_SOURCE 200809L
#endif
#ifndef _DEFAULT_SOURCE
#define _DEFAULT_SOURCE 1
#endif

#include <ctype.h>
#include <math.h>
#include <stdint.h>
#include <stdio.h>
#include <stdlib.h>
#include <string.h>
#ifdef _WIN32
#include <windows.h>
#include <winhttp.h>
#pragma comment(lib, "winhttp.lib")
#else
#include <sys/time.h>
#include <sys/types.h>
#include <sys/wait.h>
#include <unistd.h>
#endif
#ifdef _WIN32
#include <direct.h>
#else
#include <sys/stat.h>
#endif

#include "generated/rt_types.inc.c"


#include "generated/rt_mem.inc.c"
#include "generated/rt_val.inc.c"
#include "generated/rt_arena.inc.c"
#include "generated/rt_interp.inc.c"

#include "generated/rt_events.inc.c"

#include "generated/rt_prog.inc.c"

#include "generated/rt_lex.inc.c"
#include "generated/rt_parse.inc.c"
#include "generated/rt_loop.inc.c"
#include "generated/rt_scan.inc.c"

static int g_tmpn = 0;

/* forward */
static size_t emit_cmp(const char *s, size_t i, size_t n, I64A *code, StrA *vnames,
                       StrA *fnames, I64A *faddrs, I64A *fargc);
static size_t emit_block(const char *s, size_t i, size_t n, I64A *code, StrA *vnames,
                         StrA *fnames, I64A *faddrs, I64A *fargc);
static size_t emit_stmt(const char *s, size_t i, size_t n, I64A *code, StrA *vnames,
                        StrA *fnames, I64A *faddrs, I64A *fargc);

#include "generated/rt_factor.inc.c"


#include "generated/rt_expr.inc.c"

#include "generated/rt_stmt.inc.c"


#include "generated/rt_compile.inc.c"



/* ==== Map + JSON runtime (native lite host parity with WASM runtime) ==== */
static int64_t as_i64(Value v, const char *ctx);
typedef struct { Value key; Value val; } KMapEntry;
typedef struct { KMapEntry *data; size_t len, cap; } KMapObj;
static KMapObj *g_maps = NULL;
static size_t g_maps_len = 0, g_maps_cap = 0;
static Value V_map(int64_t h) { Value v; v.tag = TAG_MAP; v.payload = h; return v; }
static Value V_bool(int64_t x) { Value v; v.tag = TAG_BOOL; v.payload = x ? 1 : 0; return v; }
static Value V_null(void) { Value v; v.tag = TAG_NULL; v.payload = 0; return v; }
static int64_t kmap_alloc(void) {
  if (g_maps_len + 1 > g_maps_cap) {
    size_t ncap = g_maps_cap ? g_maps_cap * 2 : 8;
    KMapObj *nd = (KMapObj *)realloc(g_maps, ncap * sizeof(KMapObj));
    if (!nd) die("oom");
    g_maps = nd; g_maps_cap = ncap;
  }
  g_maps[g_maps_len].data = NULL; g_maps[g_maps_len].len = 0; g_maps[g_maps_len].cap = 0;
  return (int64_t)g_maps_len++;
}
static KMapObj *kmap_obj(int64_t h) {
  if (h < 0 || (size_t)h >= g_maps_len) die("bad map handle");
  return &g_maps[h];
}
static int k_truthy_c(Value v) {
  if (v.tag == TAG_I64) return v.payload != 0;
  if (v.tag == TAG_F64) return f64_bits(v) != 0.0;
  if (v.tag == TAG_BOOL) return v.payload != 0;
  if (v.tag == TAG_NULL) return 0;
  die("condition must be i64/bool");
  return 0;
}
static int km_val_eq(Value a, Value b, StrA *strs) {
  if (a.tag == TAG_I64 || a.tag == TAG_F64) {
    if (b.tag != TAG_I64 && b.tag != TAG_F64) return 0;
    return to_f64(a, "eq") == to_f64(b, "eq");
  }
  if (a.tag != b.tag) return 0;
  switch (a.tag) {
    case TAG_STR:
      if (a.payload < 0 || b.payload < 0 || (size_t)a.payload >= strs->len || (size_t)b.payload >= strs->len) die("bad str handle");
      return strcmp(strs->data[a.payload], strs->data[b.payload]) == 0;
    case TAG_BOOL: return (a.payload != 0) == (b.payload != 0);
    case TAG_NULL: return 1;
    default: return a.payload == b.payload;
  }
}
static int64_t k_deep_eq_c(Value a, Value b, StrA *strs, ListHeap *lists) {
  int numa = (a.tag == TAG_I64 || a.tag == TAG_F64);
  int numb = (b.tag == TAG_I64 || b.tag == TAG_F64);
  if (numa && numb) return to_f64(a, "eq") == to_f64(b, "eq");
  if (a.tag != b.tag) return 0;
  if (a.tag == TAG_I64) return a.payload == b.payload;
  if (a.tag == TAG_F64) return f64_bits(a) == f64_bits(b);
  if (a.tag == TAG_STR) {
    if (a.payload < 0 || b.payload < 0 || (size_t)a.payload >= strs->len || (size_t)b.payload >= strs->len) die("bad str handle");
    return strcmp(strs->data[a.payload], strs->data[b.payload]) == 0;
  }
  if (a.tag == TAG_BOOL) return (a.payload != 0) == (b.payload != 0);
  if (a.tag == TAG_NULL) return 1;
  if (a.tag == TAG_LIST) {
    ValA *A, *B; size_t i;
    if (a.payload < 0 || (size_t)a.payload >= lists->len || b.payload < 0 || (size_t)b.payload >= lists->len) die("bad list handle");
    A = &lists->data[a.payload]; B = &lists->data[b.payload];
    if (A->len != B->len) return 0;
    for (i = 0; i < A->len; i++) if (!k_deep_eq_c(A->data[i], B->data[i], strs, lists)) return 0;
    return 1;
  }
  if (a.tag == TAG_MAP) {
    KMapObj *A = kmap_obj(a.payload), *B = kmap_obj(b.payload); size_t i, j;
    if (A->len != B->len) return 0;
    for (i = 0; i < A->len; i++) {
      int found = 0;
      for (j = 0; j < B->len; j++) {
        if (km_val_eq(A->data[i].key, B->data[j].key, strs)) {
          found = 1;
          if (!k_deep_eq_c(A->data[i].val, B->data[j].val, strs, lists)) return 0;
          break;
        }
      }
      if (!found) return 0;
    }
    return 1;
  }
  return a.payload == b.payload;
}
static Value k_map_new(void) { return V_map(kmap_alloc()); }
static Value k_map_set(Value m, Value key, Value val, StrA *strs) {
  KMapObj *o; size_t i;
  if (m.tag != TAG_MAP) die("map_set: expected map");
  o = kmap_obj(m.payload);
  for (i = 0; i < o->len; i++) if (km_val_eq(o->data[i].key, key, strs)) { o->data[i].val = val; return m; }
  if (o->len + 1 > o->cap) {
    size_t nc = o->cap ? o->cap * 2 : 4;
    KMapEntry *nd = (KMapEntry *)realloc(o->data, nc * sizeof(KMapEntry));
    if (!nd) die("oom");
    o->data = nd; o->cap = nc;
  }
  o->data[o->len].key = key; o->data[o->len].val = val; o->len++;
  return m;
}
static Value k_map_get(Value m, Value key, StrA *strs) {
  KMapObj *o; size_t i;
  if (m.tag != TAG_MAP) die("map_get: expected map");
  o = kmap_obj(m.payload);
  for (i = 0; i < o->len; i++) if (km_val_eq(o->data[i].key, key, strs)) return o->data[i].val;
  return V_str(intern_str(""));
}
static Value k_map_has(Value m, Value key, StrA *strs) {
  KMapObj *o; size_t i;
  if (m.tag != TAG_MAP) die("map_has: expected map");
  o = kmap_obj(m.payload);
  for (i = 0; i < o->len; i++) if (km_val_eq(o->data[i].key, key, strs)) return V_i64(1);
  return V_i64(0);
}
static int64_t k_map_len(Value m) {
  if (m.tag != TAG_MAP) die("len: not map");
  return (int64_t)kmap_obj(m.payload)->len;
}
typedef struct { char *data; size_t len, cap; } KBuf;
static void kb_init(KBuf *b) {
  b->cap = 32; b->len = 0; b->data = (char *)malloc(b->cap);
  if (!b->data) die("oom");
  b->data[0] = 0;
}
static void kb_need(KBuf *b, size_t extra) {
  if (b->len + extra + 1 > b->cap) {
    size_t nc = b->cap ? b->cap : 32;
    while (nc < b->len + extra + 1) nc *= 2;
    char *nd = (char *)realloc(b->data, nc);
    if (!nd) die("oom");
    b->data = nd; b->cap = nc;
  }
}
static void kb_put(KBuf *b, char c) { kb_need(b, 1); b->data[b->len++] = c; b->data[b->len] = 0; }
static void kb_app(KBuf *b, const char *s, size_t n) { kb_need(b, n); memcpy(b->data + b->len, s, n); b->len += n; b->data[b->len] = 0; }
static void kb_apps(KBuf *b, const char *s) { kb_app(b, s, strlen(s)); }
static void kj_encode(KBuf *b, Value v, StrA *strs, ListHeap *lists);
static void kj_quote_into(KBuf *b, const char *s) {
  static const char *hex = "0123456789abcdef";
  const unsigned char *p = (const unsigned char *)(s ? s : "");
  kb_put(b, '"');
  for (; *p; p++) {
    unsigned char c = *p;
    if (c == '"') { kb_apps(b, "\\\""); }
    else if (c == '\\') { kb_apps(b, "\\\\"); }
    else if (c == '\b') kb_apps(b, "\\b");
    else if (c == '\f') kb_apps(b, "\\f");
    else if (c == '\n') kb_apps(b, "\\n");
    else if (c == '\r') kb_apps(b, "\\r");
    else if (c == '\t') kb_apps(b, "\\t");
    else if (c < 32) { char e[7]; e[0]='\\'; e[1]='u'; e[2]='0'; e[3]='0'; e[4]=hex[(c >> 4) & 15]; e[5]=hex[c & 15]; e[6]=0; kb_app(b, e, 6); }
    else kb_put(b, (char)c);
  }
  kb_put(b, '"');
}
static void kj_encode(KBuf *b, Value v, StrA *strs, ListHeap *lists) {
  char buf[64];
  if (v.tag == TAG_I64) { snprintf(buf, sizeof(buf), "%lld", (long long)v.payload); kb_apps(b, buf); return; }
  if (v.tag == TAG_F64) { double xv = f64_bits(v); if (isnan(xv) || isinf(xv)) die("json_encode: non-finite float"); snprintf(buf, sizeof(buf), "%g", xv); kb_apps(b, buf); return; }
  if (v.tag == TAG_STR) {
    if (v.payload < 0 || (size_t)v.payload >= strs->len) die("bad str handle");
    kj_quote_into(b, strs->data[v.payload]); return;
  }
  if (v.tag == TAG_BOOL) { kb_apps(b, v.payload ? "true" : "false"); return; }
  if (v.tag == TAG_NULL) { kb_apps(b, "null"); return; }
  if (v.tag == TAG_LIST) {
    ValA *L; size_t i;
    if (v.payload < 0 || (size_t)v.payload >= lists->len) die("bad list handle");
    L = &lists->data[v.payload];
    kb_put(b, '[');
    for (i = 0; i < L->len; i++) { if (i) kb_put(b, ','); kj_encode(b, L->data[i], strs, lists); }
    kb_put(b, ']');
    return;
  }
  if (v.tag == TAG_MAP) {
    KMapObj *o = kmap_obj(v.payload); size_t i;
    kb_put(b, '{');
    for (i = 0; i < o->len; i++) {
      if (i) kb_put(b, ',');
      kj_encode(b, o->data[i].key, strs, lists);
      kb_put(b, ':');
      kj_encode(b, o->data[i].val, strs, lists);
    }
    kb_put(b, '}');
    return;
  }
  die("json_encode: unsupported value");
}
static char *k_json_encode_c(Value v, StrA *strs, ListHeap *lists) {
  KBuf b; kb_init(&b); kj_encode(&b, v, strs, lists); return b.data;
}
typedef struct { const char *s; size_t n, i; ListHeap *lists; StrA *strs; } KJP;
static void kjp_ws(KJP *p) {
  while (p->i < p->n) {
    char c = p->s[p->i];
    if (c == ' ' || c == '\t' || c == '\n' || c == '\r') p->i++; else break;
  }
}
static int kj_hexv(char c) {
  if (c >= '0' && c <= '9') return c - '0';
  if (c >= 'a' && c <= 'f') return c - 'a' + 10;
  if (c >= 'A' && c <= 'F') return c - 'A' + 10;
  die("json_parse: bad hex escape");
  return 0;
}
static unsigned kjp_hex4(KJP *p) {
  unsigned v = 0; int k;
  if (p->i + 4 > p->n) die("json_parse: short unicode escape");
  for (k = 0; k < 4; k++) v = (v << 4) | (unsigned)kj_hexv(p->s[p->i + (size_t)k]);
  p->i += 4;
  return v;
}
static void kb_utf8(KBuf *b, unsigned cp) {
  if (cp < 0x80) kb_put(b, (char)cp);
  else if (cp < 0x800) { kb_put(b, (char)(0xC0 | (cp >> 6))); kb_put(b, (char)(0x80 | (cp & 0x3F))); }
  else if (cp < 0x10000) { kb_put(b, (char)(0xE0 | (cp >> 12))); kb_put(b, (char)(0x80 | ((cp >> 6) & 0x3F))); kb_put(b, (char)(0x80 | (cp & 0x3F))); }
  else { kb_put(b, (char)(0xF0 | (cp >> 18))); kb_put(b, (char)(0x80 | ((cp >> 12) & 0x3F))); kb_put(b, (char)(0x80 | ((cp >> 6) & 0x3F))); kb_put(b, (char)(0x80 | (cp & 0x3F))); }
}
static char *kjp_string(KJP *p) {
  KBuf b;
  if (p->i >= p->n || p->s[p->i] != '"') die("json_parse: expected string");
  p->i++;
  kb_init(&b);
  for (;;) {
    unsigned char c;
    if (p->i >= p->n) die("json_parse: unterminated string");
    c = (unsigned char)p->s[p->i++];
    if (c == '"') break;
    if (c != '\\') { kb_put(&b, (char)c); continue; }
    if (p->i >= p->n) die("json_parse: bad escape");
    {
      char e = p->s[p->i++];
      if (e == '"' || e == '\\' || e == '/') kb_put(&b, e);
      else if (e == 'b') kb_put(&b, '\b');
      else if (e == 'f') kb_put(&b, '\f');
      else if (e == 'n') kb_put(&b, '\n');
      else if (e == 'r') kb_put(&b, '\r');
      else if (e == 't') kb_put(&b, '\t');
      else if (e == 'u') {
        unsigned v = kjp_hex4(p);
        if (v >= 0xD800 && v <= 0xDBFF) {
          unsigned lo;
          if (p->i + 1 >= p->n || p->s[p->i] != '\\' || p->s[p->i + 1] != 'u') die("json_parse: lone high surrogate");
          p->i += 2;
          lo = kjp_hex4(p);
          if (lo < 0xDC00 || lo > 0xDFFF) die("json_parse: bad low surrogate");
          v = 0x10000 + ((v - 0xD800) << 10) + (lo - 0xDC00);
        } else if (v >= 0xDC00 && v <= 0xDFFF) die("json_parse: lone low surrogate");
        kb_utf8(&b, v);
      } else die("json_parse: bad escape char");
    }
  }
  return b.data;
}
static Value kjp_value(KJP *p);
static Value kjp_number(KJP *p) {
  size_t start = p->i; int hasf = 0; size_t len; char tmp[64];
  if (p->i < p->n && p->s[p->i] == '-') p->i++;
  while (p->i < p->n && p->s[p->i] >= '0' && p->s[p->i] <= '9') p->i++;
  if (p->i < p->n && p->s[p->i] == '.') {
    hasf = 1; p->i++;
    while (p->i < p->n && p->s[p->i] >= '0' && p->s[p->i] <= '9') p->i++;
  }
  if (p->i < p->n && (p->s[p->i] == 'e' || p->s[p->i] == 'E')) {
    hasf = 1; p->i++;
    if (p->i < p->n && (p->s[p->i] == '+' || p->s[p->i] == '-')) p->i++;
    while (p->i < p->n && p->s[p->i] >= '0' && p->s[p->i] <= '9') p->i++;
  }
  len = p->i - start;
  if (len == 0 || len >= sizeof(tmp)) die("json_parse: bad number");
  memcpy(tmp, p->s + start, len); tmp[len] = 0;
  if (hasf) return V_f64(strtod(tmp, NULL));
  return V_i64(strtoll(tmp, NULL, 10));
}
static Value kjp_array(KJP *p) {
  ValA empty = {0}; int64_t h; char c;
  if (p->i >= p->n || p->s[p->i] != '[') die("json_parse: expected [");
  p->i++;
  h = (int64_t)p->lists->len;
  listh_push(p->lists, empty);
  kjp_ws(p);
  if (p->i < p->n && p->s[p->i] == ']') { p->i++; return V_list(h); }
  for (;;) {
    Value v = kjp_value(p);
    vala_push(&p->lists->data[h], v);
    kjp_ws(p);
    if (p->i >= p->n) die("json_parse: unterminated array");
    c = p->s[p->i++];
    if (c == ',') continue;
    if (c == ']') break;
    die("json_parse: expected , or ]");
  }
  return V_list(h);
}
static Value kjp_object(KJP *p) {
  Value m; char c;
  if (p->i >= p->n || p->s[p->i] != '{') die("json_parse: expected {");
  p->i++;
  m = k_map_new();
  kjp_ws(p);
  if (p->i < p->n && p->s[p->i] == '}') { p->i++; return m; }
  for (;;) {
    char *ks; Value kv, vv;
    kjp_ws(p);
    ks = kjp_string(p);
    kv = V_str(intern_str(ks));
    free(ks);
    kjp_ws(p);
    if (p->i >= p->n || p->s[p->i] != ':') die("json_parse: expected :");
    p->i++;
    vv = kjp_value(p);
    m = k_map_set(m, kv, vv, p->strs);
    kjp_ws(p);
    if (p->i >= p->n) die("json_parse: unterminated object");
    c = p->s[p->i++];
    if (c == ',') continue;
    if (c == '}') break;
    die("json_parse: expected , or }");
  }
  return m;
}
static Value kjp_value(KJP *p) {
  char c;
  kjp_ws(p);
  if (p->i >= p->n) die("json_parse: unexpected eof");
  c = p->s[p->i];
  if (c == '"') { char *s = kjp_string(p); int h = intern_str(s); free(s); return V_str(h); }
  if (c == '{') return kjp_object(p);
  if (c == '[') return kjp_array(p);
  if (c == 't') { if (p->i + 4 > p->n || memcmp(p->s + p->i, "true", 4) != 0) die("json_parse: bad literal"); p->i += 4; return V_bool(1); }
  if (c == 'f') { if (p->i + 5 > p->n || memcmp(p->s + p->i, "false", 5) != 0) die("json_parse: bad literal"); p->i += 5; return V_bool(0); }
  if (c == 'n') { if (p->i + 4 > p->n || memcmp(p->s + p->i, "null", 4) != 0) die("json_parse: bad literal"); p->i += 4; return V_null(); }
  return kjp_number(p);
}
static Value k_json_parse_c(const char *text, ListHeap *lists, StrA *strs) {
  KJP p; Value v;
  p.s = text ? text : ""; p.n = strlen(p.s); p.i = 0; p.lists = lists; p.strs = strs;
  v = kjp_value(&p);
  kjp_ws(&p);
  if (p.i != p.n) die("json_parse: trailing data");
  return v;
}
static Value k_json_field_c(Value v, Value key, StrA *strs) {
  KMapObj *o; size_t i;
  if (v.tag != TAG_MAP) die("json_field: expected map/object");
  o = kmap_obj(v.payload);
  for (i = 0; i < o->len; i++) if (km_val_eq(o->data[i].key, key, strs)) return o->data[i].val;
  return V_null();
}
static Value k_json_has_c(Value v, Value key, StrA *strs) {
  KMapObj *o; size_t i;
  if (v.tag != TAG_MAP) die("json_has: expected map/object");
  o = kmap_obj(v.payload);
  for (i = 0; i < o->len; i++) if (km_val_eq(o->data[i].key, key, strs)) return V_i64(1);
  return V_i64(0);
}
static Value k_json_at_c(Value v, Value idx, StrA *strs, ListHeap *lists) {
  int64_t i = as_i64(idx, "json_at index must be i64");
  if (v.tag == TAG_LIST) {
    ValA *L;
    if (v.payload < 0 || (size_t)v.payload >= lists->len) die("bad list handle");
    L = &lists->data[v.payload];
    if (i < 0 || (size_t)i >= L->len) die("json_at index out of bounds");
    return L->data[i];
  }
  if (v.tag == TAG_STR) {
    const char *s; size_t n; char buf[2];
    if (v.payload < 0 || (size_t)v.payload >= strs->len) die("bad str handle");
    s = strs->data[v.payload]; n = strlen(s);
    if (i < 0 || (size_t)i >= n) die("json_at index out of bounds");
    buf[0] = s[i]; buf[1] = 0;
    return V_str(intern_str(buf));
  }
  die("json_at expects array/str");
  return V_i64(0);
}
static int64_t k_json_len_c(Value v, StrA *strs, ListHeap *lists) {
  if (v.tag == TAG_STR) { if (v.payload < 0 || (size_t)v.payload >= strs->len) die("bad str handle"); return (int64_t)strlen(strs->data[v.payload]); }
  if (v.tag == TAG_LIST) { if (v.payload < 0 || (size_t)v.payload >= lists->len) die("bad list handle"); return (int64_t)lists->data[v.payload].len; }
  if (v.tag == TAG_MAP) return (int64_t)kmap_obj(v.payload)->len;
  return 0;
}
static Value k_json_i64_c(Value v) {
  if (v.tag == TAG_I64) return v;
  if (v.tag == TAG_BOOL) return V_i64(v.payload ? 1 : 0);
  die("json_i64: expected i64/bool");
  return V_i64(0);
}
static Value k_json_f64_c(Value v) {
  if (v.tag == TAG_F64) return v;
  if (v.tag == TAG_I64) return V_f64((double)v.payload);
  die("json_f64: expected f64/i64");
  return V_f64(0);
}
static Value k_json_str_c(Value v) {
  if (v.tag == TAG_STR) return v;
  die("json_str: expected str");
  return V_str(0);
}
/* ==== end Map + JSON runtime ==== */


#include "generated/rt_print.inc.c"


#include "generated/rt_net.inc.c"
#include "generated/rt_str.inc.c"
#include "generated/rt_vm.inc.c"
#include "generated/rt_host.inc.c"
#include "generated/rt_selftest.inc.c"


#include "kenga_l2.c"

#include "generated/rt_cli.inc.c"
