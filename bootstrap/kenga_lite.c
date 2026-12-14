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


#include "generated/rt_print.inc.c"


#include "generated/rt_net.inc.c"
#include "generated/rt_str.inc.c"
#include "generated/rt_vm.inc.c"
#include "generated/rt_host.inc.c"
#include "generated/rt_selftest.inc.c"


#include "generated/rt_cli.inc.c"
