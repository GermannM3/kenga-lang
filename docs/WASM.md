# WASM target: Kenga → WebAssembly без C-компилятора

`kenga/emit/wasm.kenga` — эмиттер WebAssembly, **написанный на Kenga** и не
использующий C-компилятор, C-рантайм или `lower_c`/`lower_kv`. Он читает `.kenga`
и пишет стандартный `.wasm` (MVP) в виде hex-текста; запускать можно в Node или
браузере через крошечный JS-host (`scripts/wasm-run.mjs`, ~50 строк).

Это второй, независимый от C backend. C остаётся bootstrap-хостом и native-бэкендом
(`kenga-lite`, `emit-c`, `build`), но язык больше не сводится к «Kenga → C»:
один и тот же `.kenga` компилируется либо в C99, либо в WebAssembly силами Kenga.

## Команды

Из клона репозитория:

```bash
bootstrap/bin/kenga-lite emit-wasm examples/hello.kenga -o hello.wasm.hex
node scripts/wasm-run.mjs hello.wasm.hex
# hello from kenga
# 42

# или напрямую эмиттером (без CLI-сабкоманды)
bootstrap/bin/kenga-lite run --lite kenga/emit/wasm.kenga examples/hello.kenga hello.wasm.hex
```

Проверка набора примеров (`hello`, `fact_lite`, `bitops`, `float_lite`,
`wasm_f64`, `wasm_kit`, `wasm_list`, `wasm_nn`, `wasm_str`, `wasm_text`,
`wasm_report`, `wasm_map`, `wasm_data`, `agent_json`, `json_tree`, `agent_runtime`):

```bash
bash scripts/wasm-smoke.sh
scripts\wasm-smoke.cmd

# Stage 4 / 4.1: быстрый smoke Living Intelligence + Prophet-мост (lite/more)
bash scripts/living-smoke.sh
scripts\living-smoke.cmd
bash scripts/living-v2-smoke.sh
scripts\living-v2-smoke.cmd
# Stage 5 General Agent: компактный smoke (lite/more/WASM) + отдельный native Prophet мост
bash scripts/general-smoke.sh
scripts\general-smoke.cmd
```

В release-архивах (начиная со следующей сборки; для v3.15.0 ассеты `wasm.kenga` и
`wasm-run.mjs` загружены в Releases отдельно) лежат `wasm.kenga` и `wasm-run.mjs`
плоско, рядом с бинарём; CLI ищет и `kenga/emit/wasm.kenga`, и `wasm.kenga` в текущем
каталоге — поэтому standalone-сценарий работает без клона:

```bash
# новые сборки с CLI-сабкомандой:
./kenga emit-wasm hello.kenga -o hello.hex
node wasm-run.mjs hello.hex

# v3.15.0 release-бинарь (без сабкоманды emit-wasm):
./kenga run wasm.kenga hello.kenga hello.hex
node wasm-run.mjs hello.hex
```

## Что поддерживается (MVP)

- `fn` с параметрами/возвратом, вызовы, рекурсия (forward-вызовы тоже);
- `i64` литералы (decimal, `0x`, `0b`), арифметика `+ - * / %`, сравнения,
  `&& || !`, bitwise `& | ^ ~ << >>`, унарный `-`;
- `f64` литералы (decimal с `.` и `e/E`-экспонентой), арифметика `+ - * /`,
  сравнения/равенство, смешанные i64/f64 операции с промоушеном, `-x`,
  `println`/`print` через `env.print_f64`, `round(f64) -> i64`;
- `str` литералы, локальные переменные/параметры строк (указатель на статическую
  строку в linear memory); `println`/`print` для `i64`, `f64`, `str`;
- однородные списки `list` из `i64`/`f64`/`str`: литералы `[...]`, `len(xs)`, `xs[i]`,
  `xs[i] = v`, `push(xs, v)` (возвращает новый список — пишите `xs = push(xs, v)`),
  `slice(xs, a, b)`; пустой `[]` получает тип элемента при первом `push`-присваивании;
- строки: конкатенация `a + b`, равенство/неравенство `==`/`!=`, `len(s)`,
  `slice(s, a, b)` (границы зажимаются в `[0, len]`), `index_of(s, sub)` (-1 если нет),
  `starts_with(s, prefix)`, `split(s, sep)` (sep `""` — по символам), `ord(s)`
  (код первого байта, `0` для пустой строки), `to_str(i64)`/`to_str(f64)`/`to_str(str)`;
- `for x in xs` по однородному списку (литерал, локальная переменная, `split(...)`,
  `slice(...)`), с `break`/`continue`; `for i in a..b [step k]` (положительный шаг);
- **Map runtime**: `map_new()`, `map_set(m, k, v)`, `map_get(m, k)`, `map_has(m, k)`,
  `len(m)`; ключи и значения — `i64`/`f64`/`str` (и динамические значения из JSON);
  map хранит вставки в порядке добавления, `map_set` возвращает тот же handle;
- **JSON runtime**: `json_parse(text)` → динамическое значение (`dyn`), `json_encode(v)`
  → JSON-текст, `json_field(v, key)`, `json_at(v, i)`, `json_has(v, key)`,
  `json_len(v)`, `json_i64(v)`, `json_f64(v)`, `json_str(v)`; алиасы `dyn_*`.
  JSON-объекты — map, массивы — dyn-список, строки/числа/`true`/`false`/`null`
  сохраняют тип; `json_encode` экранирует строки и контрольные символы, `\uXXXX`
  (включая суррогатные пары) декодируется в UTF-8;
- динамические значения (`dyn`): `println`/`to_str`/сравнение `== !=`/арифметика
  со скалярным операндом разворачивают `dyn`; `let x: i64 = json_i64(...)` и
  аннотации типов работают, `for i in 0..json_len(xs)` + `json_at(xs, i)` — обход массивов;
- `let` с выводом типа/аннотацией, присваивание, `+= -= *= /=`;
- `if` / `else if` / `else`, `while`, `break`, `continue`, `return`, `assert`,
  `true`/`false`;
- комментарии `//` и `/* */`, CRLF.

## Матрица возможностей трёх сред (честно)

Полного паритета всех сред нет; ниже — что именно где работает (на 2026-12-16):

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
| запись состояния агента в файл | ❌ (нет файлов; `agent_json`/`agent_runtime`/`living_agent` сохраняют JSON-снимок в памяти/выводе) | ✅ | ✅ |

Контрольные примеры тройного паритета (один и тот же исходник, вывод совпадает
побайтово после нормализации CRLF): `agent_json.kenga` (вложенный JSON → изменения
→ JSON-снимок → отчёт), `json_tree.kenga` (вложенные списки, struct ↔ JSON,
глубокое сравнение, замена элементов массива, обход дерева),
`agent_runtime.kenga` (Stage 3 Agent Runtime: версионированная память, State
Engine, Tool Runtime, локальный Neural Core `neural.score`, Host Capability
Interface `host_invoke`, лимиты шагов/инструментов/памяти и восстановление после
перезапуска по JSON-снимку) и Stage 4: `living_agent.kenga` (полный эксперимент
Living Intelligence: 5 seed × 4 контроля, i64 Q1024 MLP, replay, plateau/рост с
откатом, версионированный JSON-снимок и checksum; расширенный прогон —
`scripts/living-research.sh/.cmd`) вместе с компактным `living_agent_smoke.kenga`
(быстрый CI smoke — `scripts/living-smoke.sh/.cmd`, < 5 c на среду) и отдельным
Stage 4.1: `living_agent_v2.kenga` (A_guard acceptance vs закрытый A_test, seeds
201–205, явный отчёт raw/normalized/canonical bytes; `scripts/living-v2-research.sh/.cmd`)
с компактным `living_agent_v2_smoke.kenga` (`scripts/living-v2-smoke.sh/.cmd`).
Stage 5: `general_agent.kenga` (Transfer 5.1 + Continual A→B→C→A' 5.2 +
Self-Improvement V-политика/ablations 5.3 + переносимый Prophet-совместимый
слой; `scripts/general-research.sh/.cmd`) и компактный CI smoke
`general_agent_smoke.kenga` (`scripts/general-smoke.sh/.cmd`). Файловый
I/O в WASM отсутствует, поэтому «сохранение состояния» — переносимый
JSON-снимок (`saved` / `restored`), а не запись на диск. Prophet-мост
`living_prophet_bridge.kenga` нативно исполняется в lite/more (в WASM нет
`Memory`/Prophet builtins).
Stage 5.5: `general_agent_v2.kenga` (расширенный Transfer + detector на
validation-сигналах, отдельный 3-классовый Iris softmax-MLP, 5 согласованных
continual-вариантов, pilot-only 36-сетка Self-Improvement и две замороженные
стратегии; raw/normalized/canonical/SHA-256 публикуются раздельно по каждой
среде) и компактный CI smoke `general_agent_v2_smoke.kenga`
(`scripts/general-v2-smoke.sh/.cmd`, < 5 c/среда); pilot —
`scripts/general-v2-pilot.sh/.cmd`, extended — `scripts/general-v2-research.sh/.cmd`,
benchmark/memory breakdown — `docs/GENERAL_AGENT_V2_BENCH.json`, hardware отдельно —
`docs/GENERAL_AGENT_V2_HARDWARE.json`, описание — `docs/GENERAL_AGENT_V2.md`.
Stage 5.6: `general_agent_v3.kenga` (Experience Intelligence: Memory Value 8 условий,
Experience Selection 5 политик, Capacity Efficiency 4 ячейки H2/H4/H8±M; 5 фаз,
равный бюджет 120 шагов и memory cap 8192 B; four-field parity) и компактный CI smoke
`general_agent_v3_smoke.kenga` (`scripts/general-v3-smoke.sh/.cmd`, < 5 c/среда);
pilot — `scripts/general-v3-pilot.sh/.cmd` (501–503 validation split5),
extended — `scripts/general-v3-research.sh/.cmd` (501–520, прозрачный sharding),
bench/parity — `docs/GENERAL_AGENT_V3_BENCH.json`, hardware отдельно —
`docs/GENERAL_AGENT_V3_HARDWARE.json`, описание — `docs/GENERAL_AGENT_V3.md`.
Stage 5.7: `general_agent_v4.kenga` (Memory-Driven Learning: фактор 2×2 storage×retrieval,
фиксированные H=2/H=4 с организованным episodic-опытом против H=8 без памяти, новые задачи,
рост архитектуры запрещён; four-field parity) и компактный CI smoke `general_agent_v4_smoke.kenga`
(`scripts/general-v4-smoke.sh/.cmd`, < 5 c/среда); pilot — `scripts/general-v4-pilot.sh/.cmd`
(601–603 validation split5), extended — `scripts/general-v4-research.sh/.cmd` (601–620),
bench/parity — `docs/GENERAL_AGENT_V4_BENCH.json`, hardware отдельно — `docs/GENERAL_AGENT_V4_HARDWARE.json`,
описание — `docs/GENERAL_AGENT_V4.md`.

## Чего пока нет (честно)

- `list`-параметры в WASM; `xs[i] += v`; прямая вложенная индексация `xs[i][j]`
  для dyn-списков (используйте `json_at(xs[i], j)`); `enum`/`match`, события,
  `import`, сеть/файлы; legacy `json_get`/`json_set`/`json_escape`;
- `dyn`-арифметика требует скалярного второго операнда или явного
  `json_i64`/`json_f64`/`json_str`; `dyn`/`dyn` arithmetic и `< > <= >=` для `dyn`
  не поддержаны; `for x in json_array` нельзя (используйте `json_len`/`json_at`);
- `struct` в WASM — статически типизированные поля `i64/f64/str/dyn/map`;
  прямой `json_encode(struct)` в WASM даёт JSON-объект, в lite struct не
  сериализуется, в more-VM struct — список и даёт массив; для переносимой
  конверсии используйте явные функции (`point_from_json`/`point_to_json` из
  `json_tree.kenga`); lite-хост поддерживает только `i64`-поля struct;
- строковые `< > <= >=` (в lite-хосте их тоже нет), интерполяция `${...}` (эмиттер
  видит её как обычный текст), `parse_i64`/`trim`/`replace` и прочий stdlib без
  явной реализации;
- GC/free: bump-аллокатор (heap со смещения 65536, текущий memory 8192 pages =
  512 MiB) не освобождает память; `push` копирует список; строки/JSON/map-записи
  выделяются в heap и не освобождаются; локальные имена должны быть уникальны в
  функции; исторический Stage 4 `living_agent.kenga` требовал ~15 MiB и поднял
  лимит 4→16 MiB (256 pages); полный Stage 5 `general_agent.kenga` (3 seed,
  Transfer+Continual+Self-Improvement+JSON-снимки) требует ~419 MiB (438.9 МБ) bump-heap,
  поэтому текущий эмиттер резервирует 512 MiB (8192 pages). Компактный
  `general_agent_smoke.kenga` и smoke-примеры малы и быстры, но используют тот же
  эмиттер. Stage 5.5 default `general_agent_v2.kenga` (pilot+final seed401+iris3)
  измерено занимает 468395403 B bump-heap
  (в пределах 512 MiB); extended 20 seed шардируется по 2 seed/процесс, потому что
  bump-аллокатор без GC не освобождает память между seed;
  Stage 5.6 default `general_agent_v3.kenga` (seed 501, все 3 эксперимента) занимает 152473944 B bump-heap
  (в пределах 512 MiB); extended 20 seed также шардируется по 2 seed/процесс по той же причине; Stage 5.7 default `general_agent_v4.kenga` занимает 26269574 B bump-heap и шардирует extended 601–620 по 2 seed/процесс;
- f64 `%`, subnormal-литералы и literals >18 значащих цифр;
- f64-форматирование в `to_str(f64)`/`json_encode` — упрощённый `%g`-подобный
  алгоритм (6 значащих цифр, обычный диапазон; `inf`/`nan` и очень большие
  экспоненты не форматируются как C `%g`); JSON-числа с плавающей точкой парсятся
  как `mantissa * 10^k` (простые значения совпадают с host, точность последнего
  бита для длинных мантисс не гарантируется); целые больше `i64` не поддержаны;
- статическая область строк ограничена 64 KiB (offset 1024, перед байтами u32 LE
  длина) + фиксированная data-преамбула runtime-литералов с offset 128;
  динамический heap — от 65536 до 512 MiB (текущий лимит эмиттера; исторически 16 MiB);
- значения `&&`/`||` вычисляются eagerly (без short-circuit);
- `step` в `for` только положительный.

Для неподдерживаемой конструкции эмиттер печатает `wasm emit error: ...` и
завершается с ошибкой — молчаливого мусора нет.

## Как это устроено

1. `tokenize(src)` — лексер в Kenga: идентификаторы, числа, строки с escape,
   операторы/пунктуация.
2. `parse_functions` — один проход по `fn`: сигнатуры, тела как диапазоны токенов;
   все функции получают индексы заранее (forward/recursion).
3. `parse_stmts`/`parse_expr` — рекурсивный спуск, сразу генерирует байты
   WebAssembly в hex-буфер. Типы отслеживаются для `i64`/`str`; для правил
   приоритетов — отдельные функции на уровень.
4. Структура модуля: Type, Import, Function, Memory (8192 pages = 512 MiB), Global (heap
   pointer), Export (`memory`, `main`), Code, Data. Импорты JS-host (без новых
   импортов — только три print-функции):
   `env.print_i64(i64,i32)`, `env.print_f64(f64,i32)`, `env.print_str(i32,i32)`.
   Внутренние WASM-функции (48 runtime-хелперов, hex-тела встроены в эмиттер):
   `alloc` (bump allocator от 65536), `list_push`, строковые хелперы
   (`str_concat`/`str_eq`/`str_find`/`str_slice`/`list_slice`/`split`/`str_ord`),
   `i64_to_str`, `f64_to_str`, `dyn_to_str`, `print_dyn`,
   `box_i64`/`box_f64`/`box_str`/`box_list`/`box_map`/`box_null`/`box_bool`,
   map (`map_new`/`map_set`/`map_get`/`map_has`/`map_find`), dyn-хелперы
   (`dyn_eq`, `dyn_i64`/`dyn_f64`/`dyn_str`/`dyn_map`, `dyn_list_push`,
   `dyn_len`, `dyn_at`, `dyn_field`, `dyn_has`), JSON-хелперы
   (`json_quote`, `json_encode`, `jp_ws`, `jp_hex4`, `jp_string`, `jp_number`,
   `jp_value`, `jp_array`, `jp_object`, `json_parse`).
   Форматы памяти: строка `ptr` → байты, `len` u32 LE в `ptr-4`; список `ptr` →
   `[len i32][reserved i32][8-байтовые слоты]`; `dyn` — бокс 16 байт
   `[tag i32][pad][payload i64 @+8]` (теги: 0=i64, 1=f64, 2=str, 3=dyn-list,
   4=map, 5=null, 6=bool); map — `[count i32][head i32]`, запись 16 байт
   `[next i32][keybox i32][valbox i32][pad]` (вставки в порядке добавления).
   Статические строки — в data-секции с offset 1024 (до 64 KiB); фиксированные
   runtime-литералы (`null`, `true`, `false`, скобки, кавычки, `-`, `0`, `""`) —
   в data-преамбуле с offset 128.
5. `scripts/wasm-run.mjs` — нет C: Node `WebAssembly.instantiate`, три print-функции,
   чтение UTF-8 строк из linear memory по `ptr` (длина — u32 LE в `ptr-4`).

`examples/selfhost/wasm_kit.kenga` — общий тест-набор: рекурсия (`fib`), `while`,
`for`/`step`, `break`/`continue`, `if/else`, compound assign, bitwise, строки,
`assert`; вывод совпадает между lite-VM, more-VM и WebAssembly.
`examples/selfhost/wasm_f64.kenga` и `float_lite.kenga` — f64; `wasm_list.kenga` —
списки/`push`/`xs[i]=v`; `wasm_str.kenga` — строковые операции + `slice` списков;
`wasm_text.kenga` — `for x in xs`, `split`, `ord`, `to_str`, вложенные циклы;
`wasm_report.kenga` — агентский текстовый отчёт: разбор записей через `split`,
ручной `parse_u64` через `ord`, статистика и сборка строки через `to_str` + `+`;
`wasm_map.kenga` — Map + dyn-значения + `to_str(f64)`/`to_str(dyn)`;
`wasm_data.kenga` — мини «Kenga Data Engine»: `json_parse`, обход массива
`json_at`/`json_len`, фильтрация/агрегация, сборка отчёта и `json_encode`
объекта/документа; `agent_json.kenga` — тройной паритет WASM/lite/more-VM
(вложенный JSON → изменения → JSON-снимок → отчёт); `json_tree.kenga` — Stage 2:
вложенные типизированные/dyn-списки, `struct ↔ JSON` через функции конверсии,
`json_eq`, `json_set_at`, обход дерева; `agent_runtime.kenga` — Stage 3 Agent
Runtime: версионированная память, State Engine, Tool Runtime, локальный Neural
Core, Host Capability Interface, лимиты и перезапуск по JSON-снимку;
`living_agent.kenga` — Stage 4 Living Intelligence (5 seeds × 4 controls,
fixed-point i64 MLP, replay, adaptive growth/rollback, versioned snapshot);
`living_agent_v2.kenga` — Stage 4.1 (A_guard/закрытый A_test, seeds 201–205,
raw/normalized/canonical bytes; Stage 4 артефакты не изменены);
`living_agent_v2_smoke.kenga` — быстрый CI smoke Stage 4.1;
`general_agent.kenga` — Stage 5 General Agent (Transfer/Continual/Self-Improvement,
portable Prophet-compatible JSON layer, snapshot save/restore); `general_agent_smoke.kenga`
— компактный CI smoke (<5 c/среда); `general_agent_v2.kenga` — Stage 5.5 General
Agent V2 (расширенный Transfer/detector, отдельный Iris-3, 5 continual controls,
36-сетка Self-Improvement, четыре поля parity); `general_agent_v2_smoke.kenga` —
компактный CI smoke Stage 5.5; `general_agent_v3.kenga` — Stage 5.6 Experience
Intelligence (Memory Value/Selection/Capacity, равный бюджет и memory cap,
four-field parity); `general_agent_v3_smoke.kenga` — компактный CI smoke Stage 5.6;
`living_agent_smoke.kenga` — быстрый CI smoke Stage 4;
`wasm_nn.kenga` — MLP 2→4→1 (softsign,
online SGD) учится XOR 4/4. Все примеры целиком исполняются в WebAssembly без
C-компилятора и C-рантайма; малые примеры — 2–11 КБ wasm, Node ~0.06 с; полный
`living_agent.kenga` — ~18 КБ wasm (bump-memory 16 MiB) и заметно дольше
эмитится (десятки секунд) из-за размера исходника; его быстрый CI smoke
`living_agent_smoke.kenga` эмитится ~1.3 с. Stage 5 `general_agent.kenga`
эмитится ~2.0 с (chunked-буферы эмиттера вместо квадратичной конкатенации),
`general_agent_smoke.kenga` — ~0.4 с; canonical JSON совпадает с lite/more
(нормализация только CRLF→LF; raw-байты могут отличаться переводами строк).
Нативный Prophet-мост `general_prophet_bridge.kenga` исполняется только lite/more.

### Три среды: WASM, lite и more-VM

- **WASM** — `kenga/emit/wasm.kenga` + JS-host `scripts/wasm-run.mjs`; без C-компилятора
  и C-рантайма, только 3 print-импорта.
- **lite** — C-хост `bootstrap/kenga_lite.c` (`run --lite`, а в standalone-бинаре без
  `more.kenga` — и default `run`): `TAG_MAP`/`TAG_BOOL`/`TAG_NULL`, map-heap,
  рекурсивный JSON-парсер/энкодер, опкоды `OP_MAP_*`/`OP_JSON_*` в
  `rt_types`/`rt_factor`/`rt_vm`, генераторы `rt_*.kenga` и `.inc.c` обновлены.
- **more-VM** — `kenga/compiler/more.kenga` (default `run` в клоне, когда
  `more.kenga` найден): Map/JSON runtime реализован **на чистой Kenga** внутри
  more-VM (tagged map-список `[marker, [k,v], ...]`, маркеры `true/false/null`,
  `k_json_parse_text`/`k_json_encode_val`/`k_json_*_val`, новые опкоды
  `OP_JSON_PARSE`…`OP_JSON_STR` и компиляторные маппинги; `oEq`/`oNe`/`oJmpf`/
  `oAssert`/`oPrintln`/`oToStr`/`oLen`/`oTypeof` учитывают маркеры/map).
  Исправлен разбор десятичных литералов (`parse_number`: мантисса + деление на
  10^k) — теперь `1.25 + 0.5 == 1.75` и в more-VM.

Поэтому `scripts/wasm-smoke.sh` проверяет 16 примеров (WASM vs lite), а для
`examples/agent_json.kenga`, `examples/json_tree.kenga` и `examples/agent_runtime.kenga` — **тройной паритет**
WASM / lite / more-VM. Ограничения more-VM: `\uXXXX` в JSON — printable ASCII и
`\n`/`\r`/`\t`, `\b`/`\f`/не-ASCII дают `?`; f64-формат more — свои 6 знаков
после запятой (для обычных значений совпадает, edge-формат отличается); прямой
`json_encode(struct)` не портативен (WASM объект, lite ошибка, more массив);
legacy `json_set` остаётся только в more/lite-совместимом виде (в WASM его нет).

## Почему это важно для независимости от C

| Слой | Сейчас |
|---|---|
| Компилятор/VM (more) | Kenga (`kenga/compiler/more.kenga`) |
| Emit в C (`lower_c`/`lower_kv`/`bc_src_c`) | Kenga генерирует C |
| Bootstrap host `kenga-lite` | C99 (нужен компилятор C, чтобы собрать сам хост) |
| Native `kenga build` | C99 + gcc/cc |
| **WASM target (`emit-wasm`)** | **Kenga → .wasm, без C-компилятора и C-рантайма** |
| Запуск WASM | Node / браузер (JS-host ~50 строк) |

То есть C всё ещё нужен для bootstrap-бинаря и native-сборки, но это уже не
единственный путь исполнения и не «язык = C»: WebAssembly-цель полностью написана
на Kenga и не проходит через C-кодогенератор.
