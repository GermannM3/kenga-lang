/* Kenga Gate L2.0 front-end: module resolver + signature/type contract.
 *
 * Opt-in: a source file whose first non-comment token is `module` is an L2
 * module file. Files without that header keep the legacy dialect untouched.
 *
 * This file is included by bootstrap/kenga_lite.c. It is a self-contained C99
 * translation pass: resolve `import ... as` / `import { ... } from`, detect
 * cycles, enforce export visibility, check explicit function/let types and
 * emit one flattened source string for any existing backend (lite/more/wasm/
 * lower_c/lower_kv). Syntax:
 *   module name;
 *   import "./mod.kenga" as m;
 *   import { f, g as h } from "./mod.kenga";
 *   export fn f(a: i64) -> i64 { ... }
 *   m::f(1, 2); h(3, 4);
 */
#ifndef KENGA_L2_FRONTEND_INCLUDED
#define KENGA_L2_FRONTEND_INCLUDED

#include <stdarg.h>

typedef enum {
  L2_TY_UNKNOWN = 0,
  L2_TY_I64,
  L2_TY_F64,
  L2_TY_STR,
  L2_TY_LIST,
  L2_TY_MAP,
  L2_TY_DYN,
  L2_TY_VOID
} L2Type;

enum { L2_TOK_IDENT = 0, L2_TOK_NUM = 1, L2_TOK_STR = 2, L2_TOK_PUNCT = 3, L2_TOK_EOF = 4 };

typedef struct {
  int kind;
  int line;
  char *text;
} L2Tok;

typedef struct L2Module L2Module;

typedef struct {
  char *name;
  int exported;
  L2Type ret;
  char **pnames;
  L2Type *ptypes;
  int nparams;
  int body_l;
  int body_r;
  int line;
} L2Func;

typedef struct {
  char *spec;
  char *ns_alias;
  char *sel_name;
  char *sel_local;
  L2Module *target;
  L2Func *target_func;
  int line;
} L2Import;

struct L2Module {
  int id;
  char *name;
  char *path;
  char *src;
  L2Tok *toks;
  int ntoks;
  int cap;
  int state; /* 1 active, 2 done */
  int has_name;
  L2Func *funcs;
  int nfuncs;
  int cap_funcs;
  L2Import *imports;
  int nimports;
  int cap_imports;
  unsigned char *skip;
};

static L2Module **g_l2_mods = NULL;
static int g_l2_nmods = 0;
static int g_l2_capmods = 0;
static L2Module *g_l2_root = NULL;

static const char *l2_type_name(L2Type t) {
  if (t == L2_TY_I64) return "i64";
  if (t == L2_TY_F64) return "f64";
  if (t == L2_TY_STR) return "str";
  if (t == L2_TY_LIST) return "list";
  if (t == L2_TY_MAP) return "map";
  if (t == L2_TY_DYN) return "dyn";
  if (t == L2_TY_VOID) return "void";
  if (t == L2_TY_UNKNOWN) return "unknown";
  return "?";
}

static void l2_error_at(L2Module *m, int tok, const char *code, const char *fmt, ...) {
  char msg[1024];
  va_list ap;
  va_start(ap, fmt);
  vsnprintf(msg, sizeof(msg), fmt, ap);
  va_end(ap);
  fprintf(stderr, "kenga: compile error[%s]: ", code);
  if (m) fprintf(stderr, "module '%s'", m->has_name ? m->name : "?");
  else fprintf(stderr, "module '?'");
  if (m && tok >= 0 && tok < m->ntoks) fprintf(stderr, " line %d", m->toks[tok].line);
  fprintf(stderr, ": %s\n", msg);
  exit(1);
}

static void l2_error_import(L2Module *from, const char *code, int line, const char *fmt, ...) {
  char msg[1024];
  va_list ap;
  va_start(ap, fmt);
  vsnprintf(msg, sizeof(msg), fmt, ap);
  va_end(ap);
  fprintf(stderr, "kenga: compile error[%s]: module '%s' line %d: %s\n",
          code, (from && from->has_name) ? from->name : "?", line, msg);
  exit(1);
}

static char *l2_xstrdup(const char *s) {
  size_t n = s ? strlen(s) : 0;
  char *o = (char *)malloc(n + 1);
  if (!o) { fprintf(stderr, "kenga: out of memory\n"); exit(1); }
  if (n) memcpy(o, s, n);
  o[n] = 0;
  return o;
}

static char *l2_xstrndup(const char *s, size_t n) {
  char *o = (char *)malloc(n + 1);
  if (!o) { fprintf(stderr, "kenga: out of memory\n"); exit(1); }
  memcpy(o, s, n);
  o[n] = 0;
  return o;
}

static int l2_is_alpha(int c) {
  return (c >= 'A' && c <= 'Z') || (c >= 'a' && c <= 'z') || c == '_';
}
static int l2_is_digit(int c) { return c >= '0' && c <= '9'; }
static int l2_is_alnum(int c) { return l2_is_alpha(c) || l2_is_digit(c); }

static char *l2_clean_path(const char *path) {
  size_t n = strlen(path), o = 0;
  char *tmp = (char *)malloc(n + 2);
  char **segs = (char **)malloc((n / 2 + 4) * sizeof(char *));
  int nseg = 0;
  size_t i = 0;
  int prefix_len = 0;
  char prefix[8];
  if (!tmp || !segs) { fprintf(stderr, "kenga: out of memory\n"); exit(1); }
  prefix[0] = 0;
  if (n >= 3 && l2_is_alpha((unsigned char)path[0]) && path[1] == ':' &&
      (path[2] == '/' || path[2] == '\\')) {
    prefix[0] = path[0]; prefix[1] = ':'; prefix[2] = 0;
    prefix_len = 2; i = 2;
  } else if (n >= 1 && path[0] == '/') {
    prefix[0] = '/'; prefix[1] = 0; prefix_len = 1; i = 0;
  }
  while (i < n) {
    size_t start;
    while (i < n && (path[i] == '/' || path[i] == '\\')) i++;
    start = i;
    while (i < n && path[i] != '/' && path[i] != '\\') i++;
    if (i > start) {
      char *seg = l2_xstrndup(path + start, i - start);
      if (strcmp(seg, ".") == 0) { free(seg); }
      else if (strcmp(seg, "..") == 0) {
        free(seg);
        if (nseg > 0) { free(segs[--nseg]); }
      } else {
        if (nseg >= (int)(n / 2 + 3)) { fprintf(stderr, "kenga: path too long\n"); exit(1); }
        segs[nseg++] = seg;
      }
    }
  }
  if (prefix_len) {
    memcpy(tmp + o, prefix, (size_t)prefix_len);
    o += (size_t)prefix_len;
    if (prefix_len == 2) tmp[o++] = '/';
  }
  if (prefix_len == 1 && nseg == 0) { /* keep root '/' */ }
  else if (!prefix_len && nseg == 0) { tmp[o++] = '.'; }
  for (i = 0; i < (size_t)nseg; i++) {
    if (o > 0 && tmp[o - 1] != '/') tmp[o++] = '/';
    memcpy(tmp + o, segs[i], strlen(segs[i]));
    o += strlen(segs[i]);
    free(segs[i]);
  }
  tmp[o] = 0;
  free(segs);
  if (o == 0) { strcpy(tmp, "."); }
  return tmp;
}

static char *l2_dirname(const char *path) {
  char *p = l2_xstrdup(path);
  int i = (int)strlen(p) - 1;
  while (i >= 0) {
    if (p[i] == '/') {
      if (i == 0) { p[1] = 0; return p; }
      if (i == 2 && p[1] == ':') { p[3] = 0; return p; }
      p[i] = 0;
      return p;
    }
    i--;
  }
  free(p);
  return l2_xstrdup(".");
}

static int l2_path_is_absolute(const char *spec) {
  if (!spec || !spec[0]) return 0;
  if (spec[0] == '/' || spec[0] == '\\') return 1;
  if (l2_is_alpha((unsigned char)spec[0]) && spec[1] == ':') return 1;
  return 0;
}

static char *l2_join_path(const char *dir, const char *rel) {
  size_t nd = strlen(dir), nr = strlen(rel);
  char *comb = (char *)malloc(nd + nr + 2);
  char *out;
  if (!comb) { fprintf(stderr, "kenga: out of memory\n"); exit(1); }
  memcpy(comb, dir, nd);
  comb[nd] = '/';
  memcpy(comb + nd + 1, rel, nr + 1);
  out = l2_clean_path(comb);
  free(comb);
  return out;
}

static char *l2_read_whole(const char *path) {
  FILE *f = fopen(path, "rb");
  long sz;
  char *buf;
  if (!f) return NULL;
  if (fseek(f, 0, SEEK_END) != 0) { fclose(f); return NULL; }
  sz = ftell(f);
  if (sz < 0) { fclose(f); return NULL; }
  fseek(f, 0, SEEK_SET);
  buf = (char *)malloc((size_t)sz + 1);
  if (!buf) { fclose(f); fprintf(stderr, "kenga: out of memory\n"); exit(1); }
  if (sz > 0 && fread(buf, 1, (size_t)sz, f) != (size_t)sz) {
    free(buf); fclose(f); return NULL;
  }
  buf[sz] = 0;
  fclose(f);
  return buf;
}

static const char *l2_skip_ws_comments(const char *s) {
  for (;;) {
    while (*s && (*s == ' ' || *s == '\t' || *s == '\r' || *s == '\n' || *s == '\f' || *s == '\v')) s++;
    if (s[0] == '/' && s[1] == '/') {
      s += 2;
      while (*s && *s != '\n') s++;
      continue;
    }
    if (s[0] == '/' && s[1] == '*') {
      s += 2;
      while (*s && !(s[0] == '*' && s[1] == '/')) s++;
      if (*s) s += 2;
      continue;
    }
    break;
  }
  return s;
}

static int l2_is_module_source(const char *src) {
  const char *p = l2_skip_ws_comments(src);
  return strncmp(p, "module", 6) == 0 && !l2_is_alnum((unsigned char)p[6]);
}

static L2Tok *l2_add_tok(L2Module *m, int kind, int line, const char *txt, size_t len) {
  L2Tok *t;
  if (m->ntoks >= m->cap) {
    int nc = m->cap ? m->cap * 2 : 256;
    m->toks = (L2Tok *)realloc(m->toks, (size_t)nc * sizeof(L2Tok));
    if (!m->toks) { fprintf(stderr, "kenga: out of memory\n"); exit(1); }
    m->cap = nc;
  }
  t = &m->toks[m->ntoks++];
  t->kind = kind;
  t->line = line;
  t->text = l2_xstrndup(txt, len);
  return t;
}

static void l2_tokenize(L2Module *m) {
  const char *s = m->src;
  size_t i = 0, n = strlen(s);
  int line = 1;
  while (i < n) {
    char c = s[i];
    if (c == ' ' || c == '\t' || c == '\r' || c == '\f' || c == '\v') { i++; continue; }
    if (c == '\n') { line++; i++; continue; }
    if (c == '/' && i + 1 < n && s[i + 1] == '/') {
      i += 2;
      while (i < n && s[i] != '\n') i++;
      continue;
    }
    if (c == '/' && i + 1 < n && s[i + 1] == '*') {
      i += 2;
      while (i + 1 < n && !(s[i] == '*' && s[i + 1] == '/')) {
        if (s[i] == '\n') line++;
        i++;
      }
      if (i + 1 < n) i += 2;
      continue;
    }
    if (l2_is_alpha((unsigned char)c)) {
      size_t st = i;
      while (i < n && l2_is_alnum((unsigned char)s[i])) i++;
      l2_add_tok(m, L2_TOK_IDENT, line, s + st, i - st);
      continue;
    }
    if (l2_is_digit((unsigned char)c)) {
      size_t st = i;
      int is_float = 0;
      if (c == '0' && i + 1 < n && (s[i + 1] == 'x' || s[i + 1] == 'X' || s[i + 1] == 'b' || s[i + 1] == 'B')) {
        i += 2;
        while (i < n && l2_is_alnum((unsigned char)s[i])) i++;
        l2_add_tok(m, L2_TOK_NUM, line, s + st, i - st);
        continue;
      }
      while (i < n && l2_is_digit((unsigned char)s[i])) i++;
      if (i < n && s[i] == '.' && !(i + 1 < n && s[i + 1] == '.')) {
        is_float = 1; i++;
        while (i < n && l2_is_digit((unsigned char)s[i])) i++;
      }
      if (i < n && (s[i] == 'e' || s[i] == 'E')) {
        is_float = 1; i++;
        if (i < n && (s[i] == '+' || s[i] == '-')) i++;
        while (i < n && l2_is_digit((unsigned char)s[i])) i++;
      }
      (void)is_float;
      l2_add_tok(m, L2_TOK_NUM, line, s + st, i - st);
      continue;
    }
    if (c == '"') {
      size_t st = i;
      i++;
      while (i < n) {
        if (s[i] == '\\') { i += 2; continue; }
        if (s[i] == '\n') line++;
        if (s[i] == '"') { i++; break; }
        i++;
      }
      if (i > n) i = n;
      l2_add_tok(m, L2_TOK_STR, line, s + st, i - st);
      continue;
    }
    {
      static const char *multi[] = {
        "::", "->", "=>", "==", "!=", "<=", ">=", "&&", "||", "<<", ">>",
        "+=", "-=", "*=", "/=", "%=", "..", NULL
      };
      int hit = 0, k;
      for (k = 0; multi[k]; k++) {
        size_t ml = strlen(multi[k]);
        if (i + ml <= n && strncmp(s + i, multi[k], ml) == 0) {
          l2_add_tok(m, L2_TOK_PUNCT, line, s + i, ml);
          i += ml;
          hit = 1;
          break;
        }
      }
      if (hit) continue;
      l2_add_tok(m, L2_TOK_PUNCT, line, s + i, 1);
      if (c == '\n') line++;
      i++;
    }
  }
  l2_add_tok(m, L2_TOK_EOF, line, "", 0);
}

static L2Module *l2_find_module(const char *path) {
  int i;
  for (i = 0; i < g_l2_nmods; i++) {
    if (strcmp(g_l2_mods[i]->path, path) == 0) return g_l2_mods[i];
  }
  return NULL;
}

static L2Module *l2_new_module(const char *path, int id) {
  L2Module *m = (L2Module *)calloc(1, sizeof(L2Module));
  if (!m) { fprintf(stderr, "kenga: out of memory\n"); exit(1); }
  m->id = id;
  m->path = l2_xstrdup(path);
  m->state = 1;
  if (g_l2_nmods >= g_l2_capmods) {
    int nc = g_l2_capmods ? g_l2_capmods * 2 : 8;
    g_l2_mods = (L2Module **)realloc(g_l2_mods, (size_t)nc * sizeof(L2Module *));
    if (!g_l2_mods) { fprintf(stderr, "kenga: out of memory\n"); exit(1); }
    g_l2_capmods = nc;
  }
  g_l2_mods[g_l2_nmods++] = m;
  return m;
}

static int l2_tok_is(L2Module *m, int pos, const char *text) {
  if (!m || pos < 0 || pos >= m->ntoks) return 0;
  return strcmp(m->toks[pos].text, text) == 0;
}

static L2Type l2_type_from_name(L2Module *m, int tokpos, const char *name) {
  if (strcmp(name, "i64") == 0) return L2_TY_I64;
  if (strcmp(name, "f64") == 0) return L2_TY_F64;
  if (strcmp(name, "str") == 0) return L2_TY_STR;
  if (strcmp(name, "list") == 0) return L2_TY_LIST;
  if (strcmp(name, "map") == 0) return L2_TY_MAP;
  if (strcmp(name, "dyn") == 0) return L2_TY_DYN;
  l2_error_at(m, tokpos, "L2-TYPE-TYPE", "unknown type '%s'", name);
  return L2_TY_UNKNOWN;
}

static void l2_expect_tok(L2Module *m, int *pos, const char *want, const char *code) {
  if (!l2_tok_is(m, *pos, want)) {
    l2_error_at(m, *pos, code, "expected '%s', got '%s'", want,
                (*pos < m->ntoks) ? m->toks[*pos].text : "end of file");
  }
  (*pos)++;
}

static char *l2_expect_ident(L2Module *m, int *pos, const char *code, const char *what) {
  char *name;
  if (*pos >= m->ntoks || m->toks[*pos].kind != L2_TOK_IDENT) {
    l2_error_at(m, *pos, code, "expected %s", what);
  }
  name = l2_xstrdup(m->toks[*pos].text);
  (*pos)++;
  return name;
}

static char *l2_expect_str(L2Module *m, int *pos, const char *code) {
  char *raw = m->toks[*pos].text;
  char *out;
  size_t n, i, j = 0;
  if (*pos >= m->ntoks || m->toks[*pos].kind != L2_TOK_STR) {
    l2_error_at(m, *pos, code, "expected string");
  }
  n = strlen(raw);
  out = (char *)malloc(n + 1);
  if (!out) { fprintf(stderr, "kenga: out of memory\n"); exit(1); }
  for (i = 1; i + 1 < n; i++) {
    if (raw[i] == '\\' && i + 1 < n - 1) {
      char e = raw[++i];
      if (e == 'n') out[j++] = '\n';
      else if (e == 't') out[j++] = '\t';
      else if (e == 'r') out[j++] = '\r';
      else out[j++] = e;
    } else out[j++] = raw[i];
  }
  out[j] = 0;
  (*pos)++;
  return out;
}

static L2Func *l2_find_func(L2Module *m, const char *name) {
  int i;
  for (i = 0; i < m->nfuncs; i++) if (strcmp(m->funcs[i].name, name) == 0) return &m->funcs[i];
  return NULL;
}

static L2Import *l2_add_import(L2Module *m, L2Import imp) {
  if (m->nimports >= m->cap_imports) {
    int nc = m->cap_imports ? m->cap_imports * 2 : 8;
    m->imports = (L2Import *)realloc(m->imports, (size_t)nc * sizeof(L2Import));
    if (!m->imports) { fprintf(stderr, "kenga: out of memory\n"); exit(1); }
    m->cap_imports = nc;
  }
  m->imports[m->nimports] = imp;
  return &m->imports[m->nimports++];
}

/* Hard resolver depth limit (active module chain including root), so a very
 * deep import chain fails with a controlled canonical error instead of a C
 * stack overflow. */
static int g_l2_depth = 0;
#define L2_MAX_IMPORT_DEPTH 256
static L2Module *l2_load_module(const char *raw_path, L2Module *from, int line, const char *spec);

static void l2_parse_import(L2Module *m, int *pos, int start) {
  int line = m->toks[start].line;
  char *spec = NULL;
  char *alias = NULL;
  int i;
  (*pos)++; /* import */
  if (*pos < m->ntoks && m->toks[*pos].kind == L2_TOK_STR) {
    spec = l2_expect_str(m, pos, "L2-MOD-SYNTAX");
    if (l2_tok_is(m, *pos, "as")) {
      (*pos)++;
      alias = l2_expect_ident(m, pos, "L2-MOD-SYNTAX", "module alias");
      l2_expect_tok(m, pos, ";", "L2-MOD-SYNTAX");
    } else {
      l2_error_at(m, start, "L2-MOD-SYNTAX",
                  "legacy import is not allowed in module files; use 'import \"path\" as alias' or 'import { name } from \"path\"'");
    }
  } else if (l2_tok_is(m, *pos, "{")) {
    char **names = NULL;
    char **locals = NULL;
    int nnames = 0, cap = 0;
    (*pos)++;
    if (!l2_tok_is(m, *pos, "}")) {
      for (;;) {
        char *nm = l2_expect_ident(m, pos, "L2-MOD-SYNTAX", "imported name");
        char *loc = l2_xstrdup(nm);
        if (l2_tok_is(m, *pos, "as")) {
          (*pos)++;
          free(loc);
          loc = l2_expect_ident(m, pos, "L2-MOD-SYNTAX", "alias name");
        }
        if (nnames >= cap) {
          int nc = cap ? cap * 2 : 4;
          names = (char **)realloc(names, (size_t)nc * sizeof(char *));
          locals = (char **)realloc(locals, (size_t)nc * sizeof(char *));
          cap = nc;
        }
        names[nnames] = nm;
        locals[nnames] = loc;
        nnames++;
        if (l2_tok_is(m, *pos, ",")) { (*pos)++; continue; }
        break;
      }
    }
    l2_expect_tok(m, pos, "}", "L2-MOD-SYNTAX");
    if (!l2_tok_is(m, *pos, "from")) l2_error_at(m, *pos, "L2-MOD-SYNTAX", "expected 'from'");
    (*pos)++;
    spec = l2_expect_str(m, pos, "L2-MOD-SYNTAX");
    l2_expect_tok(m, pos, ";", "L2-MOD-SYNTAX");
    {
      L2Module *target;
      char *dir, *key;
      if (l2_path_is_absolute(spec)) {
        l2_error_import(m, "L2-MOD-PATH", line, "module path must be relative: %s", spec);
      }
      dir = l2_dirname(m->path);
      key = l2_join_path(dir, spec);
      free(dir);
      target = l2_find_module(key);
      if (target && target->state == 1) {
        l2_error_import(m, "L2-MOD-CYCLE", line,
                        "circular import involving module '%s' (%s)", target->name, spec);
      }
      if (!target) {
        FILE *tf;
        if (g_l2_depth >= L2_MAX_IMPORT_DEPTH) {
          l2_error_import(m, "L2-MOD-DEPTH", line, "import nesting exceeds limit %d at '%s'", L2_MAX_IMPORT_DEPTH, spec);
        }
        tf = fopen(key, "rb");
        if (!tf) l2_error_import(m, "L2-MOD-MISSING", line, "imported module not found: %s", spec);
        fclose(tf);
        target = l2_load_module(key, m, line, spec);
      }
      free(key);
      for (i = 0; i < nnames; i++) {
        L2Import imp;
        memset(&imp, 0, sizeof(imp));
        imp.spec = l2_xstrdup(spec);
        imp.sel_name = names[i];
        imp.sel_local = locals[i];
        imp.target = target;
        imp.line = line;
        l2_add_import(m, imp);
      }
      free(names);
      free(locals);
      free(spec);
    }
    for (i = start; i < *pos; i++) m->skip[i] = 1;
    return;
  } else {
    l2_error_at(m, *pos, "L2-MOD-SYNTAX", "expected module path or '{' after import");
  }
  {
    L2Module *target;
    char *dir, *key;
    if (l2_path_is_absolute(spec)) {
      l2_error_import(m, "L2-MOD-PATH", line, "module path must be relative: %s", spec);
    }
    dir = l2_dirname(m->path);
    key = l2_join_path(dir, spec);
    free(dir);
    target = l2_find_module(key);
    if (target && target->state == 1) {
      l2_error_import(m, "L2-MOD-CYCLE", line,
                      "circular import involving module '%s' (%s)", target->name, spec);
    }
    if (!target) {
      FILE *tf;
      if (g_l2_depth >= L2_MAX_IMPORT_DEPTH) {
        l2_error_import(m, "L2-MOD-DEPTH", line, "import nesting exceeds limit %d at '%s'", L2_MAX_IMPORT_DEPTH, spec);
      }
      tf = fopen(key, "rb");
      if (!tf) l2_error_import(m, "L2-MOD-MISSING", line, "imported module not found: %s", spec);
      fclose(tf);
      target = l2_load_module(key, m, line, spec);
    }
    free(key);
    {
      L2Import imp;
      memset(&imp, 0, sizeof(imp));
      imp.spec = spec;
      imp.ns_alias = alias;
      imp.target = target;
      imp.line = line;
      l2_add_import(m, imp);
    }
  }
  for (i = start; i < *pos; i++) m->skip[i] = 1;
}

static void l2_parse_function(L2Module *m, int *pos, int exported, int start) {
  L2Func fn;
  char **pnames = NULL;
  L2Type *ptypes = NULL;
  int nparams = 0, cap = 0, i;
  int body_l, body_r, depth;
  memset(&fn, 0, sizeof(fn));
  fn.exported = exported;
  fn.line = m->toks[start].line;
  (*pos)++; /* fn */
  fn.name = l2_expect_ident(m, pos, "L2-MOD-SYNTAX", "function name");
  if (l2_find_func(m, fn.name)) {
    l2_error_at(m, start, "L2-MOD-DUP", "duplicate function '%s'", fn.name);
  }
  l2_expect_tok(m, pos, "(", "L2-MOD-SYNTAX");
  if (!l2_tok_is(m, *pos, ")")) {
    for (;;) {
      char *pn = l2_expect_ident(m, pos, "L2-TYPE-SIG", "parameter name");
      L2Type pt;
      if (!l2_tok_is(m, *pos, ":")) {
        l2_error_at(m, *pos, "L2-TYPE-SIG",
                    "parameter '%s' of '%s' requires an explicit type", pn, fn.name);
      }
      (*pos)++;
      if (*pos >= m->ntoks || m->toks[*pos].kind != L2_TOK_IDENT) {
        l2_error_at(m, *pos, "L2-TYPE-SIG", "expected type for parameter '%s'", pn);
      }
      pt = l2_type_from_name(m, *pos, m->toks[*pos].text);
      (*pos)++;
      for (i = 0; i < nparams; i++) {
        if (strcmp(pnames[i], pn) == 0) {
          l2_error_at(m, start, "L2-MOD-DUP", "duplicate parameter '%s' in function '%s'", pn, fn.name);
        }
      }
      if (nparams >= cap) {
        int nc = cap ? cap * 2 : 4;
        pnames = (char **)realloc(pnames, (size_t)nc * sizeof(char *));
        ptypes = (L2Type *)realloc(ptypes, (size_t)nc * sizeof(L2Type));
        cap = nc;
      }
      pnames[nparams] = pn;
      ptypes[nparams] = pt;
      nparams++;
      if (l2_tok_is(m, *pos, ",")) { (*pos)++; continue; }
      break;
    }
  }
  l2_expect_tok(m, pos, ")", "L2-MOD-SYNTAX");
  if (!l2_tok_is(m, *pos, "->")) {
    l2_error_at(m, *pos, "L2-TYPE-SIG", "function '%s' requires an explicit return type", fn.name);
  }
  (*pos)++;
  if (*pos >= m->ntoks || m->toks[*pos].kind != L2_TOK_IDENT) {
    l2_error_at(m, *pos, "L2-TYPE-SIG", "expected return type for function '%s'", fn.name);
  }
  fn.ret = l2_type_from_name(m, *pos, m->toks[*pos].text);
  (*pos)++;
  if (!l2_tok_is(m, *pos, "{")) {
    l2_error_at(m, *pos, "L2-MOD-SYNTAX", "expected '{' for function '%s'", fn.name);
  }
  body_l = *pos;
  depth = 0;
  body_r = -1;
  while (*pos < m->ntoks) {
    if (l2_tok_is(m, *pos, "{")) depth++;
    else if (l2_tok_is(m, *pos, "}")) {
      depth--;
      if (depth == 0) { body_r = *pos; (*pos)++; break; }
    }
    (*pos)++;
  }
  if (body_r < 0) l2_error_at(m, body_l, "L2-MOD-SYNTAX", "unterminated body for function '%s'", fn.name);
  fn.pnames = pnames;
  fn.ptypes = ptypes;
  fn.nparams = nparams;
  fn.body_l = body_l;
  fn.body_r = body_r;
  if (m->nfuncs >= m->cap_funcs) {
    int nc = m->cap_funcs ? m->cap_funcs * 2 : 8;
    m->funcs = (L2Func *)realloc(m->funcs, (size_t)nc * sizeof(L2Func));
    if (!m->funcs) { fprintf(stderr, "kenga: out of memory\n"); exit(1); }
    m->cap_funcs = nc;
  }
  m->funcs[m->nfuncs++] = fn;
}

static L2Module *l2_load_module(const char *raw_path, L2Module *from, int line, const char *spec) {
  char *path = l2_clean_path(raw_path);
  L2Module *m = l2_find_module(path);
  int pos;
  if (m) {
    free(path);
    if (m->state == 1) l2_error_import(m, "L2-MOD-CYCLE", 0, "circular import involving module '%s'", m->name);
    return m;
  }
  m = l2_new_module(path, g_l2_nmods);
  g_l2_depth++;
  m->src = l2_read_whole(path);
  if (!m->src) {
    if (from) l2_error_import(from, "L2-MOD-MISSING", line, "imported module not found: %s", spec);
    free(path);
    l2_error_import(NULL, "L2-MOD-MISSING", 0, "cannot load module file");
  }
  if (!l2_is_module_source(m->src)) {
    l2_error_at(m, -1, "L2-MOD-HEADER", "module file lacks a 'module <name>;' header");
  }
  l2_tokenize(m);
  m->skip = (unsigned char *)calloc((size_t)m->ntoks + 1, 1);
  if (!m->skip) { fprintf(stderr, "kenga: out of memory\n"); exit(1); }
  pos = 0;
  if (!l2_tok_is(m, pos, "module")) l2_error_at(m, pos, "L2-MOD-HEADER", "expected 'module'");
  pos++;
  m->name = l2_expect_ident(m, &pos, "L2-MOD-HEADER", "module name");
  m->has_name = 1;
  l2_expect_tok(m, &pos, ";", "L2-MOD-HEADER");
  while (pos < m->ntoks && m->toks[pos].kind != L2_TOK_EOF) {
    int start = pos;
    if (l2_tok_is(m, pos, "import")) {
      l2_parse_import(m, &pos, start);
      continue;
    }
    if (l2_tok_is(m, pos, "export")) {
      m->skip[pos] = 1;
      pos++;
      if (!l2_tok_is(m, pos, "fn")) {
        l2_error_at(m, pos, "L2-MOD-SYNTAX", "only 'export fn' is supported in L2.0");
      }
      l2_parse_function(m, &pos, 1, start);
      continue;
    }
    if (l2_tok_is(m, pos, "fn")) {
      l2_parse_function(m, &pos, 0, start);
      continue;
    }
    l2_error_at(m, pos, "L2-MOD-SYNTAX",
                "unsupported top-level token '%s' in L2.0 module", m->toks[pos].text);
  }
  /* Mark the module header tokens explicitly (module <name> ;). */
  for (pos = 0; pos < 3 && pos < m->ntoks; pos++) m->skip[pos] = 1;
  m->state = 2;
  g_l2_depth--;
  free(path);
  return m;
}

/* ---------- type checking ---------- */

typedef struct {
  char *name;
  L2Type type;
} L2Var;

typedef struct {
  L2Module *m;
  L2Func *fn;
  int pos;
  int end;
  L2Var *vars;
  int nvars;
  int cap;
  int saw_return;
  L2Type last_expr;
  int has_last_expr;
} L2P;

static int l2_compat(L2Type got, L2Type want) {
  if (got == want) return 1;
  if (got == L2_TY_UNKNOWN || want == L2_TY_UNKNOWN) return 1;
  if (want == L2_TY_DYN) return 1;
  return 0;
}

static void l2_p_fail(L2P *p, const char *code, const char *fmt, ...) {
  char msg[1024];
  va_list ap;
  va_start(ap, fmt);
  vsnprintf(msg, sizeof(msg), fmt, ap);
  va_end(ap);
  l2_error_at(p->m, p->pos < p->m->ntoks ? p->pos : -1, code, "%s", msg);
}

static int l2_p_is(L2P *p, const char *text) {
  return p->pos < p->end && l2_tok_is(p->m, p->pos, text);
}

static void l2_p_expect(L2P *p, const char *text, const char *code) {
  if (!l2_p_is(p, text)) {
    l2_p_fail(p, code, "expected '%s', got '%s'", text,
              (p->pos < p->end) ? p->m->toks[p->pos].text : "end of block");
  }
  p->pos++;
}

static void l2_var_add(L2P *p, const char *name, L2Type ty) {
  if (p->nvars >= p->cap) {
    int nc = p->cap ? p->cap * 2 : 16;
    p->vars = (L2Var *)realloc(p->vars, (size_t)nc * sizeof(L2Var));
    if (!p->vars) { fprintf(stderr, "kenga: out of memory\n"); exit(1); }
    p->cap = nc;
  }
  p->vars[p->nvars].name = l2_xstrdup(name);
  p->vars[p->nvars].type = ty;
  p->nvars++;
}

static L2Var *l2_var_find(L2P *p, const char *name) {
  int i;
  for (i = p->nvars - 1; i >= 0; i--) {
    if (strcmp(p->vars[i].name, name) == 0) return &p->vars[i];
  }
  return NULL;
}

static L2Import *l2_import_alias(L2Module *m, const char *alias) {
  int i;
  for (i = 0; i < m->nimports; i++) {
    if (m->imports[i].ns_alias && strcmp(m->imports[i].ns_alias, alias) == 0) return &m->imports[i];
  }
  return NULL;
}

static L2Import *l2_import_local(L2Module *m, const char *local) {
  int i;
  for (i = 0; i < m->nimports; i++) {
    if (m->imports[i].sel_local && strcmp(m->imports[i].sel_local, local) == 0) return &m->imports[i];
  }
  return NULL;
}

static L2Type l2_expr(L2P *p);

typedef struct {
  L2Type types[32];
  int n;
} L2Args;

static void l2_parse_args(L2P *p, L2Args *out) {
  out->n = 0;
  l2_p_expect(p, "(", "L2-MOD-SYNTAX");
  if (!l2_p_is(p, ")")) {
    for (;;) {
      if (out->n >= 32) l2_p_fail(p, "L2-TYPE-ARITY", "too many call arguments");
      out->types[out->n++] = l2_expr(p);
      if (l2_p_is(p, ",")) { p->pos++; continue; }
      break;
    }
  }
  l2_p_expect(p, ")", "L2-MOD-SYNTAX");
}

static void l2_check_user_call(L2P *p, L2Func *f, const char *label, L2Args *args) {
  int i;
  if (args->n != f->nparams) {
    l2_p_fail(p, "L2-TYPE-ARITY", "function '%s' expects %d argument(s), got %d",
              label, f->nparams, args->n);
  }
  for (i = 0; i < args->n; i++) {
    if (!l2_compat(args->types[i], f->ptypes[i])) {
      l2_p_fail(p, "L2-TYPE-ARG", "argument %d of '%s' expects %s, got %s",
                i + 1, label, l2_type_name(f->ptypes[i]), l2_type_name(args->types[i]));
    }
  }
}

static int l2_is_num(L2Type t) {
  return t == L2_TY_I64 || t == L2_TY_F64 || t == L2_TY_UNKNOWN || t == L2_TY_DYN;
}

static L2Type l2_check_builtin(L2P *p, const char *name, L2Args *a) {
  int i;
  if (strcmp(name, "println") == 0 || strcmp(name, "print") == 0) {
    if (a->n != 1) l2_p_fail(p, "L2-TYPE-ARITY", "function '%s' expects 1 argument(s), got %d", name, a->n);
    return L2_TY_I64;
  }
  if (strcmp(name, "assert") == 0) {
    if (a->n != 1) l2_p_fail(p, "L2-TYPE-ARITY", "function 'assert' expects 1 argument(s), got %d", a->n);
    if (!(a->types[0] == L2_TY_I64 || a->types[0] == L2_TY_DYN || a->types[0] == L2_TY_UNKNOWN)) {
      l2_p_fail(p, "L2-TYPE-ARG", "argument 1 of 'assert' expects i64, got %s", l2_type_name(a->types[0]));
    }
    return L2_TY_I64;
  }
  if (strcmp(name, "len") == 0) {
    if (a->n != 1) l2_p_fail(p, "L2-TYPE-ARITY", "function 'len' expects 1 argument(s), got %d", a->n);
    if (!(a->types[0] == L2_TY_STR || a->types[0] == L2_TY_LIST || a->types[0] == L2_TY_MAP ||
          a->types[0] == L2_TY_DYN || a->types[0] == L2_TY_UNKNOWN)) {
      l2_p_fail(p, "L2-TYPE-ARG", "argument 1 of 'len' expects str/list/map, got %s", l2_type_name(a->types[0]));
    }
    return L2_TY_I64;
  }
  if (strcmp(name, "push") == 0) {
    if (a->n != 2) l2_p_fail(p, "L2-TYPE-ARITY", "function 'push' expects 2 argument(s), got %d", a->n);
    if (!(a->types[0] == L2_TY_LIST || a->types[0] == L2_TY_UNKNOWN)) {
      l2_p_fail(p, "L2-TYPE-ARG", "argument 1 of 'push' expects list, got %s", l2_type_name(a->types[0]));
    }
    return L2_TY_LIST;
  }
  if (strcmp(name, "slice") == 0) {
    if (a->n != 3) l2_p_fail(p, "L2-TYPE-ARITY", "function 'slice' expects 3 argument(s), got %d", a->n);
    if (!(a->types[0] == L2_TY_STR || a->types[0] == L2_TY_LIST || a->types[0] == L2_TY_UNKNOWN)) {
      l2_p_fail(p, "L2-TYPE-ARG", "argument 1 of 'slice' expects str/list, got %s", l2_type_name(a->types[0]));
    }
    if (!l2_compat(a->types[1], L2_TY_I64) || !l2_compat(a->types[2], L2_TY_I64)) {
      l2_p_fail(p, "L2-TYPE-ARG", "slice bounds must be i64");
    }
    return a->types[0];
  }
  if (strcmp(name, "index_of") == 0 || strcmp(name, "starts_with") == 0) {
    if (a->n != 2) l2_p_fail(p, "L2-TYPE-ARITY", "function '%s' expects 2 argument(s), got %d", name, a->n);
    for (i = 0; i < 2; i++) if (!l2_compat(a->types[i], L2_TY_STR)) {
      l2_p_fail(p, "L2-TYPE-ARG", "argument %d of '%s' expects str, got %s", i + 1, name, l2_type_name(a->types[i]));
    }
    return L2_TY_I64;
  }
  if (strcmp(name, "split") == 0) {
    if (a->n != 2) l2_p_fail(p, "L2-TYPE-ARITY", "function 'split' expects 2 argument(s), got %d", a->n);
    for (i = 0; i < 2; i++) if (!l2_compat(a->types[i], L2_TY_STR)) {
      l2_p_fail(p, "L2-TYPE-ARG", "argument %d of 'split' expects str, got %s", i + 1, l2_type_name(a->types[i]));
    }
    return L2_TY_LIST;
  }
  if (strcmp(name, "ord") == 0) {
    if (a->n != 1) l2_p_fail(p, "L2-TYPE-ARITY", "function 'ord' expects 1 argument(s), got %d", a->n);
    if (!l2_compat(a->types[0], L2_TY_STR)) l2_p_fail(p, "L2-TYPE-ARG", "argument 1 of 'ord' expects str, got %s", l2_type_name(a->types[0]));
    return L2_TY_I64;
  }
  if (strcmp(name, "to_str") == 0) {
    if (a->n != 1) l2_p_fail(p, "L2-TYPE-ARITY", "function 'to_str' expects 1 argument(s), got %d", a->n);
    return L2_TY_STR;
  }
  if (strcmp(name, "typeof") == 0) {
    if (a->n != 1) l2_p_fail(p, "L2-TYPE-ARITY", "function 'typeof' expects 1 argument(s), got %d", a->n);
    return L2_TY_STR;
  }
  if (strcmp(name, "round") == 0) {
    if (a->n != 1) l2_p_fail(p, "L2-TYPE-ARITY", "function 'round' expects 1 argument(s), got %d", a->n);
    if (!(a->types[0] == L2_TY_F64 || a->types[0] == L2_TY_I64 || a->types[0] == L2_TY_UNKNOWN || a->types[0] == L2_TY_DYN)) {
      l2_p_fail(p, "L2-TYPE-ARG", "argument 1 of 'round' expects f64, got %s", l2_type_name(a->types[0]));
    }
    return L2_TY_I64;
  }
  if (strcmp(name, "map_new") == 0) {
    if (a->n != 0) l2_p_fail(p, "L2-TYPE-ARITY", "function 'map_new' expects 0 argument(s), got %d", a->n);
    return L2_TY_MAP;
  }
  if (strcmp(name, "map_set") == 0) {
    if (a->n != 3) l2_p_fail(p, "L2-TYPE-ARITY", "function 'map_set' expects 3 argument(s), got %d", a->n);
    if (!(a->types[0] == L2_TY_MAP || a->types[0] == L2_TY_UNKNOWN || a->types[0] == L2_TY_DYN)) {
      l2_p_fail(p, "L2-TYPE-ARG", "argument 1 of 'map_set' expects map, got %s", l2_type_name(a->types[0]));
    }
    return L2_TY_MAP;
  }
  if (strcmp(name, "map_get") == 0) {
    if (a->n != 2) l2_p_fail(p, "L2-TYPE-ARITY", "function 'map_get' expects 2 argument(s), got %d", a->n);
    if (!(a->types[0] == L2_TY_MAP || a->types[0] == L2_TY_UNKNOWN || a->types[0] == L2_TY_DYN)) {
      l2_p_fail(p, "L2-TYPE-ARG", "argument 1 of 'map_get' expects map, got %s", l2_type_name(a->types[0]));
    }
    return L2_TY_UNKNOWN;
  }
  if (strcmp(name, "map_has") == 0) {
    if (a->n != 2) l2_p_fail(p, "L2-TYPE-ARITY", "function 'map_has' expects 2 argument(s), got %d", a->n);
    if (!(a->types[0] == L2_TY_MAP || a->types[0] == L2_TY_UNKNOWN || a->types[0] == L2_TY_DYN)) {
      l2_p_fail(p, "L2-TYPE-ARG", "argument 1 of 'map_has' expects map, got %s", l2_type_name(a->types[0]));
    }
    return L2_TY_I64;
  }
  if (strcmp(name, "json_parse") == 0) {
    if (a->n != 1) l2_p_fail(p, "L2-TYPE-ARITY", "function 'json_parse' expects 1 argument(s), got %d", a->n);
    if (!l2_compat(a->types[0], L2_TY_STR)) l2_p_fail(p, "L2-TYPE-ARG", "argument 1 of 'json_parse' expects str, got %s", l2_type_name(a->types[0]));
    return L2_TY_DYN;
  }
  if (strcmp(name, "json_encode") == 0) {
    if (a->n != 1) l2_p_fail(p, "L2-TYPE-ARITY", "function 'json_encode' expects 1 argument(s), got %d", a->n);
    return L2_TY_STR;
  }
  if (strcmp(name, "json_field") == 0) {
    if (a->n != 2) l2_p_fail(p, "L2-TYPE-ARITY", "function 'json_field' expects 2 argument(s), got %d", a->n);
    if (!l2_compat(a->types[1], L2_TY_STR)) l2_p_fail(p, "L2-TYPE-ARG", "argument 2 of 'json_field' expects str, got %s", l2_type_name(a->types[1]));
    return L2_TY_DYN;
  }
  if (strcmp(name, "json_at") == 0) {
    if (a->n != 2) l2_p_fail(p, "L2-TYPE-ARITY", "function 'json_at' expects 2 argument(s), got %d", a->n);
    if (!l2_compat(a->types[1], L2_TY_I64)) l2_p_fail(p, "L2-TYPE-ARG", "argument 2 of 'json_at' expects i64, got %s", l2_type_name(a->types[1]));
    return L2_TY_DYN;
  }
  if (strcmp(name, "json_has") == 0) {
    if (a->n != 2) l2_p_fail(p, "L2-TYPE-ARITY", "function 'json_has' expects 2 argument(s), got %d", a->n);
    return L2_TY_I64;
  }
  if (strcmp(name, "json_len") == 0) {
    if (a->n != 1) l2_p_fail(p, "L2-TYPE-ARITY", "function 'json_len' expects 1 argument(s), got %d", a->n);
    return L2_TY_I64;
  }
  if (strcmp(name, "json_i64") == 0) {
    if (a->n != 1) l2_p_fail(p, "L2-TYPE-ARITY", "function 'json_i64' expects 1 argument(s), got %d", a->n);
    return L2_TY_I64;
  }
  if (strcmp(name, "json_f64") == 0) {
    if (a->n != 1) l2_p_fail(p, "L2-TYPE-ARITY", "function 'json_f64' expects 1 argument(s), got %d", a->n);
    return L2_TY_F64;
  }
  if (strcmp(name, "json_str") == 0) {
    if (a->n != 1) l2_p_fail(p, "L2-TYPE-ARITY", "function 'json_str' expects 1 argument(s), got %d", a->n);
    return L2_TY_STR;
  }
  if (strcmp(name, "json_eq") == 0) {
    if (a->n != 2) l2_p_fail(p, "L2-TYPE-ARITY", "function 'json_eq' expects 2 argument(s), got %d", a->n);
    return L2_TY_I64;
  }
  if (strcmp(name, "json_set_at") == 0) {
    if (a->n != 3) l2_p_fail(p, "L2-TYPE-ARITY", "function 'json_set_at' expects 3 argument(s), got %d", a->n);
    return L2_TY_DYN;
  }
  if (strcmp(name, "read_file") == 0 || strcmp(name, "getenv") == 0) {
    if (a->n != 1) l2_p_fail(p, "L2-TYPE-ARITY", "function '%s' expects 1 argument(s), got %d", name, a->n);
    return L2_TY_STR;
  }
  if (strcmp(name, "write_file") == 0 || strcmp(name, "append_file") == 0) {
    if (a->n != 2) l2_p_fail(p, "L2-TYPE-ARITY", "function '%s' expects 2 argument(s), got %d", name, a->n);
    if (!l2_compat(a->types[0], L2_TY_STR) || !l2_compat(a->types[1], L2_TY_STR)) {
      l2_p_fail(p, "L2-TYPE-ARG", "arguments of '%s' must be str", name);
    }
    return L2_TY_I64;
  }
  if (strcmp(name, "http_request") == 0) {
    if (a->n != 4) l2_p_fail(p, "L2-TYPE-ARITY", "function 'http_request' expects 4 argument(s), got %d", a->n);
    if (!l2_compat(a->types[0], L2_TY_STR) || !l2_compat(a->types[1], L2_TY_STR) ||
        !l2_compat(a->types[2], L2_TY_STR) || !l2_compat(a->types[3], L2_TY_STR)) {
      l2_p_fail(p, "L2-TYPE-ARG", "arguments of 'http_request' must be str");
    }
    return L2_TY_STR;
  }
  if (strcmp(name, "read_line") == 0) {
    if (a->n != 0) l2_p_fail(p, "L2-TYPE-ARITY", "function 'read_line' expects 0 argument(s), got %d", a->n);
    return L2_TY_STR;
  }
  if (strcmp(name, "argc") == 0) {
    if (a->n != 0) l2_p_fail(p, "L2-TYPE-ARITY", "function 'argc' expects 0 argument(s), got %d", a->n);
    return L2_TY_I64;
  }
  if (strcmp(name, "arg") == 0) {
    if (a->n != 1) l2_p_fail(p, "L2-TYPE-ARITY", "function 'arg' expects 1 argument(s), got %d", a->n);
    if (!l2_compat(a->types[0], L2_TY_I64)) l2_p_fail(p, "L2-TYPE-ARG", "argument 1 of 'arg' expects i64, got %s", l2_type_name(a->types[0]));
    return L2_TY_STR;
  }
  if (strcmp(name, "file_exists") == 0) {
    if (a->n != 1) l2_p_fail(p, "L2-TYPE-ARITY", "function 'file_exists' expects 1 argument(s), got %d", a->n);
    return L2_TY_I64;
  }
  l2_p_fail(p, "L2-TYPE-UNKNOWN", "unknown function '%s'", name);
  return L2_TY_UNKNOWN;
}

static L2Type l2_expr_primary(L2P *p) {
  L2Module *m = p->m;
  if (p->pos >= p->end) l2_p_fail(p, "L2-MOD-SYNTAX", "unexpected end of expression");
  {
    L2Tok *t = &m->toks[p->pos];
    if (t->kind == L2_TOK_NUM) {
      L2Type ty = L2_TY_I64;
      const char *s = t->text;
      if (!(s[0] == '0' && (s[1] == 'x' || s[1] == 'X' || s[1] == 'b' || s[1] == 'B'))) {
        if (strchr(s, '.') || strchr(s, 'e') || strchr(s, 'E')) ty = L2_TY_F64;
      }
      p->pos++;
      return ty;
    }
    if (t->kind == L2_TOK_STR) {
      p->pos++;
      return L2_TY_STR;
    }
    if (l2_p_is(p, "(")) {
      L2Type ty;
      p->pos++;
      ty = l2_expr(p);
      l2_p_expect(p, ")", "L2-MOD-SYNTAX");
      return ty;
    }
    if (l2_p_is(p, "[")) {
      p->pos++;
      if (!l2_p_is(p, "]")) {
        for (;;) {
          (void)l2_expr(p);
          if (l2_p_is(p, ",")) { p->pos++; continue; }
          break;
        }
      }
      l2_p_expect(p, "]", "L2-MOD-SYNTAX");
      return L2_TY_LIST;
    }
    if (t->kind == L2_TOK_IDENT) {
      char *name = t->text;
      if (strcmp(name, "true") == 0 || strcmp(name, "false") == 0) {
        p->pos++;
        return L2_TY_I64;
      }
      if (l2_tok_is(m, p->pos + 1, "::")) {
        char *member;
        L2Import *imp;
        L2Func *f;
        L2Args args;
        p->pos += 2;
        member = l2_expect_ident(m, &p->pos, "L2-MOD-SYNTAX", "member name");
        imp = l2_import_alias(m, name);
        if (!imp) l2_p_fail(p, "L2-MOD-ALIAS", "unknown module alias '%s'", name);
        f = l2_find_func(imp->target, member);
        if (!f || !f->exported) {
          l2_p_fail(p, "L2-MOD-EXPORT", "module '%s' has no exported function '%s'", imp->target->name, member);
        }
        if (!l2_p_is(p, "(")) l2_p_fail(p, "L2-MOD-SYNTAX", "module member '%s::%s' must be called", name, member);
        l2_parse_args(p, &args);
        {
          char label[256];
          snprintf(label, sizeof(label), "%s::%s", name, member);
          l2_check_user_call(p, f, label, &args);
        }
        free(member);
        return f->ret;
      }
      if (l2_tok_is(m, p->pos + 1, "(")) {
        L2Func *f = l2_find_func(m, name);
        L2Import *imp = l2_import_local(m, name);
        L2Args args;
        if (f || imp) {
          L2Func *target = f;
          if (!target) {
            if (!imp->target_func || !imp->target_func->exported) {
              l2_p_fail(p, "L2-MOD-EXPORT", "module '%s' has no exported function '%s'", imp->target->name, imp->sel_name);
            }
            target = imp->target_func;
          }
          p->pos++;
          l2_parse_args(p, &args);
          l2_check_user_call(p, target, name, &args);
          return target->ret;
        }
        p->pos++;
        l2_parse_args(p, &args);
        return l2_check_builtin(p, name, &args);
      }
      {
        L2Var *v = l2_var_find(p, name);
        if (!v) l2_p_fail(p, "L2-TYPE-UNKNOWN", "unknown identifier '%s'", name);
        p->pos++;
        return v->type;
      }
    }
  }
  l2_p_fail(p, "L2-MOD-SYNTAX", "unexpected token '%s' in expression", m->toks[p->pos].text);
  return L2_TY_UNKNOWN;
}

static L2Type l2_expr_postfix(L2P *p) {
  L2Type ty = l2_expr_primary(p);
  while (l2_p_is(p, "[")) {
    L2Type idx;
    p->pos++;
    idx = l2_expr(p);
    l2_p_expect(p, "]", "L2-MOD-SYNTAX");
    if (!l2_compat(idx, L2_TY_I64)) l2_p_fail(p, "L2-TYPE-ARG", "index expects i64, got %s", l2_type_name(idx));
    if (ty == L2_TY_STR) ty = L2_TY_STR;
    else if (ty == L2_TY_LIST || ty == L2_TY_MAP || ty == L2_TY_DYN || ty == L2_TY_UNKNOWN) ty = L2_TY_UNKNOWN;
    else l2_p_fail(p, "L2-TYPE-OP", "cannot index value of type %s", l2_type_name(ty));
  }
  return ty;
}

static L2Type l2_expr_unary(L2P *p) {
  if (l2_p_is(p, "-")) {
    L2Type t;
    p->pos++;
    t = l2_expr_unary(p);
    if (!l2_is_num(t)) l2_p_fail(p, "L2-TYPE-OP", "unary '-' expects numeric operand, got %s", l2_type_name(t));
    return t;
  }
  if (l2_p_is(p, "!") || l2_p_is(p, "~")) {
    const char *op = p->m->toks[p->pos].text;
    L2Type t;
    p->pos++;
    t = l2_expr_unary(p);
    if (!(t == L2_TY_I64 || t == L2_TY_UNKNOWN || t == L2_TY_DYN)) {
      l2_p_fail(p, "L2-TYPE-OP", "unary '%s' expects i64 operand, got %s", op, l2_type_name(t));
    }
    return L2_TY_I64;
  }
  return l2_expr_postfix(p);
}

static L2Type l2_expr_mul(L2P *p) {
  L2Type l = l2_expr_unary(p);
  while (l2_p_is(p, "*") || l2_p_is(p, "/") || l2_p_is(p, "%")) {
    const char *op = p->m->toks[p->pos].text;
    L2Type r, out;
    p->pos++;
    r = l2_expr_unary(p);
    if (strcmp(op, "%") == 0) {
      if (!(l == L2_TY_I64 || l == L2_TY_UNKNOWN || l == L2_TY_DYN) ||
          !(r == L2_TY_I64 || r == L2_TY_UNKNOWN || r == L2_TY_DYN)) {
        l2_p_fail(p, "L2-TYPE-OP", "operator '%%' expects i64 operands, got %s and %s",
                  l2_type_name(l), l2_type_name(r));
      }
      out = L2_TY_I64;
    } else {
      if (l == L2_TY_UNKNOWN || r == L2_TY_UNKNOWN || l == L2_TY_DYN || r == L2_TY_DYN) out = L2_TY_UNKNOWN;
      else if (l == L2_TY_F64 || r == L2_TY_F64) {
        if (!((l == L2_TY_F64 || l == L2_TY_I64) && (r == L2_TY_F64 || r == L2_TY_I64))) {
          l2_p_fail(p, "L2-TYPE-OP", "operator '%s' expects numeric operands, got %s and %s",
                    op, l2_type_name(l), l2_type_name(r));
        }
        out = L2_TY_F64;
      } else if (l == L2_TY_I64 && r == L2_TY_I64) out = L2_TY_I64;
      else l2_p_fail(p, "L2-TYPE-OP", "operator '%s' expects numeric operands, got %s and %s",
                     op, l2_type_name(l), l2_type_name(r));
    }
    l = out;
  }
  return l;
}

static L2Type l2_expr_add(L2P *p) {
  L2Type l = l2_expr_mul(p);
  while (l2_p_is(p, "+") || l2_p_is(p, "-")) {
    const char *op = p->m->toks[p->pos].text;
    L2Type r, out;
    p->pos++;
    r = l2_expr_mul(p);
    if (l == L2_TY_UNKNOWN || r == L2_TY_UNKNOWN || l == L2_TY_DYN || r == L2_TY_DYN) out = L2_TY_UNKNOWN;
    else if (l == L2_TY_STR || r == L2_TY_STR) {
      if (strcmp(op, "+") == 0 && l == L2_TY_STR && r == L2_TY_STR) out = L2_TY_STR;
      else l2_p_fail(p, "L2-TYPE-OP", "operator '%s' cannot combine %s and %s",
                     op, l2_type_name(l), l2_type_name(r));
    } else if ((l == L2_TY_I64 || l == L2_TY_F64) && (r == L2_TY_I64 || r == L2_TY_F64)) {
      out = (l == L2_TY_F64 || r == L2_TY_F64) ? L2_TY_F64 : L2_TY_I64;
    } else {
      l2_p_fail(p, "L2-TYPE-OP", "operator '%s' expects numeric or str operands, got %s and %s",
                op, l2_type_name(l), l2_type_name(r));
      out = L2_TY_UNKNOWN;
    }
    l = out;
  }
  return l;
}

static L2Type l2_expr_shift(L2P *p) {
  L2Type l = l2_expr_add(p);
  while (l2_p_is(p, "<<") || l2_p_is(p, ">>")) {
    const char *op = p->m->toks[p->pos].text;
    L2Type r;
    p->pos++;
    r = l2_expr_add(p);
    if (!(l == L2_TY_I64 || l == L2_TY_UNKNOWN || l == L2_TY_DYN) ||
        !(r == L2_TY_I64 || r == L2_TY_UNKNOWN || r == L2_TY_DYN)) {
      l2_p_fail(p, "L2-TYPE-OP", "operator '%s' expects i64 operands, got %s and %s",
                op, l2_type_name(l), l2_type_name(r));
    }
    l = L2_TY_I64;
  }
  return l;
}

static L2Type l2_expr_rel(L2P *p) {
  L2Type l = l2_expr_shift(p);
  while (l2_p_is(p, "<") || l2_p_is(p, "<=") || l2_p_is(p, ">") || l2_p_is(p, ">=")) {
    const char *op = p->m->toks[p->pos].text;
    L2Type r;
    p->pos++;
    r = l2_expr_shift(p);
    if (l != L2_TY_UNKNOWN && l != L2_TY_DYN && r != L2_TY_UNKNOWN && r != L2_TY_DYN) {
      int nums = (l == L2_TY_I64 || l == L2_TY_F64) && (r == L2_TY_I64 || r == L2_TY_F64);
      int strs = l == L2_TY_STR && r == L2_TY_STR;
      if (!nums && !strs) {
        l2_p_fail(p, "L2-TYPE-OP", "operator '%s' cannot compare %s and %s",
                  op, l2_type_name(l), l2_type_name(r));
      }
    }
    l = L2_TY_I64;
  }
  return l;
}

static L2Type l2_expr_eq(L2P *p) {
  L2Type l = l2_expr_rel(p);
  while (l2_p_is(p, "==") || l2_p_is(p, "!=")) {
    const char *op = p->m->toks[p->pos].text;
    L2Type r;
    p->pos++;
    r = l2_expr_rel(p);
    if (!l2_compat(l, r) && !l2_compat(r, l)) {
      l2_p_fail(p, "L2-TYPE-OP", "operator '%s' cannot compare %s and %s",
                op, l2_type_name(l), l2_type_name(r));
    }
    l = L2_TY_I64;
  }
  return l;
}

static L2Type l2_expr_bitand(L2P *p) {
  L2Type l = l2_expr_eq(p);
  while (l2_p_is(p, "&")) {
    L2Type r;
    p->pos++;
    r = l2_expr_eq(p);
    if (!(l == L2_TY_I64 || l == L2_TY_UNKNOWN || l == L2_TY_DYN) ||
        !(r == L2_TY_I64 || r == L2_TY_UNKNOWN || r == L2_TY_DYN)) {
      l2_p_fail(p, "L2-TYPE-OP", "operator '&' expects i64 operands, got %s and %s",
                l2_type_name(l), l2_type_name(r));
    }
    l = L2_TY_I64;
  }
  return l;
}

static L2Type l2_expr_bitxor(L2P *p) {
  L2Type l = l2_expr_bitand(p);
  while (l2_p_is(p, "^")) {
    L2Type r;
    p->pos++;
    r = l2_expr_bitand(p);
    if (!(l == L2_TY_I64 || l == L2_TY_UNKNOWN || l == L2_TY_DYN) ||
        !(r == L2_TY_I64 || r == L2_TY_UNKNOWN || r == L2_TY_DYN)) {
      l2_p_fail(p, "L2-TYPE-OP", "operator '^' expects i64 operands, got %s and %s",
                l2_type_name(l), l2_type_name(r));
    }
    l = L2_TY_I64;
  }
  return l;
}

static L2Type l2_expr_bitor(L2P *p) {
  L2Type l = l2_expr_bitxor(p);
  while (l2_p_is(p, "|")) {
    L2Type r;
    p->pos++;
    r = l2_expr_bitxor(p);
    if (!(l == L2_TY_I64 || l == L2_TY_UNKNOWN || l == L2_TY_DYN) ||
        !(r == L2_TY_I64 || r == L2_TY_UNKNOWN || r == L2_TY_DYN)) {
      l2_p_fail(p, "L2-TYPE-OP", "operator '|' expects i64 operands, got %s and %s",
                l2_type_name(l), l2_type_name(r));
    }
    l = L2_TY_I64;
  }
  return l;
}

static L2Type l2_expr_and(L2P *p) {
  L2Type l = l2_expr_bitor(p);
  while (l2_p_is(p, "&&")) {
    L2Type r;
    p->pos++;
    r = l2_expr_bitor(p);
    if (!(l == L2_TY_I64 || l == L2_TY_UNKNOWN || l == L2_TY_DYN) ||
        !(r == L2_TY_I64 || r == L2_TY_UNKNOWN || r == L2_TY_DYN)) {
      l2_p_fail(p, "L2-TYPE-OP", "operator '&&' expects i64/dyn operands, got %s and %s",
                l2_type_name(l), l2_type_name(r));
    }
    l = L2_TY_I64;
  }
  return l;
}

static L2Type l2_expr_or(L2P *p) {
  L2Type l = l2_expr_and(p);
  while (l2_p_is(p, "||")) {
    L2Type r;
    p->pos++;
    r = l2_expr_and(p);
    if (!(l == L2_TY_I64 || l == L2_TY_UNKNOWN || l == L2_TY_DYN) ||
        !(r == L2_TY_I64 || r == L2_TY_UNKNOWN || r == L2_TY_DYN)) {
      l2_p_fail(p, "L2-TYPE-OP", "operator '||' expects i64/dyn operands, got %s and %s",
                l2_type_name(l), l2_type_name(r));
    }
    l = L2_TY_I64;
  }
  return l;
}

static L2Type l2_expr(L2P *p) {
  L2Type l = l2_expr_or(p);
  if (l2_p_is(p, "?")) {
    L2Type a, b;
    p->pos++;
    a = l2_expr(p);
    l2_p_expect(p, ":", "L2-MOD-SYNTAX");
    b = l2_expr(p);
    if (a == b) return a;
    if (l2_compat(a, b)) return b;
    if (l2_compat(b, a)) return a;
    return L2_TY_UNKNOWN;
  }
  return l;
}

static int l2_is_assign_op(const char *s) {
  return strcmp(s, "=") == 0 || strcmp(s, "+=") == 0 || strcmp(s, "-=") == 0 ||
         strcmp(s, "*=") == 0 || strcmp(s, "/=") == 0 || strcmp(s, "%=") == 0;
}

static int l2_try_assignment(L2P *p) {
  int save = p->pos;
  L2Module *m = p->m;
  char *base_name = NULL;
  L2Var *var = NULL;
  int indexed = 0;
  if (p->pos >= p->end || m->toks[p->pos].kind != L2_TOK_IDENT) return 0;
  base_name = m->toks[p->pos].text;
  p->pos++;
  while (l2_p_is(p, "[")) {
    L2Type idx;
    p->pos++;
    idx = l2_expr(p);
    l2_p_expect(p, "]", "L2-MOD-SYNTAX");
    if (!l2_compat(idx, L2_TY_I64)) l2_p_fail(p, "L2-TYPE-ARG", "index expects i64, got %s", l2_type_name(idx));
    indexed = 1;
  }
  if (p->pos >= p->end || !l2_is_assign_op(m->toks[p->pos].text)) {
    p->pos = save;
    return 0;
  }
  {
    const char *op = m->toks[p->pos].text;
    L2Type rhs, cur;
    p->pos++;
    rhs = l2_expr(p);
    var = l2_var_find(p, base_name);
    if (!var) l2_p_fail(p, "L2-TYPE-UNKNOWN", "unknown identifier '%s'", base_name);
    if (indexed) {
      if (!(var->type == L2_TY_LIST || var->type == L2_TY_MAP || var->type == L2_TY_STR ||
            var->type == L2_TY_UNKNOWN || var->type == L2_TY_DYN)) {
        l2_p_fail(p, "L2-TYPE-OP", "cannot index-assign value of type %s", l2_type_name(var->type));
      }
      if (var->type == L2_TY_STR && !l2_compat(rhs, L2_TY_STR)) {
        l2_p_fail(p, "L2-TYPE-ASSIGN", "assignment to '%s' index expects str, got %s", base_name, l2_type_name(rhs));
      }
      return 1;
    }
    cur = var->type;
    if (strcmp(op, "=") == 0) {
      if (!l2_compat(rhs, cur)) {
        l2_p_fail(p, "L2-TYPE-ASSIGN", "assignment to '%s' expects %s, got %s",
                  base_name, l2_type_name(cur), l2_type_name(rhs));
      }
    } else {
      char opc[2];
      L2Type out;
      opc[0] = op[0]; opc[1] = 0;
      if (cur == L2_TY_STR) {
        if (opc[0] != '+' || !l2_compat(rhs, L2_TY_STR)) {
          l2_p_fail(p, "L2-TYPE-OP", "operator '%s' expects str operands, got %s and %s",
                    op, l2_type_name(cur), l2_type_name(rhs));
        }
        out = L2_TY_STR;
      } else if (l2_is_num(cur) && l2_is_num(rhs)) {
        if (opc[0] == '%') out = L2_TY_I64;
        else if (cur == L2_TY_F64 || rhs == L2_TY_F64) out = L2_TY_F64;
        else out = (cur == L2_TY_UNKNOWN || rhs == L2_TY_UNKNOWN) ? L2_TY_UNKNOWN : L2_TY_I64;
      } else {
        l2_p_fail(p, "L2-TYPE-OP", "operator '%s' cannot combine %s and %s",
                  op, l2_type_name(cur), l2_type_name(rhs));
        out = L2_TY_UNKNOWN;
      }
      if (!l2_compat(out, cur)) {
        l2_p_fail(p, "L2-TYPE-ASSIGN", "assignment to '%s' expects %s, got %s",
                  base_name, l2_type_name(cur), l2_type_name(out));
      }
    }
  }
  return 1;
}

static void l2_stmt(L2P *p);

static void l2_block_stmts(L2P *p) {
  int save_vars = p->nvars;
  while (p->pos < p->end && !l2_p_is(p, "}")) {
    if (l2_p_is(p, ";")) { p->pos++; continue; }
    l2_stmt(p);
  }
  l2_p_expect(p, "}", "L2-MOD-SYNTAX");
  p->nvars = save_vars;
}

static void l2_require_cond(L2P *p, L2Type t, const char *what) {
  if (!(t == L2_TY_I64 || t == L2_TY_DYN || t == L2_TY_UNKNOWN)) {
    l2_p_fail(p, "L2-TYPE-COND", "%s must be i64/dyn, got %s", what, l2_type_name(t));
  }
}

static void l2_stmt(L2P *p) {
  L2Module *m = p->m;
  if (p->pos >= p->end) return;
  if (l2_p_is(p, "let")) {
    char *name;
    L2Type ann = L2_TY_UNKNOWN, rhs;
    int has_ann = 0;
    p->pos++;
    name = l2_expect_ident(m, &p->pos, "L2-MOD-SYNTAX", "variable name");
    if (l2_p_is(p, ":")) {
      p->pos++;
      if (p->pos >= p->end || m->toks[p->pos].kind != L2_TOK_IDENT) {
        l2_p_fail(p, "L2-TYPE-LET", "expected type for variable '%s'", name);
      }
      ann = l2_type_from_name(m, p->pos, m->toks[p->pos].text);
      p->pos++;
      has_ann = 1;
    }
    l2_p_expect(p, "=", "L2-MOD-SYNTAX");
    rhs = l2_expr(p);
    if (has_ann && !l2_compat(rhs, ann)) {
      l2_p_fail(p, "L2-TYPE-LET", "variable '%s' expects %s, got %s",
                name, l2_type_name(ann), l2_type_name(rhs));
    }
    l2_var_add(p, name, has_ann ? ann : rhs);
    free(name);
    if (l2_p_is(p, ";")) p->pos++;
    return;
  }
  if (l2_p_is(p, "return")) {
    int rtok = p->pos;
    L2Type t;
    p->pos++;
    p->saw_return = 1;
    if (p->pos >= p->end || l2_p_is(p, ";") || l2_p_is(p, "}")) {
      l2_error_at(m, rtok, "L2-TYPE-RETURN", "return in '%s' requires a value of type %s",
                  p->fn->name, l2_type_name(p->fn->ret));
    }
    t = l2_expr(p);
    if (!l2_compat(t, p->fn->ret)) {
      l2_error_at(m, rtok, "L2-TYPE-RETURN", "return type mismatch in '%s': expected %s, got %s",
                  p->fn->name, l2_type_name(p->fn->ret), l2_type_name(t));
    }
    if (l2_p_is(p, ";")) p->pos++;
    return;
  }
  if (l2_p_is(p, "if")) {
    L2Type cond;
    p->pos++;
    cond = l2_expr(p);
    l2_require_cond(p, cond, "if condition");
    l2_p_expect(p, "{", "L2-MOD-SYNTAX");
    l2_block_stmts(p);
    if (l2_p_is(p, "else")) {
      p->pos++;
      if (l2_p_is(p, "if")) { l2_stmt(p); }
      else {
        l2_p_expect(p, "{", "L2-MOD-SYNTAX");
        l2_block_stmts(p);
      }
    }
    return;
  }
  if (l2_p_is(p, "while")) {
    L2Type cond;
    p->pos++;
    cond = l2_expr(p);
    l2_require_cond(p, cond, "while condition");
    l2_p_expect(p, "{", "L2-MOD-SYNTAX");
    l2_block_stmts(p);
    return;
  }
  if (l2_p_is(p, "for")) {
    char *vn;
    int save_vars = p->nvars;
    L2Type start;
    p->pos++;
    vn = l2_expect_ident(m, &p->pos, "L2-MOD-SYNTAX", "for variable");
    l2_p_expect(p, "in", "L2-MOD-SYNTAX");
    start = l2_expr(p);
    if (l2_p_is(p, "..")) {
      L2Type endty;
      p->pos++;
      endty = l2_expr(p);
      if (!l2_compat(start, L2_TY_I64) || !l2_compat(endty, L2_TY_I64)) {
        l2_p_fail(p, "L2-TYPE-ARG", "range bounds must be i64, got %s and %s",
                  l2_type_name(start), l2_type_name(endty));
      }
      if (l2_p_is(p, "step")) {
        L2Type st;
        p->pos++;
        st = l2_expr(p);
        if (!l2_compat(st, L2_TY_I64)) l2_p_fail(p, "L2-TYPE-ARG", "range step must be i64, got %s", l2_type_name(st));
      }
      l2_var_add(p, vn, L2_TY_I64);
    } else {
      if (!(start == L2_TY_LIST || start == L2_TY_DYN || start == L2_TY_UNKNOWN)) {
        l2_p_fail(p, "L2-TYPE-ARG", "for-in expects list, got %s", l2_type_name(start));
      }
      l2_var_add(p, vn, L2_TY_UNKNOWN);
    }
    free(vn);
    l2_p_expect(p, "{", "L2-MOD-SYNTAX");
    l2_block_stmts(p);
    p->nvars = save_vars;
    return;
  }
  if (l2_p_is(p, "break") || l2_p_is(p, "continue")) {
    p->pos++;
    if (l2_p_is(p, ";")) p->pos++;
    return;
  }
  if (l2_p_is(p, "{")) {
    p->pos++;
    l2_block_stmts(p);
    return;
  }
  if (l2_try_assignment(p)) {
    if (l2_p_is(p, ";")) p->pos++;
    return;
  }
  {
    L2Type t = l2_expr(p);
    p->last_expr = t;
    p->has_last_expr = 1;
    if (l2_p_is(p, ";")) p->pos++;
    else if (p->pos < p->end && !l2_p_is(p, "}")) {
      l2_p_fail(p, "L2-MOD-SYNTAX", "expected ';' after expression, got '%s'", m->toks[p->pos].text);
    }
  }
}

static void l2_check_func_body(L2Module *m, L2Func *f) {
  L2P p;
  int i;
  memset(&p, 0, sizeof(p));
  p.m = m;
  p.fn = f;
  p.pos = f->body_l + 1;
  p.end = f->body_r;
  for (i = 0; i < f->nparams; i++) l2_var_add(&p, f->pnames[i], f->ptypes[i]);
  while (p.pos < p.end) {
    if (l2_p_is(&p, ";")) { p.pos++; continue; }
    l2_stmt(&p);
  }
  if (f->ret != L2_TY_VOID) {
    if (!p.saw_return) {
      if (p.has_last_expr) {
        if (!l2_compat(p.last_expr, f->ret)) {
          l2_error_at(m, f->body_l, "L2-TYPE-RETURN",
                      "function '%s' returns %s on its final expression, expected %s",
                      f->name, l2_type_name(p.last_expr), l2_type_name(f->ret));
        }
      } else {
        l2_error_at(m, f->body_l, "L2-TYPE-RETURN",
                    "function '%s' must return a value of type %s", f->name, l2_type_name(f->ret));
      }
    }
  }
  free(p.vars);
}

static void l2_check_module_symbols(L2Module *m) {
  int i, j;
  for (i = 0; i < m->nimports; i++) {
    L2Import *imp = &m->imports[i];
    if (imp->ns_alias) {
      if (l2_find_func(m, imp->ns_alias)) {
        l2_error_import(m, "L2-MOD-ALIAS", imp->line,
                        "import alias '%s' conflicts with a function in module '%s'", imp->ns_alias, m->name);
      }
      for (j = 0; j < m->nimports; j++) {
        if (j == i) continue;
        if (m->imports[j].ns_alias && strcmp(m->imports[j].ns_alias, imp->ns_alias) == 0) {
          l2_error_import(m, "L2-MOD-ALIAS", imp->line, "duplicate module alias '%s'", imp->ns_alias);
        }
        if (m->imports[j].sel_local && strcmp(m->imports[j].sel_local, imp->ns_alias) == 0) {
          l2_error_import(m, "L2-MOD-ALIAS", imp->line, "import alias '%s' conflicts with another import", imp->ns_alias);
        }
      }
    } else if (imp->sel_local) {
      L2Func *f;
      if (l2_find_func(m, imp->sel_local)) {
        l2_error_import(m, "L2-MOD-ALIAS", imp->line,
                        "imported name '%s' conflicts with a function in module '%s'", imp->sel_local, m->name);
      }
      for (j = 0; j < m->nimports; j++) {
        if (j == i) continue;
        if (m->imports[j].sel_local && strcmp(m->imports[j].sel_local, imp->sel_local) == 0) {
          l2_error_import(m, "L2-MOD-ALIAS", imp->line, "duplicate imported name '%s'", imp->sel_local);
        }
        if (m->imports[j].ns_alias && strcmp(m->imports[j].ns_alias, imp->sel_local) == 0) {
          l2_error_import(m, "L2-MOD-ALIAS", imp->line, "imported name '%s' conflicts with a module alias", imp->sel_local);
        }
      }
      f = l2_find_func(imp->target, imp->sel_name);
      if (!f || !f->exported) {
        l2_error_import(m, "L2-MOD-EXPORT", imp->line,
                        "module '%s' has no exported function '%s'", imp->target->name, imp->sel_name);
      }
      imp->target_func = f;
    }
  }
}

static void l2_check_all(void) {
  int mi, fi;
  L2Func *mainf = NULL;
  for (mi = 0; mi < g_l2_nmods; mi++) l2_check_module_symbols(g_l2_mods[mi]);
  mainf = l2_find_func(g_l2_root, "main");
  if (!mainf) l2_error_at(g_l2_root, -1, "L2-MOD-MAIN", "root module '%s' requires 'fn main() -> i64'", g_l2_root->name);
  if (mainf->nparams != 0 || mainf->ret != L2_TY_I64) {
    l2_error_at(g_l2_root, mainf->line - 1, "L2-MOD-MAIN", "'main' must have signature fn main() -> i64");
  }
  for (mi = 0; mi < g_l2_nmods; mi++) {
    L2Module *m = g_l2_mods[mi];
    for (fi = 0; fi < m->nfuncs; fi++) l2_check_func_body(m, &m->funcs[fi]);
  }
}

/* ---------- flattening / name mangling ---------- */

typedef struct {
  char *buf;
  size_t len, cap;
} L2Buf;

static void l2_buf_add(L2Buf *b, const char *s) {
  size_t n = strlen(s);
  if (b->len + n + 2 > b->cap) {
    size_t nc = b->cap ? b->cap * 2 : 1024;
    while (nc < b->len + n + 2) nc *= 2;
    b->buf = (char *)realloc(b->buf, nc);
    if (!b->buf) { fprintf(stderr, "kenga: out of memory\n"); exit(1); }
    b->cap = nc;
  }
  memcpy(b->buf + b->len, s, n);
  b->len += n;
  b->buf[b->len] = 0;
}

static void l2_buf_token(L2Buf *b, const char *s) {
  if (b->len) l2_buf_add(b, " ");
  l2_buf_add(b, s);
}

static char *l2_mangle(L2Module *m, const char *name) {
  char tmp[512];
  if (m->id == 0) return l2_xstrdup(name);
  snprintf(tmp, sizeof(tmp), "__l2m_%d_%s", m->id, name);
  return l2_xstrdup(tmp);
}

static void l2_emit_module_tokens(L2Module *m, L2Buf *b) {
  int i;
  int *emit = (int *)calloc((size_t)m->ntoks + 1, sizeof(int));
  if (!emit) { fprintf(stderr, "kenga: out of memory\n"); exit(1); }
  for (i = 0; i < m->ntoks; i++) emit[i] = 1;
  for (i = 0; i < m->nimports; i++) {
    /* import directive tokens were marked skip at parse time; nothing else */
  }
  for (i = 0; i < m->ntoks; i++) {
    L2Tok *t = &m->toks[i];
    if (t->kind == L2_TOK_EOF) break;
    if (m->skip[i]) continue;
    if (t->kind == L2_TOK_IDENT) {
      L2Import *ns = l2_import_alias(m, t->text);
      if (ns && l2_tok_is(m, i + 1, "::") && i + 2 < m->ntoks && m->toks[i + 2].kind == L2_TOK_IDENT) {
        char *fn = m->toks[i + 2].text;
        L2Func *f = l2_find_func(ns->target, fn);
        if (!f || !f->exported) {
          l2_error_at(m, i, "L2-MOD-EXPORT", "module '%s' has no exported function '%s'", ns->target->name, fn);
        }
        {
          char *mg = l2_mangle(ns->target, fn);
          l2_buf_token(b, mg);
          free(mg);
        }
        i += 2;
        continue;
      }
      {
        L2Import *sel = l2_import_local(m, t->text);
        if (sel && l2_tok_is(m, i + 1, "(")) {
          char *mg = l2_mangle(sel->target, sel->sel_name);
          l2_buf_token(b, mg);
          free(mg);
          continue;
        }
      }
      {
        L2Func *own = l2_find_func(m, t->text);
        if (own) {
          int prev_fn = (i > 0 && strcmp(m->toks[i - 1].text, "fn") == 0);
          int next_call = l2_tok_is(m, i + 1, "(");
          if (prev_fn || next_call) {
            char *mg = l2_mangle(m, t->text);
            l2_buf_token(b, mg);
            free(mg);
            continue;
          }
        }
      }
    }
    l2_buf_token(b, t->text);
  }
  free(emit);
  l2_buf_add(b, "\n");
}

static unsigned char *g_l2_emitted = NULL;
static int g_l2_emitted_cap = 0;

static void l2_emit_ordered(L2Module *m, L2Buf *b) {
  int i;
  if (m->id >= g_l2_emitted_cap) {
    int nc = g_l2_emitted_cap ? g_l2_emitted_cap * 2 : 8;
    while (nc <= m->id) nc *= 2;
    g_l2_emitted = (unsigned char *)realloc(g_l2_emitted, (size_t)nc);
    if (!g_l2_emitted) { fprintf(stderr, "kenga: out of memory\n"); exit(1); }
    memset(g_l2_emitted + g_l2_emitted_cap, 0, (size_t)(nc - g_l2_emitted_cap));
    g_l2_emitted_cap = nc;
  }
  if (g_l2_emitted[m->id]) return;
  g_l2_emitted[m->id] = 1;
  for (i = 0; i < m->nimports; i++) {
    if (m->imports[i].target != m) l2_emit_ordered(m->imports[i].target, b);
  }
  l2_emit_module_tokens(m, b);
}

static char *l2_build_flat(L2Module *root) {
  L2Buf b;
  memset(&b, 0, sizeof(b));
  l2_buf_add(&b, "");
  l2_emit_ordered(root, &b);
  return b.buf ? b.buf : l2_xstrdup("");
}

/* Public entry: return flattened source if path is an L2 module file, else NULL. */
static char *l2_resolve_file(const char *path) {
  char *src;
  L2Module *root;
  if (!path) return NULL;
  src = l2_read_whole(path);
  if (!src) return NULL; /* legacy error path handles missing files */
  if (!l2_is_module_source(src)) {
    free(src);
    return NULL;
  }
  free(src);
  g_l2_mods = NULL; g_l2_nmods = 0; g_l2_capmods = 0; g_l2_root = NULL;
  free(g_l2_emitted); g_l2_emitted = NULL; g_l2_emitted_cap = 0;
  g_l2_depth = 0;
  root = l2_load_module(path, NULL, 0, NULL);
  g_l2_root = root;
  l2_check_all();
  return l2_build_flat(root);
}

/* Write flattened L2 source to a temp file so existing backends can read it. */
static char *l2_write_temp(const char *src) {
  char path[1024];
#ifdef _WIN32
  char dir[MAX_PATH + 1];
  if (GetTempPathA(sizeof(dir), dir) == 0) strcpy(dir, ".");
  if (GetTempFileNameA(dir, "kgl", 0, path) == 0) {
    fprintf(stderr, "kenga: cannot create temporary L2 source file\n");
    exit(1);
  }
#else
  char tmpl[] = "/tmp/kenga_l2_XXXXXX";
  int fd;
  strcpy(path, tmpl);
  fd = mkstemp(path);
  if (fd < 0) {
    fprintf(stderr, "kenga: cannot create temporary L2 source file\n");
    exit(1);
  }
  close(fd);
#endif
  {
    FILE *f = fopen(path, "wb");
    size_t n = strlen(src);
    if (!f) {
      fprintf(stderr, "kenga: cannot create temporary L2 source file\n");
      exit(1);
    }
    if (n) fwrite(src, 1, n, f);
    fclose(f);
  }
  return l2_xstrdup(path);
}

static void l2_remove_temp(char *path) {
  if (!path) return;
  remove(path);
  free(path);
}

#endif /* KENGA_L2_FRONTEND_INCLUDED */
