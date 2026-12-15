# Dialect gap (2026-08-30)

Lab Dialect. Columns: **SPEC** = portable subset (`docs/SPEC.md`); **lite** = `kenga/emit/rt_*.kenga` → `kenga-lite`; **more** = `kenga/compiler/more.kenga`; **bc** = `kenga/emit/bc_src_c.kenga`; **lower_c** = `kenga/emit/lower_c.kenga`; **rust** — удалён в 3.15 (ветка `rust-legacy`), колонка оставлена для истории.

| Feature | SPEC | lite | more | bc | lower_c | rust |
|---|---|---|---|---|---|---|
| bitwise `& ^ \| ~ << >>` | full VM | **yes** | **yes** | **yes** | **yes** | yes |
| hex/bin `0x` `0b` | full only | **yes** (`rt_parse`) | **yes** | **yes** | **yes** | yes |
| for-in-list | yes | yes | yes | yes | yes | yes |
| for-range `a..b` | yes | yes | yes | yes | yes | yes |
| break/continue | yes | yes | yes | yes | yes | yes |
| elif `else if` | yes | yes | yes | yes | yes | yes |
| struct | exp. | yes | yes | yes | yes | yes |
| import | exp. | yes (flatten) | yes | yes | yes | yes |
| events `on`/`emit`/`pump` | exp. | yes | yes | yes | yes | yes |
| argc/arg | no | yes | yes | yes | **yes** | no (call) |
| match | exp. | **yes** (i64 stmt) | **yes** (i64 + str) | **yes** (i64 stmt) | **yes** (i64 stmt) | yes (VM no) |
| enum | exp. | **yes** (unit) | **yes** (unit) | **yes** (unit) | **yes** (unit) | yes (ident) |
| compound `+=` | no | **yes** | **yes** | **yes** | **yes** | yes |
| stepped `0..10 step 2` | no | **yes** | **yes** | **yes** | **yes** | yes |
| `true`/`false` | yes | yes | yes | yes | yes | yes |
| `%` | yes | yes | yes | yes | yes | yes |
| `&&` `\|\|` | yes | **JMPF skip** | **JMPF skip** | **JMPF skip** | C `&&` | yes |
| `slice` / `index_of` / `starts_with` / `split` | no | **yes** | **yes** | **yes** (str) | no | no |
| map / json_set | no | no | **yes** | no | no | no |
| match string arm | exp. | no | **yes** | no | no | yes (parse) |
| getenv / http / json | no | **yes** | **yes** | **yes** | no | no |
| `append_file` | no | **yes** | **yes** | **yes** | no | no |
| интерполяция `"a${x}b"` | no | **yes** | **yes** | **yes** | **yes** | no |
| деструктуризация `let (a, b) = e` | no | **yes** | **yes** | **yes** | **yes** | no |
| тернарник `c ? a : b` | no | **yes** | **yes** | **yes** | **yes** | no |
| `match` по строкам | exp. | **yes** | **yes** | **yes** | **yes** | yes (parse) |
| `\r` в строках + CRLF-исходники | yes | **yes** | **yes** | **yes** | **yes** | yes |
| `qdot_i8` (нативный int8-dot) | no | **yes** | **yes** | **yes** | **yes** | no |
| `qdot_i8_packed` (7 int8 в i64-word, меньше памяти) | no | **yes** | **yes** | **yes** | **yes** | no |

`lower_kv` поддерживает деструктуризацию, тернарник и `match` (включая строковые
ветви). `f64` в интерполяции печатается с дробной частью во всех диалектах.
`qdot_i8` есть во всех живых диалектах, включая `lower_c` и `lower_kv`
(C-цикл поверх списков); переносимый `qdot()` остаётся как fallback.
`qdot_i8_packed` (и `pack_i8`/`qdot_packed` в `stdlib/quant.kenga`) тоже есть во всех
живых диалектах: 7 знаковых int8 в одном i64-word; вес-список в 7× меньше, ценой
распаковки в ядре (см. `docs/BENCH.md`).

Closed this pass: bitwise + hex/bin; `+=` / `step`; short-circuit; integer `match` and unit `enum`; string `slice`/`index_of`/`starts_with`/`split`; host I/O; `map_*` / `json_set`; string `match` on more; `lite.kenga` `for i in a..b` + `break`/`continue` + `match` i64; `append_file`; интерполяция строк (`$$` → `$`); деструктуризация `let (a, b) = e`; `\r` и CRLF-исходники; тернарник `c ? a : b` на всех диалектах; строковый `match` на lite/bc/lower_c; f64 в `to_str`; int8-квантизация в `stdlib/quant.kenga`.
