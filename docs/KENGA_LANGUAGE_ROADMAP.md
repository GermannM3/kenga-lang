# Kenga Language Roadmap

Дата среза As-is: **2026-12-18**. Документ описывает только **трек Language**.
Experience Intelligence (Stage 5.x) и Native Model (M1–M3-B) сюда не входят: это
три независимых направления (Language | Native Model | Experience), интеграция —
позже и только после отдельных зелёных сигналов.

## 0. Назначение и границы

- **Трек Language** — самостоятельный язык системного и прикладного
  программирования: компилятор, диалекты исполнения, runtime, стандартная
  библиотека, инструменты, экосистема.
- **Не покрывает** исследовательские этапы Agent/Experience и Native Model.
  Отрицательные результаты 5.8/5.9 и M3-B не являются аргументами за/против
  языка и не подменяют language-gate.
- **Честная цель:** последовательно закрывать *области применения* C, C++, C# и
  Python (системы/нативный код, типизированные приложения, прикладные CLI/сети/
  данные), а не одной операцией «заменить все четыре языка сразу».
- **Эволюционно:** развиваем существующие `kenga-lite`, `more.kenga`,
  `emit/*`; big-bang rewrite компилятора запрещён. `rust-legacy` (архив до 3.14)
  не трогаем.

## 1. Принцип доказательности

Утверждение «Kenga умеет X» действительно только если есть **проверяемый
артефакт в репозитории**: `examples/...kenga` + скрипт запуска и/или шаг CI,
который падает при регрессии. Наличие пункта в тексте или старом changelog —
не доказательство. Ниже каждая строка имеет формат:

**As-is (ссылка на тест/документ) | Target | Gate (конкретная проверка)**

## 2. As-is: фактическое состояние

### 2.1 Toolchain и self-host (подтверждено)

| Возможность | Факт / где доказано |
|---|---|
| C99 host bootstrap без Rust | `bootstrap/kenga_lite.c`, `bootstrap/build.sh/.cmd`; CI job `lite` собирает `kenga-lite` и гоняет selftest |
| `emit-c` (lower_c / `--kv` lower_kv) | `kenga/emit/lower_c.kenga`, `lower_kv.kenga`, `docs/SELFHOST.md`; CI: `emit-c`, `build`, `Examples` |
| Chicken-egg lite | Отдельный CI step: `kenga_lite.kenga` → `emit-c --kv` → C99 → `kenga-lite ok`; `bootstrap/rebuild-from-kenga.sh/.cmd` |
| Self-host fixpoint полного компилятора | `scripts/selfhost-proof.sh/.cmd`: `gen0` C99 → `more.gen0.c` → `gen1`; `gen1` компилирует `more.kenga` → `gen2`; `gen0.c == gen2.c` побайтово; CI step «Self-host proof (more.kenga fixpoint: gen1 -> gen2, byte-identical C)» |
| Пересборка `more` из Kenga | `bootstrap/rebuild-more.sh/.cmd`; CI covers fixpoint; описание `docs/SELFHOST.md` |
| Rust удалён из main | `docs/LANG_CHANGELOG.md` 3.15: `src/`, `tests/`, `Cargo.toml`, `Cargo.lock` убраны; `rust-legacy` — архив |
| Auto backend `kenga build` | CI step «build auto backend (lower_c / lower_kv)»: `nn_mlp.kenga`, `sugar.kenga` |
| Матрица диалектов | `docs/DIALECT_GAP.md` (обновление 2026-12-16), `docs/WASM.md` (матрица 2026-12-16) |

### 2.2 Диалекты исполнения

Пустая ячейка/«н/д» означает, что соответствующая возможность **не
подтверждена** отдельной строкой в `docs/DIALECT_GAP.md` / `docs/WASM.md`.
`lower_kv` в таблице `DIALECT_GAP` отдельной колонкой не выделен (описан в
тексте); для него указано только то, что явно подтверждено.

| Возможность | lite | more | bc | lower_c | lower_kv | wasm |
|---|---|---|---|---|---|---|
| `i64`/`f64`/`str`, control flow, fn/рекурсия | да | да | да | да | да | да |
| битовые `& ^ \| ~ << >>` | да | да | да | да | да (по `DIALECT_GAP`/changelog) | да |
| `hex`/`bin` литералы | да | да | да | да | да (по changelog) | да |
| `for`/`step`/`break`/`continue` | да | да | да | да | да (Gate L0: step/continue native) | да (for range/списки) |
| `elif`, `+=`, тернарник `?:`, деструктуризация | да | да | да | да | да (по `DIALECT_GAP`) | частично (нет тернарника/деструктуризации в матрице WASM) |
| `struct` | да (по WASM-матрице: только `i64`-поля) | да (динамические поля) | да | да | н/д (в `DIALECT_GAP` отдельной колонки нет) | да (поля `i64/f64/str/dyn/map`; `json_encode(struct)` — объект) |
| `enum` (unit) | да | да | да | да | н/д | **нет** |
| `match` i64/str | да (i64 stmt; строки — по `DIALECT_GAP` строке «match по строкам») | да (i64 + str) | да (i64 stmt) | да (i64 stmt) | да (`match` включая строковые ветви) | **нет** |
| события `on/emit/pump` | да | да | да | да | н/д | **нет** |
| `import` | да (flatten) | да | да | да | да (flatten, по changelog) | **нет** |
| `map_new/map_set/map_get/map_has` | **нет** | да | **нет** | **нет** | да (Gate L0: `rt_kval_json`) | да |
| JSON runtime (`json_parse/encode/field/at/has/len/i64/f64/str`, `dyn_*`) | да | да | да | н/д | да (Gate L0) | да |
| host I/O (`getenv`, `http_request`, файлы, `argc/arg`) | да | да | да | `argc/arg` — да; сеть/JSON — нет | да (Gate L0: файлы/HTTP через curl) | **нет** файлов/сети; `argc/arg` нет |
| `slice`/`index_of`/`starts_with`/`split` | да | да | да (str) | **нет** | н/д | да |
| `append_file` | да | да | да | **нет** | н/д | **нет** |
| `qdot_i8`/`qdot_i8_packed` | да | да | да | да | да | н/д (вне матрицы WASM) |
| Однородные/вложенные списки, `push`, `xs[i]=v` | да | да | да | да | да | да (вложенные/dyn — через `json_*`) |
| `list`-параметры | частично (да в lite) | да | да | да | да | **нет** |
| GC / free | **нет** | **нет** | **нет** | **нет** | **нет** | **нет** |
| `json_encode(struct)` | ошибка | массив `[...]` | н/д | н/д | н/д | объект `{...}` — **не портативно** |
| `json_eq` / `json_set_at` | да | да | н/д | н/д | н/д | да |
| `to_str(f64)` формат | C `%g` | свои 6 знаков после точки | н/д | н/д | н/д | упрощённый `%g` (6 знач. цифр) |
| полный UTF-8 `\uXXXX`/`\b`/`\f` | да | ограничено (`\uXXXX` только printable ASCII + `\n\r\t`) | н/д | н/д | н/д | да |
| `Memory`/Prophet builtins | да | да | да | **нет** | н/д | **нет** |
| `now_ms` | да | да | да | да | да | **нет** (в эмиттере WASM отсутствует) |
| legacy `json_get/json_set/json_escape` | частично (`json_get/json_escape`; `json_set` — more) | да | н/д | н/д | н/д | **нет** |

Явно из `docs/WASM.md` («Чего пока нет»): в WASM отсутствуют `enum`/`match`,
события, `import`, сеть/файлы, `list`-параметры, `xs[i] += v`, прямая вложенная
индексация `xs[i][j]`, `dyn`-арифметика без скаляра, `for x in json_array`, GC;
`&&`/`||` вычисляются eagerly; `step` только положительный; `push` копирует
список; bump-allocator не освобождает память (текущий лимит эмиттера 512 MiB).

### 2.3 Паритет «один исходник» (WASM + lite + more-VM)

Подтверждённые тройные паритеты (одинаковый canonical JSON-вывод; raw может
отличаться только CRLF/LF), из `docs/DIALECT_GAP.md` / `docs/WASM.md`:

| Примеры | Где проверка |
|---|---|
| `examples/agent_json.kenga`, `json_tree.kenga`, `agent_runtime.kenga` | `scripts/wasm-smoke.sh/.cmd` (тройной паритет), CI step «WASM target» |
| `living_agent.kenga`, `living_agent_smoke.kenga`, `living_agent_v2.kenga`, `living_agent_v2_smoke.kenga` | `scripts/living-smoke.sh`, `living-v2-smoke.sh`, `wasm-smoke.sh` |
| `general_agent.kenga`, `general_agent_smoke.kenga`, `general_agent_v2.kenga`, `general_agent_v2_smoke.kenga`, `general_agent_v3.kenga`, `general_agent_v3_smoke.kenga`, `general_agent_v4.kenga`, `general_agent_v4_smoke.kenga`, `general_agent_v5.kenga`, `general_agent_v6.kenga` и их smoke | отдельные `scripts/general*-smoke.sh`, `general-v5/v6-smoke.sh`, CI step «WASM target» + smokes |
| `agent_json.kenga` (вложенный JSON → изменения → снимок → отчёт) | `docs/WASM.md`; `scripts/wasm-smoke.sh` |
| `json_tree.kenga` (вложенные списки/struct↔JSON/`json_eq`/`json_set_at`) | `docs/WASM.md`; `scripts/wasm-smoke.sh` |
| `examples/selfhost/wasm_kit.kenga`, `wasm_f64.kenga`, `wasm_list.kenga`, `wasm_str.kenga`, `wasm_text.kenga`, `wasm_report.kenga`, `wasm_map.kenga`, `wasm_data.kenga`, `wasm_nn.kenga` | `docs/WASM.md`; `scripts/wasm-smoke.sh` |

Отдельно не входят в parity WASM: native Prophet-мосты
(`examples/living_prophet_bridge.kenga`, `general_prophet_bridge.kenga`) —
в WASM нет `Memory`/Prophet builtins; они проверяются на lite/more.

### 2.4 Stdlib (что реально лежит в дереве)

Файлы `stdlib/`: `agent.kenga`, `dict.kenga`, `list.kenga`, `math.kenga`,
`mind.kenga`, `nn.kenga`, `ppm_out.kenga`, `quant.kenga`, `str.kenga`
(подтверждено листингом; таблица модулей — `docs/LANGUAGE.md`). Сеть/JSON/файлы
сейчас встроены в lite/more/bc builtins (`getenv`, `http_request`, `json_*`,
`read_file`/`write_file`/`append_file`), а не выделены в stdlib-модули.
Проверки: `examples/stdlib_kit.kenga`, `examples/dict_kit.kenga`,
`examples/selfhost/str_stdlib.kenga` (CI «Examples»).

### 2.5 Производительность (честно, из `docs/BENCH.md`)

- Iris online MLP: Kenga native **139.1 ms / 4.0 MiB**; pure Python 627.3 ms /
  12.9 MiB; NumPy online 769.4 ms / 27.5 MiB; NumPy vectorized batch 156.0 ms /
  27.6 MiB (без импорта ~30–40 мс — сырой BLAS быстрее Kenga в ~3–4×);
  PyTorch CPU batch 3.59 s / 572.9 MiB.
- int8 `qdot` batch (262.1M MAC, checksum совпадает): Kenga native **234.7 ms /
  5.9 MiB**; NumPy `int32` 263.1 ms / 27.8 MiB (включая импорт); PyTorch 2.43 s /
  488.8 MiB; **C-эталон `-O2` 105.4 ms / 3.8 MiB — Kenga медленнее ~2.2×**.
- Packed int8 (7 значений в i64-word): вес-список 22.4 МБ → 3.2 МБ (7×),
  RSS 33.3 → 6.4 MiB, но packed-`qdot` медленнее unpacked (390.3 vs 234.7 ms) —
  компромисс ради памяти, не пиковой скорости.
- Cold start: `kenga version` 7.1 ms / 2.0 MiB; Python `import numpy` 121.6 ms /
  25.6 MiB; `import torch` 2.30 s / 485.9 MiB; release tar.gz ~148.5 КБ vs
  NumPy site-packages 32.1 MiB / PyTorch 4.36 GiB.
- Kenga host VM заметно медленнее native (Iris 831.8 vs 139.1 ms; qdot 394.6 vs
  234.7 ms); для perf-задач нужен `kenga build`.
- Нет замеров ARM/GPU/больших моделей; это честное сравнение малых живых сетей
  на CPU, а не заявление о превосходстве над C/BLAS.

### 2.6 Чего нет (явный backlog факта)

- **Полноценные generics / type classes / traits**: в текущей матрице
  `docs/DIALECT_GAP.md`/`docs/WASM.md` не заявлены; в `docs/LANG_CHANGELOG.md`
  есть старые parser-записи (union/bounded arrays/generic pointers), но они не
  подтверждены работающим runtime/CI-тестом в текущем main → считаем
  «нет/частично, требует проверки и gate».
- **Полноценный статический typechecker**: есть аннотации `let x: i64`, `dyn`,
  но вывод типов и ошибки компиляции не описаны как формальная система;
  `dyn`-арифметика/сравнения ограничены (особенно WASM).
- **GC / ownership / безопасное управление временем жизни**: нет; bump-allocator
  без free; `push` копирует список; строки/JSON/map не освобождаются.
- **Многопоточность, atomics, mutex**: нет; `docs/LANGUAGE.md` прямо говорит:
  «Это не потоки. Один VM, очередь событий»; таймеры кооперативные (`after_ms`/
  `pump`).
- **Общий FFI и системные вызовы**: нет как контракта; есть только C-хост,
  emit-c и x86 port I/O intrinsics в старом changelog (не в текущем runtime).
- **Полный паритет WASM с lite/more**: нет (см. 2.2); WASM — MVP для
  переносимого подмножества (числа, строки, списки, map/JSON, struct без
  прямого `json_encode(struct)`).
- **Toolchain**: нет подтверждённых package manager, formatter, linter, LSP,
  debugger, REPL (в репозитории нет соответствующих файлов/CI); есть только
  CLI `kenga run/emit-c/build/emit-wasm/chat` и self-host fixpoint.
- **Stdlib**: нет модулей БД, криптографии, сокетов/TLS как stdlib-файлов,
  графики; HTTP есть builtin в lite/more/bc, PPM/WAV чтение — builtin
  (`load_ppm`, `load_wav`), `stdlib/ppm_out.kenga` — запись PPM.
- **Процессы**: нет API spawn/kill/pipe; файлы/время/env/http есть.
- **Ошибки/исключения**: нет исключений/Result-типа; runtime-ошибка завершает
  процесс (SPEC 9); match/enum без payload в живом runtime (по DIALECT_GAP).
- **Float**: f64 `%`, subnormal, determinism/large literals/NaN edge-format
  не подтверждены (WASM.md); `to_str(f64)` формат различается между средами.

## 3. Целевая архитектура (Target, без реализации в этом PR)

- **Компилятор:** ядро `kenga/compiler/more.kenga` + существующие backend’ы
  `kenga/emit/*` (`lower_c`, `lower_kv`, `bc_*`, `wasm`) + C99 bootstrap-хост.
  Эволюция: исправлять диалектные дыры и добавлять проверяемые тесты, не
  переписывая работающий self-host компилятор.
- **Runtime:** текущая модель значений (i64/f64/str/list/map/dyn/KVal) остаётся;
  исследование памяти/владения — отдельный этап **Systems** после Core-gate, а
  не внезапная замена runtime.
- **Платформы:** Windows native, Linux native, WASM MVP. Обещание — **одинаковая
  семантика только на portable subset**, подтверждённая матрицей тестов; для
  платформенных builtins (файлы/сеть/время/Prophet) — отдельные контракты.
- **Границы:** не обещать «замену C++/C#/Python целиком»; обещать закрытие
  областей по очереди (CLI/HTTP/данные → systems/производительность → типы/
  обобщения → инструменты).

## 4. Пять требований (критерии, а не статус «готово»)

1. **Один исходный код — несколько платформ.** Portable subset должен давать
   одинаковый результат на Windows/Linux native и WASM; gate — parity-матрица.
2. **Самостоятельные бинарники без внешнего runtime.** `kenga build`/`emit-c`
   без pip/cargo/python-зависимостей; gate — CI-сборка и запуск в пустом
   каталоге.
3. **Сильная система типов.** Статическая типизация, вывод типов, generics и
   понятные ошибки компиляции — отдельный этап после фиксации Core-семантики.
4. **Контролируемая память.** Не копировать вслепую C++ или Python: исследовать
   владение/время жизни/безопасный доступ; до этого честно публиковать, что
   сейчас bump-аллокатор без GC.
5. **Практическая пригодность.** Не только ML: CLI, файлы, HTTP, затем
   многопоточность/БД — с примерами и CI, а не только описанием.

## 5. Этапы

### 5.1 Kenga Core

| Тема | As-is (ссылка) | Target | Gate (конкретный тест) | Статус |
|---|---|---|---|---|
| Семантика/i64-ядро | `docs/SPEC.md`, `examples/selfhost/*`, CI `lite` | Стабильная спецификация portable subset | `scripts/selfhost-proof` + `scripts/wasm-smoke` зелёные; N reference-программ дают одинаковый stdout native/WASM | частично |
| Диалектная матрица | `docs/DIALECT_GAP.md`, `docs/WASM.md` | Явные дыры и запрет молчаливых расхождений | CI-тест матрицы `scripts/wasm-smoke.sh` + новые parity-примеры | частично (документ есть, отдельного matrix-gate нет) |
| Ошибки компиляции | ошибки `emit-wasm`/компилятора в CI-логах | Понятные коды/сообщения | Негативные тесты: неподдерживаемая конструкция даёт ошибку, не мусор | частично |
| Portable subset | `docs/SPEC.md` §10 | Один список `supported on all`, отдельные списки platform builtins | Parity-матрица: каждый пункт portable subset имеет пример+скрипт | частично |

### 5.2 Kenga Runtime

| Тема | As-is (ссылка) | Target | Gate | Статус |
|---|---|---|---|---|
| Строки/списки | `docs/LANGUAGE.md`, `wasm-smoke.sh`, `stdlib_kit` | Единая семантика строк/списков на native/WASM (кроме явно platform-only) | Parity-тесты `wasm_*` + новые edge-cases (пустые строки, UTF-8, вложенные списки) | частично |
| Файлы/CLI/OK | `examples/selfhost/bc_files.kenga`, `examples/telegram_bot.kenga`, `read_file/write_file/append_file` | CLI/файловый API на всех native-диалектах; WASM — явный отказ | CI-сборка CLI-артефакта + smoke с файлами/temp-dir; WASM negative test | частично |
| Время/сеть | `after_ms`/`now_ms`/`http_request` в lite/more/bc; WASM без них | Контракт platform-only; timeout/ошибки документированы | `examples/async_tick.kenga`, `net_lite.kenga`, smoke `telegram_bot` без сети | частично |
| Память/GC | bump без free; лимит WASM 512 MiB (`docs/WASM.md`) | Решение после Systems-этапа (владелец/арена/GC или явный лимит) | Нет до утверждения дизайна; пока публиковать лимиты и утечки | открыто |

### 5.3 Kenga Systems

| Тема | As-is | Target | Gate | Статус |
|---|---|---|---|---|
| Потоки/atomics | нет; один VM, кооперативные таймеры (`docs/LANGUAGE.md`) | Контракт многопоточности/atomic (после Core) | Новый тест с потоками/atomic на native; WASM — отдельно | открыто |
| FFI | нет общего контракта; C-хост/emit-c, port I/O только история | Минимальный C ABI/FFI или явный отказ | Пример вызова C-функции + тест | открыто |
| C-подобная производительность | бенчи `docs/BENCH.md`; C-эталон быстрее ~2.2× на qdot; native Iris быстрее Python | Цели по памяти/старту и явные поражения | `python scripts/bench_nn.py --reps 3` + CI bench smoke (checksum/correctness) | частично |

### 5.4 Kenga Standard Library

| Тема | As-is | Target | Gate | Статус |
|---|---|---|---|---|
| Базовые модули | `stdlib/{str,math,list,dict,quant,nn,mind,agent,ppm_out}.kenga`; `examples/stdlib_kit.kenga`, `dict_kit.kenga` | Стабильные версионированные модули | CI запускает kit-тесты на lite/more/native | частично |
| JSON/HTTP | builtins lite/more/bc (`http_request`, `json_*`), native parity `json_tree.kenga` | Явный модуль/контракт, ошибки/лимиты | Сетевые smoke без сети (`net_lite.kenga`), JSON parity | частично |
| Крипто/БД/графика | в дереве нет | Отдельные библиотеки с тестами и зависимостями (или честный отказ) | Пока нет; не заявлять до появления кода+CI | открыто |

### 5.5 Kenga Toolchain

| Тема | As-is | Target | Gate | Статус |
|---|---|---|---|---|
| Сборка/self-host | `bootstrap/build.*`, `rebuild-*`, `selfhost-proof`, `kenga build` | Воспроизводимая сборка без Rust | CI `lite`: selfhost-proof + auto build | частично |
| Package manager / fmt / lint / LSP / debugger / REPL | файлов и CI нет | Проектировать после стабилизации Core | Тест на каждую команду; без теста не считать готовым | открыто |

### 5.6 Kenga Ecosystem

| Тема | As-is | Target | Gate | Статус |
|---|---|---|---|---|
| Примеры/документация | `examples/**` (включая `tour/`, `selfhost/`, `ml/`), `docs/EXAMPLES_INDEX.md`, `docs/LANGUAGE.md` | Примеры реальных CLI/HTTP/файловых приложений | Один не-ML артефакт (CLI/HTTP/файлы) в CI | частично |
| Миграции/внешние проекты | только `docs/REPLACE_RUST.md` (историческая рамка) | Гайды по переносу областей применения | Реальный портированный пример + тест | открыто |

## 6. Первый Language Gate (ближайший, измеримый)

**Gate L0 (документ + базовая матрица):**
1. `docs/KENGA_LANGUAGE_ROADMAP.md` существует, ссылается на
   `DIALECT_GAP.md`/`WASM.md`/`SELFHOST.md`/`BENCH.md`/`SPEC.md`.
2. Существующий CI `lite` остаётся зелёным: self-host fixpoint
   (`scripts/selfhost-proof.sh`), WASM smoke (`scripts/wasm-smoke.sh`), все
   smoke-этапы Stage 4–5.9; код компилятора/runtime в этом PR не меняется.
3. **Матрица паритета:** набор **N=10** эталонных программ (старт: существующие
   `wasm_kit`, `wasm_f64`, `wasm_list`, `wasm_str`, `wasm_text`, `wasm_map`,
   `wasm_data`, `agent_json`, `json_tree`, `agent_runtime`) прогоняется на
   native (lite/more или native build) и WASM с одинаковым stdout; расхождение —
   fail CI. Для platform-only возможностей (файлы/сеть/Prophet/`now_ms`) в
   матрице явно стоит «WASM: не обещано».
4. **Не-ML артефакт:** один CLI/HTTP/файловый пример (например, на базе
   `examples/selfhost/bc_files.kenga` / `telegram_bot.kenga` без сети) с
   воспроизводимым stdout/файловым результатом в CI.

**Статус OOP-A (Struct Methods) на 2026-12-18: ВЫПОЛНЕН** — `docs/KENGA_OOP_A_CONTRACT.md`, `tests/conformance_oop_a/` (31 тест: 11 positive + 20 negative, 124/124 обязательных test×env pass; все 4 среды; canonical `OOP-*`), `scripts/language_gate_oop_a.py`, `docs/LANGUAGE_GATE_OOP_A_REPORT.json`, CI job `language-gate-oop-a`. `struct`/`impl` методы с явным `self`, private поля/методы, compiler-defined flat-leaf форма (не map), nested литералы/поля, value-семантика копий, межмодульные struct/методы, рекурсия методов; L2.2 заморожен тегом `language-gate-l2.2` (`8f750e7`). Без наследования/virtual/override, интерфейсов, статических методов, JSON на struct, `list`/`map`-полей.

**Статус L2.2 (Real Programs) на 2026-12-18: ВЫПОЛНЕН** — `docs/KENGA_L2_2_REAL_PROGRAMS.md`, `tests/apps_l2_2/` (4 прикладных проекта × модули: `cli_tool`, `json_analyzer`, `http_client`, `file_indexer`; 22 сценария, 70/70 обязательных test×env pass, 18 optional WASM unsupported — не pass), golden stdout/exit/stderr и `report.txt`, loopback HTTP-лог, app-level и controlled runtime ошибки, source/artifact/wall/RSS-измерения и лимиты; `scripts/language_gate_l2_2.py`, `docs/LANGUAGE_GATE_L2_2_REPORT.json`, CI job `language-gate-l2-2`. L2.1 заморожен тегом `language-gate-l2.1` (`8dfa16a`); L2 front-end расширен типами `write_file`/`append_file`/`http_request`/`read_line`. OOP Level A — следующий отдельный кандидат по `docs/ADR_OOP_DESIGN.md`.

**Статус L2.1 (Runtime Stress) на 2026-12-18: ВЫПОЛНЕН** — `docs/KENGA_L2_1_RUNTIME_STRESS.md`, `tests/conformance_l2_1/` (32 сценария = 8 modules-графов + 8 types + 8 memory + 8 execution; 128/128 обязательных test×env pass; 0 fail/unsupported/skipped; лимиты wall/RSS/входных данных и parity/controlled runtime проверки выполнены), `scripts/language_gate_l2_1.py`, `docs/LANGUAGE_GATE_L2_1_REPORT.json`, CI job `language-gate-l2-1`; L2.0 заморожен тегом `language-gate-l2.0` (`000a38e`). Добавлены `L2-MOD-DEPTH` (предел 256) и WASM-исправления (ternary `?:`, wrap `INT64_MIN/-1` и `% -1`). OOP-дизайн без кода: `docs/ADR_OOP_DESIGN.md`.

**Статус L2.0 (Module & Type Contract) на 2026-12-18: ВЫПОЛНЕН** — `docs/KENGA_L2_MODULE_TYPE_CONTRACT.md`, `tests/conformance_l2/` (29 тестов, 116/116 обязательных test×env pass, 0 fail/unsupported/skipped; 23 канонические ошибки компиляции одинаковы на wasm/lite/more/native, 6 программ дают одинаковый stdout), `scripts/language_gate_l2.py`, `docs/LANGUAGE_GATE_L2_REPORT.json`, CI job `language-gate-l2`. Включён явный `module`-слой: `export fn`, пространство имён `import ... as`, выборочный импорт `import { ... } from`, относительное разрешение путей, дедупликация, запрет циклов, приватность, манглинг функций не-root модулей; статический контракт сигнатур/аннотаций `i64/f64/str/list/map/dyn` с каноническими ошибками до backend’а. Legacy-файлы не затронуты; L1 заморожен тегом `language-gate-l1` (`8a407b2`).

**Статус L1 (Core Semantics) на 2026-12-18: ВЫПОЛНЕН** — `docs/KENGA_CORE_SEMANTICS.md`, `tests/conformance/` (18 тестов, 71/71 обязательных test×env pass; 1 optional WASM unsupported для platform-only argc/getenv, не pass), `scripts/language_gate_l1.py`, `docs/LANGUAGE_GATE_L1_REPORT.json`, CI job `language-gate-l1`. Покрыты типы/i64 wrap/f64 IEEE/UTF-8 байтовые строки/функции/циклы/коллекции/JSON/точные runtime и compile ошибки по средам; исправлены div0 в lite/more/native, WASM OOB/non-finite JSON, JSON NaN/Inf во всех средах, duplicate-local в одном блоке.

**Статус L0 на 2026-12-18: ВЫПОЛНЕН** (`scripts/language_gate_l0.py`,
`docs/LANGUAGE_GATE_L0.md`, `docs/LANGUAGE_GATE_L0_REPORT.json`, CI job
`language-gate-l0`). 10/10 программ дали одинаковый stdout на WASM/lite/more/
native (включая `kenga build --kv`), 7/7 сценариев `examples/language/l0_tool.kenga`
(CLI/файлы/loopback HTTP) прошли на lite и native, WASM negative-test для
инструмента подтверждён; жёсткие лимиты wall/RSS выполнены; self-host fixpoint
и wasm-smoke зелёные. Найденные при этом дыры `lower_kv` (map/JSON runtime,
`for step`, compound assignment, корректный `continue` в for, HTTP-заглушка)
исправлены и покрыты Gate L0.

## 7. Что не делать в Language-треке

- Не подменять Language-работу экспериментами Stage 5.x / Native Model и не
  смешивать метрики.
- Не объявлять возможность готовой без `example + script` и проверки в CI.
- Не делать big-bang rewrite компилятора/runtime и не возвращать Rust в main.
- Не утверждать «Kenga заменяет C/C++/C#/Python» и не выдавать бенчмарк малых
  сетей за общее превосходство.
- Не запускать Stage 6 / M4 / усложнение Prophet в рамках Language-трека.

## 8. Ссылки

- `docs/DIALECT_GAP.md` — матрица диалектов и WASM/lite/more (2026-12-16)
- `docs/WASM.md` — WASM MVP, ограничения и parity-примеры
- `docs/SELFHOST.md` — C99 bootstrap, emit-c, self-host fixpoint
- `docs/BENCH.md` — честные бенчмарки vs Python/NumPy/PyTorch/C
- `docs/LANGUAGE.md` — справочник языка; `docs/SPEC.md` — спецификация
- `docs/LANG_CHANGELOG.md` — история изменений языка
- `scripts/language_gate_l0.py`, `scripts/language-gate-l0.sh/.cmd`,
  `docs/LANGUAGE_GATE_L0.md`, `docs/LANGUAGE_GATE_L0_REPORT.json`
- `scripts/language_gate_l2.py`, `scripts/language-gate-l2.sh/.cmd`,
  `docs/KENGA_L2_MODULE_TYPE_CONTRACT.md`, `docs/LANGUAGE_GATE_L2.md`,
  `docs/LANGUAGE_GATE_L2_REPORT.json` (`tests/conformance_l2/`, CI job
  `language-gate-l2`)
- `scripts/language_gate_l2_1.py`, `scripts/language-gate-l2-1.sh/.cmd`,
  `docs/KENGA_L2_1_RUNTIME_STRESS.md`, `docs/LANGUAGE_GATE_L2_1.md`,
  `docs/LANGUAGE_GATE_L2_1_REPORT.json` (`tests/conformance_l2_1/`, CI job
  `language-gate-l2-1`), `docs/ADR_OOP_DESIGN.md`
- `scripts/language_gate_l2_2.py`, `scripts/language-gate-l2-2.sh/.cmd`,
  `docs/KENGA_L2_2_REAL_PROGRAMS.md`, `docs/LANGUAGE_GATE_L2_2.md`,
  `docs/LANGUAGE_GATE_L2_2_REPORT.json` (`tests/apps_l2_2/`, CI job
  `language-gate-l2-2`)
- `scripts/language_gate_oop_a.py`, `scripts/language-gate-oop-a.sh/.cmd`,
  `docs/KENGA_OOP_A_CONTRACT.md`, `docs/LANGUAGE_GATE_OOP_A.md`,
  `docs/LANGUAGE_GATE_OOP_A_REPORT.json` (`tests/conformance_oop_a/`, CI job
  `language-gate-oop-a`)
- `scripts/selfhost-proof.sh/.cmd`, `scripts/wasm-smoke.sh/.cmd`,
  `scripts/wasm-run.mjs`, `scripts/bench_nn.py`, `scripts/bench_ref.py`,
  `scripts/bench_qdot_ref.c`
- `.github/workflows/ci.yml` — job `lite` (selftest, selfhost-proof, WASM, bench
  correctness smoke, Stage 4–5.9 smokes)
- `README.md`, `docs/LANGUAGE.md`, `docs/SPEC.md`
