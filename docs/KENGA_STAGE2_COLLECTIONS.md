# Kenga Stage 2.0 — Typed Collections `List<T>` / `Map<K,V>` (2026-12-18)

Статус: **первый вертикальный срез Stage 2 — Gate `STAGE2-COLLECTIONS`**.
Поверх Stage 1 Typed IR / `kenga-ir` schema 1, L0–OOP-A и self-host fixpoint.
Полный Stage 2 (generic struct/impl/fn, traits/static dispatch) остаётся
следующими срезами; здесь зафиксирован строго типизированный контракт
встроенных коллекций без `dyn`-обходов и без переписывания backend'ов.

## 1. Синтаксис и область действия

Только `module`-диалект; legacy `list`/`map` и legacy-исходники не изменены.

```kenga
let xs: List<i64> = list_new<i64>();
xs = push(xs, 10);
xs[0] = 15;
println(xs[0]);
let part: List<i64> = slice(xs, 0, 1);

let m: Map<str, i64> = map_new<str, i64>();
m = map_set(m, "a", 7);
println(map_get(m, "a"));
println(map_has(m, "a"));
```

- `List<T>` — ровно один аргумент типа; `Map<K,V>` — ровно два.
- Допустимые аргументы: `i64`, `f64`, `str`, `dyn`, OOP-A struct, а также
  вложенные `List<...>` / `Map<...,...>` (глубина до 8).
- Не допускаются как аргументы: untyped `list`, untyped `map`, `void`,
  неизвестные типы. Ключ `Map` — только `i64` или `str`.
- Типизированная коллекция и untyped `list`/`map` **несовместимы** в обе
  стороны; `dyn` не является обходом для typed-позиций. Возврат/параметр/let
  проверяются статически.

### 1.1 Конструкторы и lowering

- `list_new<T>()` — типизированный конструктор `List<T>`. Lowering: замена
  вызова на `[]` (существующий backend-литерал).
- `map_new<K,V>()` — типизированный конструктор `Map<K,V>`. Lowering: замена
  на `map_new()` (существующий builtin).
- Аннотации `List<T>`/`Map<K,V>` в исходнике, попадающем в backend, заменяются
  на `list`/`map`; в `struct`/`impl` заголовках и `copy`-helper'ах
  используются backend-имена типов (`list`/`map`).
- Runtime не переписан: значение остаётся обычным `list`/`map` Value;
  типизация — статический контракт front-end'а. IR сохраняет точные имена
  `List<i64>` / `Map<str, i64>` в сигнатурах, полях и типах выражений.

## 2. Операции и статические правила

| Операция | Тип результата | Проверка |
|---|---|---|
| `len(xs)` | `i64` | принимает `List<T>`, `Map<K,V>`, `str`, untyped `list/map`, `dyn` |
| `push(xs, v)` | тот же `List<T>` | `v` совместим с `T`, иначе `L2-TYPE-COL-ELEM` |
| `slice(xs, a, b)` | тот же `List<T>` | `a`/`b` — `i64` |
| `xs[i]` | `T` | `i` — `i64`; для `Map` — `L2-TYPE-COL-ARG` |
| `xs[i] = v` | — | `v` совместим с `T`, иначе `L2-TYPE-COL-ELEM`; только `=`; для `Map` — `L2-TYPE-COL-ARG` |
| `for x in xs` | `x: T` | только `List<T>`; `Map` — `L2-TYPE-ARG` |
| `map_set(m, k, v)` | тот же `Map<K,V>` | `k` совместим с `K` (`L2-TYPE-COL-KEY`), `v` с `V` (`L2-TYPE-COL-VALUE`) |
| `map_get(m, k)` | `V` | `k` совместим с `K` (`L2-TYPE-COL-KEY`) |
| `map_has(m, k)` | `i64` | `k` совместим с `K` (`L2-TYPE-COL-KEY`) |
| `map_new<...>()` | `Map<K,V>` | ровно 2 type-аргумента |
| `list_new<...>()` | `List<T>` | ровно 1 type-аргумент |

Обычные `L2-TYPE-LET`, `L2-TYPE-ARG`, `L2-TYPE-RETURN`, `L2-TYPE-ASSIGN`
продолжают работать для несовместимости типов (например `List<str>` в
параметре `List<i64>`).

## 3. Канонические диагностики

Формат прежний: `kenga: compile error[<CODE>]: module '<m>' line <n>: <msg>` на
всех 4 средах до backend'а; выходной файл/исполнение не создаются.

- `L2-TYPE-GENERIC-ARITY` — неверное число/структура type-аргументов
  (`List`, `List<i64, str>`, `map_new<str>()`, лишний `>`, отсутствие `<` и т.п.);
- `L2-TYPE-GENERIC-ARG` — недопустимый аргумент (`List<list>`, `Map<f64,i64>`,
  неизвестный/`void` тип);
- `L2-TYPE-COL-ELEM` — несовместимый элемент при `push` или записи `xs[i] = v`;
- `L2-TYPE-COL-KEY` — несовместимый ключ `map_set`/`map_get`/`map_has`;
- `L2-TYPE-COL-VALUE` — несовместимое значение `map_set`;
- `L2-TYPE-COL-ARG` — операция не для этой коллекции (индексация/запись
  `Map<K,V>` через `[]`, запись только `=` и т.п.).

## 4. Capability honesty (WASM MVP)

WASM backend, как и раньше, не поддерживает list-параметры/возвраты функций и
`for-in` по списку; это **явно помечено** в манифесте как `optional_envs:
["wasm"]` с capability-строкой и учитывается статусом `unsupported`, а **не**
`pass`. Основные операции `List<T>`/`Map<K,V>` (конструкторы, push/index/
assignment/len/slice, map_set/get/has/len, map-функции, cross-module map)
проходят на всех 4 средах. Два optional-теста (`list_funcs_for_in`,
`list_cross_module`) на WASM дают `unsupported` (2 ячейки), на lite/more/native
— зелёные.

## 5. Gate `language-gate-stage2-collections`

- `scripts/language_gate_stage2_collections_manifest.json` — 29 тестов:
  8 positive (6 required all-env + 2 optional-WASM), 21 negative.
- `scripts/language_gate_stage2_collections.py` — раннер/отчёт (wall/RSS/
  source-лимиты, golden stdout parity, canonical error parity, explicit
  unsupported never pass).
- `tests/conformance_stage2_collections/positive|errors|fixtures` — тесты,
  включая вложенные generic-типы в объявлениях, cross-module map/list,
  `List<str>`, `List<f64>`, `Map<i64,str>`, for-in, slice, все
  `L2-TYPE-GENERIC-*`/`L2-TYPE-COL-*` ошибки.
- `docs/LANGUAGE_GATE_STAGE2_COLLECTIONS_REPORT.json` — последний отчёт:
  **114/114 required pass**, 2 optional WASM `unsupported` (не pass),
  0 fail/skipped/input/budget нарушений; source/IR/selfhost Stage 1 зелёные.
- CI job `language-gate-stage2-collections`.

## 6. Что остаётся на следующие срезы Stage 2

- generic `struct Box<T>` / generic `fn` / generic `impl` с monomorphization
  и специализированными helper'ами/span-ами;
- traits/interfaces и статическая диспетчеризация (compile-time contract
  tests, bounds), `Option`/`Result` и pattern matching;
- миграция backend'ов на IR (после equivalence proof) и memory model Stage 3.
