# Kenga L2.1 — Runtime Stress Contract

Дата: **2026-12-18**. Спецификация Language Gate **L2.1** (Runtime Stress).
L2.0 Module & Type Contract остаётся закрытым baseline (тег
`language-gate-l2.0` на `000a38e`); L2.1 проверяет устойчивость уже
существующих модулей, типов, памяти и исполнения под нагрузкой и добавляет
явный предел глубины резолвера модулей.

## 1. Область

L2.1 — отдельный набор из **32 сценариев** (по 8 на каждое направление):

| Направление | Что проверяется | Сценарии |
|---|---|---|
| `modules/` | глубина импортов, широкий fanout, ромбы/повторные импорты, дедупликация, циклы, отсутствующий модуль, предел глубины | `deep_chain_64`, `deep_chain_200`, `wide_fanout_64`, `diamond_64`, `repeated_shared_64`, `large_cycle_128`, `over_depth_300`, `missing_deep_128` |
| `types/` | сложные выражения, вложенные вызовы, границы `i64`, UTF-8 строки, `dyn` JSON, локальные коллекции, рекурсия, негативная ошибка вложенного вызова | `complex_expressions`, `nested_calls`, `boundaries_i64`, `strings_utf8`, `dyn_json_typed`, `collections_local`, `recursive_calls`, `type_error_nested_call` |
| `memory/` | большие строки, списки, map, JSON-массивы, вложенный JSON, мутация и split | `string_64k`, `string_slice_search`, `list_5000`, `map_1000`, `json_array_1000`, `nested_json_depth_64`, `nested_json_mutation`, `string_split_1000` |
| `execution/` | глубокая рекурсия, взаимная рекурсия, call-heavy fib, длинные/вложенные циклы, цепочка функций, цикл вызовов, контролируемая runtime-ошибка после работы | `recursion_2000`, `mutual_recursion_1000`, `fib_18`, `long_loop_50000`, `nested_loops_200x100`, `call_chain_64`, `call_loop_5000`, `recursion_after_work_error` |

Все 4 среды (`wasm`, `lite`, `more`, `native`) обязательны для каждого
сценария. Положительные сценарии (`run`) должны давать одинаковый
нормализованный stdout; ошибки компиляции (`compile_error`) — одинаковый
канонический `kenga: compile error[L2-...]`; контролируемая runtime-ошибка
(`runtime_error`) — точный ожидаемый exit/stdout/stderr каждой среды.

## 2. Большие графы модулей

Большие графы не коммитятся сотнями файлов, а детерминированно генерируются
runner’ом во временном каталоге:

- `chain(N)` — цепочка из N модулей `m_0 -> m_1 -> ...`; каждый экспортирует
  функцию, вызывающую следующий модуль; глубина 64 и 200 (ниже предела 256).
- `wide(64)` — корень импортирует 64 модуля под разными namespace-алиасами и
  вызывает все экспорты.
- `diamond(64)` — DAG, где узлы импортируют двух общих детей (`i+1`, `i+2`);
  один модуль загружается/генерируется один раз, несмотря на множество путей.
- `repeated(64)` — один модуль импортируется 64 раза, в т.ч. через
  `./shared.kenga` и `././shared.kenga` (нормализация путей + дедупликация).
- `cycle(128)` — цикл из 128 модулей, должен контролируемо завершиться
  `L2-MOD-CYCLE`.
- `chain(300)` — превышает предел глубины, должен завершиться
  `L2-MOD-DEPTH` (не падением C-стека).
- `chain(128, missing=true)` — отсутствующий модуль на глубине 129, должен
  завершиться `L2-MOD-MISSING`.

### L2-MOD-DEPTH

L2.1 добавляет жёсткий предел активной цепочки модулей (включая корневой):
**256**. При превышении front-end `bootstrap/kenga_l2.c` печатает
каноническую ошибку

```
kenga: compile error[L2-MOD-DEPTH]: module '<name>' line <N>: import nesting exceeds limit 256 at '<spec>'
```

с exit 1 и пустым stdout одинаково на всех 4 средах. Это защищает резолвер
от неконтролируемого рекурсивного обхода C-стека. Ошибка дополняет коды
L2.0 (`L2-MOD-*`, `L2-TYPE-*`) и не меняет поведение файлов ниже предела.

## 3. Лимиты

Лимиты заданы в `scripts/language_gate_l2_1_manifest.json` и проверяются для
каждой ячейки test×env (измерения wall-clock и peak RSS; на Linux CI
используется `wait4` maxrss, на Windows — `psutil`/sampled RSS при наличии):

| Лимит | Значение |
|---|---|
| `wasm`, `lite`, `native` wall_ms | 10 000 мс |
| `more` wall_ms | 60 000 мс |
| `wasm`, `lite`, `native` peak_rss_mib | 256 MiB |
| `more` peak_rss_mib | 512 MiB |
| `emit_timeout_ms` / `build_timeout_ms` | 60 000 мс |
| `max_source_bytes_per_test` | 131 072 байт |
| `max_source_files_per_test` | 512 файлов |
| `max_generated_modules` | 512 модулей |
| `module_depth_limit` | 256 активных модулей |

Runner считает входные файлы по графу импортов (root + достижимые
`.kenga`-файлы), записывает фактические `files/modules/source_bytes` и
сверяет их с ожидаемыми в манифесте и с лимитами. Превышение любого лимита —
fail gate, даже если stdout совпал.

## 4. Контролируемые негативные сценарии

- `modules/large_cycle_128` — `L2-MOD-CYCLE`.
- `modules/over_depth_300` — `L2-MOD-DEPTH`.
- `modules/missing_deep_128` — `L2-MOD-MISSING`.
- `types/type_error_nested_call` — `L2-TYPE-ARG`.
- `execution/recursion_after_work_error` — 100-уровневая рекурсия доводит до
  `i64` деления на ноль; среда завершается контролируемым runtime error
  (точные сообщения зафиксированы по средам в манифесте, как в L1).

Все негативные сценарии обязаны завершиться за отведённый бюджет, без
зависания, без тихого успешного выхода и без повреждения данных. L2.1 **не**
пытается намеренно исчерпывать RAM/стек через OOM/stack overflow: лимиты
ресурсов являются внешними budget-проверками runner’а, а не новым API
исключений/аллокаторов.

## 5. Что вне L2.1

- Отдельная компиляция модулей, бинарные интерфейсы, package manager —
  осознанно отложены: flatten-подход не переделывается без доказательств
  узкого места.
- Generics, параметрические коллекции, GC/ownership, потоки/atomics, FFI,
  toolchain (formatter/LSP/debugger), stdlib БД/крипто — backlog roadmap.
- OOP не входит в L2.1; дизайн-предложение зафиксировано отдельно в
  `docs/ADR_OOP_DESIGN.md` (методы/инкапсуляция — кандидат после L2.2;
  классическое наследование не рекомендуется).
