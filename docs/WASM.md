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
`wasm_report`, `wasm_map`, `wasm_data`):

```bash
bash scripts/wasm-smoke.sh
scripts\wasm-smoke.cmd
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

## Чего пока нет (честно)

- вложенные списки и `list`-параметры; `xs[i] += v`; разнородные однородные списки;
  `json_encode` принимает скаляры/`dyn`/map/`dyn`-список, но не типизированный
  homogeneous-список (`[1,2]`, `["a"]`) — для JSON-массивов используйте `json_parse`;
- `dyn`-арифметика требует скалярного второго операнда или явного
  `json_i64`/`json_f64`/`json_str`; `dyn`/`dyn` arithmetic и `< > <= >=` для `dyn`
  не поддержаны; `for x in json_array` нельзя (используйте `json_len`/`json_at`);
- строковые `< > <= >=` (в lite-хосте их тоже нет), интерполяция `${...}` (эмиттер
  видит её как обычный текст), `parse_i64`/`trim`/`replace` и прочий stdlib без
  явной реализации;
- `struct`/`enum`/`match`, события, `import`, сеть/файлы;
- GC/free: bump-аллокатор (heap со смещения 65536, memory 16 pages = 1 MiB) не
  освобождает память; `push` копирует список; строки/JSON/map-записи выделяются в
  heap и не освобождаются; локальные имена должны быть уникальны в функции;
- f64 `%`, subnormal-литералы и literals >18 значащих цифр;
- f64-форматирование в `to_str(f64)`/`json_encode` — упрощённый `%g`-подобный
  алгоритм (6 значащих цифр, обычный диапазон; `inf`/`nan` и очень большие
  экспоненты не форматируются как C `%g`); JSON-числа с плавающей точкой парсятся
  как `mantissa * 10^k` (простые значения совпадают с host, точность последнего
  бита для длинных мантисс не гарантируется); целые больше `i64` не поддержаны;
- статическая область строк ограничена 64 KiB (offset 1024, перед байтами u32 LE
  длина) + фиксированная data-преамбула runtime-литералов с offset 128;
  динамический heap — от 65536 до 1 MiB;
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
4. Структура модуля: Type, Import, Function, Memory (16 pages), Global (heap
   pointer), Export (`memory`, `main`), Code, Data. Импорты JS-host (без новых
   импортов — только три print-функции):
   `env.print_i64(i64,i32)`, `env.print_f64(f64,i32)`, `env.print_str(i32,i32)`.
   Внутренние WASM-функции (45 runtime-хелперов, hex-тела встроены в эмиттер):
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
объекта/документа; `wasm_nn.kenga` — MLP 2→4→1 (softsign, online SGD) учится
XOR 4/4. Все примеры целиком исполняются в WebAssembly без C-компилятора и
C-рантайма (2–9 КБ wasm, Node ~0.06 с), вывод побайтово совпадает с нативным
lite-хостом (`--lite`) после нормализации переводов строк.

### Нативная пара (lite-хост) и честная граница с more-VM

Тот же Map + JSON runtime добавлен в C-хост `bootstrap/kenga_lite.c`
(`TAG_MAP`/`TAG_BOOL`/`TAG_NULL`, map-heap, рекурсивный JSON-парсер/энкодер,
опкоды `OP_MAP_*`/`OP_JSON_*` в `rt_types`/`rt_factor`/`rt_vm`; генераторы
`rt_*.kenga` обновлены и `.inc.c` перегенерированы). Поэтому `kenga-lite
run --lite file.kenga` и WASM дают одинаковый вывод для `wasm_map.kenga` и
`wasm_data.kenga`; именно это проверяет `scripts/wasm-smoke.sh`.

Граница: в репозитории `kenga-lite run file.kenga` **без** `--lite` по-прежнему
уходит в `more.kenga` (more-VM), где исторически есть `map_*`/`json_set`/
`json_get`/`json_escape` на списках, но ещё нет новых `json_parse`/`json_encode`/
`dyn`-аксессоров. В standalone-бинаре без `kenga/compiler/more.kenga` работает
lite-хост, поэтому новые builtins доступны и без `--lite`.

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
