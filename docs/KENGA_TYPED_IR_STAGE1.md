# Kenga Typed IR — Stage 1 (2026-12-18)

Статус: **реализован и проверен Gate `architecture-stage1`** (baseline Stage 1,
поверх замороженных L0–OOP-A и self-host fixpoint). Языковая семантика не
менялась; legacy-путь и backend'ы остаются эталоном до поэтапной миграции.

## 1. Цель и границы Stage 1

Stage 1 — вертикальный срез типизированного IR в C-хосте (`bootstrap/kenga_l2.c`)
по strangler-схеме:

- единая схема JSON `kenga-ir` schema 1 для модулей, импортов, типов, struct/impl,
  функций, методов и выражений (выражения пока как *typed expression footprint*:
  владелец, статический тип и span);
- байтовые spans для каждого объявления и выражения, проверяемые против исходника;
- канонические диагностики L2/OOP-A сохраняются, `emit-ir` даёт тот же stderr,
  что и обычный путь компиляции;
- legacy-источники без заголовка `module <name>;` не трогаются: для них `emit-ir`
  возвращает fallback-конверт `dialect: "legacy"` с пустым `modules`;
- backend'ы (`lite`, `more`, `lower_c`, `lower_kv`, `wasm`) не переписываются и
  продолжают получать существующий текст/токен-правки; IR пока только
  параллельный проход (dual-run).

Сознательно **не входит** в Stage 1:

- структурированный expression AST / CFG / SSA и замена token-edit lowering;
- generics, traits, `List<T>`, `Map<K,V>`, `Option`/`Result`;
- новая модель памяти, runtime/capability enforcement, FFI, async;
- миграция backend'ов на IR (только после доказательства эквивалентности);
- любые сущности Kenga Agent / Experience и Native Kenga Model — они остаются
  в независимых треках.

## 2. Поток данных и dual-run

```
.kenga (module / legacy)
        │
        ▼
 bootstrap/kenga_lite.c + kenga_l2.c
        │
        ├── существующий front-end ──► token edits / flatten ──► backend'ы ──► 4 среды
        │                                                       (эталон, не изменён)
        │
        └── l2_emit_ir_file() (тот же tokenizer/resolver/typechecker)
                │
                ▼
        kenga-ir JSON (schema 1)  ──► scripts/architecture_stage1.py
                                      (schema/spans/golden/corpus/лимиты)
```

`emit-ir` использует тот же разбор и проверку типов, что и компиляция, поэтому
любая семантическая ошибка L2/OOP-A воспроизводится в том же виде. При
успешном разборе `l2_check_all()` дополнительно собирает footprint выражений.
Существующий вывод байткода/C/WASM не зависит от IR.

## 3. CLI

```
kenga-lite emit-ir <input.kenga> [-o out.ir.json]
```

- по умолчанию выход `out.ir.json`; при ошибке компиляции файл не создаётся;
- код возврата 0 — IR записан; 1 — ошибка чтения/записи или каноническая ошибка
  компиляции L2/OOP-A; 2 — неверное использование CLI;
- help (`kenga-lite help`) перечисляет `emit-ir`.

## 4. Схема `kenga-ir` schema 1

### 4.1 Конверт

```json
{
  "format": "kenga-ir",
  "schema_version": 1,
  "stage": "1.0",
  "dialect": "module",
  "spans": "byte_offsets",
  "root_module_id": 0,
  "diagnostics": {"strict": true, "canonical_error_prefix": "kenga: compile error"},
  "modules": []
}
```

- `dialect`: `"module"` — обычный модульный IR; `"legacy"` — fallback для
  legacy-источника: `root_module_id: null`, `modules: []`, `diagnostics` и
  `spans` присутствуют, семантика legacy не интерпретируется IR.
- `root_module_id` всегда `0` для `module`-диалекта: корневой файл является
  модулем 0, импорты получают последовательные id.

### 4.2 Модуль

Поля элемента `modules[]`:

| Поле | Тип | Смысл |
|---|---|---|
| `id` | int | последовательный id модуля (0 = корень) |
| `name` | string | имя из `module <name>;` |
| `path` | string | нормализованный root-relative POSIX путь исходника |
| `source_bytes` | int | длина исходника в байтах (должна совпадать с файлом) |
| `span` | span | span заголовка `module <name>;` |
| `capabilities` | string[] | статически обнаруженные builtin-возможности: `argv`, `files`, `env`, `network`, `time` |
| `imports` | object[] | импорты модуля |
| `structs` | object[] | OOP-A struct-объявления и layout |
| `functions` | object[] | функции модуля |
| `methods` | object[] | `impl`-методы модуля |
| `expressions` | object[] | typed expression footprint модуля |

`capabilities` — пока только аннотация (поиск имён builtin в токенах модуля:
`argc`/`arg` → `argv`; `read_file`/`write_file`/`append_file`/`file_exists`/
`read_line` → `files`; `getenv` → `env`; `http_request` → `network`;
`now_ms`/`sleep_ms` → `time`). Runtime-проверка возможностей не добавлена,
WASM-неподдерживаемые возможности по-прежнему честно `unsupported` в своих gate.

### 4.3 Импорт

```json
{"kind":"namespace","spec":"../fixtures/geom.kenga","target_id":1,"alias":"g",
 "name":null,"local":null,"span":{"line":2,"start":12,"end":49}}
```

- `kind`: `"namespace"` (`alias` заполнен, `name`/`local` = null) или
  `"selective"` (`name`/`local` заполнены, `alias` = null);
- `target_id` обязан ссылаться на существующий модуль; граф импортов ацикличен
  (проверяется валидатором gate, как и L2-MOD-CYCLE).

### 4.4 Struct, поля и flat-leaf layout

```json
{
  "id": 0, "name": "Outer", "exported": true,
  "decl_span": {"line": 5, "start": 70, "end": 123},
  "fields": [
    {"name":"p","type":"Inner","private":false,"first_leaf":0,"leaf_count":2,
     "span":{"line":7,"start":90,"end":93}},
    {"name":"n","type":"i64","private":false,"first_leaf":2,"leaf_count":1,
     "span":{"line":8,"start":100,"end":104}}
  ],
  "leaves": [
    {"name":"f0","type":"i64"},{"name":"f1","type":"i64"},{"name":"f2","type":"i64"}
  ]
}
```

- `fields` идут в порядке объявления; `first_leaf`/`leaf_count` описывают
  непрерывное покрытие `leaves` (вложенные struct-поля разворачиваются в листья);
- `private` фиксирует модификатор доступа; `decl_span` покрывает весь
  `[export] struct ... }`; `span` поля указывает на имя поля (или `private`);
- `leaves[].name` — backend-имена плоских слотов, `leaves[].type` — типы листьев;
- `id` struct'а уникален глобально (используется в `owner_struct_id` методов и в
  именах helper-функций копирования).

### 4.5 Функция

```json
{
  "name":"main","exported":false,"backend":"main",
  "signature":{"params":[],"return":"i64"},
  "decl_span":{"line":3,"start":60,"end":72},
  "body_span":{"line":3,"start":73,"end":120}
}
```

- `signature.params[]`: `{name, type}`; `return` — имя типа (`i64`, `f64`, `str`,
  `list`, `map`, `dyn`, `void`, имя struct'а);
- `backend` — mangled-имя, которое получает backend;
- `decl_span` — сигнатура без тела, `body_span` — от `{` до `}` включительно;
  `decl_span.end <= body_span.start`.

### 4.6 Метод (`impl`)

```json
{
  "name":"total","exported":true,"owner_struct":"Outer","owner_struct_id":1,
  "backend":"__oop_m_1_total",
  "signature":{"params":[{"name":"self","type":"Outer"},{"name":"k","type":"i64"}],
               "return":"i64"},
  "header_span":{"line":12,"start":200,"end":236},
  "body_span":{"line":12,"start":228,"end":260}
}
```

- первый параметр сигнатуры — `self: <owner_struct>`;
- `backend` начинается с `__oop_m_` и уникален в модуле;
- `owner_struct`/`owner_struct_id` обязаны совпадать с real struct'ом этого же
  модуля;
- `header_span` начинается не позже `body_span` и заканчивается не позже конца
  `body_span`.

### 4.7 Typed expression footprint

```json
{
  "scope":"__oop_m_1_total","kind":"method","module_id":1,"type":"i64",
  "span":{"line":14,"start":250,"end":267}
}
```

- каждая запись — выражение, разобранное typechecker'ом: `scope` — backend
  функции/метода-владельца, `kind` — `function` или `method`, `module_id` —
  id модуля, `type` — выведенный статический тип, `span` — точный диапазон
  токенов выражения в исходнике;
- `span` каждого выражения обязан лежать внутри `body_span` своего scope;
  непустое тело обязано иметь хотя бы один expression footprint;
- footprint сохраняет перекрывающиеся вложенные выражения (аргументы, операнды,
  условия, ветви `?:`) в порядке разбора; это источник для source-map и базы для
  будущего структурированного AST/IR. Точная структура узлов (бинарные/унарные
  операции, вызовы, lvalue) в Stage 1 ещё не сериализуется — это следующий срез.

### 4.8 Spans и source-map

- смещения `start`/`end` — **0-based байтовые** полуоткрытые интервалы `[start, end)`
  в исходном файле модуля;
- `line` — **1-based** номер строки начала; проверяется как
  `1 + count('\n' в source[:start])`;
- все span-объекты в IR проверяются валидатором gate на границы файла,
  непустоту и соответствие строки; `source_bytes` сверяется с фактическим
  размером файла; `path` обязан быть нормализованным root-relative POSIX путём.

## 5. Диагностика

`emit-ir` при ошибке L2/OOP-A:

- завершается с кодом 1, ничего не пишет в stdout и не создаёт выходной файл;
- печатает в stderr ту же каноническую строку
  `kenga: compile error[<CODE>]: module '<m>' line <n>: <message>`, что и
  обычный compile/run путь (проверяется для всех error-кейсов Stage 1 и для всех
  path-bearing `compile_error` тестов L2/L2.1/OOP-A);
- код диагностики сохраняется в `diagnostics.canonical_error_prefix`/тестах
  отрицательных IR-случаев.

Валидатор схемы (`scripts/architecture_stage1.py`) самопроверяется 10
негативными мутациями golden IR: неверный `format`/`schema_version`, выход span
за границы, неверная строка span, несогласованный leaf layout, висячий импорт,
неизвестный scope выражения, выражение вне тела, дублирующийся backend-символ,
отсутствующий owner struct метода. Каждая мутация обязана быть отклонена.

## 6. Legacy fallback

Файлы без `module <name>;` не меняют поведение:

- `kenga-lite emit-ir legacy.kenga -o out.json` возвращает:
  `dialect: "legacy"`, `root_module_id: null`, `modules: []`, `spans: "byte_offsets"`,
  `diagnostics` с тем же конвертом;
- legacy-компиляция/исполнение и все legacy backend'ы идут старым путём без
  участия IR; mixing legacy и module-диалектов не разрешён (как и раньше).

## 7. Gate `architecture-stage1`

Артефакты:

- `docs/KENGA_TYPED_IR_STAGE1.md` — эта спецификация;
- `scripts/architecture_stage1_manifest.json` — фикстуры, ожидаемые метаданные,
  error-кейсы, schema-negative кейсы, corpus-манифесты, лимиты;
- `scripts/architecture_stage1.py` — раннер/валидатор/отчёт;
- `tests/architecture_stage1/golden/*.ir.json` — golden IR 5 фикстур
  (OOP-A nested/private, L2.2 indexer, L2 nested graph, legacy);
- `docs/ARCHITECTURE_STAGE1_REPORT.json` — отчёт последнего прогона;
- CI job `architecture-stage1`.

Что проверяет раннер:

1. **Fixtures (5)**: `emit-ir` успешен, два запуска байт-идентичны, JSON
   соответствует схеме и ожидаемым метаданным, golden совпадает байт-в-байт,
   все spans валидны, IR ≤ 262144 байт, время ≤ 30 с, RSS ≤ 512 MiB (если
   измерим).
2. **Error cases (2)**: канонический stderr совпадает с compile path и
   манифестом, выходной файл не создаётся.
3. **Schema-negative (10)**: валидатор отклоняет каждую повреждённую IR.
4. **Corpus dual-run**: все path-bearing тесты из
   `language_gate_l2_manifest.json` (29), `language_gate_l2_1_manifest.json`
   (24 из 32; 8 генерируемых графов создаются раннером L2.1 во временной
   директории и в IR-corpus не входят), `language_gate_l2_2_manifest.json` (22)
   и `language_gate_oop_a_manifest.json` (31) — итого **92 уникальных пути**:
   `run`/`runtime_error` обязаны дать валидный IR, `compile_error` — тот же
   канонический stderr, что и существующий gate. В корпусе 48 успешных IR и
   44 канонических compile-error (0 падений).
5. **Source/duplicate budget**: `bootstrap/kenga_l2.c` ≤ 140000 байт (бюджет Stage 1 был 112000; поднят при Stage 2.1 generics),
   `bootstrap/kenga_lite.c` ≤ 25000 байт, число определений `resolve_imports`
   в `kenga/**/*.kenga` ≤ 4 (baseline Stage 0 — 4; новых дублирующих
   резолверов/парсеров не добавлено).
6. **Regression**: последовательно запускаются все существующие gate'ы
   `language-gate-l0/l1/l2/l2-1/l2-2/oop-a` (зелёные), `scripts/selfhost-proof.sh`
   (fixpoint `gen0.c == gen2.c`, 480599 байт) и `scripts/wasm-smoke.sh`.

Измеренные метрики Stage 1 (Windows 11, Python 3.14.2, Node v24.18.0; отчёт
`docs/ARCHITECTURE_STAGE1_REPORT.json`):

- `bootstrap/kenga_l2.c`: 102549 байт / 2786 строк; `bootstrap/kenga_lite.c`:
  19481 байт / 513 строк;
- IR fixtures: 7451 + 5848 + 37974 + 8055 + 210 = **59538 байт**; отношение
  IR/исходники модулей от 7.0× до 10.5×; максимальное время `emit-ir` на
  фикстуре ≈ 19.3 мс;
- corpus: 92 пути, 0 падений; regression: L0 10/10 + tool 7/7, L1 71/71
  required (+1 optional WASM unsupported), L2.0 116/116, L2.1 128/128,
  L2.2 70/70 required (+18 optional WASM unsupported), OOP-A 124/124;
  self-host fixpoint 480599 байт; WASM smoke OK.

## 8. Критерии выхода Stage 1

- [x] спецификация схемы `kenga-ir` schema 1 (модули, импорты, struct/layout,
  функции, методы, typed expression footprint, spans, диагностики, capability-
  аннотации);
- [x] один IR-проход в C-хосте покрывает L2/OOP-A (и legacy через fallback) без
  изменения пользовательской семантики;
- [x] все L0–OOP-A gate'ы зелёные, self-host fixpoint без регрессии;
- [x] CI проверяет schema/IR consistency, golden, spans, диагностики, лимиты и
  корпус;
- [x] измерены размер/время IR, source budget и baseline дублей;
- [x] backend'ы не переписаны big-bang; их замена на IR остаётся отдельным
  последующим шагом после equivalence-proof.

Следующий срез (Stage 2): generics / typed collections / traits поверх этого
IR-фундамента, затем структурированный expression AST/IR и постепенная миграция
backend'ов.
