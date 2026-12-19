/* Kenga L2/OOP-A/Stage2 front-end: modules, typed IR, OOP-A struct/methods and
 * typed collections; non-module sources untouched. Included by kenga_lite.c. */
#ifndef KENGA_L2_FRONTEND_INCLUDED
#define KENGA_L2_FRONTEND_INCLUDED

#include <stdarg.h>

typedef int L2Type;
enum {
  L2_TY_UNKNOWN = 0,
  L2_TY_I64,
  L2_TY_F64,
  L2_TY_STR,
  L2_TY_LIST,
  L2_TY_MAP,
  L2_TY_DYN,
  L2_TY_VOID
};

enum { L2_TOK_IDENT = 0, L2_TOK_NUM = 1, L2_TOK_STR = 2, L2_TOK_PUNCT = 3, L2_TOK_EOF = 4 };

typedef struct {
  int kind;
  int line;
  int start; /* byte offset in source */
  int end;
  char *text;
} L2Tok;

typedef struct L2Module L2Module;
typedef struct L2Trait L2Trait;

typedef struct {
  int n;
  L2Trait *list[4];
} L2TraitBound;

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
  int decl_start;
  int decl_end;
  L2Type *tparams;
  int ntparams;
  L2TraitBound *tbounds;
} L2Func;

typedef struct {
  char *spec;
  char *ns_alias;
  char *sel_name;
  char *sel_local;
  L2Module *target;
  L2Func *target_func;
  int line;
  int span_start;
  int span_end;
} L2Import;

typedef struct { int start, end; char *text; } L2Edit; /* replace tokens [start,end) */
typedef struct L2Struct L2Struct;
typedef struct {
  char *name;
  L2Type type;
  int private_;
  L2Module *owner;
  int first_leaf;
  int leaf_count;
  int span_start;
} L2SField;
typedef struct {
  char *backend;
  L2Type type;
  int private_;
  L2Module *owner;
} L2Leaf;
struct L2Struct {
  char *name;
  L2Module *mod;
  int exported;
  L2SField *fields;
  int nfields;
  L2Leaf *leaves;
  int nleaves;
  int flatten_state;
  int decl_start;
  int decl_end;
  L2Type *tparams;
  int ntparams;
};
typedef struct {
  char *name;
  int exported;
  L2Struct *owner;
  L2Module *mod;
  L2Func sig;
  char *backend;
  int span_start;
  int span_end;
  L2Trait *trait_owner;
} L2Method;

struct L2Trait {
  char *name;
  L2Module *mod;
  int exported;
  L2Func *methods;
  int nmethods;
  int cap_methods;
};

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
  L2Edit *edits;
  int nedits;
  int cap_edits;
  char **ins_before;
  char **ins_after;
};

static L2Module **g_l2_mods = NULL;
static int g_l2_nmods = 0;
static int g_l2_capmods = 0;
static L2Module *g_l2_root = NULL;
static L2Struct **g_oop_structs = NULL;
static int g_oop_nstructs = 0, g_oop_capstructs = 0;
static L2Method *g_oop_methods = NULL;
static int g_oop_nmethods = 0, g_oop_capmethods = 0;
static L2Trait **g_l2_traits = NULL;
static int g_l2_ntraits = 0, g_l2_captraits = 0;
typedef struct {
  L2Trait *tr;
  L2Struct *st;
} L2TraitImpl;
static L2TraitImpl *g_l2_timpls = NULL;
static int g_l2_ntimpls = 0, g_l2_captimpls = 0;
typedef struct {
  int module_id;
  int start_tok;
  int end_tok;
  L2Type type;
  int kind; /* 0 function, 1 method */
  char *scope;
} L2IrExpr;
static L2IrExpr *g_ir_exprs = NULL;
static int g_ir_nexprs = 0, g_ir_capexprs = 0;
static int g_ir_collect = 0;
static char *g_ir_scope = NULL;
static int g_ir_scope_kind = 0;
static int g_ir_scope_mod = -1;
static char *l2_xstrdup(const char *s);
static void l2_edit_add(L2Module *m, int start, int end, const char *text);
static char *l2_expect_ident(L2Module *m, int *pos, const char *code, const char *what);
static int l2_struct_id(L2Struct *st);
static int l2_type_equal(L2Type a, L2Type b);
typedef struct {
  char *name;
  int kind; /* 0 List, 1 Map, 2 generic struct instance */
  int nargs;
  L2Type args[4];
  L2Struct *base;
} L2GType;
static L2GType *g_l2_gtypes = NULL;
static int g_l2_ngtypes = 0, g_l2_capgtypes = 0;
typedef struct { char *name; } L2TypeParam;
static L2TypeParam *g_l2_tparams = NULL;
static int g_l2_ntparams = 0, g_l2_captparams = 0;
static L2Type *g_l2_tp_scope = NULL;
static int g_l2_ntp_scope = 0;
#define L2_TY_STRUCT_BASE 1000
#define L2_TY_TPARAM_BASE 30000
#define L2_TY_GTYPE_BASE 50000
#define L2_IS_STRUCT_TY(t) ((t) >= L2_TY_STRUCT_BASE && (t) < L2_TY_TPARAM_BASE)
#define L2_IS_TPARAM(t) ((t) >= L2_TY_TPARAM_BASE && (t) < L2_TY_GTYPE_BASE)
#define L2_STRUCT_ID(t) ((t) - L2_TY_STRUCT_BASE)
#define L2_TPARAM_ID(t) ((t) - L2_TY_TPARAM_BASE)
#define L2_IS_GTYPE(t) ((t) >= L2_TY_GTYPE_BASE)
static int l2_gtype_id(L2Type t) { return t - L2_TY_GTYPE_BASE; }
static int l2_gtype_kind(L2Type t) { int i = l2_gtype_id(t); return (i >= 0 && i < g_l2_ngtypes) ? g_l2_gtypes[i].kind : -1; }
static int l2_gtype_nargs(L2Type t) { int i = l2_gtype_id(t); return (i >= 0 && i < g_l2_ngtypes) ? g_l2_gtypes[i].nargs : 0; }
static L2Type l2_gtype_arg(L2Type t, int k) { int i = l2_gtype_id(t); return (i >= 0 && i < g_l2_ngtypes && k >= 0 && k < g_l2_gtypes[i].nargs) ? g_l2_gtypes[i].args[k] : L2_TY_UNKNOWN; }
static L2Struct *l2_gtype_base(L2Type t) { int i = l2_gtype_id(t); return (i >= 0 && i < g_l2_ngtypes) ? g_l2_gtypes[i].base : NULL; }
static L2Type l2_gtype_a(L2Type t) { return l2_gtype_arg(t, 0); }
static L2Type l2_gtype_b(L2Type t) { return l2_gtype_arg(t, 1); }
static int l2_is_list_ty(L2Type t) { return t == L2_TY_LIST || (L2_IS_GTYPE(t) && l2_gtype_kind(t) == 0); }
static int l2_is_map_ty(L2Type t) { return t == L2_TY_MAP || (L2_IS_GTYPE(t) && l2_gtype_kind(t) == 1); }
static int l2_is_gstruct_ty(L2Type t) { return L2_IS_GTYPE(t) && l2_gtype_kind(t) == 2 && l2_gtype_base(t) != NULL; }
static int l2_is_struct_value_ty(L2Type t) { return L2_IS_STRUCT_TY(t) || l2_is_gstruct_ty(t); }
static L2Struct *l2_type_struct(L2Type t) {
  if (L2_IS_STRUCT_TY(t)) { int sid = L2_STRUCT_ID(t); return (sid >= 0 && sid < g_oop_nstructs) ? g_oop_structs[sid] : NULL; }
  if (l2_is_gstruct_ty(t)) return l2_gtype_base(t);
  return NULL;
}

static const char *l2_type_name(L2Type t) {
  if (t == L2_TY_I64) return "i64";
  if (t == L2_TY_F64) return "f64";
  if (t == L2_TY_STR) return "str";
  if (t == L2_TY_LIST) return "list";
  if (t == L2_TY_MAP) return "map";
  if (t == L2_TY_DYN) return "dyn";
  if (t == L2_TY_VOID) return "void";
  if (t == L2_TY_UNKNOWN) return "unknown";
  if (L2_IS_GTYPE(t)) {
    int gid = l2_gtype_id(t);
    if (gid >= 0 && gid < g_l2_ngtypes) return g_l2_gtypes[gid].name;
    return "?";
  }
  if (L2_IS_TPARAM(t)) {
    int pid = L2_TPARAM_ID(t);
    if (pid >= 0 && pid < g_l2_ntparams) return g_l2_tparams[pid].name;
    return "T?";
  }
  if (L2_IS_STRUCT_TY(t)) {
    int sid = L2_STRUCT_ID(t);
    if (sid >= 0 && sid < g_oop_nstructs) return g_oop_structs[sid]->name;
    return "struct";
  }
  return "?";
}
static const char *l2_backend_type_name(L2Type t) {
  if (L2_IS_TPARAM(t)) return "dyn";
  if (L2_IS_GTYPE(t)) {
    int k = l2_gtype_kind(t);
    if (k == 0) return "list";
    if (k == 1) return "map";
    if (k == 2 && l2_gtype_base(t)) return l2_gtype_base(t)->name;
    return "dyn";
  }
  return l2_type_name(t);
}
static void l2_types_reset(void) {
  g_l2_ngtypes = 0; g_l2_ntparams = 0; g_l2_tp_scope = NULL; g_l2_ntp_scope = 0;
  g_l2_ntraits = 0; g_l2_ntimpls = 0;
}
static L2Type l2_make_tparam(const char *name) {
  int i;
  for (i = 0; i < g_l2_ntparams; i++) if (strcmp(g_l2_tparams[i].name, name) == 0) return L2_TY_TPARAM_BASE + i;
  if (g_l2_ntparams >= g_l2_captparams) {
    int nc = g_l2_captparams ? g_l2_captparams * 2 : 16;
    g_l2_tparams = (L2TypeParam *)realloc(g_l2_tparams, (size_t)nc * sizeof(L2TypeParam));
    if (!g_l2_tparams) { fprintf(stderr, "kenga: out of memory\n"); exit(1); }
    g_l2_captparams = nc;
  }
  g_l2_tparams[g_l2_ntparams].name = l2_xstrdup(name);
  return L2_TY_TPARAM_BASE + g_l2_ntparams++;
}
static int l2_gtype_same(L2GType *g, int kind, int nargs, const L2Type *args, L2Struct *base) {
  int i;
  if (g->kind != kind || g->nargs != nargs) return 0;
  if (kind == 2 && g->base != base) return 0;
  for (i = 0; i < nargs; i++) if (g->args[i] != args[i]) return 0;
  return 1;
}
static L2Type l2_gtype_new(int kind, int nargs, const L2Type *args, L2Struct *base) {
  int i;
  char nm[512];
  size_t off = 0;
  for (i = 0; i < g_l2_ngtypes; i++)
    if (l2_gtype_same(&g_l2_gtypes[i], kind, nargs, args, base)) return L2_TY_GTYPE_BASE + i;
  if (g_l2_ngtypes >= g_l2_capgtypes) {
    int nc = g_l2_capgtypes ? g_l2_capgtypes * 2 : 16;
    g_l2_gtypes = (L2GType *)realloc(g_l2_gtypes, (size_t)nc * sizeof(L2GType));
    if (!g_l2_gtypes) { fprintf(stderr, "kenga: out of memory\n"); exit(1); }
    g_l2_capgtypes = nc;
  }
  if (kind == 0) snprintf(nm, sizeof(nm), "List<%s>", l2_type_name(args[0]));
  else if (kind == 1) snprintf(nm, sizeof(nm), "Map<%s, %s>", l2_type_name(args[0]), l2_type_name(args[1]));
  else {
    off = (size_t)snprintf(nm, sizeof(nm), "%s<", base ? base->name : "Struct");
    for (i = 0; i < nargs && off + 2 < sizeof(nm); i++)
      off += (size_t)snprintf(nm + off, sizeof(nm) - off, "%s%s", i ? ", " : "", l2_type_name(args[i]));
    snprintf(nm + off, sizeof(nm) - off, ">");
  }
  g_l2_gtypes[g_l2_ngtypes].name = l2_xstrdup(nm);
  g_l2_gtypes[g_l2_ngtypes].kind = kind;
  g_l2_gtypes[g_l2_ngtypes].nargs = nargs;
  for (i = 0; i < nargs && i < 4; i++) g_l2_gtypes[g_l2_ngtypes].args[i] = args[i];
  g_l2_gtypes[g_l2_ngtypes].base = base;
  return L2_TY_GTYPE_BASE + g_l2_ngtypes++;
}
static L2Type l2_make_gtype(int kind, L2Type a, L2Type b) {
  L2Type args[2];
  args[0] = a; args[1] = b;
  return l2_gtype_new(kind, kind == 0 ? 1 : 2, args, NULL);
}
static L2Type l2_make_gstruct(L2Struct *base, const L2Type *args, int nargs) {
  return l2_gtype_new(2, nargs, args, base);
}

static void l2_ir_note_expr(L2Module *m, int start_tok, int end_tok, L2Type ty) {
  L2IrExpr *e;
  if (!g_ir_collect || !g_ir_scope || !m || g_ir_scope_mod != m->id) return;
  if (end_tok <= start_tok || start_tok < 0 || end_tok > m->ntoks) return;
  if (g_ir_nexprs > 0) {
    L2IrExpr *last = &g_ir_exprs[g_ir_nexprs - 1];
    if (last->module_id == m->id && last->start_tok == start_tok && last->end_tok == end_tok &&
        last->type == ty && last->kind == g_ir_scope_kind && strcmp(last->scope, g_ir_scope) == 0) return;
  }
  if (g_ir_nexprs >= g_ir_capexprs) {
    int nc = g_ir_capexprs ? g_ir_capexprs * 2 : 256;
    g_ir_exprs = (L2IrExpr *)realloc(g_ir_exprs, (size_t)nc * sizeof(L2IrExpr));
    if (!g_ir_exprs) { fprintf(stderr, "kenga: out of memory\n"); exit(1); }
    g_ir_capexprs = nc;
  }
  e = &g_ir_exprs[g_ir_nexprs++];
  e->module_id = m->id;
  e->start_tok = start_tok;
  e->end_tok = end_tok;
  e->type = ty;
  e->kind = g_ir_scope_kind;
  e->scope = l2_xstrdup(g_ir_scope);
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
  {
    size_t srclen = strlen(m->src);
    if (len > 0 && txt >= m->src && txt <= m->src + srclen) t->start = (int)(txt - m->src);
    else t->start = (int)srclen;
    t->end = t->start + (int)len;
  }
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
  { int i; for (i = 0; i < g_oop_nstructs; i++) {
      if (strcmp(g_oop_structs[i]->name, name) == 0) {
        if (g_oop_structs[i]->mod != m && !g_oop_structs[i]->exported) {
          l2_error_at(m, tokpos, "OOP-PRIVATE-STRUCT", "struct '%s' is private to module '%s'", name, g_oop_structs[i]->mod->name);
        }
        return L2_TY_STRUCT_BASE + i;
      }
    }
  }
  l2_error_at(m, tokpos, "L2-TYPE-TYPE", "unknown type '%s'", name);
  return L2_TY_UNKNOWN;
}

typedef struct {
  L2Module *m;
  int *pos;
  int pending_gt;
  const char *code;
} L2TypeReader;

static int l2_valid_generic_arg(L2Type t) {
  if (t == L2_TY_I64 || t == L2_TY_F64 || t == L2_TY_STR || t == L2_TY_DYN) return 1;
  if (L2_IS_STRUCT_TY(t) || L2_IS_GTYPE(t) || L2_IS_TPARAM(t)) return 1;
  return 0;
}
static int l2_tp_scope_find(const char *name, L2Type *out) {
  int i;
  for (i = 0; i < g_l2_ntp_scope; i++) {
    if (strcmp(l2_type_name(g_l2_tp_scope[i]), name) == 0) { *out = g_l2_tp_scope[i]; return 1; }
  }
  return 0;
}
static void l2_tp_scope_set(L2Type *params, int n) { g_l2_tp_scope = params; g_l2_ntp_scope = n; }
static L2Trait *l2_trait_by_name(const char *name) {
  int i;
  for (i = 0; i < g_l2_ntraits; i++) if (strcmp(g_l2_traits[i]->name, name) == 0) return g_l2_traits[i];
  return NULL;
}
static L2Func *l2_trait_find_method(L2Trait *tr, const char *name) {
  int i;
  for (i = 0; i < tr->nmethods; i++) if (strcmp(tr->methods[i].name, name) == 0) return &tr->methods[i];
  return NULL;
}
static int l2_struct_implements_trait(L2Struct *st, L2Trait *tr) {
  int i;
  for (i = 0; i < g_l2_ntimpls; i++) if (g_l2_timpls[i].tr == tr && g_l2_timpls[i].st == st) return 1;
  return 0;
}
static L2Type *l2_parse_tparams(L2Module *m, int *pos, const char *code, int *out_n, int delete_tokens, int allow_bounds, L2TraitBound **out_bounds) {
  L2Type *arr = NULL;
  L2TraitBound *bounds = NULL;
  int n = 0, cap = 0, lt, i;
  *out_n = 0;
  if (out_bounds) *out_bounds = NULL;
  if (!l2_tok_is(m, *pos, "<")) return NULL;
  lt = *pos; (*pos)++;
  for (;;) {
    int j; char *name;
    L2TraitBound *bd = NULL;
    if (*pos >= m->ntoks || m->toks[*pos].kind != L2_TOK_IDENT)
      l2_error_at(m, *pos, code, "expected type parameter name");
    if (strcmp(m->toks[*pos].text, ">") == 0)
      l2_error_at(m, *pos, "L2-TYPE-GENERIC-ARITY", "empty type parameter list");
    name = l2_expect_ident(m, pos, code, "type parameter name");
    for (j = 0; j < n; j++) if (strcmp(l2_type_name(arr[j]), name) == 0)
      l2_error_at(m, *pos - 1, "L2-TYPE-GENERIC-ARITY", "duplicate type parameter '%s'", name);
    if (n >= 4) l2_error_at(m, *pos - 1, "L2-TYPE-GENERIC-ARITY", "too many type parameters (max 4)");
    if (n >= cap) { int nc = cap ? cap * 2 : 4; arr = (L2Type *)realloc(arr, (size_t)nc * sizeof(L2Type)); bounds = (L2TraitBound *)realloc(bounds, (size_t)nc * sizeof(L2TraitBound)); cap = nc; }
    arr[n] = l2_make_tparam(name);
    memset(&bounds[n], 0, sizeof(L2TraitBound));
    if (l2_tok_is(m, *pos, ":")) {
      if (!allow_bounds) l2_error_at(m, *pos, "L2-TRAIT-SYNTAX", "trait bounds are supported on generic functions in this slice");
      (*pos)++;
      for (;;) {
        char *tn;
        L2Trait *tr;
        if (*pos >= m->ntoks || m->toks[*pos].kind != L2_TOK_IDENT)
          l2_error_at(m, *pos, "L2-TRAIT-SYNTAX", "expected trait name in bound of '%s'", name);
        tn = l2_expect_ident(m, pos, "L2-TRAIT-SYNTAX", "trait name");
        tr = l2_trait_by_name(tn);
        if (!tr) l2_error_at(m, *pos - 1, "L2-TRAIT-UNKNOWN", "unknown trait '%s' in bound of '%s'", tn, name);
        if (tr->mod != m && !tr->exported) l2_error_at(m, *pos - 1, "L2-TRAIT-UNKNOWN", "trait '%s' is private to module '%s'", tn, tr->mod->name);
        if (bounds[n].n >= 4) l2_error_at(m, *pos - 1, "L2-TRAIT-BOUND", "too many trait bounds on '%s' (max 4)", name);
        bd = &bounds[n];
        bd->list[bd->n++] = tr;
        free(tn);
        if (l2_tok_is(m, *pos, "+")) { (*pos)++; continue; }
        break;
      }
    }
    n++;
    if (l2_tok_is(m, *pos, ",")) { (*pos)++; continue; }
    break;
  }
  if (!l2_tok_is(m, *pos, ">")) l2_error_at(m, *pos, "L2-TYPE-GENERIC-ARITY", "expected '>' closing type parameter list");
  (*pos)++;
  if (delete_tokens) l2_edit_add(m, lt, *pos, "");
  *out_n = n;
  if (out_bounds) *out_bounds = bounds; else free(bounds);
  return arr;
}

static int l2_valid_map_key(L2Type t) { return t == L2_TY_I64 || t == L2_TY_STR; }
static void l2_tr_expect_gt(L2TypeReader *tr) {
  L2Module *m = tr->m;
  int *pos = tr->pos;
  if (tr->pending_gt > 0) { tr->pending_gt--; return; }
  if (l2_tok_is(m, *pos, ">")) { (*pos)++; return; }
  if (l2_tok_is(m, *pos, ">>")) { (*pos)++; tr->pending_gt++; return; }
  l2_error_at(m, *pos < m->ntoks ? *pos : -1, "L2-TYPE-GENERIC-ARITY", "expected '>' closing generic type arguments");
}
static L2Type l2_parse_type_tr(L2TypeReader *tr, int depth) {
  L2Module *m = tr->m;
  int *pos = tr->pos;
  int tok;
  char *name;
  if (depth > 8) l2_error_at(m, *pos < m->ntoks ? *pos : -1, tr->code, "generic type nesting exceeds limit 8");
  if (*pos >= m->ntoks || m->toks[*pos].kind != L2_TOK_IDENT)
    l2_error_at(m, *pos < m->ntoks ? *pos : -1, tr->code, "expected type");
  tok = *pos;
  name = m->toks[tok].text;
  (*pos)++;
  { L2Type tp; if (l2_tp_scope_find(name, &tp)) return tp; }
  { L2Struct *gst = NULL; int i;
    for (i = 0; i < g_oop_nstructs; i++) if (g_oop_structs[i]->ntparams > 0 && strcmp(g_oop_structs[i]->name, name) == 0) { gst = g_oop_structs[i]; break; }
    if (gst) {
      L2Type args[4]; int n = 0;
      if (!l2_tok_is(m, *pos, "<"))
        l2_error_at(m, tok, "L2-TYPE-GENERIC-ARITY", "generic struct '%s' requires %d type argument(s)", name, gst->ntparams);
      (*pos)++;
      for (;;) {
        L2Type a = l2_parse_type_tr(tr, depth + 1);
        if (!l2_valid_generic_arg(a))
          l2_error_at(m, tok, "L2-TYPE-GENERIC-ARG", "type '%s' is not allowed as %s type argument", l2_type_name(a), name);
        if (n >= 4) l2_error_at(m, tok, "L2-TYPE-GENERIC-ARITY", "too many type arguments for '%s'", name);
        args[n++] = a;
        if (l2_tok_is(m, *pos, ",")) { (*pos)++; continue; }
        break;
      }
      l2_tr_expect_gt(tr);
      if (n != gst->ntparams)
        l2_error_at(m, tok, "L2-TYPE-GENERIC-ARITY", "generic struct '%s' expects %d type argument(s), got %d", name, gst->ntparams, n);
      if (gst->mod != m && !gst->exported)
        l2_error_at(m, tok, "OOP-PRIVATE-STRUCT", "struct '%s' is private to module '%s'", name, gst->mod->name);
      return l2_make_gstruct(gst, args, n);
    }
  }
  if (strcmp(name, "List") == 0 || strcmp(name, "Map") == 0) {
    int is_list = (name[0] == 'L');
    L2Type a, b = 0;
    if (!l2_tok_is(m, *pos, "<"))
      l2_error_at(m, tok, "L2-TYPE-GENERIC-ARITY", "generic type '%s' requires %d type argument(s)", name, is_list ? 1 : 2);
    (*pos)++;
    a = l2_parse_type_tr(tr, depth + 1);
    if (!l2_valid_generic_arg(a))
      l2_error_at(m, tok, "L2-TYPE-GENERIC-ARG", "type '%s' is not allowed as %s type argument", l2_type_name(a), name);
    if (is_list) {
      l2_tr_expect_gt(tr);
      return l2_make_gtype(0, a, 0);
    }
    if (!l2_tok_is(m, *pos, ","))
      l2_error_at(m, tok, "L2-TYPE-GENERIC-ARITY", "generic type 'Map' requires 2 type argument(s), got 1");
    (*pos)++;
    b = l2_parse_type_tr(tr, depth + 1);
    if (!l2_valid_generic_arg(b))
      l2_error_at(m, tok, "L2-TYPE-GENERIC-ARG", "type '%s' is not allowed as Map value type", l2_type_name(b));
    l2_tr_expect_gt(tr);
    if (!l2_valid_map_key(a))
      l2_error_at(m, tok, "L2-TYPE-GENERIC-ARG", "Map key type must be i64 or str, got %s", l2_type_name(a));
    return l2_make_gtype(1, a, b);
  }
  return l2_type_from_name(m, tok, name);
}
static L2Type l2_parse_type_edit(L2Module *m, int *pos, const char *code, int add_edit) {
  L2TypeReader tr;
  L2Type t;
  int start = *pos;
  tr.m = m; tr.pos = pos; tr.pending_gt = 0; tr.code = code;
  t = l2_parse_type_tr(&tr, 0);
  if (tr.pending_gt != 0)
    l2_error_at(m, *pos < m->ntoks ? *pos : -1, "L2-TYPE-GENERIC-ARITY", "unexpected extra '>' in generic type");
  if (add_edit && (L2_IS_GTYPE(t) || L2_IS_TPARAM(t))) l2_edit_add(m, start, *pos, l2_backend_type_name(t));
  return t;
}
static L2Type l2_parse_type(L2Module *m, int *pos, const char *code) {
  return l2_parse_type_edit(m, pos, code, 0);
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


static void l2_sappend(char **buf, size_t *len, size_t *cap, const char *text) {
  size_t n = strlen(text);
  if (*len + n + 1 > *cap) {
    size_t nc = *cap ? *cap * 2 : 256;
    while (nc < *len + n + 1) nc *= 2;
    *buf = (char *)realloc(*buf, nc);
    if (!*buf) { fprintf(stderr, "kenga: out of memory\n"); exit(1); }
    *cap = nc;
  }
  memcpy(*buf + *len, text, n + 1);
  *len += n;
}

static void l2_edit_add(L2Module *m, int start, int end, const char *text) {
  if (start >= end) return;
  if (m->nedits >= m->cap_edits) {
    int nc = m->cap_edits ? m->cap_edits * 2 : 16;
    m->edits = (L2Edit *)realloc(m->edits, (size_t)nc * sizeof(L2Edit));
    if (!m->edits) { fprintf(stderr, "kenga: out of memory\n"); exit(1); }
    m->cap_edits = nc;
  }
  m->edits[m->nedits].start = start;
  m->edits[m->nedits].end = end;
  m->edits[m->nedits].text = l2_xstrdup(text);
  m->nedits++;
}

static void l2_ins_add(char ***arr, int pos, const char *text) {
  char *old = (*arr)[pos];
  if (!old) { (*arr)[pos] = l2_xstrdup(text); return; }
  size_t a = strlen(old), b = strlen(text);
  char *nw = (char *)malloc(a + b + 1);
  if (!nw) { fprintf(stderr, "kenga: out of memory\n"); exit(1); }
  memcpy(nw, old, a); memcpy(nw + a, text, b + 1);
  free(old); (*arr)[pos] = nw;
}

static char *l2_copy_fn_name(int sid) {
  char buf[64];
  snprintf(buf, sizeof(buf), "__oop_copy_%d", sid);
  return l2_xstrdup(buf);
}

static void l2_wrap_copy(L2Module *m, L2Type ty, int start, int end) {
  L2Struct *cst;
  int sid;
  char pre[96], post[8];
  if (!l2_is_struct_value_ty(ty) || end <= start) return;
  cst = l2_type_struct(ty);
  sid = l2_struct_id(cst);
  snprintf(pre, sizeof(pre), "__oop_copy_%d(", sid);
  strcpy(post, ")");
  if (start < m->ntoks) l2_ins_add(&m->ins_before, start, pre);
  if (end - 1 < m->ntoks) l2_ins_add(&m->ins_after, end - 1, post);
}

static L2Struct *l2_struct_by_name(const char *name) {
  int i;
  for (i = 0; i < g_oop_nstructs; i++) if (strcmp(g_oop_structs[i]->name, name) == 0) return g_oop_structs[i];
  return NULL;
}
static L2Struct *l2_generic_struct_by_name(const char *name) {
  int i;
  for (i = 0; i < g_oop_nstructs; i++) if (g_oop_structs[i]->ntparams > 0 && strcmp(g_oop_structs[i]->name, name) == 0) return g_oop_structs[i];
  return NULL;
}
static int l2_struct_id(L2Struct *st) {
  int i;
  for (i = 0; i < g_oop_nstructs; i++) if (g_oop_structs[i] == st) return i;
  return -1;
}
static L2SField *l2_field_find(L2Struct *st, const char *name) {
  int i;
  for (i = 0; i < st->nfields; i++) if (strcmp(st->fields[i].name, name) == 0) return &st->fields[i];
  return NULL;
}
static L2Method *l2_method_find(L2Struct *st, const char *name) {
  int i;
  for (i = 0; i < g_oop_nmethods; i++) if (g_oop_methods[i].owner == st && strcmp(g_oop_methods[i].name, name) == 0) return &g_oop_methods[i];
  return NULL;
}

static int l2_fn_is_method(L2Func *f) {
  int i;
  for (i = 0; i < g_oop_nmethods; i++) if (&g_oop_methods[i].sig == f) return 1;
  return 0;
}

static L2Type l2_type_subst(L2Type t, L2Type *from, L2Type *to, int n) {
  int i;
  if (L2_IS_TPARAM(t)) {
    for (i = 0; i < n; i++) if (from[i] == t) return to[i];
    return t;
  }
  if (L2_IS_GTYPE(t)) {
    int k = l2_gtype_kind(t), na = l2_gtype_nargs(t), changed = 0, lim = na < 4 ? na : 4;
    L2Type newargs[4];
    L2Struct *base = l2_gtype_base(t);
    for (i = 0; i < lim; i++) {
      newargs[i] = l2_type_subst(l2_gtype_arg(t, i), from, to, n);
      if (newargs[i] != l2_gtype_arg(t, i)) changed = 1;
    }
    if (!changed) return t;
    return l2_gtype_new(k, lim, newargs, base);
  }
  return t;
}
static L2Type l2_field_type_in(L2Struct *st, L2SField *f, L2Type owner_ty) {
  if (st && st->ntparams > 0 && l2_is_gstruct_ty(owner_ty) && l2_gtype_base(owner_ty) == st) {
    L2Type args[4]; int i, lim = st->ntparams < 4 ? st->ntparams : 4;
    for (i = 0; i < lim; i++) args[i] = l2_gtype_arg(owner_ty, i);
    return l2_type_subst(f->type, st->tparams, args, lim);
  }
  return f->type;
}
static void l2_struct_flatten(L2Module *m, L2Struct *st, int tok) {
  int i, j, total = 0, out = 0;
  if (st->flatten_state == 2) return;
  if (st->flatten_state == 1) l2_error_at(m, tok, "OOP-RECURSIVE-STRUCT", "recursive struct '%s' by value is not allowed", st->name);
  st->flatten_state = 1;
  for (i = 0; i < st->nfields; i++) {
    L2SField *f = &st->fields[i];
    f->first_leaf = total;
    if (l2_is_struct_value_ty(f->type)) {
      L2Struct *ts = l2_type_struct(f->type);
      l2_struct_flatten(m, ts, tok);
      f->leaf_count = ts->nleaves;
    } else {
      f->leaf_count = 1;
    }
    total += f->leaf_count;
  }
  st->nleaves = total;
  st->leaves = (L2Leaf *)calloc((size_t)(total ? total : 1), sizeof(L2Leaf));
  for (i = 0; i < st->nfields; i++) {
    L2SField *f = &st->fields[i];
    if (l2_is_struct_value_ty(f->type)) {
      L2Struct *ts = l2_type_struct(f->type);
      for (j = 0; j < ts->nleaves; j++) {
        L2Type lt = ts->leaves[j].type;
        if (l2_is_gstruct_ty(f->type) && ts->ntparams > 0) {
          L2Type args[4]; int q, lim = ts->ntparams < 4 ? ts->ntparams : 4;
          for (q = 0; q < lim; q++) args[q] = l2_gtype_arg(f->type, q);
          lt = l2_type_subst(lt, ts->tparams, args, lim);
        }
        char bn[32]; snprintf(bn, sizeof(bn), "f%d", out++);
        st->leaves[out - 1].backend = l2_xstrdup(bn);
        st->leaves[out - 1].type = lt;
        st->leaves[out - 1].private_ = 0;
        st->leaves[out - 1].owner = st->mod;
      }
    } else {
      char bn[32]; snprintf(bn, sizeof(bn), "f%d", out++);
      st->leaves[out - 1].backend = l2_xstrdup(bn);
      st->leaves[out - 1].type = f->type;
      st->leaves[out - 1].private_ = f->private_;
      st->leaves[out - 1].owner = st->mod;
    }
  }
  st->flatten_state = 2;
}

static void l2_parse_struct_decl(L2Module *m, int *pos, int exported, int start) {
  char *name;
  L2Struct *st;
  int i;
  if (!l2_tok_is(m, *pos, "struct")) l2_error_at(m, *pos, "OOP-SYNTAX", "expected 'struct'");
  (*pos)++;
  name = l2_expect_ident(m, pos, "OOP-SYNTAX", "struct name");
  if (l2_struct_by_name(name)) {
    l2_error_at(m, start, "OOP-DUP-STRUCT", "duplicate struct '%s'", name);
  }
  st = (L2Struct *)calloc(1, sizeof(L2Struct));
  st->name = name; st->mod = m; st->exported = exported;
  if (l2_tok_is(m, *pos, "<")) st->tparams = l2_parse_tparams(m, pos, "OOP-SYNTAX", &st->ntparams, 0, 0, NULL);
  if (g_oop_nstructs >= g_oop_capstructs) {
    int nc = g_oop_capstructs ? g_oop_capstructs * 2 : 8;
    g_oop_structs = (L2Struct **)realloc(g_oop_structs, (size_t)nc * sizeof(L2Struct *));
    g_oop_capstructs = nc;
  }
  g_oop_structs[g_oop_nstructs++] = st;
  l2_expect_tok(m, pos, "{", "OOP-SYNTAX");
  if (l2_tok_is(m, *pos, "}")) l2_error_at(m, *pos, "OOP-SYNTAX", "struct '%s' must have at least one field", name);
  l2_tp_scope_set(st->tparams, st->ntparams);
  while (1) {
    int priv = 0;
    int ftok; char *fname; L2Type fty; int fspan = *pos;
    if (l2_tok_is(m, *pos, "private")) { priv = 1; (*pos)++; }
    fname = l2_expect_ident(m, pos, "OOP-SYNTAX", "field name");
    if (l2_field_find(st, fname)) l2_error_at(m, *pos - 1, "OOP-DUP-FIELD", "duplicate field '%s' in struct '%s'", fname, name);
    if (!l2_tok_is(m, *pos, ":")) l2_error_at(m, *pos, "OOP-FIELD-TYPE", "field '%s' requires an explicit type", fname);
    (*pos)++;
    if (*pos >= m->ntoks || m->toks[*pos].kind != L2_TOK_IDENT) l2_error_at(m, *pos, "OOP-FIELD-TYPE", "expected type for field '%s'", fname);
    ftok = *pos; (void)ftok;
    fty = l2_parse_type(m, pos, "OOP-FIELD-TYPE");
    st->fields = (L2SField *)realloc(st->fields, (size_t)(st->nfields + 1) * sizeof(L2SField));
    st->fields[st->nfields].name = fname; st->fields[st->nfields].type = fty;
    st->fields[st->nfields].private_ = priv; st->fields[st->nfields].owner = m;
    st->fields[st->nfields].first_leaf = 0; st->fields[st->nfields].leaf_count = 0;
    st->fields[st->nfields].span_start = fspan;
    st->nfields++;
    if (l2_tok_is(m, *pos, ",")) { (*pos)++; continue; }
    break;
  }
  l2_expect_tok(m, pos, "}", "OOP-SYNTAX");
  l2_tp_scope_set(NULL, 0);
  if (l2_tok_is(m, *pos, ";")) (*pos)++;
  st->decl_start = start; st->decl_end = *pos;
  l2_struct_flatten(m, st, start);
  {
    char *out = NULL; size_t len = 0, cap = 0; char tmp[128];
    l2_sappend(&out, &len, &cap, "struct ");
    l2_sappend(&out, &len, &cap, st->name);
    l2_sappend(&out, &len, &cap, " {");
    for (i = 0; i < st->nleaves; i++) {
      if (i) l2_sappend(&out, &len, &cap, ",");
      snprintf(tmp, sizeof(tmp), " %s: %s", st->leaves[i].backend, l2_backend_type_name(st->leaves[i].type));
      l2_sappend(&out, &len, &cap, tmp);
    }
    l2_sappend(&out, &len, &cap, " }");
    l2_edit_add(m, start, *pos, out);
    free(out);
  }
}

static void l2_parse_trait(L2Module *m, int *pos, int exported, int start) {
  L2Trait *tr;
  char *name;
  if (!l2_tok_is(m, *pos, "trait")) l2_error_at(m, *pos, "L2-TRAIT-SYNTAX", "expected 'trait'");
  (*pos)++;
  name = l2_expect_ident(m, pos, "L2-TRAIT-SYNTAX", "trait name");
  if (l2_trait_by_name(name)) l2_error_at(m, start, "L2-TRAIT-DUP", "duplicate trait '%s'", name);
  if (l2_tok_is(m, *pos, "<")) l2_error_at(m, *pos, "L2-TRAIT-SYNTAX", "generic traits are not supported in this slice");
  tr = (L2Trait *)calloc(1, sizeof(L2Trait));
  tr->name = name; tr->mod = m; tr->exported = exported;
  if (g_l2_ntraits >= g_l2_captraits) {
    int nc = g_l2_captraits ? g_l2_captraits * 2 : 8;
    g_l2_traits = (L2Trait **)realloc(g_l2_traits, (size_t)nc * sizeof(L2Trait *));
    if (!g_l2_traits) { fprintf(stderr, "kenga: out of memory\n"); exit(1); }
    g_l2_captraits = nc;
  }
  g_l2_traits[g_l2_ntraits++] = tr;
  l2_expect_tok(m, pos, "{", "L2-TRAIT-SYNTAX");
  while (!l2_tok_is(m, *pos, "}")) {
    L2Func meth;
    L2Type self_tp = l2_make_tparam("Self"), pty;
    int exp = 0, j;
    char *pn = NULL;
    memset(&meth, 0, sizeof(meth));
    if (l2_tok_is(m, *pos, "export")) { exp = 1; (*pos)++; }
    if (!l2_tok_is(m, *pos, "fn")) l2_error_at(m, *pos, "L2-TRAIT-SYNTAX", "expected fn in trait '%s'", tr->name);
    (*pos)++;
    meth.name = l2_expect_ident(m, pos, "L2-TRAIT-SYNTAX", "trait method name");
    meth.line = m->toks[*pos - 1].line;
    if (l2_trait_find_method(tr, meth.name)) l2_error_at(m, *pos - 1, "L2-TRAIT-DUP", "duplicate trait method '%s' in '%s'", meth.name, tr->name);
    if (!l2_tok_is(m, *pos, "(")) l2_error_at(m, *pos, "L2-TRAIT-SIG", "expected '(' for trait method '%s'", meth.name);
    (*pos)++;
    l2_tp_scope_set(&self_tp, 1);
    if (!l2_tok_is(m, *pos, ")")) {
      for (;;) {
        pn = l2_expect_ident(m, pos, "L2-TRAIT-SIG", "parameter name");
        if (!l2_tok_is(m, *pos, ":")) l2_error_at(m, *pos, "L2-TRAIT-SIG", "parameter '%s' requires explicit type", pn);
        (*pos)++;
        if (*pos >= m->ntoks || m->toks[*pos].kind != L2_TOK_IDENT) l2_error_at(m, *pos, "L2-TRAIT-SIG", "expected parameter type");
        pty = l2_parse_type(m, pos, "L2-TRAIT-SIG");
        for (j = 0; j < meth.nparams; j++) if (strcmp(meth.pnames[j], pn) == 0)
          l2_error_at(m, *pos - 1, "L2-TRAIT-SIG", "duplicate parameter '%s' in trait method '%s'", pn, meth.name);
        meth.pnames = (char **)realloc(meth.pnames, (size_t)(meth.nparams + 1) * sizeof(char *));
        meth.ptypes = (L2Type *)realloc(meth.ptypes, (size_t)(meth.nparams + 1) * sizeof(L2Type));
        meth.pnames[meth.nparams] = pn; meth.ptypes[meth.nparams] = pty; meth.nparams++;
        if (l2_tok_is(m, *pos, ",")) { (*pos)++; continue; }
        break;
      }
    }
    l2_expect_tok(m, pos, ")", "L2-TRAIT-SIG");
    if (!l2_tok_is(m, *pos, "->")) l2_error_at(m, *pos, "L2-TRAIT-SIG", "trait method '%s' requires explicit return type", meth.name);
    (*pos)++;
    if (*pos >= m->ntoks || m->toks[*pos].kind != L2_TOK_IDENT) l2_error_at(m, *pos, "L2-TRAIT-SIG", "expected return type for trait method '%s'", meth.name);
    meth.ret = l2_parse_type(m, pos, "L2-TRAIT-SIG");
    l2_tp_scope_set(NULL, 0);
    if (meth.nparams < 1 || strcmp(meth.pnames[0], "self") != 0 || meth.ptypes[0] != self_tp)
      l2_error_at(m, *pos - 1, "L2-TRAIT-SIG", "first parameter of trait method '%s' must be self: Self", meth.name);
    if (l2_tok_is(m, *pos, ";")) (*pos)++;
    else if (!l2_tok_is(m, *pos, "}")) l2_error_at(m, *pos, "L2-TRAIT-SYNTAX", "expected ';' after trait method '%s'", meth.name);
    meth.exported = exp;
    if (tr->nmethods >= tr->cap_methods) {
      int nc = tr->cap_methods ? tr->cap_methods * 2 : 4;
      tr->methods = (L2Func *)realloc(tr->methods, (size_t)nc * sizeof(L2Func));
      if (!tr->methods) { fprintf(stderr, "kenga: out of memory\n"); exit(1); }
      tr->cap_methods = nc;
    }
    tr->methods[tr->nmethods++] = meth;
  }
  (*pos)++;
  if (l2_tok_is(m, *pos, ";")) (*pos)++;
  l2_edit_add(m, start, *pos, "");
}

static void l2_parse_impl(L2Module *m, int *pos, int start) {
  char *tname; L2Struct *st; int body_close;
  L2Type *impl_tp = NULL, target_ty = L2_TY_UNKNOWN;
  int impl_ntp = 0, i;
  L2Trait *trait_impl = NULL;
  if (!l2_tok_is(m, *pos, "impl")) l2_error_at(m, *pos, "OOP-SYNTAX", "expected 'impl'");
  (*pos)++;
  if (l2_tok_is(m, *pos, "<")) {
    impl_tp = l2_parse_tparams(m, pos, "OOP-SYNTAX", &impl_ntp, 0, 0, NULL);
    l2_tp_scope_set(impl_tp, impl_ntp);
  }
  if (*pos < m->ntoks && m->toks[*pos].kind == L2_TOK_IDENT && l2_tok_is(m, *pos + 1, "for")) {
    char *trname = l2_expect_ident(m, pos, "OOP-SYNTAX", "impl trait name");
    L2Trait *tr = l2_trait_by_name(trname);
    if (!tr) l2_error_at(m, *pos - 1, "L2-TRAIT-UNKNOWN", "unknown trait '%s'", trname);
    if (tr->mod != m && !tr->exported) l2_error_at(m, *pos - 1, "L2-TRAIT-UNKNOWN", "trait '%s' is private to module '%s'", trname, tr->mod->name);
    free(trname);
    (*pos)++;
    target_ty = l2_parse_type(m, pos, "OOP-SYNTAX");
    st = l2_type_struct(target_ty);
    if (!st) l2_error_at(m, *pos - 1, "OOP-UNKNOWN-STRUCT", "impl trait target is not a struct");
    tname = st->name;
    if (l2_is_gstruct_ty(target_ty)) {
      if (st->ntparams != impl_ntp) l2_error_at(m, start, "L2-TYPE-GENERIC-ARITY", "impl for '%s' expects %d type parameter(s), got %d", tname, st->ntparams, impl_ntp);
      for (i = 0; i < impl_ntp; i++) {
        if (l2_gtype_arg(target_ty, i) != impl_tp[i])
          l2_error_at(m, start, "OOP-SYNTAX", "impl target must use its declared type parameters in order");
      }
    } else {
      if (impl_ntp > 0) l2_error_at(m, start, "L2-TYPE-GENERIC-ARITY", "non-generic struct '%s' cannot have impl type parameters", tname);
      if (!L2_IS_STRUCT_TY(target_ty)) l2_error_at(m, start, "OOP-SYNTAX", "invalid impl target");
    }
    if (l2_struct_implements_trait(st, tr))
      l2_error_at(m, start, "L2-TRAIT-DUP", "trait '%s' is already implemented for struct '%s'", tr->name, tname);
    trait_impl = tr;
  } else if (*pos < m->ntoks && m->toks[*pos].kind == L2_TOK_IDENT && !l2_tok_is(m, *pos + 1, "<")) {
    tname = l2_expect_ident(m, pos, "OOP-SYNTAX", "impl type name");
    st = l2_struct_by_name(tname);
    if (!st) l2_error_at(m, *pos - 1, "OOP-UNKNOWN-STRUCT", "unknown struct '%s'", tname);
    if (st->ntparams > 0) l2_error_at(m, start, "L2-TYPE-GENERIC-ARITY", "generic struct '%s' requires impl type arguments", tname);
    if (impl_ntp > 0) l2_error_at(m, start, "L2-TYPE-GENERIC-ARITY", "non-generic struct '%s' cannot have impl type parameters", tname);
    target_ty = L2_TY_STRUCT_BASE + l2_struct_id(st);
  } else {
    target_ty = l2_parse_type(m, pos, "OOP-SYNTAX");
    st = l2_type_struct(target_ty);
    if (!st) l2_error_at(m, *pos - 1, "OOP-UNKNOWN-STRUCT", "impl target is not a struct");
    tname = st->name;
    if (!l2_is_gstruct_ty(target_ty)) l2_error_at(m, start, "L2-TYPE-GENERIC-ARITY", "generic impl requires generic struct target");
    if (st->ntparams != impl_ntp) l2_error_at(m, start, "L2-TYPE-GENERIC-ARITY", "impl for '%s' expects %d type parameter(s), got %d", tname, st->ntparams, impl_ntp);
    for (i = 0; i < impl_ntp; i++) {
      if (l2_gtype_arg(target_ty, i) != impl_tp[i])
        l2_error_at(m, start, "OOP-SYNTAX", "impl target must use its declared type parameters in order");
    }
  }
  if (st->mod != m) l2_error_at(m, start, "OOP-IMPL-MODULE", "impl for '%s' must be in its defining module", tname);
  if (!l2_tok_is(m, *pos, "{")) l2_error_at(m, *pos, "OOP-SYNTAX", "expected '{' after impl type");
  (*pos)++;
  l2_edit_add(m, start, *pos, "");
  while (!l2_tok_is(m, *pos, "}")) {
    int mstart = *pos, exp = 0, open_i, close_i, depth, i;
    L2Method meth; char *mn; char *hdr = NULL; size_t hlen = 0, hcap = 0;
    memset(&meth, 0, sizeof(meth));
    if (l2_tok_is(m, *pos, "export")) { exp = 1; (*pos)++; }
    if (!l2_tok_is(m, *pos, "fn")) l2_error_at(m, *pos, "OOP-SYNTAX", "expected method fn in impl '%s'", tname);
    (*pos)++;
    mn = l2_expect_ident(m, pos, "OOP-SYNTAX", "method name");
    if (l2_method_find(st, mn)) l2_error_at(m, mstart, "OOP-DUP-METHOD", "duplicate method '%s' on struct '%s'", mn, tname);
    if (trait_impl && !l2_trait_find_method(trait_impl, mn))
      l2_error_at(m, mstart, "L2-TRAIT-EXTRA", "method '%s' is not declared by trait '%s'", mn, trait_impl->name);
    if (!l2_tok_is(m, *pos, "(")) l2_error_at(m, *pos, "OOP-SYNTAX", "expected '('");
    (*pos)++;
    meth.sig.name = mn;
    meth.sig.exported = 0; /* container method visibility tracked separately */
    meth.sig.tparams = impl_tp; meth.sig.ntparams = impl_ntp;
    meth.name = mn; meth.exported = exp; meth.owner = st; meth.mod = m;
    meth.trait_owner = trait_impl;
    if (!l2_tok_is(m, *pos, ")")) {
      while (1) {
        int ptok; char *pn = l2_expect_ident(m, pos, "OOP-METHOD-SIG", "parameter name");
        if (!l2_tok_is(m, *pos, ":")) l2_error_at(m, *pos, "OOP-METHOD-SIG", "parameter '%s' requires explicit type", pn);
        (*pos)++;
        if (*pos >= m->ntoks || m->toks[*pos].kind != L2_TOK_IDENT) l2_error_at(m, *pos, "OOP-METHOD-SIG", "expected parameter type");
        ptok = *pos; (void)ptok;
        {
          L2Type pty = l2_parse_type(m, pos, "OOP-METHOD-SIG");
          int k;
          for (k = 0; k < meth.sig.nparams; k++) if (strcmp(meth.sig.pnames[k], pn) == 0)
            l2_error_at(m, mstart, "OOP-DUP-FIELD", "duplicate parameter '%s'", pn);
          meth.sig.pnames = (char **)realloc(meth.sig.pnames, (size_t)(meth.sig.nparams + 1) * sizeof(char *));
          meth.sig.ptypes = (L2Type *)realloc(meth.sig.ptypes, (size_t)(meth.sig.nparams + 1) * sizeof(L2Type));
          meth.sig.pnames[meth.sig.nparams] = pn; meth.sig.ptypes[meth.sig.nparams] = pty;
          meth.sig.nparams++;
        }
        if (l2_tok_is(m, *pos, ",")) { (*pos)++; continue; }
        break;
      }
    }
    l2_expect_tok(m, pos, ")", "OOP-SYNTAX");
    if (meth.sig.nparams < 1 || strcmp(meth.sig.pnames[0], "self") != 0 ||
        meth.sig.ptypes[0] != target_ty) {
      l2_error_at(m, mstart, "OOP-METHOD-RECEIVER", "first parameter of method '%s' must be self: %s", mn, tname);
    }
    if (!l2_tok_is(m, *pos, "->")) l2_error_at(m, *pos, "OOP-METHOD-SIG", "method '%s' requires explicit return type", mn);
    (*pos)++;
    if (*pos >= m->ntoks || m->toks[*pos].kind != L2_TOK_IDENT) l2_error_at(m, *pos, "OOP-METHOD-SIG", "expected return type for method '%s'", mn);
    meth.sig.ret = l2_parse_type(m, pos, "OOP-METHOD-SIG");
    if (trait_impl) {
      L2Func *tmeth = l2_trait_find_method(trait_impl, mn);
      L2Type self_tp = l2_make_tparam("Self");
      L2Type sub_from[1], sub_to[1];
      int k, sig_ok = 1;
      sub_from[0] = self_tp; sub_to[0] = target_ty;
      if (!tmeth || meth.sig.nparams != tmeth->nparams) sig_ok = 0;
      else {
        for (k = 0; k < meth.sig.nparams; k++) {
          L2Type want = l2_type_subst(tmeth->ptypes[k], sub_from, sub_to, 1);
          if (!l2_type_equal(meth.sig.ptypes[k], want)) { sig_ok = 0; break; }
        }
        if (!l2_type_equal(meth.sig.ret, l2_type_subst(tmeth->ret, sub_from, sub_to, 1))) sig_ok = 0;
      }
      if (!sig_ok) l2_error_at(m, mstart, "L2-TRAIT-SIG", "method '%s' signature does not match trait '%s'", mn, trait_impl->name);
    }
    if (!l2_tok_is(m, *pos, "{")) l2_error_at(m, *pos, "OOP-SYNTAX", "expected '{' for method '%s'", mn);
    open_i = *pos; depth = 0; close_i = -1;
    while (*pos < m->ntoks) {
      if (l2_tok_is(m, *pos, "{")) depth++;
      else if (l2_tok_is(m, *pos, "}")) { depth--; if (depth == 0) { close_i = *pos; (*pos)++; break; } }
      (*pos)++;
    }
    if (close_i < 0) l2_error_at(m, open_i, "OOP-SYNTAX", "unterminated method '%s'", mn);
    meth.sig.body_l = open_i; meth.sig.body_r = close_i; meth.sig.line = m->toks[mstart].line;
    meth.span_start = mstart; meth.span_end = close_i + 1;
    {
      char b[64]; snprintf(b, sizeof(b), "__oop_m_%d_%s", l2_struct_id(st), mn);
      meth.backend = l2_xstrdup(b);
    }
    if (g_oop_nmethods >= g_oop_capmethods) {
      int nc = g_oop_capmethods ? g_oop_capmethods * 2 : 8;
      g_oop_methods = (L2Method *)realloc(g_oop_methods, (size_t)nc * sizeof(L2Method));
      g_oop_capmethods = nc;
    }
    g_oop_methods[g_oop_nmethods++] = meth;
    l2_sappend(&hdr, &hlen, &hcap, "fn "); l2_sappend(&hdr, &hlen, &hcap, meth.backend); l2_sappend(&hdr, &hlen, &hcap, "(");
    for (i = 0; i < meth.sig.nparams; i++) {
      char tmp[256]; if (i) l2_sappend(&hdr, &hlen, &hcap, ", ");
      snprintf(tmp, sizeof(tmp), "%s: %s", meth.sig.pnames[i], l2_backend_type_name(meth.sig.ptypes[i]));
      l2_sappend(&hdr, &hlen, &hcap, tmp);
    }
    l2_sappend(&hdr, &hlen, &hcap, ") -> "); l2_sappend(&hdr, &hlen, &hcap, l2_backend_type_name(meth.sig.ret));
    l2_sappend(&hdr, &hlen, &hcap, " {");
    l2_edit_add(m, mstart, open_i + 1, hdr);
    free(hdr);
  }
  l2_tp_scope_set(NULL, 0);
  if (trait_impl) {
    int ti;
    for (ti = 0; ti < trait_impl->nmethods; ti++) {
      L2Func *tm = &trait_impl->methods[ti];
      int found = 0, mi;
      for (mi = 0; mi < g_oop_nmethods; mi++) {
        if (g_oop_methods[mi].owner == st && g_oop_methods[mi].trait_owner == trait_impl &&
            strcmp(g_oop_methods[mi].name, tm->name) == 0) { found = 1; break; }
      }
      if (!found) l2_error_at(m, start, "L2-TRAIT-MISSING", "trait impl for '%s' missing method '%s' of trait '%s'", tname, tm->name, trait_impl->name);
    }
    if (g_l2_ntimpls >= g_l2_captimpls) {
      int nc = g_l2_captimpls ? g_l2_captimpls * 2 : 8;
      g_l2_timpls = (L2TraitImpl *)realloc(g_l2_timpls, (size_t)nc * sizeof(L2TraitImpl));
      if (!g_l2_timpls) { fprintf(stderr, "kenga: out of memory\n"); exit(1); }
      g_l2_captimpls = nc;
    }
    g_l2_timpls[g_l2_ntimpls].tr = trait_impl;
    g_l2_timpls[g_l2_ntimpls].st = st;
    g_l2_ntimpls++;
  }
  body_close = *pos;
  l2_edit_add(m, body_close, body_close + 1, "");
  (*pos)++;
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
        imp.span_start = start;
        imp.span_end = *pos;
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
      imp.span_start = start;
      imp.span_end = *pos;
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
  if (l2_tok_is(m, *pos, "<")) {
    fn.tparams = l2_parse_tparams(m, pos, "L2-TYPE-SIG", &fn.ntparams, 1, 1, &fn.tbounds);
    l2_tp_scope_set(fn.tparams, fn.ntparams);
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
      pt = l2_parse_type_edit(m, pos, "L2-TYPE-SIG", 1);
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
  fn.ret = l2_parse_type_edit(m, pos, "L2-TYPE-SIG", 1);
  l2_tp_scope_set(NULL, 0);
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
  fn.decl_start = start;
  fn.decl_end = body_l;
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
  m->ins_before = (char **)calloc((size_t)m->ntoks + 2, sizeof(char *));
  m->ins_after = (char **)calloc((size_t)m->ntoks + 2, sizeof(char *));
  if (!m->skip || !m->ins_before || !m->ins_after) { fprintf(stderr, "kenga: out of memory\n"); exit(1); }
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
      if (l2_tok_is(m, pos + 1, "struct")) { pos++; l2_parse_struct_decl(m, &pos, 1, start); continue; }
      if (l2_tok_is(m, pos + 1, "impl")) { pos++; l2_parse_impl(m, &pos, start); continue; }
      if (l2_tok_is(m, pos + 1, "trait")) { pos++; l2_parse_trait(m, &pos, 1, start); continue; }
      m->skip[pos] = 1;
      pos++;
      if (!l2_tok_is(m, pos, "fn")) {
        l2_error_at(m, pos, "L2-MOD-SYNTAX", "expected fn, struct or impl after export");
      }
      l2_parse_function(m, &pos, 1, start);
      continue;
    }
    if (l2_tok_is(m, pos, "struct")) { l2_parse_struct_decl(m, &pos, 0, start); continue; }
    if (l2_tok_is(m, pos, "impl")) { l2_parse_impl(m, &pos, start); continue; }
    if (l2_tok_is(m, pos, "trait")) { l2_parse_trait(m, &pos, 0, start); continue; }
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
static L2Type l2_expr_or(L2P *p);
static L2Type l2_expr_and(L2P *p);
static L2Type l2_expr_bitor(L2P *p);
static L2Type l2_expr_bitxor(L2P *p);
static L2Type l2_expr_bitand(L2P *p);
static L2Type l2_expr_eq(L2P *p);
static L2Type l2_expr_rel(L2P *p);
static L2Type l2_expr_shift(L2P *p);
static L2Type l2_expr_add(L2P *p);
static L2Type l2_expr_mul(L2P *p);
static L2Type l2_expr_unary(L2P *p);
static L2Type l2_expr_postfix(L2P *p);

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
      { int as = p->pos; L2Type at = l2_expr(p); int ae = p->pos;
        if (l2_is_struct_value_ty(at)) l2_wrap_copy(p->m, at, as, ae);
        out->types[out->n++] = at; }
      if (l2_p_is(p, ",")) { p->pos++; continue; }
      break;
    }
  }
  l2_p_expect(p, ")", "L2-MOD-SYNTAX");
}

static int l2_type_equal(L2Type a, L2Type b) {
  int i, n;
  if (a == b) return 1;
  if (L2_IS_GTYPE(a) && L2_IS_GTYPE(b)) {
    if (l2_gtype_kind(a) != l2_gtype_kind(b)) return 0;
    if (l2_gtype_base(a) != l2_gtype_base(b)) return 0;
    n = l2_gtype_nargs(a);
    if (n != l2_gtype_nargs(b)) return 0;
    for (i = 0; i < n; i++) if (!l2_type_equal(l2_gtype_arg(a, i), l2_gtype_arg(b, i))) return 0;
    return 1;
  }
  return 0;
}
static int l2_unify_param(L2Type pat, L2Type act, L2Func *f, L2Type *to, int *filled) {
  int i;
  if (L2_IS_TPARAM(pat)) {
    for (i = 0; i < f->ntparams; i++) {
      if (f->tparams[i] == pat) {
        if (!filled[i]) { to[i] = act; filled[i] = 1; return 1; }
        return l2_type_equal(to[i], act) || l2_compat(act, to[i]);
      }
    }
    return pat == act;
  }
  if (pat == act) return 1;
  if (L2_IS_GTYPE(pat) && L2_IS_GTYPE(act)) {
    int k;
    if (l2_gtype_kind(pat) != l2_gtype_kind(act) || l2_gtype_base(pat) != l2_gtype_base(act)) return 0;
    if (l2_gtype_nargs(pat) != l2_gtype_nargs(act)) return 0;
    for (k = 0; k < l2_gtype_nargs(pat); k++)
      if (!l2_unify_param(l2_gtype_arg(pat, k), l2_gtype_arg(act, k), f, to, filled)) return 0;
    return 1;
  }
  return l2_compat(act, pat);
}
static int l2_unify_generic(L2Func *f, L2Args *args, L2Type *to, int *filled) {
  int i;
  for (i = 0; i < f->ntparams; i++) { to[i] = L2_TY_UNKNOWN; filled[i] = 0; }
  for (i = 0; i < args->n; i++) {
    if (!l2_unify_param(f->ptypes[i], args->types[i], f, to, filled)) return 0;
  }
  for (i = 0; i < f->ntparams; i++) if (!filled[i]) return 0;
  return 1;
}
static L2Type l2_check_user_call(L2P *p, L2Func *f, const char *label, L2Args *args) {
  int i;
  if (args->n != f->nparams) {
    l2_p_fail(p, "L2-TYPE-ARITY", "function '%s' expects %d argument(s), got %d",
              label, f->nparams, args->n);
  }
  if (f->ntparams > 0) {
    L2Type to[4]; int filled[4], bi;
    if (!l2_unify_generic(f, args, to, filled))
      l2_p_fail(p, "L2-TYPE-GENERIC-ARG", "generic function '%s' argument types do not match its type parameters", label);
    for (bi = 0; bi < f->ntparams; bi++) {
      L2TraitBound *bd = f->tbounds ? &f->tbounds[bi] : NULL;
      int ti;
      if (!bd) continue;
      for (ti = 0; ti < bd->n; ti++) {
        L2Trait *tr = bd->list[ti];
        L2Struct *base = l2_type_struct(to[bi]);
        if (L2_IS_TPARAM(to[bi])) {
          int found = 0, ci, cj;
          L2Func *caller = p->fn;
          if (caller) for (ci = 0; ci < caller->ntparams; ci++) if (caller->tparams[ci] == to[bi] && caller->tbounds)
            for (cj = 0; cj < caller->tbounds[ci].n; cj++) if (caller->tbounds[ci].list[cj] == tr) found = 1;
          if (!found)
            l2_p_fail(p, "L2-TRAIT-BOUND", "type parameter '%s' does not guarantee trait '%s' required by '%s'", l2_type_name(to[bi]), tr->name, label);
          continue;
        }
        if (!base || !l2_struct_implements_trait(base, tr))
          l2_p_fail(p, "L2-TRAIT-BOUND", "type '%s' does not implement trait '%s' required by '%s'", l2_type_name(to[bi]), tr->name, label);
      }
    }
    return l2_type_subst(f->ret, f->tparams, to, f->ntparams);
  }
  for (i = 0; i < args->n; i++) {
    if (!l2_compat(args->types[i], f->ptypes[i])) {
      l2_p_fail(p, "L2-TYPE-ARG", "argument %d of '%s' expects %s, got %s",
                i + 1, label, l2_type_name(f->ptypes[i]), l2_type_name(args->types[i]));
    }
  }
  return f->ret;
}

static int l2_is_num(L2Type t) {
  return t == L2_TY_I64 || t == L2_TY_F64 || t == L2_TY_UNKNOWN || t == L2_TY_DYN;
}

static L2Type l2_check_builtin(L2P *p, const char *name, L2Args *a) {
  int i;
  if (strncmp(name, "json_", 5) == 0 || strncmp(name, "dyn_", 4) == 0) {
    for (i = 0; i < a->n; i++) if (L2_IS_STRUCT_TY(a->types[i]))
      l2_p_fail(p, "OOP-JSON-UNSUPPORTED", "JSON builtins on struct values are not supported in OOP-A");
  }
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
    if (!(a->types[0] == L2_TY_STR || l2_is_list_ty(a->types[0]) || l2_is_map_ty(a->types[0]) ||
          a->types[0] == L2_TY_DYN || a->types[0] == L2_TY_UNKNOWN)) {
      l2_p_fail(p, "L2-TYPE-ARG", "argument 1 of 'len' expects str/list/map, got %s", l2_type_name(a->types[0]));
    }
    return L2_TY_I64;
  }
  if (strcmp(name, "push") == 0) {
    if (a->n != 2) l2_p_fail(p, "L2-TYPE-ARITY", "function 'push' expects 2 argument(s), got %d", a->n);
    if (!(l2_is_list_ty(a->types[0]) || a->types[0] == L2_TY_UNKNOWN)) {
      l2_p_fail(p, "L2-TYPE-ARG", "argument 1 of 'push' expects list, got %s", l2_type_name(a->types[0]));
    }
    if (L2_IS_GTYPE(a->types[0]) && l2_gtype_kind(a->types[0]) == 0) {
      L2Type elem = l2_gtype_a(a->types[0]);
      if (!l2_compat(a->types[1], elem)) {
        l2_p_fail(p, "L2-TYPE-COL-ELEM", "push to %s expects %s element, got %s",
                  l2_type_name(a->types[0]), l2_type_name(elem), l2_type_name(a->types[1]));
      }
      return a->types[0];
    }
    return L2_TY_LIST;
  }
  if (strcmp(name, "slice") == 0) {
    if (a->n != 3) l2_p_fail(p, "L2-TYPE-ARITY", "function 'slice' expects 3 argument(s), got %d", a->n);
    if (!(a->types[0] == L2_TY_STR || l2_is_list_ty(a->types[0]) || a->types[0] == L2_TY_UNKNOWN)) {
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
    if (!(l2_is_map_ty(a->types[0]) || a->types[0] == L2_TY_UNKNOWN || a->types[0] == L2_TY_DYN)) {
      l2_p_fail(p, "L2-TYPE-ARG", "argument 1 of 'map_set' expects map, got %s", l2_type_name(a->types[0]));
    }
    if (L2_IS_GTYPE(a->types[0]) && l2_gtype_kind(a->types[0]) == 1) {
      L2Type kt = l2_gtype_a(a->types[0]), vt = l2_gtype_b(a->types[0]);
      if (!l2_compat(a->types[1], kt)) {
        l2_p_fail(p, "L2-TYPE-COL-KEY", "map_set on %s expects %s key, got %s",
                  l2_type_name(a->types[0]), l2_type_name(kt), l2_type_name(a->types[1]));
      }
      if (!l2_compat(a->types[2], vt)) {
        l2_p_fail(p, "L2-TYPE-COL-VALUE", "map_set on %s expects %s value, got %s",
                  l2_type_name(a->types[0]), l2_type_name(vt), l2_type_name(a->types[2]));
      }
      return a->types[0];
    }
    return L2_TY_MAP;
  }
  if (strcmp(name, "map_get") == 0) {
    if (a->n != 2) l2_p_fail(p, "L2-TYPE-ARITY", "function 'map_get' expects 2 argument(s), got %d", a->n);
    if (!(l2_is_map_ty(a->types[0]) || a->types[0] == L2_TY_UNKNOWN || a->types[0] == L2_TY_DYN)) {
      l2_p_fail(p, "L2-TYPE-ARG", "argument 1 of 'map_get' expects map, got %s", l2_type_name(a->types[0]));
    }
    if (L2_IS_GTYPE(a->types[0]) && l2_gtype_kind(a->types[0]) == 1) {
      L2Type kt = l2_gtype_a(a->types[0]);
      if (!l2_compat(a->types[1], kt)) {
        l2_p_fail(p, "L2-TYPE-COL-KEY", "map_get on %s expects %s key, got %s",
                  l2_type_name(a->types[0]), l2_type_name(kt), l2_type_name(a->types[1]));
      }
      return l2_gtype_b(a->types[0]);
    }
    return L2_TY_UNKNOWN;
  }
  if (strcmp(name, "map_has") == 0) {
    if (a->n != 2) l2_p_fail(p, "L2-TYPE-ARITY", "function 'map_has' expects 2 argument(s), got %d", a->n);
    if (!(l2_is_map_ty(a->types[0]) || a->types[0] == L2_TY_UNKNOWN || a->types[0] == L2_TY_DYN)) {
      l2_p_fail(p, "L2-TYPE-ARG", "argument 1 of 'map_has' expects map, got %s", l2_type_name(a->types[0]));
    }
    if (L2_IS_GTYPE(a->types[0]) && l2_gtype_kind(a->types[0]) == 1) {
      L2Type kt = l2_gtype_a(a->types[0]);
      if (!l2_compat(a->types[1], kt)) {
        l2_p_fail(p, "L2-TYPE-COL-KEY", "map_has on %s expects %s key, got %s",
                  l2_type_name(a->types[0]), l2_type_name(kt), l2_type_name(a->types[1]));
      }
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


static void l2_expr_struct_lit_body(L2P *p, L2Struct *st, L2Type owner_inst, L2Leaf *ctx, int ctxn, int nested) {
  L2Module *m = p->m;
  unsigned char seen[128]; int i;
  if (st->nfields > 128) l2_p_fail(p, "OOP-SYNTAX", "struct '%s' has too many fields", st->name);
  memset(seen, 0, sizeof(seen));
  if (l2_p_is(p, "}")) l2_p_fail(p, "OOP-MISSING-FIELD", "struct literal '%s' is empty", st->name);
  while (1) {
    int label_pos = p->pos;
    char *fn = l2_expect_ident(m, &p->pos, "OOP-SYNTAX", "field name in struct literal");
    L2SField *f = l2_field_find(st, fn);
    L2Type ft;
    if (!f) l2_p_fail(p, "OOP-UNKNOWN-FIELD", "unknown field '%s' in struct '%s'", fn, st->name);
    if (seen[f - st->fields]) l2_p_fail(p, "OOP-DUP-FIELD", "duplicate field '%s' in struct literal '%s'", fn, st->name);
    if (f->private_ && f->owner != m) l2_p_fail(p, "OOP-PRIVATE-FIELD", "field '%s' of struct '%s' is private", fn, st->name);
    seen[f - st->fields] = 1;
    l2_p_expect(p, ":", "OOP-SYNTAX");
    ft = l2_field_type_in(st, f, owner_inst);
    if (l2_type_struct(ft) != NULL) {
      int inner_start;
      L2Struct *ist;
      if (p->pos >= p->end || m->toks[p->pos].kind != L2_TOK_IDENT) l2_p_fail(p, "OOP-FIELD-TYPE", "nested field '%s' requires struct literal", fn);
      {
        int tt = l2_parse_type(m, &p->pos, "OOP-FIELD-TYPE");
        if (!l2_type_equal(tt, ft)) l2_p_fail(p, "OOP-FIELD-TYPE", "field '%s' expects %s, got %s", fn, l2_type_name(ft), l2_type_name(tt));
      }
      l2_p_expect(p, "{", "OOP-SYNTAX");
      inner_start = p->pos;
      l2_edit_add(m, label_pos, inner_start, "");
      ist = l2_type_struct(ft);
      l2_expr_struct_lit_body(p, ist, ft, ctx + f->first_leaf, f->leaf_count, 1);
      if (!l2_p_is(p, "}")) l2_p_fail(p, "OOP-SYNTAX", "expected '}' closing nested literal");
      { int ci = p->pos; l2_edit_add(m, ci, ci + 1, ""); p->pos++; }
    } else {
      int vs = p->pos; L2Type vt;
      l2_edit_add(m, label_pos, label_pos + 1, ctx[f->first_leaf].backend);
      vt = l2_expr(p);
      if (!l2_compat(vt, ft)) {
        l2_p_fail(p, "OOP-FIELD-TYPE", "field '%s' of '%s' expects %s, got %s", fn, st->name, l2_type_name(ft), l2_type_name(vt));
      }
      if (l2_is_struct_value_ty(vt)) l2_wrap_copy(m, vt, vs, p->pos);
    }
    if (l2_p_is(p, ",")) { p->pos++; continue; }
    break;
  }
  for (i = 0; i < st->nfields; i++) if (!seen[i]) l2_p_fail(p, "OOP-MISSING-FIELD", "struct literal '%s' missing field '%s'", st->name, st->fields[i].name);
  if (nested) {
    /* caller consumes '}', we record removal there; see below */
  }
}

static L2Type l2_parse_struct_literal_at_brace(L2P *p, L2Struct *st, L2Type owner_inst) {
  int close_idx;
  l2_p_expect(p, "{", "OOP-SYNTAX");
  l2_expr_struct_lit_body(p, st, owner_inst, st->leaves, st->nleaves, 0);
  if (!l2_p_is(p, "}")) l2_p_fail(p, "OOP-SYNTAX", "expected '}' closing struct literal");
  close_idx = p->pos;
  p->pos++;
  (void)close_idx;
  return owner_inst;
}

/* parse full literal starting at type ident; pos at ident */
static L2Type l2_parse_struct_literal(L2P *p, L2Struct *st, L2Type owner_inst) {
  p->pos++; /* type name */
  return l2_parse_struct_literal_at_brace(p, st, owner_inst);
}

/* parse nested literal body from after its '{'; removes its closing '}' */
static L2Type l2_parse_nested_literal(L2P *p, L2Struct *st, L2Type owner_inst, L2Leaf *ctx, int ctxn) {
  L2Module *m = p->m;
  int close_idx;
  l2_expr_struct_lit_body(p, st, owner_inst, ctx, ctxn, 1);
  if (!l2_p_is(p, "}")) l2_p_fail(p, "OOP-SYNTAX", "expected '}' closing nested literal");
  close_idx = p->pos;
  l2_edit_add(m, close_idx, close_idx + 1, "");
  p->pos++;
  return owner_inst;
}

static L2Type l2_method_subst(L2Func *sig, L2Type owner_ty, L2Type t) {
  if (sig->ntparams > 0 && l2_is_gstruct_ty(owner_ty) && l2_gtype_nargs(owner_ty) >= sig->ntparams) {
    L2Type to[4]; int i;
    for (i = 0; i < sig->ntparams && i < 4; i++) to[i] = l2_gtype_arg(owner_ty, i);
    return l2_type_subst(t, sig->tparams, to, sig->ntparams);
  }
  return t;
}

/* Field/method chain on a simple struct variable. pos is after base identifier. */
static L2Type l2_struct_chain(L2P *p, int base_pos, const char *base_name, L2Type base_ty) {
  L2Module *m = p->m;
  int first_dot = p->pos;
  int offset = 0;
  L2Struct *base_st = l2_type_struct(base_ty);
  L2Type cur = base_ty;
  if (!base_st) l2_p_fail(p, "OOP-METHOD-RECEIVER", "field/method access requires a struct value, not %s", l2_type_name(base_ty));
  while (l2_tok_is(m, p->pos, ".")) {
    int dot = p->pos;
    int mem_pos;
    char *mem;
    L2Struct *st;
    L2SField *f;
    p->pos++;
    mem_pos = p->pos;
    if (p->pos >= p->end || m->toks[p->pos].kind != L2_TOK_IDENT)
      l2_p_fail(p, "OOP-UNKNOWN-FIELD", "expected field or method name");
    mem = m->toks[p->pos].text;
    p->pos++;
    st = l2_type_struct(cur);
    if (!st) l2_p_fail(p, "OOP-FIELD-TYPE", "member '%s' requires a struct value, not %s", mem, l2_type_name(cur));
    if (l2_tok_is(m, p->pos, "(")) {
      L2Method *meth;
      L2Args args;
      int args_start = p->pos + 1;
      int after;
      char *repl; char pre[512];
      if (dot != first_dot) l2_p_fail(p, "OOP-METHOD-RECEIVER", "method receiver must be a struct variable or self");
      meth = l2_method_find(st, mem);
      if (!meth) l2_p_fail(p, "OOP-UNKNOWN-METHOD", "unknown method '%s' on struct '%s'", mem, st->name);
      if (meth->mod != m && !meth->exported) l2_p_fail(p, "OOP-PRIVATE-METHOD", "method '%s' on '%s' is private", mem, st->name);
      l2_parse_args(p, &args);
      after = p->pos;
      if (args.n != meth->sig.nparams - 1) l2_p_fail(p, "OOP-METHOD-ARITY", "method '%s' expects %d argument(s), got %d", mem, meth->sig.nparams - 1, args.n);
      { int ai2; for (ai2 = 0; ai2 < args.n; ai2++) { L2Type want = l2_method_subst(&meth->sig, cur, meth->sig.ptypes[ai2 + 1]); if (!l2_compat(args.types[ai2], want)) l2_p_fail(p, "OOP-METHOD-ARG", "argument %d of method '%s' expects %s, got %s", ai2 + 1, mem, l2_type_name(want), l2_type_name(args.types[ai2])); } }
      if (strcmp(base_name, "self") == 0) {
        snprintf(pre, sizeof(pre), "%s(%s", meth->backend, base_name);
      } else {
        snprintf(pre, sizeof(pre), "%s(__oop_copy_%d(%s)", meth->backend, l2_struct_id(st), base_name);
      }
      if (args.n == 0) {
        char text[640]; snprintf(text, sizeof(text), "%s)", pre);
        l2_edit_add(m, base_pos, after, text);
        return l2_method_subst(&meth->sig, cur, meth->sig.ret);
      } else {
        char text[640]; snprintf(text, sizeof(text), "%s,", pre);
        repl = l2_xstrdup(text);
        l2_edit_add(m, base_pos, args_start, repl);
        free(repl);
        return l2_method_subst(&meth->sig, cur, meth->sig.ret);
      }
    }
    f = l2_field_find(st, mem);
    if (!f) l2_p_fail(p, "OOP-UNKNOWN-FIELD", "unknown field '%s' in struct '%s'", mem, st->name);
    if (f->private_ && f->owner != m) l2_p_fail(p, "OOP-PRIVATE-FIELD", "field '%s' of struct '%s' is private", mem, st->name);
    offset += f->first_leaf;
    { L2Type ft = l2_field_type_in(st, f, cur);
      if (l2_type_struct(ft) != NULL) {
        if (!l2_tok_is(m, p->pos, ".")) l2_p_fail(p, "OOP-FIELD-TYPE", "nested field '%s' must be accessed through a leaf field", mem);
        cur = ft;
        continue;
      } else {
        char text[96];
        snprintf(text, sizeof(text), ".%s", base_st->leaves[offset].backend);
        l2_edit_add(m, first_dot, p->pos, text);
        return ft;
      }
    }
  }
  l2_p_fail(p, "OOP-UNKNOWN-FIELD", "expected field access after '%s'", base_name);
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
      if (strcmp(name, "list_new") == 0 || (strcmp(name, "map_new") == 0 && l2_tok_is(m, p->pos + 1, "<"))) {
        int is_list = (strcmp(name, "list_new") == 0);
        int ctor_start = p->pos;
        int cpos = p->pos + 1;
        L2TypeReader tr;
        L2Type a, b = 0, made;
        tr.m = m; tr.pos = &cpos; tr.pending_gt = 0; tr.code = "L2-TYPE-GENERIC-ARITY";
        if (!l2_tok_is(m, cpos, "<"))
          l2_p_fail(p, "L2-TYPE-GENERIC-ARITY", "%s requires %d explicit type argument(s)", name, is_list ? 1 : 2);
        cpos++;
        a = l2_parse_type_tr(&tr, 1);
        if (!l2_valid_generic_arg(a))
          l2_p_fail(p, "L2-TYPE-GENERIC-ARG", "type '%s' is not allowed as %s type argument", l2_type_name(a), name);
        if (is_list) {
          l2_tr_expect_gt(&tr);
          made = l2_make_gtype(0, a, 0);
        } else {
          if (!l2_tok_is(m, cpos, ","))
            l2_p_fail(p, "L2-TYPE-GENERIC-ARITY", "map_new requires exactly 2 type arguments");
          cpos++;
          b = l2_parse_type_tr(&tr, 1);
          if (!l2_valid_generic_arg(b))
            l2_p_fail(p, "L2-TYPE-GENERIC-ARG", "type '%s' is not allowed as Map value type", l2_type_name(b));
          l2_tr_expect_gt(&tr);
          if (!l2_valid_map_key(a))
            l2_p_fail(p, "L2-TYPE-GENERIC-ARG", "Map key type must be i64 or str, got %s", l2_type_name(a));
          made = l2_make_gtype(1, a, b);
        }
        if (tr.pending_gt != 0)
          l2_p_fail(p, "L2-TYPE-GENERIC-ARITY", "unexpected extra '>' in %s type arguments", name);
        if (!l2_tok_is(m, cpos, "(") || !l2_tok_is(m, cpos + 1, ")"))
          l2_p_fail(p, "L2-MOD-SYNTAX", "%s type arguments must be followed by '()'", name);
        cpos += 2;
        l2_edit_add(m, ctor_start, cpos, is_list ? "[]" : "map_new()");
        p->pos = cpos;
        return made;
      }
      if (l2_tok_is(m, p->pos + 1, "{") || (l2_tok_is(m, p->pos + 1, "<") && l2_generic_struct_by_name(name))) {
        L2Struct *lst = l2_struct_by_name(name);
        if (lst && lst->ntparams == 0 && l2_tok_is(m, p->pos + 1, "{")) {
          if (lst->mod != m && !lst->exported)
            l2_p_fail(p, "OOP-PRIVATE-STRUCT", "struct '%s' is private to module '%s'", name, lst->mod->name);
          return l2_parse_struct_literal(p, lst, L2_TY_STRUCT_BASE + l2_struct_id(lst));
        }
        if (lst && lst->ntparams > 0 && l2_tok_is(m, p->pos + 1, "<")) {
          int ctor_start = p->pos;
          int cpos = p->pos + 1;
          L2TypeReader tr;
          L2Type args[4]; int nargs = 0, made;
          tr.m = m; tr.pos = &cpos; tr.pending_gt = 0; tr.code = "L2-TYPE-GENERIC-ARITY";
          cpos++;
          for (;;) {
            L2Type a = l2_parse_type_tr(&tr, 1);
            if (!l2_valid_generic_arg(a))
              l2_p_fail(p, "L2-TYPE-GENERIC-ARG", "type '%s' is not allowed as %s type argument", l2_type_name(a), name);
            if (nargs >= 4) l2_p_fail(p, "L2-TYPE-GENERIC-ARITY", "too many type arguments for '%s'", name);
            args[nargs++] = a;
            if (l2_tok_is(m, cpos, ",")) { cpos++; continue; }
            break;
          }
          l2_tr_expect_gt(&tr);
          if (tr.pending_gt != 0)
            l2_p_fail(p, "L2-TYPE-GENERIC-ARITY", "unexpected extra '>' in %s type arguments", name);
          if (nargs != lst->ntparams)
            l2_p_fail(p, "L2-TYPE-GENERIC-ARITY", "generic struct '%s' expects %d type argument(s), got %d", name, lst->ntparams, nargs);
          if (lst->mod != m && !lst->exported)
            l2_p_fail(p, "OOP-PRIVATE-STRUCT", "struct '%s' is private to module '%s'", name, lst->mod->name);
          if (!l2_tok_is(m, cpos, "{"))
            l2_p_fail(p, "OOP-SYNTAX", "expected '{' for generic struct literal '%s'", name);
          if (tr.pending_gt != 0)
            l2_p_fail(p, "L2-TYPE-GENERIC-ARITY", "unexpected extra '>' in generic struct literal");
          made = l2_make_gstruct(lst, args, nargs);
          l2_edit_add(m, ctor_start, cpos, lst->name);
          p->pos = cpos;
          return l2_parse_struct_literal_at_brace(p, lst, made);
        }
      }
      if (l2_tok_is(m, p->pos + 1, ".")) {
        L2Var *sv = l2_var_find(p, name);
        if (sv && l2_is_struct_value_ty(sv->type)) {
          int bp = p->pos;
          p->pos++;
          return l2_struct_chain(p, bp, name, sv->type);
        }
        if (sv) l2_p_fail(p, "OOP-METHOD-RECEIVER", "field/method access requires a struct value, not %s", l2_type_name(sv->type));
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
          char label[256]; L2Type call_ret;
          snprintf(label, sizeof(label), "%s::%s", name, member);
          call_ret = l2_check_user_call(p, f, label, &args);
          free(member);
          return call_ret;
        }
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
          return l2_check_user_call(p, target, name, &args);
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

static L2Type l2_expr_postfix_i(L2P *p) {
  L2Type ty = l2_expr_primary(p);
  while (l2_p_is(p, "[")) {
    L2Type idx;
    p->pos++;
    idx = l2_expr(p);
    l2_p_expect(p, "]", "L2-MOD-SYNTAX");
    if (!l2_compat(idx, L2_TY_I64)) l2_p_fail(p, "L2-TYPE-ARG", "index expects i64, got %s", l2_type_name(idx));
    if (L2_IS_GTYPE(ty) && l2_gtype_kind(ty) == 0) ty = l2_gtype_a(ty);
    else if (L2_IS_GTYPE(ty) && l2_gtype_kind(ty) == 1)
      l2_p_fail(p, "L2-TYPE-COL-ARG", "typed %s must be read with map_get, not []", l2_type_name(ty));
    else if (ty == L2_TY_STR) ty = L2_TY_STR;
    else if (ty == L2_TY_LIST || ty == L2_TY_MAP || ty == L2_TY_DYN || ty == L2_TY_UNKNOWN) ty = L2_TY_UNKNOWN;
    else l2_p_fail(p, "L2-TYPE-OP", "cannot index value of type %s", l2_type_name(ty));
  }
  return ty;
}

static L2Type l2_expr_unary_i(L2P *p) {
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

static L2Type l2_expr_mul_i(L2P *p) {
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

static L2Type l2_expr_add_i(L2P *p) {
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

static L2Type l2_expr_shift_i(L2P *p) {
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

static L2Type l2_expr_rel_i(L2P *p) {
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

static L2Type l2_expr_eq_i(L2P *p) {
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

static L2Type l2_expr_bitand_i(L2P *p) {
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

static L2Type l2_expr_bitxor_i(L2P *p) {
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

static L2Type l2_expr_bitor_i(L2P *p) {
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

static L2Type l2_expr_and_i(L2P *p) {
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

static L2Type l2_expr_or_i(L2P *p) {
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

static L2Type l2_expr_i(L2P *p) {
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

static L2Type l2_ir_expr_ret(L2Module *m, int st, int en, L2Type t) {
  l2_ir_note_expr(m, st, en, t);
  return t;
}
#define L2_IR_WRAP_EXPR(name, inner) \
  static L2Type name(L2P *p) { int st = p->pos; L2Type t = inner(p); return l2_ir_expr_ret(p->m, st, p->pos, t); }
L2_IR_WRAP_EXPR(l2_expr_postfix, l2_expr_postfix_i)
L2_IR_WRAP_EXPR(l2_expr_unary, l2_expr_unary_i)
L2_IR_WRAP_EXPR(l2_expr_mul, l2_expr_mul_i)
L2_IR_WRAP_EXPR(l2_expr_add, l2_expr_add_i)
L2_IR_WRAP_EXPR(l2_expr_shift, l2_expr_shift_i)
L2_IR_WRAP_EXPR(l2_expr_rel, l2_expr_rel_i)
L2_IR_WRAP_EXPR(l2_expr_eq, l2_expr_eq_i)
L2_IR_WRAP_EXPR(l2_expr_bitand, l2_expr_bitand_i)
L2_IR_WRAP_EXPR(l2_expr_bitxor, l2_expr_bitxor_i)
L2_IR_WRAP_EXPR(l2_expr_bitor, l2_expr_bitor_i)
L2_IR_WRAP_EXPR(l2_expr_and, l2_expr_and_i)
L2_IR_WRAP_EXPR(l2_expr_or, l2_expr_or_i)
L2_IR_WRAP_EXPR(l2_expr, l2_expr_i)
#undef L2_IR_WRAP_EXPR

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
  if (l2_tok_is(m, p->pos, ".")) {
    L2Var *bv = l2_var_find(p, base_name);
    if (bv && l2_is_struct_value_ty(bv->type)) {
      int first_dot = p->pos, offset = 0;
      L2Type cur = bv->type, final_ft = L2_TY_UNKNOWN;
      L2SField *final_f = NULL;
      while (l2_tok_is(m, p->pos, ".")) {
        char *mem; L2Struct *st; L2SField *f;
        p->pos++;
        if (p->pos >= p->end || m->toks[p->pos].kind != L2_TOK_IDENT) { p->pos = save; return 0; }
        mem = m->toks[p->pos].text; p->pos++;
        if (l2_tok_is(m, p->pos, "(")) { p->pos = save; return 0; }
        st = l2_type_struct(cur);
        if (!st) l2_p_fail(p, "OOP-FIELD-TYPE", "field '%s' requires a struct value, not %s", mem, l2_type_name(cur));
        f = l2_field_find(st, mem);
        if (!f) l2_p_fail(p, "OOP-UNKNOWN-FIELD", "unknown field '%s' in struct '%s'", mem, st->name);
        if (f->private_ && f->owner != m) l2_p_fail(p, "OOP-PRIVATE-FIELD", "field '%s' of struct '%s' is private", mem, st->name);
        offset += f->first_leaf;
        { L2Type ft = l2_field_type_in(st, f, cur);
          if (l2_type_struct(ft) != NULL) {
            if (!l2_tok_is(m, p->pos, ".")) l2_p_fail(p, "OOP-FIELD-TYPE", "nested field '%s' cannot be assigned as a whole in OOP-A", mem);
            cur = ft; continue;
          }
          final_f = f; final_ft = ft; cur = ft; break;
        }
      }
      if (!final_f || !l2_is_assign_op(m->toks[p->pos].text)) { p->pos = save; return 0; }
      {
        const char *op = m->toks[p->pos].text;
        L2Type rhs; int rs, re; char text[96];
        L2Struct *base_st = l2_type_struct(bv->type);
        snprintf(text, sizeof(text), ".%s", base_st->leaves[offset].backend);
        l2_edit_add(m, first_dot, p->pos - 0, text); /* end adjusted below */
        /* replace from first_dot through last field token (before assign op) */
        m->edits[m->nedits - 1].end = p->pos;
        p->pos++;
        rs = p->pos; rhs = l2_expr(p); re = p->pos;
        if (strcmp(op, "=") != 0) l2_p_fail(p, "L2-TYPE-OP", "field assignment only supports '=' in OOP-A");
        if (!l2_compat(rhs, final_ft)) {
          l2_p_fail(p, "OOP-FIELD-TYPE", "field '%s' expects %s, got %s", final_f->name, l2_type_name(final_ft), l2_type_name(rhs));
        }
        if (l2_is_struct_value_ty(rhs)) l2_wrap_copy(m, rhs, rs, re);
        return 1;
      }
    }
  }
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
    int rs, re;
    p->pos++;
    rs = p->pos; rhs = l2_expr(p); re = p->pos;
    var = l2_var_find(p, base_name);
    if (var && !indexed && strcmp(op, "=") == 0 && l2_is_struct_value_ty(var->type)) l2_wrap_copy(m, var->type, rs, re);
    if (!var) l2_p_fail(p, "L2-TYPE-UNKNOWN", "unknown identifier '%s'", base_name);
    if (indexed) {
      if (!(l2_is_list_ty(var->type) || l2_is_map_ty(var->type) || var->type == L2_TY_STR ||
            var->type == L2_TY_UNKNOWN || var->type == L2_TY_DYN)) {
        l2_p_fail(p, "L2-TYPE-OP", "cannot index-assign value of type %s", l2_type_name(var->type));
      }
      if (L2_IS_GTYPE(var->type) && l2_gtype_kind(var->type) == 0) {
        L2Type elem = l2_gtype_a(var->type);
        if (!l2_compat(rhs, elem)) {
          l2_p_fail(p, "L2-TYPE-COL-ELEM", "assignment to '%s' index expects %s, got %s",
                    base_name, l2_type_name(elem), l2_type_name(rhs));
        }
        if (strcmp(op, "=") != 0) l2_p_fail(p, "L2-TYPE-COL-OP", "indexed assignment on %s only supports '='", l2_type_name(var->type));
      }
      if (L2_IS_GTYPE(var->type) && l2_gtype_kind(var->type) == 1) {
        l2_p_fail(p, "L2-TYPE-COL-ARG", "typed %s must be updated with map_set, not []", l2_type_name(var->type));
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
      ann = l2_parse_type_edit(m, &p->pos, "L2-TYPE-LET", 1);
      has_ann = 1;
    }
    l2_p_expect(p, "=", "L2-MOD-SYNTAX");
    { int rs = p->pos; rhs = l2_expr(p); int re = p->pos; (void)rs; (void)re;
      if (has_ann && !l2_compat(rhs, ann)) {
        l2_p_fail(p, "L2-TYPE-LET", "variable '%s' expects %s, got %s",
                  name, l2_type_name(ann), l2_type_name(rhs));
      }
      if (l2_is_struct_value_ty(has_ann ? ann : rhs)) l2_wrap_copy(m, has_ann ? ann : rhs, rs, re);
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
    { int rs = p->pos; t = l2_expr(p); int re = p->pos;
      if (!l2_compat(t, p->fn->ret)) {
        l2_error_at(m, rtok, l2_fn_is_method(p->fn) ? "OOP-METHOD-RETURN" : "L2-TYPE-RETURN",
                    "return type mismatch in '%s': expected %s, got %s",
                    p->fn->name, l2_type_name(p->fn->ret), l2_type_name(t));
      }
      if (l2_is_struct_value_ty(t)) l2_wrap_copy(m, t, rs, re);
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
      if (L2_IS_GTYPE(start) && l2_gtype_kind(start) == 0) {
        l2_var_add(p, vn, l2_gtype_a(start));
      } else {
        if (!(start == L2_TY_LIST || start == L2_TY_DYN || start == L2_TY_UNKNOWN)) {
          l2_p_fail(p, "L2-TYPE-ARG", "for-in expects list, got %s", l2_type_name(start));
        }
        l2_var_add(p, vn, L2_TY_UNKNOWN);
      }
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
  l2_tp_scope_set(f->tparams, f->ntparams);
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
  l2_tp_scope_set(NULL, 0);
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

static char *l2_mangle(L2Module *m, const char *name);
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
    for (fi = 0; fi < m->nfuncs; fi++) {
      char *sc = l2_mangle(m, m->funcs[fi].name);
      g_ir_scope = sc; g_ir_scope_kind = 0; g_ir_scope_mod = m->id;
      l2_check_func_body(m, &m->funcs[fi]);
      free(sc); g_ir_scope = NULL; g_ir_scope_mod = -1;
    }
  }
  for (mi = 0; mi < g_oop_nmethods; mi++) {
    g_ir_scope = g_oop_methods[mi].backend; g_ir_scope_kind = 1; g_ir_scope_mod = g_oop_methods[mi].mod->id;
    l2_check_func_body(g_oop_methods[mi].mod, &g_oop_methods[mi].sig);
    g_ir_scope = NULL; g_ir_scope_mod = -1;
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
  int i, ei = 0, ns;
  L2Edit *ed = m->edits;
  int ne = m->nedits;
  /* insertion sort edits by start */
  for (i = 1; i < ne; i++) {
    L2Edit key = ed[i]; int j = i - 1;
    while (j >= 0 && ed[j].start > key.start) { ed[j + 1] = ed[j]; j--; }
    ed[j + 1] = key;
  }
  i = 0;
  while (i < m->ntoks) {
    L2Tok *t;
    if (m->ins_before[i]) l2_buf_token(b, m->ins_before[i]);
    if (ei < ne && ed[ei].start == i) {
      if (ed[ei].text && ed[ei].text[0]) l2_buf_token(b, ed[ei].text);
      { int k; for (k = ed[ei].start; k < ed[ei].end && k < m->ntoks; k++) if (m->ins_after[k]) l2_buf_token(b, m->ins_after[k]); }
      i = ed[ei].end;
      ei++;
      continue;
    }
    t = &m->toks[i];
    if (t->kind == L2_TOK_EOF) break;
    if (m->skip[i]) { i++; continue; }
    if (t->kind == L2_TOK_IDENT) {
      L2Import *nsimp = l2_import_alias(m, t->text);
      if (nsimp && l2_tok_is(m, i + 1, "::") && i + 2 < m->ntoks && m->toks[i + 2].kind == L2_TOK_IDENT) {
        char *fn = m->toks[i + 2].text;
        L2Func *f = l2_find_func(nsimp->target, fn);
        if (!f || !f->exported) {
          l2_error_at(m, i, "L2-MOD-EXPORT", "module '%s' has no exported function '%s'", nsimp->target->name, fn);
        }
        { char *mg = l2_mangle(nsimp->target, fn); l2_buf_token(b, mg); free(mg); }
        i += 3;
        continue;
      }
      {
        L2Import *sel = l2_import_local(m, t->text);
        if (sel && l2_tok_is(m, i + 1, "(")) {
          char *mg = l2_mangle(sel->target, sel->sel_name);
          l2_buf_token(b, mg); free(mg);
          i++;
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
            l2_buf_token(b, mg); free(mg);
            i++;
            continue;
          }
        }
      }
    }
    l2_buf_token(b, t->text);
    if (m->ins_after[i]) l2_buf_token(b, m->ins_after[i]);
    i++;
  }
  /* copy helpers for module structs */
  for (ns = 0; ns < g_oop_nstructs; ns++) {
    L2Struct *st = g_oop_structs[ns];
    if (st->mod != m) continue;
    l2_buf_add(b, "\nfn __oop_copy_");
    { char nb[16]; snprintf(nb, sizeof(nb), "%d", ns); l2_buf_add(b, nb); }
    l2_buf_add(b, "(p: "); l2_buf_add(b, st->name); l2_buf_add(b, ") -> "); l2_buf_add(b, st->name);
    l2_buf_add(b, " { return "); l2_buf_add(b, st->name); l2_buf_add(b, " {");
    for (i = 0; i < st->nleaves; i++) {
      char tmp[96];
      if (i) l2_buf_add(b, ",");
      snprintf(tmp, sizeof(tmp), " %s: p.%s", st->leaves[i].backend, st->leaves[i].backend);
      l2_buf_add(b, tmp);
    }
    l2_buf_add(b, " }; }\n");
  }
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

static void l2_ir_str(L2Buf *b, const char *s) {
  l2_buf_add(b, "\"");
  while (s && *s) {
    char c = *s++;
    if (c == '"') l2_buf_add(b, "\\\"");
    else if (c == '\\') l2_buf_add(b, "\\\\");
    else if (c == '\n') l2_buf_add(b, "\\n");
    else if (c == '\r') l2_buf_add(b, "\\r");
    else if (c == '\t') l2_buf_add(b, "\\t");
    else if ((unsigned char)c < 32) { char tmp[8]; snprintf(tmp, sizeof(tmp), "\\u%04x", (unsigned char)c); l2_buf_add(b, tmp); }
    else { char tmp[2]; tmp[0] = c; tmp[1] = 0; l2_buf_add(b, tmp); }
  }
  l2_buf_add(b, "\"");
}
static void l2_ir_num(L2Buf *b, long long n) {
  char tmp[64]; snprintf(tmp, sizeof(tmp), "%lld", n); l2_buf_add(b, tmp);
}
static void l2_ir_key(L2Buf *b, const char *k) { l2_ir_str(b, k); l2_buf_add(b, ":"); }
static void l2_ir_span(L2Buf *b, L2Module *m, int start_tok, int end_tok) {
  int st = start_tok, en = end_tok - 1;
  if (st < 0 || st >= m->ntoks) st = 0;
  if (en < st || en >= m->ntoks) en = st;
  l2_buf_add(b, "{\"line\":"); l2_ir_num(b, m->toks[st].line);
  l2_buf_add(b, ",\"start\":"); l2_ir_num(b, m->toks[st].start);
  l2_buf_add(b, ",\"end\":"); l2_ir_num(b, m->toks[en].end); l2_buf_add(b, "}");
}
static void l2_ir_type_params(L2Buf *b, L2Module *m, L2Func *f) {
  int i;
  l2_buf_add(b, "{\"params\":[");
  for (i = 0; i < f->nparams; i++) {
    if (i) l2_buf_add(b, ",");
    l2_buf_add(b, "{\"name\":"); l2_ir_str(b, f->pnames[i]);
    l2_buf_add(b, ",\"type\":"); l2_ir_str(b, l2_type_name(f->ptypes[i]));
    l2_buf_add(b, "}");
  }
  l2_buf_add(b, "],\"return\":"); l2_ir_str(b, l2_type_name(f->ret));
  l2_buf_add(b, "}");
}
static int l2_ir_cap_flag(L2Module *m, const char *name) {
  int i;
  for (i = 0; i < m->ntoks; i++) if (m->toks[i].kind == L2_TOK_IDENT && strcmp(m->toks[i].text, name) == 0) return 1;
  return 0;
}
static void l2_ir_module(L2Buf *b, L2Module *m, int first_mod) {
  int i, first; int cap_argv, cap_files, cap_env, cap_net, cap_time;
  if (!first_mod) l2_buf_add(b, ",");
  l2_buf_add(b, "{\"id\":"); l2_ir_num(b, m->id);
  l2_buf_add(b, ",\"name\":"); l2_ir_str(b, m->name);
  l2_buf_add(b, ",\"path\":"); l2_ir_str(b, m->path);
  l2_buf_add(b, ",\"source_bytes\":"); l2_ir_num(b, (long long)strlen(m->src));
  l2_buf_add(b, ",\"span\":"); l2_ir_span(b, m, 0, 3);
  l2_buf_add(b, ",\"capabilities\":[");
  cap_argv = l2_ir_cap_flag(m, "argc") || l2_ir_cap_flag(m, "arg");
  cap_files = l2_ir_cap_flag(m, "read_file") || l2_ir_cap_flag(m, "write_file") || l2_ir_cap_flag(m, "append_file") || l2_ir_cap_flag(m, "file_exists") || l2_ir_cap_flag(m, "read_line");
  cap_env = l2_ir_cap_flag(m, "getenv");
  cap_net = l2_ir_cap_flag(m, "http_request");
  cap_time = l2_ir_cap_flag(m, "now_ms") || l2_ir_cap_flag(m, "sleep_ms");
  first = 1;
  if (cap_argv) { if (!first) l2_buf_add(b, ","); l2_buf_add(b, "\"argv\""); first = 0; }
  if (cap_files) { if (!first) l2_buf_add(b, ","); l2_buf_add(b, "\"files\""); first = 0; }
  if (cap_env) { if (!first) l2_buf_add(b, ","); l2_buf_add(b, "\"env\""); first = 0; }
  if (cap_net) { if (!first) l2_buf_add(b, ","); l2_buf_add(b, "\"network\""); first = 0; }
  if (cap_time) { if (!first) l2_buf_add(b, ","); l2_buf_add(b, "\"time\""); first = 0; }
  l2_buf_add(b, "],\"imports\":[");
  for (i = 0; i < m->nimports; i++) {
    L2Import *imp = &m->imports[i];
    if (i) l2_buf_add(b, ",");
    l2_buf_add(b, "{\"kind\":");
    l2_ir_str(b, imp->ns_alias ? "namespace" : "selective");
    l2_buf_add(b, ",\"spec\":"); l2_ir_str(b, imp->spec);
    l2_buf_add(b, ",\"target_id\":"); l2_ir_num(b, imp->target->id);
    l2_buf_add(b, ",\"alias\":"); if (imp->ns_alias) l2_ir_str(b, imp->ns_alias); else l2_buf_add(b, "null");
    l2_buf_add(b, ",\"name\":"); if (imp->sel_name) l2_ir_str(b, imp->sel_name); else l2_buf_add(b, "null");
    l2_buf_add(b, ",\"local\":"); if (imp->sel_local) l2_ir_str(b, imp->sel_local); else l2_buf_add(b, "null");
    l2_buf_add(b, ",\"span\":"); l2_ir_span(b, m, imp->span_start, imp->span_end);
    l2_buf_add(b, "}");
  }
  l2_buf_add(b, "],\"structs\":[");
  first = 1;
  for (i = 0; i < g_oop_nstructs; i++) {
    L2Struct *st = g_oop_structs[i]; int j;
    if (st->mod != m) continue;
    if (!first) l2_buf_add(b, ","); first = 0;
    l2_buf_add(b, "{\"id\":"); l2_ir_num(b, i);
    l2_buf_add(b, ",\"name\":"); l2_ir_str(b, st->name);
    l2_buf_add(b, ",\"exported\":"); l2_buf_add(b, st->exported ? "true" : "false");
    l2_buf_add(b, ",\"decl_span\":"); l2_ir_span(b, m, st->decl_start, st->decl_end);
    l2_buf_add(b, ",\"fields\":[");
    for (j = 0; j < st->nfields; j++) {
      L2SField *f = &st->fields[j];
      if (j) l2_buf_add(b, ",");
      l2_buf_add(b, "{\"name\":"); l2_ir_str(b, f->name);
      l2_buf_add(b, ",\"type\":"); l2_ir_str(b, l2_type_name(f->type));
      l2_buf_add(b, ",\"private\":"); l2_buf_add(b, f->private_ ? "true" : "false");
      l2_buf_add(b, ",\"first_leaf\":"); l2_ir_num(b, f->first_leaf);
      l2_buf_add(b, ",\"leaf_count\":"); l2_ir_num(b, f->leaf_count);
      l2_buf_add(b, ",\"span\":"); l2_ir_span(b, m, f->span_start, f->span_start + 1);
      l2_buf_add(b, "}");
    }
    l2_buf_add(b, "],\"leaves\":[");
    for (j = 0; j < st->nleaves; j++) {
      if (j) l2_buf_add(b, ",");
      l2_buf_add(b, "{\"name\":"); l2_ir_str(b, st->leaves[j].backend);
      l2_buf_add(b, ",\"type\":"); l2_ir_str(b, l2_type_name(st->leaves[j].type)); l2_buf_add(b, "}");
    }
    l2_buf_add(b, "]}");
  }
  l2_buf_add(b, "],\"functions\":[");
  for (i = 0; i < m->nfuncs; i++) {
    L2Func *f = &m->funcs[i]; char *mg;
    if (i) l2_buf_add(b, ",");
    l2_buf_add(b, "{\"name\":"); l2_ir_str(b, f->name);
    l2_buf_add(b, ",\"exported\":"); l2_buf_add(b, f->exported ? "true" : "false");
    mg = l2_mangle(m, f->name);
    l2_buf_add(b, ",\"backend\":"); l2_ir_str(b, mg); free(mg);
    l2_buf_add(b, ",\"signature\":"); l2_ir_type_params(b, m, f);
    l2_buf_add(b, ",\"decl_span\":"); l2_ir_span(b, m, f->decl_start, f->decl_end);
    l2_buf_add(b, ",\"body_span\":"); l2_ir_span(b, m, f->body_l, f->body_r + 1);
    l2_buf_add(b, "}");
  }
  l2_buf_add(b, "],\"methods\":[");
  first = 1;
  for (i = 0; i < g_oop_nmethods; i++) {
    L2Method *meth = &g_oop_methods[i];
    if (meth->mod != m) continue;
    if (!first) l2_buf_add(b, ","); first = 0;
    l2_buf_add(b, "{\"name\":"); l2_ir_str(b, meth->name);
    l2_buf_add(b, ",\"exported\":"); l2_buf_add(b, meth->exported ? "true" : "false");
    l2_buf_add(b, ",\"owner_struct\":"); l2_ir_str(b, meth->owner->name);
    l2_buf_add(b, ",\"owner_struct_id\":"); l2_ir_num(b, l2_struct_id(meth->owner));
    l2_buf_add(b, ",\"backend\":"); l2_ir_str(b, meth->backend);
    l2_buf_add(b, ",\"signature\":"); l2_ir_type_params(b, m, &meth->sig);
    l2_buf_add(b, ",\"header_span\":"); l2_ir_span(b, m, meth->span_start, meth->sig.body_l + 1);
    l2_buf_add(b, ",\"body_span\":"); l2_ir_span(b, m, meth->sig.body_l, meth->sig.body_r + 1);
    l2_buf_add(b, "}");
  }
  l2_buf_add(b, "],\"expressions\":[");
  first = 1;
  for (i = 0; i < g_ir_nexprs; i++) {
    L2IrExpr *e = &g_ir_exprs[i];
    if (e->module_id != m->id) continue;
    if (!first) l2_buf_add(b, ","); first = 0;
    l2_buf_add(b, "{\"scope\":"); l2_ir_str(b, e->scope);
    l2_buf_add(b, ",\"kind\":"); l2_ir_str(b, e->kind ? "method" : "function");
    l2_buf_add(b, ",\"module_id\":"); l2_ir_num(b, e->module_id);
    l2_buf_add(b, ",\"type\":"); l2_ir_str(b, l2_type_name(e->type));
    l2_buf_add(b, ",\"span\":"); l2_ir_span(b, m, e->start_tok, e->end_tok);
    l2_buf_add(b, "}");
  }
  l2_buf_add(b, "]}");
}

static char *l2_emit_ir_file(const char *path) {
  char *src, *out; L2Buf b; int i, first;
  src = l2_read_whole(path);
  if (!src) return NULL;
  if (!l2_is_module_source(src)) {
    free(src);
    return l2_xstrdup("{\"format\":\"kenga-ir\",\"schema_version\":1,\"stage\":\"1.0\",\"dialect\":\"legacy\",\"spans\":\"byte_offsets\",\"root_module_id\":null,\"diagnostics\":{\"strict\":true,\"canonical_error_prefix\":\"kenga: compile error\"},\"modules\":[]}\n");
  }
  free(src);
  g_l2_mods = NULL; g_l2_nmods = 0; g_l2_capmods = 0; g_l2_root = NULL;
  g_oop_structs = NULL; g_oop_nstructs = 0; g_oop_capstructs = 0;
  g_oop_methods = NULL; g_oop_nmethods = 0; g_oop_capmethods = 0;
  g_l2_depth = 0;
  l2_types_reset();
  g_ir_nexprs = 0; g_ir_collect = 1; g_ir_scope = NULL; g_ir_scope_mod = -1;
  g_l2_root = l2_load_module(path, NULL, 0, NULL);
  l2_check_all();
  g_ir_collect = 0;
  memset(&b, 0, sizeof(b)); l2_buf_add(&b, "");
  l2_buf_add(&b, "{\"format\":\"kenga-ir\",\"schema_version\":1,\"stage\":\"1.0\",\"dialect\":\"module\",\"spans\":\"byte_offsets\",\"root_module_id\":"); l2_ir_num(&b, g_l2_root->id);
  l2_buf_add(&b, ",\"diagnostics\":{\"strict\":true,\"canonical_error_prefix\":\"kenga: compile error\"},\"modules\":[");
  for (i = 0; i < g_l2_nmods; i++) { first = (i == 0); l2_ir_module(&b, g_l2_mods[i], first); }
  l2_buf_add(&b, "]}\n");
  out = b.buf; return out;
}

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
  g_oop_structs = NULL; g_oop_nstructs = 0; g_oop_capstructs = 0;
  g_oop_methods = NULL; g_oop_nmethods = 0; g_oop_capmethods = 0;
  free(g_l2_emitted); g_l2_emitted = NULL; g_l2_emitted_cap = 0;
  g_l2_depth = 0;
  l2_types_reset();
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
