# Kenga Architecture Review — Stage 0 (2026-12-18)

**Статус:** архитектурный аудит, **ни одна строка исходников не менялась**.
Дата: 2026-12-18. Базовая точка: `main` = `63ed79d`; замороженные вехи:
`language-gate-l1` (`8a407b2`), `language-gate-l2.0` (`000a38e`),
`language-gate-l2.1` (`8dfa16a`), `language-gate-l2.2` (`8f750e7`).

Цель Stage 0 — не добавить очередной синтаксис, а понять, что уже построено,
где архитектурные блокеры для генераций/памяти/инструментов и какие
измеримые этапы должны идти следующими. Отдельно зафиксировано, что
Agent/Experience и Native Model не смешиваются с Language-треком.

## 1. Краткий вывод

Kenga уже имеет доказуемое ядро (L0–L2.2, OOP-A) и self-host fixpoint, но
текущая архитектура — **набор работающих независимых front-end/backend
цепочек с общим C99-хостом**, а не единая компиляторная платформа. Главные
архитектурные долги:

1. **Нет AST и общего типизированного IR.** L2/OOP-A front-end работает на
   потоке токенов и текстовых правках (`kenga_l2.c`), каждый backend снова
   разбирает исходник. Это главный блокер для generics, вывода типов,
   traits, LSP/отладчика и оптимизаций.
2. **Дублирование парсеров, резолверов и типовых правил.** В дереве пять
   самостоятельных front-end’ов и несколько независимых реализаций импорта;
   OOP-A живёт только в L2-слое, legacy `struct` имеет другое поведение.
3. **Нет единой модели памяти.** lite/more/lower_c/lower_kv используют
   разные heap/`realloc`-механизмы, WASM — bump-линейную память 512 MiB;
   владение/GC/arena/FFI не формализованы. Value-семантика OOP-A реализована
   копирующими хелперами front-end’а, а не моделью runtime.
4. **Типовая система — контракт модулей/сигнатур, не полная система типов.**
   Нет generics, параметризованных `List<T>/Map<K,V>`, traits/interfaces,
   Option/Result, строгого вывода; `dyn` — постепенный обход.
5. **Runtime/capability-слой не формализован как платформа.** Platform-builtins
   различаются по средам (WASM явно `unsupported`), ошибки legacy-сред
   различаются, системных API/FFI/процессов/потоков/list_dir нет.
6. **Toolchain отсутствует как продукт.** Есть CLI `run/eval/emit-c/emit-wasm/
   build/chat/demo/version/help` и Python-скрипты Gate’ов, но нет
   `kenga.toml`, `kenga new/check/test/fmt/package`, LSP, debugger, profiler,
   полноценного тест-раннера и версионирования библиотек.
7. **Flatten-модули пока достаточны, но нет доказательств масштабирования.**
   L2 разделяет циклы/дедупликацию и глубину 256, однако отдельной
   компиляции/бинарных интерфейсов нет; переписывать это сейчас не нужно,
   нужен измеримый trigger для перехода.

Рекомендация: **следующий инженерный шаг — не generics как расширение
токенового front-end’а, а Stage 1: общий AST/типизированный IR и протокол
его совместимости с существующими backend’ами.** Generics, traits, память,
FFI и tooling должны проектироваться поверх него.

## 2. Карта системы «как есть»

### 2.1 Поток компиляции/исполнения

```
                 .kenga source (module / legacy)
                              │
                    kenga-lite C99 host
             bootstrap/kenga_lite.c (+ generated/*.inc.c)
                              │
        ┌─────────────────────┴──────────────────────┐
        │                                             │
  L2/OOP-A front-end                         legacy path
  bootstrap/kenga_l2.c                       (no `module` header)
  tokenize → parse/typecheck → edits           │
  flatten modules → temp source                │
        │                                             │
        └───────────────┬─────────────────────────────┘
                        │ selected by CLI / source marks
        ┌───────────────┼────────────────┬──────────────────┐
        ▼               ▼                ▼                  ▼
 lite C VM       more.kenga VM      lower_c.kenga      lower_kv.kenga     wasm.kenga
 generated C     bytecode compiler  Kenga→C99          Kenga→C99 (KVal)    Kenga→.wasm hex
 + Node runtime  on lite host       + gcc/cc           + gcc/cc           + Node wasm-run.mjs
```

- `bootstrap/kenga_lite.c` — C99-хост: подключает 22 сгенерированных
  `bootstrap/generated/rt_*.inc.c`, затем `kenga_l2.c` и `rt_cli.inc.c`
  (включения — строки 60–513). C-хост одновременно содержит lite-VM,
  компилятор в C и драйвер CLI.
- `kenga/compiler/more.kenga` — self-host компилятор/VM на Kenga; `resolve_imports`
  строка 915, `vm_exec` 1807, `compile_lite` 3576, `main` 3767.
- `kenga/emit/lower_c.kenga` (1971 строка) — C99 backend без KVal:
  `lower_program` 1597; `lower_kv.kenga` (2462) — C99 backend с KVal:
  `lower_program` 2159; `wasm.kenga` (2488) — независимый WASM-эмиттер:
  `compile_source` 2299. `lower_c`/`lower_kv` имеют собственные
  `resolve_imports` (1399/1975).
- `kenga/emit/rt_cli.kenga` / `bootstrap/generated/rt_cli.inc.c` — CLI.
  Команды: `run`, `eval`, `emit-c`, `emit-wasm`, `build`, `chat`, `demo`,
  `version`, `help`; других продуктовых команд нет.
- В репозитории 34 файла `bootstrap/generated/*.inc.c` общим объёмом
  **410 610 байт** (по `Length`); они являются отслеживаемым генерируемым
  слоем, а не только build-артефактом.

### 2.2 Self-host и fixpoint

`scripts/selfhost-proof.sh`:
1. `emit-c --kv kenga/compiler/more.kenga` → `gen0.c` → `kenga-more-gen1`;
2. `gen1` проходит self-test `kenga-more ok` и компилирует `more.kenga`
   через `lower_kv.kenga` на more-VM → `gen2.c`;
3. `cmp gen0.c gen2.c` — побайтовое совпадение (**480 599 байт** в
   последнем прогоне);
4. `gen2` также проходит self-test и запускает `examples/hello.kenga`.

Это сильная проверка регрессии, но одновременно **жёсткое ограничение на
изменения компилятора**: любой рефакторинг `more.kenga`/`lower_kv.kenga`
должен сохранять детерминированный fixpoint. Для Stage 1 нужен протокол
изменения: старый путь остаётся эталоном, новый AST/IR проходит двойной
прогон и только затем заменяет участок.

## 3. Подсистемы и подтверждённые факты

### 3.1 Front-end, AST и типизированный IR

- В `bootstrap/kenga_l2.c` (2 502 строки): токенизация (`l2_tokenize` 348),
  разбор `struct` (650), `impl` (709), импорт/граф (`l2_load_module` 1041),
  field/method chain (`l2_struct_chain` 1502), выражения (`l2_expr_primary`
  1571), проверка тел (`l2_check_func_body` 2204), emission с текстовыми
  правками/вставками (`l2_emit_module_tokens` 2328), резолвер/L2-вход
  (`l2_resolve_file` 2440).
- **AST нет.** После разбора строятся `L2Edit`-интервалы, `ins_before/
  ins_after` и замены токенов; OOP-A дополнительно делает:
  - flatten вложенных `struct` в flat-leaf backend-поля;
  - статическую подстановку методов через текстовые замены;
  - генерацию copy-хелперов и обёрток value-семантики;
  - текстовые преобразования вложенных литералов и приватности.
  Всё это связано с конкретными позициями токенов, а не с деревом.
- `kenga_l2.c` — C99-код, вкомпилированный в C-хост; `more.kenga` и
  backend’ы — отдельные Kenga-программы. Единого AST/IR между ними нет.
- Legacy-файлы без `module` не проходят L2-слой и обрабатываются старым
  путём (`more`/lite/backend’ы); это сохраняет совместимость, но раздваивает
  семантику.

**Следствие:** generics/type inference/traits/Option/Result, LSP
(symbol spans), debugger (source maps) и оптимизации потребуют общего
типизированного представления. Наращивать текстовые `L2Edit` для generics
означает повторение текущего долга в квадрате.

### 3.2 Система типов

- В `kenga_l2.c` типы — компактный enum `L2_TY_*` (`i64/f64/str/list/map/
  dyn/void/unknown`) плюс динамические struct-типы `L2_TY_STRUCT_BASE + id`;
  `struct`‑типы и методы хранятся в глобальных таблицах `g_oop_structs/
  g_oop_methods`.
- `list`/`map` не параметризованы; элементы `list/map` и значения `dyn` —
  постепенные (`UNKNOWN`/`dyn`); generics, traits/interfaces, Option/Result,
  pattern matching с payload, exhaustive checking нет.
- Проверка типов разделена:
  - L2/OOP-A — статические сигнатуры/аргументы/возвраты/поля/методы и
    канонические `L2-*`/`OOP-*` ошибки;
  - `wasm.kenga` — собственные kind-проверки и отдельные ограничения
    (`enum/match/import/файлы/сеть/list-параметры` не поддержаны);
  - `more.kenga`, `lower_c`, `lower_kv`, lite — legacy-динамика и свои
    сообщения об ошибках.
- OOP-A достиг согласованного уровня A (struct-методы, private, static
  dispatch, value-copy), но **не** является фундаментом для generics:
  параметрические типы, type classes и traits в нём отсутствуют.
- В языке нет nullability/Option и Result; ошибки runtime/ОС завершают
  процесс (`assert`, `die`, `trap`) или возвращают прикладные коды вручную.

### 3.3 Модули и импорт

- L2-резолвер `l2_load_module` (`kenga_l2.c:1041`) поддерживает
  относительные пути, нормализацию, дедупликацию, запрет циклов,
  `L2-MOD-DEPTH` (активная цепочка ≤ 256) и privatность/импорт-алиасы.
  CLI передаёт L2-вход в backend через временный flatten-файл.
- Независимые resolver’ы/загрузчики:
  - C-хост `load_with_imports` (`bootstrap/generated/rt_host.inc.c:120`);
  - `more.kenga:resolve_imports` (915);
  - `lower_c.kenga:resolve_imports` (1399);
  - `lower_kv.kenga:resolve_imports` (1975);
  - L2 `l2_load_module` (1041) + L2 CLI-путь.
- Отдельной компиляции модулей, интерфейсных файлов, бинарных ABI,
  инкрементальной пересборки и нормального package-графа нет. L2.1
  стресс-тесты (цепочка 200, ромбы/повторные импорты, 300 > лимита) и L2.2
  показали, что flatten пока не является узким местом, но trigger для
  отдельной компиляции не определён.

### 3.4 Память

Подтверждённые модели различаются:

| Среда | Представление/память | Освобождение/GC |
|---|---|---|
| lite (`bootstrap/generated/rt_*`) | тегированные `Value`, глобальные `ListHeap`/`StructHeap`/`StrA`, динамические массивы через `xrealloc`, `I64A/ValA` | нет GC; отдельные `vala_free/listh_free/structh_free` только при очистке VM/компилятора; пользовательские графы не освобождаются во время исполнения |
| more VM | Kenga-байткод исполняется на lite-хосте; значения — Kenga-списки/строки/хендлы | аналогично lite; больше ОЗУ из-за интерпретатора и структур компилятора |
| lower_c | C99-типы/`KList` (`realloc`), `malloc` для строк/массивов | нет владения/GC; освобождение не является контрактом |
| lower_kv | `KVal`/`KListObj`/интернированные строки, глобальные таблицы `realloc/malloc` | нет GC; отдельные `free` во внутренних операциях, не общий lifetime |
| wasm | линейная память **8192 pages = 512 MiB**, `heap` bump от 65536 (`wasm.kenga:2405–2418`); строковые данные < 64 KiB | bump-аллокатор, без free/GC и без общего compaction |

- Value-семантика OOP-A (`let b=a`, параметры, возврат, receiver) реализована
  на этапе front-end’а генерацией `__oop_copy_<id>` и обёртками, а не
  runtime-моделью; legacy `struct` остаётся handle/reference-семантикой.
- Нет единого описания lifetimes/ownership/borrow checker/arena/RC/GC;
  `docs/KENGA_RESOURCE_SPEC.md` и roadmap фиксируют это как открытый этап.
- Нет контролируемой диагностики OOM/stack exhaustion на уровне языка:
  часть путей завершает процесс `die()`/abort/trap, часть может упереться в
  лимит WASM; L2.1 намеренно не провоцировал OOM.

### 3.5 Runtime, capabilities и FFI

- Platform-builtins: `argc/arg`, файлы (`read_file`, `write_file`,
  `append_file`, `file_exists`), `getenv`, `http_request`, `read_line`,
  `now_ms`/`sleep_ms`/события; lite/more/native имеют их, WASM — нет
  (`wasm emit error: unknown function ...`; L2.2 фиксирует явный
  `unsupported`, не pass).
- Нет `list_dir`, процессов, сокетов/TLS как stdlib, pthread/Go-подобной
  concurrency, async/await, atomics как переносимого API, полноценного
  системного FFI.
- В `lower_c.kenga` (606–621) есть только low-level intrincics
  `mmio_read*/mmio_write*`, `atomic_load/store/fence`, `asm(...)`; это не
  общий C ABI/FFI и не портативный контракт.
- Ошибки runtime в legacy-средах исторически различаются (например,
  `invalid_json`: `kenga-lite: json_parse: expected string` vs
  `kenga-lite: assert failed` vs `kenga: json_parse: expected string`);
  L2/OOP-A compile errors каноничны, runtime — нет.
- Capability-профили не описаны как формальный манифест платформы (есть
  только частные проверки в Gate-скриптах и документах).

### 3.6 Инструменты разработчика

- В репозитории нет `kenga.toml`, проекта `kenga new`, package manager,
  formatter, linter, check, test runner, LSP, debugger, REPL, profiler.
- Есть CLI-команды `run/eval/emit-c/emit-wasm/build/chat/demo/version/help`
  (`rt_cli.kenga`), self-host build/rebuild-скрипты (`bootstrap/rebuild-*`),
  smoke/Gate Python-скрипты (`scripts/`), `stdlib/` из 9 `.kenga`-файлов без
  версионирования/манифеста.
- Нет исходных карт/отладочной информации для bytecode/C/WASM; emitted C
  содержит runtime, но не имеет DWARF/source map контракта.
- Это подтверждает, что tooling нужно начинать не после всех языковых
  возможностей, а параллельно с появлением AST/IR.

### 3.7 Gate’ы, тесты и продуктовая зрелость

- CI содержит `kenga-lite` и отдельные Language jobs:
  `language-gate-l0`, `language-gate-l1`, `language-gate-l2` (L2.0),
  `language-gate-l2-1` (L2.1), `language-gate-l2-2` (L2.2),
  `language-gate-oop-a` (OOP-A), плюс отдельные research/smoke jobs
  Agent/Model.
- Последние Language-результаты: L0 10/10 + 7/7 tool; L1 71/71 + 1 optional
  unsupported; L2.0 116/116; L2.1 128/128; L2.2 70/70 required + 18 optional
  WASM unsupported; OOP-A 124/124.
- Примеры и приложения (`tests/conformance*`, `tests/apps_l2_2`,
  `tests/conformance_oop_a`, `examples/`) находятся в одном репозитории и
  проверяются внешними Python-runner’ами; **независимых внешних проектов**,
  собственного HTTP-сервера/БД/пакетного менеджера/JSON-парсера на Kenga
  пока нет (кроме тестовых/демонстрационных приложений).
- `docs/BENCH.md` содержит честные замеры на выбранных ML/CPU задачах, но
  нет единого benchmark suite по категориям пользователя (арифметика,
  коллекции, строки, JSON, сеть, параллельные задачи, компиляция) против
  C/Rust/C++/Go/Python, а также compile-time/startup/artifact/dependency
  матрицы.

## 4. Зависимости подсистем

| Подсистема | Зависит от | Потребители | Риск изменения |
|---|---|---|---|
| C99-хост + generated includes | libc/Node/curl/WinHTTP (platform), generator sync | все среды, CLI | высокий: selfhost/fixpoint, Windows/Linux parity |
| L2/OOP-A front-end (`kenga_l2.c`) | токенайзер, struct/method-таблицы, CLI temp-file | все 4 среды для `module`-файлов | высокий: текстовые правки, дублирует типы/семантику |
| L2 module resolver | пути/дедуп/циклы/глубина 256 | L2/OOP-A, gate L2.1/L2.2 | средний; нет отдельной компиляции |
| `more.kenga` VM/compiler | lite VM, Kenga stdlib, legacy resolver | self-host fixpoint, `run` non-lite, legacy gates | очень высокий: fixpoint 480 599 Б |
| `lower_c` / `lower_kv` | свои парсеры/резолверы, C99 runtime | `emit-c`, `build`, native Gates | высокий: дублирование и расхождения |
| `wasm.kenga` | свой парсер/kind-чекер, линейная память, Node host | WASM Gates, L2.2 portable | высокий: MVP-ограничения, статическая типизация |
| runtime-модели (`rt_*`, `rt_kval`, wasm heap) | C99/JS host, malloc/arena | все backend’ы | очень высокий: память/ошибки/FFI/безопасность |
| CLI/selfhost scripts | host, backends, file/network builtins | пользователь, CI | средний |
| Gate’ы/манифесты/report | Python runner + все среды | CI/Pages | низкий для языка, но растёт число ручных скриптов |

## 5. Блокеры и открытые вопросы (приоритизировано)

| ID | Блокер | Подтверждение | Влияние |
|---|---|---|---|
| **B1** | Нет AST/типизированного IR; фронтенд — токеновые правки | `kenga_l2.c` 2 502 строки, `L2Edit`/`ins_before/after`, `l2_emit_module_tokens`; 5 парсеров | generics/type inference/traits/LSP/debugger/оптимизации требуют переписывания фронтенда; высший приоритет |
| **B2** | Дублирование парсеров/типов/резолверов; legacy и L2 семантика расходятся | `more.kenga:915,3576`; `lower_c.kenga:1399,1597`; `lower_kv.kenga:1975,2159`; `wasm.kenga:2299`; `rt_host.inc.c:120`; `kenga_l2.c:1041` | каждый фикс/фича множится на среды; риск новых межсредовых дефектов |
| **B3** | Нет единой memory/ownership модели | lite `ValA`/heaps + `xrealloc`; lower_c `malloc/realloc`; lower_kv `KVal`; wasm 512 MiB bump; OOP-A copy helpers; GC/free нет | нельзя гарантировать предсказуемую память, OOM/stack diagnosis, FFI/системный код |
| **B4** | Неполная типовая система | `L2_TY_*` enum, unparameterized list/map, `dyn` gradual; нет generics/Option/Result/traits; OOP-A flatten/copy | крупные библиотеки вынуждены обходить типы через `dyn`; нельзя строить безопасные коллекции/контракты |
| **B5** | Runtime/capability разрознены | platform builtins только lite/more/native; WASM unknown; `list_dir`/process/async/FFI отсутствуют; runtime-ошибки legacy не унифицированы | реальные приложения требуют платформенных адаптеров и не имеют единого API; FFI/системный этап не начат |
| **B6** | Toolchain отсутствует | CLI `rt_cli.kenga` только run/eval/emit/build/chat/demo/version/help; нет manifest/LSP/debug/fmt/test/package | язык остаётся «компилятором для тестов», а не продуктом; внешние пользователи не могут начать проект |
| **B7** | Модульная компиляция/масштабирование не формализованы | L2 flatten→temp; только resolver depth 256; нет ABI/инкрементальности | пока L2.1/L2.2 проходят, но пакетный менеджер/большие проекты/IDE потребуют отдельной компиляции; нужен trigger |
| **B8** | Self-host/fixpoint и generated runtime жёстко связаны | `selfhost-proof.sh`: `gen0.c == gen2.c` 480 599 Б; 34 generated `.inc.c` (410 610 Б) | большой барьер для рефакторинга; нужен поэтапный strangler-план и dual-run |
| **B9** | Продуктовые доказательства отсутствуют | нет независимых проектов/пакетов/пользователей; Gate’ы и примеры только в репо; bench не покрывает C/Rust/Go категории | нельзя считать язык зрелым по числу Gate’ов; нужны контрольные точки 0.1–1.0 |
| **B10** | OOP-A ограничен и сосуществует с legacy `struct` | OOP-A contract: нет generics/traits/list/map/JSON; legacy reference vs OOP-A value | нужна долгосрочная унификация или явная стратегия «module = новый язык, legacy = заморожен» |

## 6. Варианты для следующих этапов

### 6.1 Общий AST / типизированный IR (перед generics)

| Вариант | Плюсы | Минусы | Оценка |
|---|---|---|---|
| **A. AST/IR в C-host (`kenga_l2.c` рядом с существующим)** | быстрый прототип; не трогает selfhost fixpoint; можно использовать L0–OOP-A как golden | усиливает C/Kenga split; LSP/debugger и порт в Kenga всё равно потребуют переноса | приемлемо для Stage 1 spike |
| **B. AST/IR на Kenga (`kenga/compiler/typed.kenga` + generators)** | соответствует self-host, единый язык компилятора, проще переносить в toolchain | выше стартовая цена и влияние на fixpoint; нужен dual-run | стратегически предпочтительно |
| **C. Продолжать token-edits и добавлять generics поверх** | нулевой upfront | хрупко, нет source map/символов, повторит текущие дефекты в большем масштабе | **не рекомендуется** |

**Рекомендация:** Stage 1 — зафиксировать схему AST/типизированного IR
(модули, функции, структуры, методы, выражения, spans, диагностические коды,
capability/аннотации) и реализовать её по strangler-схеме: новый путь
должен уметь разобрать и проверить все существующие L0–OOP-A сценарии и
давать байт-в-байт/поведенчески тот же результат; legacy остаётся
fallback до доказанной замены.

### 6.2 Generics + traits (после AST/IR)

- Решение о представлении: **monomorphization** (нативные/WASM специализации)
  vs **boxed/erased** (интерпретаторы) vs **typed runtime handles**.
  Для системного/производительного профиля предпочтителен
  monomorphization с явным ограничением code-size; для `dyn`/dynamic
  runtime — отдельный gradual слой.
- `List<T>/Map<K,V>` и типизированные коллекции должны быть встроенными
  типами/IR-операциями, а не `dyn`-хелперами, иначе типы элементов не
  станут контрактом.
- Traits/interfaces — статическая диспетчеризация (мономорфные словари/
  constraints) в первой версии; dynamic dispatch — только после memory/ABI.
- Option/Result и exhaustive pattern matching — часть типового IR,
  а не синтаксический сахар над `dyn`.

### 6.3 Память и runtime

- Сначала **измерительный слой**: счетчики аллокаций/освобождений/pyковой
  памяти по средам (lite C heap, more, lower_c, lower_kv, wasm bump),
  повтор L2.1/L2.2 сценариев + новые stress-профили.
- Кандидаты моделей:
  1. value semantics + stack/value structs (уже частично OOP-A);
  2. arena для временных объектов/парсинга;
  3. ownership/borrowing (opt-in, системный профиль);
  4. reference counting для разделяемых объектов (с циклами/слабыми
     ссылками или запретом циклов);
  5. tracing GC — только как отдельный runtime-профиль, не обязательный для
     WASM/native;
  6. bump/no-free для короткоживущих CLI/компиляторных задач с явным
     лимитом и диагностикой OOM.
- WASM должен получить явный capability/memory профиль: bump-арена с
  лимитом, либо отдельный сборщик/arena API; нельзя требовать от него
  нативных свойств.

### 6.4 Runtime/capability/FFI

- Ввести **машинно-читаемые capability profiles** (JSON/manifest):
  `core`, `files`, `argv`, `env`, `network`, `process`, `threads`,
  `wasm`, `native-ffi`; Gate-раннеры и docs используют один профиль.
  Уже сейчас L2.2 показывает, что `unsupported` в WASM — правильный
  контракт; нужно сделать его формальным API, а не только тестом.
- Унифицировать runtime-ошибки по кодам/форматам там, где поведение
  переносимо; сохранять exact per-env expected только для честно
  платформенных различий.
- FFI: начать с узкого C ABI в native-only профиле (`extern fn` с
  фиксированными скалярными/непрозрачными типами, generator обёрток,
  ошибки/ABI-версия), WASM — через явные imports с capability.
  Bare-metal `asm/mmio/atomic` из `lower_c` оставить отдельным low-level
  профилем, не смешивая с переносимым FFI.

### 6.5 Модульная компиляция

- Не переписывать flatten сейчас. Ввести **измеримые triggers**:
  - compile/check время проекта превышает согласованный порог или
    становится доминирующим в IDE;
  - число модулей/пакетов выходит за пределы, где flatten/256 depth
    перестаёт быть удобным;
  - package manager/независимые библиотеки требуют стабильного ABI;
  - LSP нужен инкрементальный анализ.
- До trigger: сохранять L2 resolver, фиксировать cache/dedup/limits и
  golden-тесты; после trigger — модульный IR/интерфейсы и incremental
  graph, не «big-bang».

### 6.6 Toolchain

- Начать параллельно с AST/IR:
  - `kenga.toml` + структура проекта (`src/`, `tests/`, `examples/`);
  - `kenga new`, `build`, `run`, `check`, `test`, `fmt`;
  - единый `kenga test` runner вместо внешних Python-скриптов там, где это
    возможно;
  - LSP/autocomplete/go-to-definition — на AST/span/symbol table;
  - debugger/profiler — на IR с source maps и runtime telemetry;
  - package manager/versioning — после стабилизации module ABI/типов.
- Formatting/lint/check можно проектировать сразу после AST, не дожидаясь
  memory/FFI.

## 7. Предлагаемая последовательность и измеримые критерии

### Stage 1 (следующий Gate): **Typed IR / Architecture Baseline**

Не generics целиком, а фундамент:

1. Спецификация AST/типизированного IR (модули, функции, struct/impl,
   выражения, spans, диагностические коды, capability-аннотации).
2. Один front-end/типчекер для L2/OOP-A (и, по возможности, legacy-пути
   через адаптер) с dual-run против всех текущих Gate’ов.
3. Модульный/типовой API для backend’ов (backend получает IR/типизированные
   сущности, а не только текст/токены) либо официальный конвертер IR→backend.
4. Метрики: покрытие всех текущих L0–OOP-A
   сценариев; отсутствие роста числа дублирующих парсеров/резолверов;
   фикспойнт `gen0.c == gen2.c`; source-map/span для каждого выражения.
5. Stage 1 не меняет пользовательскую семантику; новые возможности не
   добавляются до прохождения этого gate.

**Exit criteria Stage 1:** все L0–OOP-A зелёные; один AST/IR-проход
покрывает L2/OOP-A; documented schema; CI проверяет schema/IR consistency;
no fixpoint regression; измерены размер/время IR и количество дублей.

### Stage 2: Generics / Typed Collections / Traits

**Exit criteria:**
- `List<T>`, `Map<K,V>`, generic struct/impl и typed collection checks на
  всех 4 средах (или явный capability для WASM, не pass);
- trait/interface static dispatch и compile-time contract tests;
- canonical errors для type/generic constraints;
- golden/semantic parity, memory/artifact measurements;
- L2/OOP-A/OOP-B tests, selfhost fixpoint; отсутствие `dyn`-обходов в
  новых библиотечных тестах.

### Stage 3: Memory Model + Runtime/Capabilities

**Exit criteria:**
- утверждённая модель памяти (value/arena/ownership/RC/GC profile) и
  машинно-читаемые capability profiles;
- измерения alloc/free/pyковой памяти и контролируемые OOM/stack errors;
- runtime API spec (files/process/network/timers/concurrency/async/FFI);
- FFI proof на native с explicit C ABI + WASM imports contract;
- stress/bounds/leak gates; никаких silent corruption.

### Stage 4: Real Platform / Toolchain

**Exit criteria:**
- `kenga.toml`, `kenga new/build/run/check/test/fmt`, package/versioning;
- LSP/autocomplete/go-to-definition (AST/source maps), debugger/profiler;
- независимые проекты: HTTP-сервер, JSON-парсер, файловый индексатор,
  CLI/агент/обработка данных; CI собирает и запускает их вне `tests/`
  (external fixtures).
- benchmark suite по категориям (arithmetic/collections/strings/JSON/
  network/concurrency/compile) с C/Rust/C++/Go/Python и метриками
  runtime/RAM/artifact/compile/startup/dependencies.

### Продуктовые контрольные точки (предложение)

| Точка | Критерий готовности (измеримый) |
|---|---|
| **Kenga 0.1** | Стабильные L2/OOP-A + Typed IR; `kenga new/build/run/check/test/fmt`; минимум 2 самостоятельных проекта вне conformance-тестов; все существующие Language gates зелёные; ни одного известного P0 дефекта в portable core |
| **Kenga 0.2** | Generics/`List<T>`/`Map<K,V>`/traits static; package/local library workflow; large-module project; LSP skeleton (completion/go-to-def/check); compile time/RSS/artifact budget |
| **Kenga 0.3** | Memory/ownership model + capability profiles; FFI native proof; concurrency/async contract; stress/leak gates; WASM capability honesty; benchmark vs C/Rust/Go на выбранных категориях |
| **Kenga 0.5** | Полный toolchain: package manager/versioning, formatter, linter, LSP, debugger, profiler, docs; independent projects (HTTP server, DB, JSON parser, package manager, agent/data system) |
| **Kenga 1.0** | Стабильная спецификация/совместимость, migration policy, внешние пользователи/проекты, воспроизводимый релиз и долгосрочный CI; 6 независимых приложений из списка выше |

## 8. Что делать прямо сейчас (рекомендация)

1. **Зафиксировать этот Stage 0 как решение** и не добавлять новые языковые
   возможности до Stage 1 (Typed IR).
2. **Stage 1 — Typed IR/Architecture Baseline** по strangler-плану:
   - схема AST/IR + spans + diagnostic codes;
   - dual-run нового front-end’а против L0–OOP-A;
   - selfhost fixpoint и все Gate’ы как обязательный контур;
   - не менять legacy fallback до доказанного parity.
3. **Параллельно** (без ожидания memory/FFI):
   - прототип `kenga.toml`/`kenga check`/`fmt` на AST;
   - формализовать capability profile (core/files/argv/env/network/WASM);
   - измерительный memory/alloc baseline для текущих 4 сред.
4. **Не делать сейчас:**
   - generics через текстовые `L2Edit`;
   - tracing GC/собственный GC «на всякий случай»;
   - наследование/virtual OOP;
   - big-bang переписывание `more.kenga`/backend’ов;
   - объявлять продукт зрелым по числу пройденных Gate’ов.

## 9. Ключевые ссылки

- `bootstrap/kenga_lite.c:60–513` — состав C99-хоста и generated includes.
- `bootstrap/kenga_l2.c:348,650,709,1041,1502,1571,2204,2328,2440` —
  токенизация, struct/impl, module resolver, поля/методы, typecheck, emission,
  L2 entry.
- `kenga/compiler/more.kenga:915,1807,3576,3767`; `kenga/emit/lower_c.kenga:
  1399,1597`; `lower_kv.kenga:1975,2159`; `wasm.kenga:2405–2427,2299`.
- `bootstrap/generated/rt_host.inc.c:120`; `bootstrap/generated/rt_arena.inc.c`;
  `bootstrap/generated/rt_kval*.inc.c`.
- `docs/SELFHOST.md`; `docs/WASM.md`; `docs/DIALECT_GAP.md`;
  `docs/KENGA_LANGUAGE_ROADMAP.md`; `docs/KENGA_OOP_A_CONTRACT.md`;
  `docs/KENGA_L2_MODULE_TYPE_CONTRACT.md`; `docs/LANGUAGE_GATE_*`.
- `.github/workflows/ci.yml:12–219` — `kenga-lite` + Language Gate jobs.
- `scripts/selfhost-proof.sh`, `scripts/language_gate_{l0,l1,l2,l2_1,l2_2,oop_a}.py`.
- `stdlib/` — 9 модулей; `kenga/emit/rt_cli.kenga` — CLI-команды.
