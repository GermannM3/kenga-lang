/* Kenga KVal portable Map + JSON runtime (native emit-c --kv).
 * Included at the end of rt_kval.inc.c. */
#ifndef KENGA_RT_KVAL_JSON_INC
#define KENGA_RT_KVAL_JSON_INC

typedef struct { KVal key; KVal val; } KJsonMapEntry;
typedef struct { KJsonMapEntry *data; size_t len, cap; } KJsonMap;
static KJsonMap *g_kjmaps = NULL;
static size_t g_kjmaps_len = 0, g_kjmaps_cap = 0;

static int kj_is_num(KVal v) { return v.tag == KV_I64 || v.tag == KV_F64; }
static int64_t kj_map_alloc(void) {
  if (g_kjmaps_len + 1 > g_kjmaps_cap) {
    size_t nc = g_kjmaps_cap ? g_kjmaps_cap * 2 : 8;
    KJsonMap *nd = (KJsonMap *)realloc(g_kjmaps, nc * sizeof(KJsonMap));
    if (!nd) k_die("oom");
    g_kjmaps = nd; g_kjmaps_cap = nc;
  }
  g_kjmaps[g_kjmaps_len].data = NULL;
  g_kjmaps[g_kjmaps_len].len = 0;
  g_kjmaps[g_kjmaps_len].cap = 0;
  return (int64_t)g_kjmaps_len++;
}
static KJsonMap *kj_map_obj_KVal(KVal m) {
  if (m.tag != KV_MAP) k_die("expected map");
  if (m.u.i < 0 || (size_t)m.u.i >= g_kjmaps_len) k_die("bad map handle");
  return &g_kjmaps[m.u.i];
}
static int kj_key_eq(KVal a, KVal b) {
  if (a.tag == KV_I64 && b.tag == KV_I64) return a.u.i == b.u.i;
  if (a.tag == KV_F64 && b.tag == KV_F64) return a.u.f == b.u.f;
  if (kj_is_num(a) && kj_is_num(b)) return kval_as_f64(a) == kval_as_f64(b);
  if (a.tag == KV_STR && b.tag == KV_STR) return strcmp(a.u.s ? a.u.s : "", b.u.s ? b.u.s : "") == 0;
  if (a.tag == KV_BOOL && b.tag == KV_BOOL) return (a.u.i != 0) == (b.u.i != 0);
  if (a.tag == KV_NULL && b.tag == KV_NULL) return 1;
  return 0;
}
static KVal kj_map_new(void) { KVal v; v.tag = KV_MAP; v.u.i = kj_map_alloc(); return v; }
static KVal kj_map_set(KVal m, KVal key, KVal val) {
  KJsonMap *o = kj_map_obj_KVal(m);
  size_t i;
  for (i = 0; i < o->len; i++) {
    if (kj_key_eq(o->data[i].key, key)) { o->data[i].val = val; return m; }
  }
  if (o->len + 1 > o->cap) {
    size_t nc = o->cap ? o->cap * 2 : 4;
    KJsonMapEntry *nd = (KJsonMapEntry *)realloc(o->data, nc * sizeof(KJsonMapEntry));
    if (!nd) k_die("oom");
    o->data = nd; o->cap = nc;
  }
  o->data[o->len].key = key; o->data[o->len].val = val; o->len++;
  return m;
}
static KVal kj_map_get_or_null(KVal m, KVal key) {
  KJsonMap *o = kj_map_obj_KVal(m);
  size_t i;
  for (i = 0; i < o->len; i++) if (kj_key_eq(o->data[i].key, key)) return o->data[i].val;
  KVal n; n.tag = KV_NULL; n.u.i = 0; return n;
}
static KVal kj_map_get(KVal m, KVal key) {
  KJsonMap *o = kj_map_obj_KVal(m);
  size_t i;
  for (i = 0; i < o->len; i++) if (kj_key_eq(o->data[i].key, key)) return o->data[i].val;
  return kval_str("");
}
static KVal kj_map_has(KVal m, KVal key) {
  KJsonMap *o = kj_map_obj_KVal(m);
  size_t i;
  for (i = 0; i < o->len; i++) if (kj_key_eq(o->data[i].key, key)) return kval_i64(1);
  return kval_i64(0);
}
static int64_t kj_map_len(KVal m) { return (int64_t)kj_map_obj_KVal(m)->len; }
static KVal kj_null_val(void) { KVal v; v.tag = KV_NULL; v.u.i = 0; return v; }
static KVal kj_bool_val(int b) { KVal v; v.tag = KV_BOOL; v.u.i = b ? 1 : 0; return v; }

typedef struct { char *data; size_t len, cap; } KjBuf;
static void kj_buf_init(KjBuf *b) { b->cap = 64; b->len = 0; b->data = (char *)malloc(b->cap); if (!b->data) k_die("oom"); b->data[0] = 0; }
static void kj_buf_need(KjBuf *b, size_t extra) {
  if (b->len + extra + 1 > b->cap) {
    size_t nc = b->cap ? b->cap : 64;
    while (nc < b->len + extra + 1) nc *= 2;
    char *nd = (char *)realloc(b->data, nc); if (!nd) k_die("oom");
    b->data = nd; b->cap = nc;
  }
}
static void kj_buf_putc(KjBuf *b, char c) { kj_buf_need(b, 1); b->data[b->len++] = c; b->data[b->len] = 0; }
static void kj_buf_puts(KjBuf *b, const char *s) { size_t n = strlen(s); kj_buf_need(b, n); memcpy(b->data + b->len, s, n + 1); b->len += n; }
static void kj_buf_utf8(KjBuf *b, unsigned cp) {
  if (cp < 0x80) kj_buf_putc(b, (char)cp);
  else if (cp < 0x800) { kj_buf_putc(b, (char)(0xC0 | (cp >> 6))); kj_buf_putc(b, (char)(0x80 | (cp & 0x3F))); }
  else if (cp < 0x10000) { kj_buf_putc(b, (char)(0xE0 | (cp >> 12))); kj_buf_putc(b, (char)(0x80 | ((cp >> 6) & 0x3F))); kj_buf_putc(b, (char)(0x80 | (cp & 0x3F))); }
  else { kj_buf_putc(b, (char)(0xF0 | (cp >> 18))); kj_buf_putc(b, (char)(0x80 | ((cp >> 12) & 0x3F))); kj_buf_putc(b, (char)(0x80 | ((cp >> 6) & 0x3F))); kj_buf_putc(b, (char)(0x80 | (cp & 0x3F))); }
}
static const char *kj_enc_str(const char *s) {
  KjBuf b; kj_buf_init(&b); kj_buf_putc(&b, '"');
  if (!s) s = "";
  while (*s) {
    unsigned char c = (unsigned char)*s++;
    if (c == '"') kj_buf_puts(&b, "\\\"");
    else if (c == '\\') kj_buf_puts(&b, "\\\\");
    else if (c == '\n') kj_buf_puts(&b, "\\n");
    else if (c == '\r') kj_buf_puts(&b, "\\r");
    else if (c == '\t') kj_buf_puts(&b, "\\t");
    else if (c == '\b') kj_buf_puts(&b, "\\b");
    else if (c == '\f') kj_buf_puts(&b, "\\f");
    else if (c < 32) { char tmp[8]; snprintf(tmp, sizeof tmp, "\\u%04x", (unsigned)c); kj_buf_puts(&b, tmp); }
    else kj_buf_putc(&b, (char)c);
  }
  kj_buf_putc(&b, '"');
  return k_sintern_take(b.data);
}
static void kj_encode_buf(KVal v, KjBuf *b) {
  char tmp[64];
  if (v.tag == KV_I64) { snprintf(tmp, sizeof tmp, "%lld", (long long)v.u.i); kj_buf_puts(b, tmp); }
  else if (v.tag == KV_F64) { if (isnan(v.u.f) || isinf(v.u.f)) k_die("json_encode: non-finite float"); snprintf(tmp, sizeof tmp, "%.15g", v.u.f); kj_buf_puts(b, tmp); }
  else if (v.tag == KV_STR) { kj_buf_puts(b, kj_enc_str(v.u.s ? v.u.s : "")); }
  else if (v.tag == KV_BOOL) { kj_buf_puts(b, v.u.i ? "true" : "false"); }
  else if (v.tag == KV_NULL) { kj_buf_puts(b, "null"); }
  else if (v.tag == KV_LIST) {
    KListObj *l = klist_obj(v.u.list_id); size_t i;
    kj_buf_putc(b, '[');
    for (i = 0; i < l->len; i++) { if (i) kj_buf_putc(b, ','); kj_encode_buf(l->data[i], b); }
    kj_buf_putc(b, ']');
  } else if (v.tag == KV_MAP) {
    KJsonMap *o = kj_map_obj_KVal(v); size_t i;
    kj_buf_putc(b, '{');
    for (i = 0; i < o->len; i++) {
      if (i) kj_buf_putc(b, ',');
      if (o->data[i].key.tag == KV_STR) kj_buf_puts(b, kj_enc_str(o->data[i].key.u.s ? o->data[i].key.u.s : ""));
      else kj_encode_buf(o->data[i].key, b);
      kj_buf_putc(b, ':'); kj_encode_buf(o->data[i].val, b);
    }
    kj_buf_putc(b, '}');
  } else { kj_buf_puts(b, "null"); }
}
static const char *kj_json_encode_cstr(KVal v) {
  KjBuf b; kj_buf_init(&b); kj_encode_buf(v, &b);
  return k_sintern_take(b.data);
}

typedef struct { const char *s; size_t n, i; } KjParser;
static void kj_ws(KjParser *p) { while (p->i < p->n) { char c = p->s[p->i]; if (c == ' ' || c == '\n' || c == '\r' || c == '\t') p->i++; else break; } }
static int kj_hex4(KjParser *p, unsigned *out) {
  unsigned v = 0; int k;
  if (p->i + 4 > p->n) return 0;
  for (k = 0; k < 4; k++) {
    char c = p->s[p->i++]; v <<= 4;
    if (c >= '0' && c <= '9') v += (unsigned)(c - '0');
    else if (c >= 'a' && c <= 'f') v += (unsigned)(c - 'a' + 10);
    else if (c >= 'A' && c <= 'F') v += (unsigned)(c - 'A' + 10);
    else return 0;
  }
  *out = v; return 1;
}
static KVal kj_parse_value(KjParser *p);
static KVal kj_parse_string(KjParser *p) {
  KjBuf b; kj_buf_init(&b);
  if (p->i >= p->n || p->s[p->i] != '"') k_die("json_parse: expected string");
  p->i++;
  while (p->i < p->n) {
    char c = p->s[p->i++];
    if (c == '"') return kval_str_take(b.data);
    if (c == '\\') {
      if (p->i >= p->n) k_die("json_parse: bad escape");
      char e = p->s[p->i++];
      if (e == '"') kj_buf_putc(&b, '"');
      else if (e == '\\') kj_buf_putc(&b, '\\');
      else if (e == '/') kj_buf_putc(&b, '/');
      else if (e == 'b') kj_buf_putc(&b, '\b');
      else if (e == 'f') kj_buf_putc(&b, '\f');
      else if (e == 'n') kj_buf_putc(&b, '\n');
      else if (e == 'r') kj_buf_putc(&b, '\r');
      else if (e == 't') kj_buf_putc(&b, '\t');
      else if (e == 'u') {
        unsigned cp; if (!kj_hex4(p, &cp)) k_die("json_parse: bad unicode escape");
        if (cp >= 0xD800 && cp <= 0xDBFF) {
          if (p->i + 1 < p->n && p->s[p->i] == '\\' && p->s[p->i+1] == 'u') {
            unsigned lo; p->i += 2; if (!kj_hex4(p, &lo)) k_die("json_parse: bad low surrogate");
            cp = 0x10000 + ((cp - 0xD800) << 10) + (lo - 0xDC00);
          } else k_die("json_parse: lone high surrogate");
        }
        kj_buf_utf8(&b, cp);
      } else k_die("json_parse: bad escape");
    } else { kj_buf_putc(&b, c); }
  }
  k_die("json_parse: unterminated string"); return kval_str("");
}
static KVal kj_parse_number(KjParser *p) {
  size_t start = p->i; int isf = 0;
  if (p->i < p->n && p->s[p->i] == '-') p->i++;
  while (p->i < p->n) {
    char c = p->s[p->i];
    if (c >= '0' && c <= '9') { p->i++; continue; }
    if (c == '.' || c == 'e' || c == 'E' || c == '+' || c == '-') { isf = 1; p->i++; continue; }
    break;
  }
  size_t len = p->i - start;
  char tmp[128]; if (len == 0 || len >= sizeof tmp) k_die("json_parse: bad number");
  memcpy(tmp, p->s + start, len); tmp[len] = 0;
  if (isf) return kval_f64(strtod(tmp, NULL));
  return kval_i64(strtoll(tmp, NULL, 10));
}
static KVal kj_parse_array(KjParser *p) {
  int64_t id = klist_new();
  p->i++; kj_ws(p);
  if (p->i < p->n && p->s[p->i] == ']') { p->i++; return kval_list(id); }
  while (p->i < p->n) {
    KVal v = kj_parse_value(p); klist_push_val(id, v); kj_ws(p);
    if (p->i < p->n && p->s[p->i] == ',') { p->i++; kj_ws(p); continue; }
    if (p->i < p->n && p->s[p->i] == ']') { p->i++; return kval_list(id); }
    k_die("json_parse: expected , or ]");
  }
  k_die("json_parse: unterminated array"); return kval_list(id);
}
static KVal kj_parse_object(KjParser *p) {
  KVal m = kj_map_new();
  p->i++; kj_ws(p);
  if (p->i < p->n && p->s[p->i] == '}') { p->i++; return m; }
  while (p->i < p->n) {
    KVal key = kj_parse_string(p); kj_ws(p);
    if (p->i >= p->n || p->s[p->i] != ':') k_die("json_parse: expected :");
    p->i++; KVal val = kj_parse_value(p); m = kj_map_set(m, key, val); kj_ws(p);
    if (p->i < p->n && p->s[p->i] == ',') { p->i++; kj_ws(p); continue; }
    if (p->i < p->n && p->s[p->i] == '}') { p->i++; return m; }
    k_die("json_parse: expected , or }");
  }
  k_die("json_parse: unterminated object"); return m;
}
static KVal kj_parse_value(KjParser *p) {
  kj_ws(p);
  if (p->i >= p->n) k_die("json_parse: unexpected eof");
  char c = p->s[p->i];
  if (c == '"') return kj_parse_string(p);
  if (c == '[') return kj_parse_array(p);
  if (c == '{') return kj_parse_object(p);
  if (c == 't' && p->i + 4 <= p->n && memcmp(p->s + p->i, "true", 4) == 0) { p->i += 4; return kj_bool_val(1); }
  if (c == 'f' && p->i + 5 <= p->n && memcmp(p->s + p->i, "false", 5) == 0) { p->i += 5; return kj_bool_val(0); }
  if (c == 'n' && p->i + 4 <= p->n && memcmp(p->s + p->i, "null", 4) == 0) { p->i += 4; return kj_null_val(); }
  if (c == '-' || (c >= '0' && c <= '9')) return kj_parse_number(p);
  k_die("json_parse: unexpected char"); return kj_null_val();
}
static KVal kj_json_parse_cstr(const char *text) {
  KjParser p; p.s = text ? text : ""; p.n = strlen(p.s); p.i = 0;
  KVal v = kj_parse_value(&p); kj_ws(&p);
  if (p.i != p.n) k_die("json_parse: trailing data");
  return v;
}
static KVal kj_json_field(KVal v, KVal key) {
  if (v.tag == KV_MAP) return kj_map_get_or_null(v, key);
  return kj_null_val();
}
static KVal kj_json_at(KVal v, KVal idx) {
  if (v.tag == KV_LIST) {
    int64_t i = kval_as_i64(idx);
    KListObj *l = klist_obj(v.u.list_id);
    if (i < 0 || (size_t)i >= l->len) return kj_null_val();
    return l->data[i];
  }
  return kj_null_val();
}
static KVal kj_json_has(KVal v, KVal key) {
  if (v.tag == KV_MAP) return kj_map_has(v, key);
  return kval_i64(0);
}
static KVal kj_json_len(KVal v) {
  if (v.tag == KV_LIST) return kval_i64(klist_len(v.u.list_id));
  if (v.tag == KV_MAP) return kval_i64(kj_map_len(v));
  if (v.tag == KV_STR) return kval_i64((int64_t)strlen(v.u.s ? v.u.s : ""));
  return kval_i64(0);
}
static KVal kj_json_i64(KVal v) {
  if (v.tag == KV_I64) return v;
  if (v.tag == KV_F64) return kval_i64((int64_t)v.u.f);
  if (v.tag == KV_BOOL) return kval_i64(v.u.i ? 1 : 0);
  return kval_i64(0);
}
static KVal kj_json_f64(KVal v) {
  if (v.tag == KV_F64) return v;
  if (v.tag == KV_I64) return kval_f64((double)v.u.i);
  if (v.tag == KV_BOOL) return kval_f64(v.u.i ? 1.0 : 0.0);
  return kval_f64(0.0);
}
static KVal kj_json_str(KVal v) {
  if (v.tag == KV_STR) return v;
  k_die("json_str: expected str"); return kval_str("");
}
static int kj_json_eq(KVal a, KVal b) {
  if (kj_is_num(a) && kj_is_num(b)) return kval_as_f64(a) == kval_as_f64(b);
  if (a.tag != b.tag) return 0;
  if (a.tag == KV_I64) return a.u.i == b.u.i;
  if (a.tag == KV_F64) return a.u.f == b.u.f;
  if (a.tag == KV_BOOL) return (a.u.i != 0) == (b.u.i != 0);
  if (a.tag == KV_NULL) return 1;
  if (a.tag == KV_STR) return strcmp(a.u.s ? a.u.s : "", b.u.s ? b.u.s : "") == 0;
  if (a.tag == KV_LIST) {
    KListObj *A = klist_obj(a.u.list_id), *B = klist_obj(b.u.list_id);
    size_t i; if (A->len != B->len) return 0;
    for (i = 0; i < A->len; i++) if (!kj_json_eq(A->data[i], B->data[i])) return 0;
    return 1;
  }
  if (a.tag == KV_MAP) {
    KJsonMap *A = kj_map_obj_KVal(a), *B = kj_map_obj_KVal(b);
    size_t i, j; if (A->len != B->len) return 0;
    for (i = 0; i < A->len; i++) {
      int found = 0;
      for (j = 0; j < B->len; j++) {
        if (kj_key_eq(A->data[i].key, B->data[j].key)) {
          found = 1;
          if (!kj_json_eq(A->data[i].val, B->data[j].val)) return 0;
          break;
        }
      }
      if (!found) return 0;
    }
    return 1;
  }
  return 0;
}
static KVal kj_json_set_at(KVal list, KVal idx, KVal val) {
  if (list.tag == KV_LIST) klist_set_val(list.u.list_id, kval_as_i64(idx), val);
  return list;
}
static int64_t kj_val_len_ext(KVal v) {
  if (v.tag == KV_MAP) return kj_map_len(v);
  if (v.tag == KV_NULL || v.tag == KV_BOOL) return 0;
  return kval_len(v);
}
static int kj_val_eq_ext(KVal a, KVal b) {
  if (a.tag == KV_BOOL && b.tag == KV_BOOL) return (a.u.i != 0) == (b.u.i != 0);
  if (a.tag == KV_NULL && b.tag == KV_NULL) return 1;
  if (a.tag == KV_MAP && b.tag == KV_MAP) return kj_json_eq(a, b);
  return kval_eq(a, b);
}
static const char *kj_to_str_ext(KVal v) {
  if (v.tag == KV_BOOL) return v.u.i ? "true" : "false";
  if (v.tag == KV_NULL) return "null";
  if (v.tag == KV_MAP || v.tag == KV_LIST) return kj_json_encode_cstr(v);
  return NULL;
}
#endif
