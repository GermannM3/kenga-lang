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

## Актуальная матрица WASM / lite / more-VM (2026-12-16)

| Возможность | WASM (`emit-wasm`) | lite (`run --lite` / standalone) | more-VM (`run` в клоне) |
|---|---|---|---|
| `i64`/`f64`/`str`, control flow, функции/рекурсия | ✅ | ✅ | ✅ |
| однородные списки, `for x in xs`, `slice` | ✅ | ✅ | ✅ |
| вложенные/смешанные списки: литералы `[[1,2],[3]]`, `[1,"a",2.5]`, `json_len`/`json_at`, обход, `json_encode` | ✅ (typed → kind 10–12; вложенные/смешанные → dyn-list kind 23) | ✅ | ✅ |
| Map: `map_new/set/get/has`, `len(map)`, порядок вставок | ✅ | ✅ | ✅ |
| JSON: `json_parse`/`json_encode`/`json_field`/`json_at`/`json_has`/`json_len`/`json_i64`/`json_f64`/`json_str`, `dyn_*` | ✅ | ✅ | ✅ (см. ограничение `\uXXXX` ниже) |
| JSON `null`/`bool`: печать, `to_str`, `if`/`assert`, `== true/false/1/0`, отсутствующий ключ/map_get → `null`/`""` | ✅ | ✅ | ✅ |
| `json_eq(a,b)` — глубокое сравнение (объекты без учёта порядка ключей, массивы с учётом порядка, числа i64/f64) | ✅ | ✅ | ✅ |
| `json_set_at(list, i, v)` — замена элемента массива на месте | ✅ | ✅ | ✅ |
| `struct`: объявление, литералы, поля, присваивание полям, параметры/возврат функций | ✅ поля `i64/f64/str/dyn/map` | ✅ только `i64`-поля | ✅ динамические поля |
| struct ↔ JSON в общем исходнике (`point_from_json`/`point_to_json` из `json_tree.kenga`) | ✅ | ✅ | ✅ |
| прямой `json_encode(struct)` | ⚠️ объект `{...}` | ❌ ошибка | ⚠️ массив `[...]` (struct = список) — не портативно |
| `agent_json.kenga`, `json_tree.kenga`, `agent_runtime.kenga`, `living_agent.kenga`, `living_agent_smoke.kenga`, `living_agent_v2.kenga`, `living_agent_v2_smoke.kenga`, `general_agent.kenga`, `general_agent_smoke.kenga`, `general_agent_v2.kenga`, `general_agent_v2_smoke.kenga`, `general_agent_v3.kenga`, `general_agent_v3_smoke.kenga`, `general_agent_v4.kenga`, `general_agent_v4_smoke.kenga` (один исходник без изменений, одинаковый canonical JSON-вывод; raw может отличаться только CRLF/LF) | ✅ | ✅ | ✅ |
| `living_prophet_bridge.kenga`, `general_prophet_bridge.kenga` (Prophet `Memory` builtins, отдельно от parity) | ❌ нет builtins | ✅ | ✅ |
| `to_str(f64)`/JSON-float | ✅ упрощённый `%g` (6 знач. цифр, обычный диапазон) | ✅ C `%g` | ✅ свои 6 знаков после запятой (обычные значения совпадают; edge-формат отличается) |
| полный UTF-8 в `\uXXXX`, `\b`, `\f` в JSON | ✅ | ✅ | ⚠️ `\uXXXX` — printable ASCII + `\n`/`\r`/`\t`; `\b`/`\f`/не-ASCII → `?` |
| legacy `json_get`/`json_set`/`json_escape` | ❌ | ✅ (`json_get`/`json_escape`; `json_set` — more) | ✅ (`json_set`/`json_get`/`json_escape`) |
| `enum`/`match`, события, `import`, файлы, сеть | ❌ | ✅ (lite-подмножество) | ✅ (more-подмножество) |
| `list`-параметры, `dyn`-арифметика без скаляра, GC | ❌ (`list`-параметры/GC нет) | частично (`list`-параметры — да; GC нет) | ✅ динамические списки; GC нет |
| запись состояния агента в файл | ❌ (нет файлов; `agent_json`/`agent_runtime` сохраняют JSON-снимок в памяти/выводе) | ✅ | ✅ |

Подробности и команды: `docs/WASM.md`, `docs/AGENT_RUNTIME.md`,
`docs/LIVING_AGENT.md`, `docs/LIVING_AGENT_V2.md`, `docs/GENERAL_AGENT.md`,
`docs/GENERAL_AGENT_V2.md`, `docs/GENERAL_AGENT_V3.md`, `docs/GENERAL_AGENT_V4.md`, `docs/EXPERIENCE_INTELLIGENCE_PROTOCOL.md`,
`docs/MEMORY_DRIVEN_LEARNING_PROTOCOL.md`,
`docs/KENGA_LANGUAGE_MODEL.md`, `docs/KENGA_LANGUAGE_MODEL_M0_M1_PROTOCOL.md`.
Контрольные примеры тройного паритета:
`examples/agent_json.kenga`, `examples/json_tree.kenga`,
`examples/agent_runtime.kenga`, `examples/living_agent.kenga`,
`examples/living_agent_smoke.kenga`, `examples/living_agent_v2.kenga`,
`examples/living_agent_v2_smoke.kenga`, `examples/general_agent.kenga`,
`examples/general_agent_smoke.kenga`, `examples/general_agent_v2.kenga`, `examples/general_agent_v2_smoke.kenga`,
`examples/general_agent_v3.kenga`, `examples/general_agent_v3_smoke.kenga`,
`examples/general_agent_v4.kenga` и `examples/general_agent_v4_smoke.kenga` (одна и та же программа без изменений,
canonical JSON-вывод WASM/lite/more-VM совпадает; raw-байты могут отличаться
только CRLF/LF).


## Gate L0 update (2026-12-18)

`lower_kv` native build получил map/JSON runtime (`rt_kval_json.inc.c`), builtins
`map_new/map_set/map_get/map_has`, `json_parse/encode/field/at/has/len/i64/f64/str`,
`dyn_*`, `json_eq`, `json_set_at`; также исправлены `for ... step`, compound
`+= -= *= /=` и `continue` внутри `for` (C-for), а `k_http_request` получил
loopback HTTP через `curl`. Подтверждено Gate L0: 10 эталонных программ
(WASM/lite/more/native) и `examples/language/l0_tool.kenga`; см.
`docs/LANGUAGE_GATE_L0.md` и `docs/LANGUAGE_GATE_L0_REPORT.json`.

## Gate L2.0 update (2026-12-18)

Явно включаемый модульно-типовой слой (`module <name>;`): `export fn`,
`import "path" as alias`, `import { name as local } from "path"` и вызовы
`alias::name` работают на всех 4 средах через общий front-end
`bootstrap/kenga_l2.c` до backend’а; относительные пути, дедупликация,
запрет циклов, приватность экспортов, манглинг не-root функций, канонические
ошибки `kenga: compile error[L2-...]` и контракт сигнатур/типов
`i64/f64/str/list/map/dyn`. Legacy-файлы без `module`-заголовка не затронуты.
29 тестов, 116/116 обязательных test×env pass; см. `docs/LANGUAGE_GATE_L2.md`
и `docs/LANGUAGE_GATE_L2_REPORT.json`. `list`-параметры в WASM остаются
неподдерживаемыми (известная дыра, не pass).

## Gate L2.1 update (2026-12-18)

Runtime Stress: 32 сценария (8 generated module-графов + 8 types + 8 memory +
8 execution), 128/128 обязательных test×env pass, лимиты wall/RSS/входных
данных и parity/controlled runtime проверки выполнены; см.
`docs/LANGUAGE_GATE_L2_1.md` и `docs/LANGUAGE_GATE_L2_1_REPORT.json`.
Добавлен предел глубины резолвера модулей **256** с канонической ошибкой
`L2-MOD-DEPTH`. В WASM добавлены ternary `?:` и wrap-семантика
`INT64_MIN / -1` и `% -1` (runtime-хелперы; деление на ноль по-прежнему
trap). OOP-дизайн зафиксирован в `docs/ADR_OOP_DESIGN.md` без кода:
рекомендуемый будущий минимум — методы на `struct` + инкапсуляция, позже
traits/interfaces; классическое наследование не рекомендуется.

## Gate OOP-A update (2026-12-18)

OOP-A (Struct Methods) выполнен: `tests/conformance_oop_a/` — 31 тест (11
positive + 20 negative), 124/124 обязательных test×env pass на
wasm/lite/more/native; `docs/KENGA_OOP_A_CONTRACT.md`,
`docs/LANGUAGE_GATE_OOP_A_REPORT.json`. Реализованы opt-in module `struct` с
полями `i64/f64/str/dyn` + вложенными flat-leaf структурами,
`impl`-методы с явным `self`, private поля/методы, статическая
диспетчеризация, nested литералы/поля, value-семантика копий, межмодульные
struct/методы, canonical `OOP-*` ошибки. Lite получил смешанные `ValA`-поля.
Без наследования/virtual/override, интерфейсов, JSON на struct, `list/map`
полей. L2.2 заморожен тегом `language-gate-l2.2` (`8f750e7`).

## Gate L2.2 update (2026-12-18)

Real Programs закрыт: `tests/apps_l2_2/` — 4 многомодульных приложения
(`cli_tool`, `json_analyzer`, `http_client`, `file_indexer`), 22 сценария,
70/70 обязательных test×env pass, 18 optional WASM unsupported (не pass);
golden stdout/exit/stderr, golden `report.txt`, loopback HTTP-лог
(`GET /ping`, `POST /echo`), app-level ошибки exit 2/3/4, controlled
`invalid_json`, лимиты wall/RSS/source/artifact. L2 front-end расширен
типами `write_file`/`append_file`/`http_request`/`read_line`. См.
`docs/LANGUAGE_GATE_L2_2.md`, `docs/LANGUAGE_GATE_L2_2_REPORT.json`.
Следующий кандидат — отдельный Gate OOP Level A по `docs/ADR_OOP_DESIGN.md`
(методы на `struct` + приватные поля + статическая диспетчеризация;
наследование/виртуальные вызовы не входят).
