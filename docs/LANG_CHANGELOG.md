# Kenga Language Changelog

## 2026-12-18 (Gate OOP-A — Struct Methods)

Gate OOP-A выполнен: `tests/conformance_oop_a/` — 31 тест (11 положительных + 20 негативных ошибок компиляции), 124/124 обязательных test×env pass на wasm/lite/more/native, `run_stdout_parity_4env=true`, `compile_error_canonical_4env=true`; `scripts/language_gate_oop_a.py`, manifest, report, `docs/KENGA_OOP_A_CONTRACT.md`, `docs/LANGUAGE_GATE_OOP_A.md`, CI job `language-gate-oop-a`. L2.2 заморожен тегом `language-gate-l2.2` (`8f750e7`).

Реализованы opt-in module `struct` (поля `i64/f64/str/dyn` + вложенные структуры), `impl` методы с явным `self`, приватные поля/методы, статическая диспетчеризация, вложенные литералы/пути полей, value-семантика через copy-хелперы, передача/возврат/рекурсия/методы из других модулей, канонические `OOP-*` ошибки до backend’а; `json_*` на struct запрещён. Lite `StructObj.fields` переведён на `ValA` (смешанные поля); legacy `struct` не изменён.

## 2026-12-18 (Gate L2.2 — Real Programs)

Gate L2.2 выполнен: `tests/apps_l2_2/` — четыре прикладных проекта из нескольких модулей (`cli_tool`, `json_analyzer`, `http_client`, `file_indexer`; 17 `.kenga`-файлов), 22 сценария, **70/70 обязательных test×env pass**, 0 fail/skipped, 18 optional WASM unsupported (не pass), `optional_fail=0`, `input_fail=0`, `budget_fail=0`, `file_fail=0`; `scripts/language_gate_l2_2.py`, `scripts/language_gate_l2_2_manifest.json`, `docs/KENGA_L2_2_REAL_PROGRAMS.md`, `docs/LANGUAGE_GATE_L2_2.md`, `docs/LANGUAGE_GATE_L2_2_REPORT.json`, CI job `language-gate-l2-2`.

Проверены golden stdout/exit/stderr, golden-файл `report.txt` индексатора (sha256 совпал на lite/more/native), loopback HTTP-запросы `GET /ping` и `POST /echo` (без внешней сети), app-level ошибки (exit 2/3/4), контролируемая runtime-ошибка `invalid_json`, исходные графы ≥3 модулей на entrypoint, размеры исходников/артефактов и wall/RSS-лимиты. L2 front-end получил типы платформенных builtin’ов `write_file`/`append_file`/`http_request`/`read_line`. WASM: переносимые core-entrypoints обязательны и проходят на всех 4 средах; платформенные адаптеры для WASM MVP — явный `unsupported`. L2.1 заморожен тегом `language-gate-l2.1` (`8dfa16a`). OOP Level A в L2.2 не входил; ADR обновлён — следующий кандидат отдельный Gate.

## 2026-12-18 (Gate L2.1 — Runtime Stress)

Gate L2.1 выполнен: `tests/conformance_l2_1/` (24 committed сценария + 8 детерминированно генерируемых module-graph сценариев; всего 32 теста, 128/128 обязательных test×env pass, 0 fail/unsupported/skipped, `input_limits_ok`, `time_and_rss_limits_ok`, `run_stdout_parity_4env`, `compile_error_canonical_4env`, `runtime_error_controlled_4env` — true); `scripts/language_gate_l2_1.py`, `scripts/language_gate_l2_1_manifest.json`, `docs/KENGA_L2_1_RUNTIME_STRESS.md`, `docs/LANGUAGE_GATE_L2_1.md`, `docs/LANGUAGE_GATE_L2_1_REPORT.json`, CI job `language-gate-l2-1`, OOP-ADR `docs/ADR_OOP_DESIGN.md`.

L2.0 заморожен тегом `language-gate-l2.0` на `000a38e`. В L2.1 добавлен жёсткий предел активной цепочки импортов **256** и каноническая ошибка `L2-MOD-DEPTH` (защита резолвера от переполнения C-стека); исправлены найденные стресс-тестами WASM-дефекты: поддержка ternary `?:` в `kenga/emit/wasm.kenga`, wrap-семантика `INT64_MIN / -1` и `% -1` через runtime-хелперы (деление на ноль по-прежнему trap). OOP в L2.1 не реализовывался: ADR рекомендует после L2.2 только уровень «методы на struct + инкапсуляция», без классического наследования, traits/интерфейсы — позже.

## 2026-12-18 (Gate L2.0 — Module & Type Contract)

Gate L2.0 выполнен: `tests/conformance_l2/` (29 тестов, 116/116 обязательных test×env pass, 0 fail, 0 unsupported, 0 skipped; оба проверяемых свойства — `run_stdout_parity_4env` и `compile_error_canonical_4env` — true); `scripts/language_gate_l2.py`, `scripts/language_gate_l2_manifest.json`, `docs/KENGA_L2_MODULE_TYPE_CONTRACT.md`, `docs/LANGUAGE_GATE_L2.md`, `docs/LANGUAGE_GATE_L2_REPORT.json`, CI job `language-gate-l2`.

Добавлен явно включаемый L2-слой (`module <name>;`): `export fn`, `import "path" as alias`, `import { name as local } from "path"`, вызовы `alias::name`, относительное разрешение путей, дедупликация модулей, запрет циклов, приватность неэкспортированных функций, манглинг функций не-root модулей, канонические ошибки компиляции `kenga: compile error[L2-...]` до запуска backend’а на всех 4 средах. Контракт типов L2.0: `i64/f64/str/list/map/dyn`, обязательные аннотации сигнатур, проверка аргументов/арности/возвратов/let/присваиваний/операторов/условий, запрет неявных преобразований на границах, явные `round`/числовые выражения; `dyn` и элементы коллекций — постепенные типы. Legacy-файлы без `module`-заголовка не затронуты; self-host fixpoint и L0/L1 сохранены. L1-артефакты заморожены тегом `language-gate-l1` на `8a407b2`.

## 2026-12-18 (Gate L1 — Core Semantics)

Gate L1 выполнен: `tests/conformance/{core,types,functions,control_flow,strings,collections,errors,runtime}/` (18 тестов, 71/71 обязательных test×env pass, 1 optional unsupported — WASM для platform-only `argc/getenv`, не pass); `scripts/language_gate_l1.py`, `scripts/language_gate_l1_manifest.json`, `docs/KENGA_CORE_SEMANTICS.md`, `docs/LANGUAGE_GATE_L1.md`, `docs/LANGUAGE_GATE_L1_REPORT.json`, CI job `language-gate-l1`.

Исправления семантики: i64 div0 runtime error в lite/more/native (ранее SIGFPE/без диагностики), `INT64_MIN/-1` wrap; WASM bounds-check списка (trap вместо 0) и non-finite `json_encode`; JSON NaN/Inf error в lite/more/WASM/native; duplicate scalar `let` в одном блоке — compile error в lite/more/native (блочная область, совместимая с self-host кодом; WASM остаётся unique-per-function); native `json_str` требует str.

## 2026-12-18 (Gate L0 + lower_kv fixes)

Gate L0 выполнен (`docs/LANGUAGE_GATE_L0.md`, `docs/LANGUAGE_GATE_L0_REPORT.json`, CI job `language-gate-l0`): 10 эталонных программ дают одинаковый stdout на WASM/lite/more/native (`kenga build --kv`), 7/7 сценариев `examples/language/l0_tool.kenga` (CLI/файлы/loopback HTTP) проходят на lite/native, WASM negative-test подтверждён, лимиты wall/RSS выполнены; self-host fixpoint и wasm-smoke зелёные.

Исправления языка, найденные Gate L0: `lower_kv` получил KVal Map/JSON runtime (`bootstrap/generated/rt_kval_json.inc.c`, `kenga/emit/rt_kval.kenga`) и builtins `map_*`/`json_*`/`dyn_*`; поддержаны `for ... step`, compound `+= -= *= /=`, корректный `continue` в for (C-for); `k_http_request` для native build использует curl с таймаутами (loopback HTTP). Тесты: `scripts/language_gate_l0.py`, `scripts/selfhost-proof.sh`, `scripts/wasm-smoke.sh`.

## 2026-12-18 (docs)

Добавлен `docs/KENGA_LANGUAGE_ROADMAP.md`: Language-трек отделён от Agent/Experience и Native Model; As-is только с подтверждёнными ссылками (`DIALECT_GAP`, `WASM`, `SELFHOST`, `BENCH`, `SPEC`, `LANGUAGE`, `ci.yml`), явный backlog отсутствующих возможностей (generics/типы, память/GC, потоки/atomics, FFI, полный WASM-паритет, package manager/fmt/lint/LSP/debugger/REPL, БД/крипто/графика, процессы), этапы Core → Runtime → Systems → Stdlib → Toolchain → Ecosystem и первый измеримый gate L0 (parity-матрица native↔WASM + не-ML CLI/файловый артефакт в CI). Код компилятора/runtime не менялся.

## 3.15 (2026-12-14)

**Rust удалён из дерева.** `src/`, `tests/`, `Cargo.toml`, `Cargo.lock` и CI-job `test` убраны;
архив — ветка `rust-legacy` (и теги ≤ v3.14). В `main` только Kenga + C99-хост.

| Что | Где |
|---|---|
| `src/` удалён; CI = один job `kenga-lite` | репозиторий, `.github/workflows/ci.yml` |
| `kenga emit-c --kv <in> -o out.c` | `lower_kv` в argv-режиме (KVal, строки, гетеро-списки) |
| `lower_kv`: `==` / `!=` всегда через `kval_eq` | сравнение строк/списков из индексов больше не падает |
| `lower_kv` argv-режим для self-host компиляции | `kenga/emit/lower_kv.kenga` |
| **chicken-egg**: `kenga_lite.kenga` → `emit-c --kv` → C99 → exe → `kenga-lite ok` | `bootstrap/rebuild-from-kenga.*`, CI step |
| **chicken-egg полного `more.kenga`** → C99 → exe → весь self-test `kenga-more ok` | `bootstrap/rebuild-more.*`, CI step |
| lower-бэкенды: `slice()` вместо посимвольной сборки (25 КБ: 294 с → 1 с) | `lower_c`, `lower_kv` |
| `lower_kv`: битовые `& \| ^ ~ << >>`, builtins argc/arg/file_exists/read_line/getenv/read_bytes/slice/after_ms/flush_due/timer_n/json_*/url_encode/html_text, динамические `+ - * / < > <= >=` и `typeof` по KVal-тегу | `rt_kval`, `lower_kv` |
| `lower_kv`: унарные `~ - !` применяются после постфиксной индексации (`~stack[spi]`) | `lower_kv` |
| stdlib: `upper/ends_with/contains/repeat/replace/pad_*`, `parse_f64`, `sqrt_f/floor_i/ceil_i/gcd/sign`, `sort_asc/reverse/join/unique/range/has_value/min_of` | `stdlib/{str,math,list}.kenga`, `examples/stdlib_kit.kenga` |
| `lower_kv`: `index_of/starts_with/split` builtins; `kenga build` выбирает KV и для файлов с `import` | `rt_kval`, `lower_kv`, `rt_cli` |
| `stdlib/dict.kenga` — портативный словарь (set/get/has/del/keys/merge) | все диалекты | `dict_kit.kenga` |
| `examples/ml/nn_dataset.kenga` — CSV → `parse_f64` → MLP → accuracy 24/25 | more-VM и native | `nn_dataset.kenga` |
| lower_c / lower_kv: escape-последовательности `\n` `\t` `\r` в строках | раньше `"\t"` превращался в `"t"` |
| `lower_kv`: `to_str` диспетчеризуется по KVal-тегу в рантайме | f64 в интерполяции больше не обрезается (`0.5` вместо `0`) |
| `kenga emit-c`/`build`: авто-выбор lower_c / lower_kv по builtins, `--kv` | `nn_mlp.kenga`, `sugar.kenga` собираются и работают |
| `scripts/unix-smoke.sh` без cargo | собирает `kenga-lite` из C99-хоста |
| docs/scripts без `cargo install` | README, BOOTSTRAP, UNIX, LEARN, SPEC, INDEPENDENCE, ROADMAP, SHARE |
| **self-host fixpoint**: `gen0` C99-хост → `gen1` → сам компилирует `more.kenga` → `gen2`; `gen0.c == gen2.c` побайтово; оба self-test + hello | `scripts/selfhost-proof.sh/.cmd`, CI step |
| квадратичная память self-host исправлена: `more.kenga` 20 ГБ → 78 МБ, 75 с → 23 с | `resolve_imports` через `slice`, быстрый `collapse_dollars`, балансный `join_parts`, линейные `k_slice_str`/`k_slice_list`, interning строк в `rt_kval` |
| **killer demo** без клона репо: один release-бинарь + `kenga_demo.kenga`; MLP 4→10→3 на встроенном Iris, 147/150 f64 и 147/150 int8 `qdot_i8`, ~1 с | `examples/kenga_demo.kenga`, CI step, ассет Release |
| **живые сети**: рост 1→2 нейрона на плато, XOR 4/4, drift 0/4→4/4 онлайн; 9.6 мс native vs 35.6 мс pure Python | `examples/ml/living_grow.kenga` |
| **packed int8**: 7 int8 в i64-word, `pack_i8`/`qdot_packed`/`qdot_i8_packed` во всех живых диалектах; вес-список 1.4M значений 22.4 МБ→3.2 МБ (7×), RSS 33.3→6.4 MiB | `stdlib/quant.kenga`, `examples/ml/quant_packed.kenga`, `bench_i8mem_*` |
| **воспроизводимый бенч** vs Python/NumPy/PyTorch/C: Iris, qdot, packed-память, living, cold start; честные победы/поражения | `scripts/bench_nn.py`, `scripts/bench_ref.py`, `scripts/bench_qdot_ref.c`, `docs/BENCH.md`, CI bench smoke |
| **WASM-цель без C**: `kenga/emit/wasm.kenga` (эмиттер на Kenga) → WebAssembly hex → Node/browser host; `kenga emit-wasm`, CI smoke на `hello`/`fact_lite`/`bitops`/`wasm_kit` | `kenga/emit/wasm.kenga`, `examples/selfhost/wasm_kit.kenga`, `scripts/wasm-run.mjs`, `scripts/wasm-smoke.sh/.cmd`, `docs/WASM.md` |
| **WASM f64**: литералы (`.`, `e/E`), `+ - * /`, сравнения/равенство, смешанные i64/f64, `round`, `println/print`, `env.print_f64`; smoke `float_lite`/`wasm_f64` | `kenga/emit/wasm.kenga`, `examples/selfhost/wasm_f64.kenga`, `docs/WASM.md` |
| **WASM списки + MLP**: однородные `list` (литералы/`len`/индексы/`xs[i]=v`/`push`), bump-аллокатор и `list_push` в WASM; MLP 2→4→1 учится XOR 4/4 в WebAssembly без C (~2 КБ wasm, 0.06 с Node) | `kenga/emit/wasm.kenga`, `examples/selfhost/wasm_list.kenga`, `examples/selfhost/wasm_nn.kenga`, `docs/WASM.md` |
| **WASM строки + for-in-list + to_str/ord**: `str_concat`/`str_eq`/`str_find`/`str_slice`/`list_slice`/`split`/`i64_to_str`/`str_ord` хелперы; строковые `+`/`==`/`!=`/`slice`/`index_of`/`starts_with`/`split`/`ord`/`to_str(i64/str)`, `for x in xs` по typed-спискам; агентский текстовый отчёт и XOR MLP в WASM без C | `kenga/emit/wasm.kenga`, `examples/selfhost/wasm_str.kenga`, `examples/selfhost/wasm_text.kenga`, `examples/selfhost/wasm_report.kenga`, `docs/WASM.md` |
| **Map + JSON runtime (native + WASM)**: `map_new/set/get/has`, `len(map)`, dyn-боксы (i64/f64/str/list/map/null/bool), `json_parse` (объекты/массивы/строки с `\uXXXX`/числа/true/false/null), `json_encode`, `json_field/at/has/len/i64/f64/str` (+ `dyn_*`), `to_str(f64)`/`to_str(dyn)`; 45 WASM-хелперов + data-преамбула; паритет WASM с нативным `--lite` хостом на 13 smoke-примерах (`wasm_map`, `wasm_data`) | `kenga/emit/wasm.kenga`, `bootstrap/kenga_lite.c`, `kenga/emit/rt_{types,print,vm,factor}.kenga`, `examples/selfhost/wasm_map.kenga`, `examples/selfhost/wasm_data.kenga`, `scripts/wasm-smoke.*`, `docs/WASM.md` |
| **Stage 2: JSON-дерево, структуры, глубокое сравнение**: `json_eq` (объекты без учёта порядка ключей, массивы с порядком, числа i64/f64), `json_set_at` (замена элемента массива на месте) во всех трёх средах; вложенные/смешанные списки в WASM (dyn-list kind 23, `list_boxify`), поддержка `struct` в WASM-эмиттере (объявления, литералы, поля/присваивание, параметры/возврат, поля `i64/f64/str/dyn/map`); `examples/json_tree.kenga` — тройной паритет WASM/lite/more-VM (вложенные списки, struct ↔ JSON, обход/изменение дерева, `json_eq`); 15 примеров в WASM smoke + тройной паритет двух примеров; обновлена честная матрица сред | `kenga/emit/wasm.kenga`, `kenga/compiler/more.kenga`, `bootstrap/kenga_lite.c`, `examples/json_tree.kenga`, `scripts/wasm-smoke.{sh,cmd}`, `docs/WASM.md`, `docs/LANGUAGE.md`, `README.md` |
| **Stage 4: Kenga Living Intelligence**: `examples/living_agent.kenga` — полный замороженный эксперимент 5 seeds × 4 контрольные группы (`baseline`/`online`/`replay`/`living`) в одном исходнике без импортов для WASM/lite/more-VM: локальная i64 Q1024 MLP 2→2→1 ReLU (SGD+momentum, hinge), две нелинейные фазы (V-граница слева → XOR-дрейф справа), отдельные train/val/test PRNG split и неизменяемый retention A, replay-буфер 32 из 256, версионированный JSON-снимок (schema/model_version, architecture, weights, momentum, replay_buffer, facts, metrics, adaptation_history, checksum) с валидацией/откатом повреждённых и несовместимых снимков, обнаружение plateau + capacity check + рост H+2 с проверкой B_val/retention и откатом; результаты: Living retention 87.5% / B 80.0% против Online 65.8%/62.1% и Replay 86.3%/65.0%, 6 из 12 попыток роста приняты, остальные отклонены; тройной паритет полного JSON-отчёта; быстрый smoke `living_agent_smoke.kenga` (`scripts/living-smoke.sh/.cmd`), расширенный `scripts/living-research.sh/.cmd`; Prophet-мост `examples/living_prophet_bridge.kenga` (lite/more) и три роли памяти (facts/эпизоды/параметры); host-бенчмарк `scripts/living_bench.py` + `docs/LIVING_AGENT_BENCH.json` (фактические wall-clock/RSS/скорости обучения и инференса); WASM bump-memory 256 страниц = 16 MiB для полного эксперимента; `docs/LIVING_AGENT.md` | `examples/living_agent.kenga`, `examples/living_agent_smoke.kenga`, `examples/living_prophet_bridge.kenga`, `scripts/living_*`, `kenga/emit/wasm.kenga`, `docs/LIVING_AGENT.md`, `docs/LIVING_AGENT_BENCH.json`, `docs/WASM.md`, `README.md` |
| **Stage 4.1: методологическая коррекция Living Intelligence**: отдельный `examples/living_agent_v2.kenga` (Stage 4 файлы/доки/бенч не изменены): `A_guard` split=4 только для acceptance/rollback, закрытый `A_test` split=3 только в финальном отчёте, свежие seed 201-205, прежняя модель/бюджеты/4 контроля; parity и host-бенчмарк публикуют отдельно `raw_bytes`, `normalized_bytes`, canonical JSON bytes/SHA-256 (нормализация только CRLF→LF), `scripts/living_parity.py`, `scripts/living_bench.py --example/--benchmark-name`; результаты 5 seed × 4 группы: Living 75.4% B / 96.3% retention closed A_test против Online 67.1%/68.8% и Replay 60.4%/84.2%, 7/11 адаптаций принято; быстрый smoke `examples/living_agent_v2_smoke.kenga` (`scripts/living-v2-smoke.sh/.cmd`, <5 c/среда), расширенный прогон `scripts/living-v2-research.sh/.cmd`, CI smoke + отдельный workflow_dispatch research job; `docs/LIVING_AGENT_V2.md`, `docs/LIVING_AGENT_V2_BENCH.json` | `examples/living_agent_v2.kenga`, `examples/living_agent_v2_smoke.kenga`, `scripts/living-v2-*`, `scripts/living_parity.py`, `scripts/living_bench.py`, `docs/LIVING_AGENT_V2.md`, `docs/LIVING_AGENT_V2_BENCH.json`, `.github/workflows/ci.yml`, `README.md` |
| **Stage 5: Kenga General Agent (Transfer → Continual → Self-Improvement → Hardware)**: `examples/general_agent.kenga` — один исходник для WASM/lite/more (canonical JSON parity): общий fixed-point MLP `4→H→1` Q=1024, versioned snapshot (weights/momentum/replay/Prophet/checksum), портируемый Prophet-совместимый слой (episodes/facts/surprise-gate/importance/consolidation/retrieval/serialize-restore; совместимость по ролям, не бит-идентичность нативному Prophet); 5.1 Transfer: 2D geometry, 1D tabular, logic XOR/AND/composite, новая комбинация, бинарный Iris; zero-shot/fine-tune/partial-freeze/cross-domain/from-scratch; fine-tune 908‰ против from-scratch 925‰, negative transfer Iris −117‰ (fine-tuning не называется переносом без выигрыша); 5.2 Continual A→B→C→A' 5 контролей (`naive_online`/`replay`/`fixed_architecture`/`living`/`living_prophet`), retention всех прошлых фаз, save/restore после каждой фазы и 15/15 continuous-equivalence; fixed H=8 820‰ > living 766‰, living_prophet 787‰, replay 779‰, naive 637‰ (отрицательный результат роста опубликован); 5.3 Self-Improvement детерминированная `V(a)=G_new−λR_loss−μC_compute−νC_memory` + retention-guard, ablations no_cost/no_retention_guard/always_fine_tune/always_grow/full_policy; full_policy 93 шага vs 224, 0 negative gain/retention-drop, но retention 791‰ vs always_grow 846‰; 5.4 hardware: CPU reference i7-7700K (WASM 243 ms/458 MiB, lite 357 ms/39 MiB, more 123.7 s/160 MiB, emit 2.03 s), существующий OpenCL GEMM путь проверен отдельно на GTX 1660 SUPER (max_abs_err=0), CUDA не добавлялся, old Acer Aspire V3-771 manual pending без SSH, i7-7700K не выдан за старое железо; компактный CI smoke `examples/general_agent_smoke.kenga` (<5 c/среда), полный research `scripts/general-research.sh/.cmd`, host benchmark `scripts/general_bench.py` + `docs/GENERAL_AGENT_BENCH.json`, hardware `scripts/general_hardware.py` + `docs/GENERAL_AGENT_HARDWARE.json`, native Prophet мост `examples/general_prophet_bridge.kenga` (lite/more, отдельно от parity); эмиттер WASM: chunked-буферы (emit ~2 с) и memory 8192 pages = 512 MiB под bump-аллокатор; `docs/GENERAL_AGENT.md` | `examples/general_agent.kenga`, `examples/general_agent_smoke.kenga`, `examples/general_prophet_bridge.kenga`, `scripts/general-*`, `kenga/emit/wasm.kenga`, `docs/GENERAL_AGENT.md`, `docs/GENERAL_AGENT_BENCH.json`, `docs/GENERAL_AGENT_HARDWARE.json`, `.github/workflows/ci.yml`, `README.md` |
| **Stage 5.7: Memory-Driven Learning (2×2 Storage × Retrieval; фиксированные H=2/H=4 против H=8)**: протокол `docs/MEMORY_DRIVEN_LEARNING_PROTOCOL.md`; отдельный `examples/general_agent_v4.kenga` (исторические v1–v3 и Stage 4/4.1/5/5.5/5.6 не изменены): новые задачи 13/14/15/16/17, episodic-only память, равный бюджет 120 шагов, memory cap 8192 B, рост архитектуры запрещён; фактор 2×2 `store_all/store_selected` × `nearest/utility` (utility по validation-приросту фазы-источника) + `no_memory`; capacity H2/H4+M vs H8 noM + H8+M reference. 20 seed 601–620 closed split3 (pilot 601–603 только split5): фактор 2×2: store_selected_utility 586.2‰ лучше store_all_nearest 557.5‰ на +28.75‰, но no_memory 598.8‰ остаётся выше; главные эффекты: хранение +13.8‰, извлечение +15.0‰, interaction +25.0‰; Capacity: H2+M 586.2‰, H4+M 620.0‰, H8 noM 602.5‰, H8+M 600.0‰ (H4+M обошла H8 noM на +17.5‰ final seen, но уступила по new skill; H2+M не догнала). Host default seed601 WASM/lite/more 80.1/33.7/4142.5 ms, peak RSS 66.5/7.1/29.6 MiB; bump 26269574 B при baseline 512 MiB; extended 91.7 c; default raw/normalized/canonical=9847/9847/9814 (SHA `97c0a5bb1fb524be…`), extended combined raw 208425/208447/208447 normalized 208425 canonical 194176. Smoke `examples/general_agent_v4_smoke.kenga` (`scripts/general-v4-smoke.sh/.cmd`, memory probes + four-field parity + native bridge отдельно), pilot `scripts/general-v4-pilot.sh/.cmd`, extended `scripts/general-v4-research.sh/.cmd`, bench `scripts/general_v4_bench.py` → `docs/GENERAL_AGENT_V4_BENCH.json`, hardware отдельно `scripts/general_v4_hardware.py` → `docs/GENERAL_AGENT_V4_HARDWARE.json` (existing OpenCL GEMM probe, без CUDA/GPU-заявлений; Acer Aspire V3-771 manual pending), описание `docs/GENERAL_AGENT_V4.md` | `examples/general_agent_v4.kenga`, `examples/general_agent_v4_smoke.kenga`, `scripts/general_v4_*.py`, `scripts/general-v4-*.sh/.cmd`, `docs/MEMORY_DRIVEN_LEARNING_PROTOCOL.md`, `docs/GENERAL_AGENT_V4.md`, `docs/GENERAL_AGENT_V4_BENCH.json`, `docs/GENERAL_AGENT_V4_HARDWARE.json`, `.github/workflows/ci.yml`, документация |
| **Stage 5.6: Experience Intelligence (Memory Value → Experience Selection → Capacity Efficiency)**: протокол до кода `docs/EXPERIENCE_INTELLIGENCE_PROTOCOL.md`; отдельный `examples/general_agent_v3.kenga` (исторические Stage 4/4.1/5/5.5 не изменены): 5 фаз A=geom_v→B=logic_xor→C=tabular_1d→D=geom_v_shift→E=logic_ctx_or, равный бюджет 120 шагов, memory cap 8192 B, память episodic/facts/replay/procedural. Extended 20 seed 501–520 (closed split3; pilot 501–503 только validation split5): Memory Value: episodic 65.0‰ и replay 61.2‰ к final seen, facts 3.8‰, procedural -1.2‰, all_memory -11.2‰, oracle -18.8‰, irrelevant -45.0‰; Selection: ни одна политика не превзошла keep_everything; Capacity: H2+M 641.2‰, H4+M 670.0‰, H8 noM 677.5‰, H8+M 708.8‰ — маленькая модель с опытом не догнала H8 без памяти; Selection: keep_everything 666.25‰ лучше value-gated/merge-forget/oracle; irrelevant memory вредна, episodic/replay дают вклад, all/oracle хуже no_memory. Capacity: H2+M/H4+M/H8 noM/H8+M = 641.2/670.0/677.5/708.8‰; host default WASM/lite/more 125.4/64.6/9937.1 ms, bump 152473944 B при baseline 512 MiB; extended 263.5 c; default raw/normalized/canonical=17102/17102/17069 (SHA `12e83c74213b7edc…`), extended combined raw 374341/374363/374363 normalized 374341 canonical 359251; компактный CI smoke `examples/general_agent_v3_smoke.kenga` (`scripts/general-v3-smoke.sh/.cmd`, memory probes + four-field parity + native bridge отдельно), pilot `scripts/general-v3-pilot.sh/.cmd`, extended `scripts/general-v3-research.sh/.cmd`, bench `scripts/general_v3_bench.py` → `docs/GENERAL_AGENT_V3_BENCH.json`, hardware отдельно `scripts/general_v3_hardware.py` → `docs/GENERAL_AGENT_V3_HARDWARE.json` (existing OpenCL GEMM probe, без CUDA/GPU-заявлений; Acer Aspire V3-771 manual pending), описание `docs/GENERAL_AGENT_V3.md`; Native Model protocol M0/M1 `docs/KENGA_LANGUAGE_MODEL_M0_M1_PROTOCOL.md` (PoC отдельной веткой) | `examples/general_agent_v3.kenga`, `examples/general_agent_v3_smoke.kenga`, `scripts/general_v3_*.py`, `scripts/general-v3-*.sh/.cmd`, `docs/EXPERIENCE_INTELLIGENCE_PROTOCOL.md`, `docs/KENGA_LANGUAGE_MODEL_M0_M1_PROTOCOL.md`, `docs/GENERAL_AGENT_V3.md`, `docs/GENERAL_AGENT_V3_BENCH.json`, `docs/GENERAL_AGENT_V3_HARDWARE.json`, `.github/workflows/ci.yml`, документация |
| **Stage 5.5: Kenga General Agent V2 (валидация и оптимизация)**: отдельный `examples/general_agent_v2.kenga` (Stage 4/4.1/5 не изменены) — расширенный Transfer (11 задач: 6 Stage-5-совместимых + связанные geometry/logic + combo, детектор на validation-сигналах с замороженными порогами и probe-бюджетом, закрытый test split3, precision/recall/F1/FP/FN и сравнение с always-from-scratch), отдельный 3-классовый Iris softmax-MLP, 5 согласованных continual-вариантов (H=2/4/6/8/adaptive, равный лимит шагов, save/restore после каждой фазы), pilot-only 36-сетка Self-Improvement и две замороженные стратегии (max quality / min cost при quality ≥ 90% лучшего) с сохранением знака actual gain/retention delta. Результаты (20 seed 401–420): Transfer (20 seed): fine-tune 929,1‰ vs from-scratch 951,6‰; детектор на закрытом test: TP/FP/TN/FN=2/6/185/27, precision 0.250, recall 0.069, F1 0.108; strategy 952,0‰ vs always-fs 951,6‰; отдельный 3-классовый Iris test 966,0‰; continual adaptive 749,8‰, fixed H=8 764,8‰ (5 согласованных вариантов, save/restore эквивалентен continuous); self quality/cost retention 782,9‰/784,1‰, new skill 712,5‰/706,2‰; WASM/lite/more default source: 295.5/650.2/142475.1 ms, peak RSS 489.2/59.1/231.1 MiB; bump default 468395403 B (~446.7 MiB) при неизменном baseline 512 MiB; parity четырёх полей (raw/normalized/canonical/SHA-256): default source wasm 140058/140058/140025 (SHA `7a8168563312f063…`), extended combined raw 1216783/1216805/1216805, normalized 1216783, canonical 1198268. Smoke `examples/general_agent_v2_smoke.kenga` (`scripts/general-v2-smoke.sh/.cmd`, <5 c/среда), pilot `scripts/general-v2-pilot.sh/.cmd`, extended `scripts/general-v2-research.sh/.cmd`, host bench/memory `scripts/general_v2_bench.py` → `docs/GENERAL_AGENT_V2_BENCH.json` (четыре поля raw/normalized/canonical/SHA-256), отдельная hardware `scripts/general_v2_hardware.py` → `docs/GENERAL_AGENT_V2_HARDWARE.json` (existing OpenCL GEMM probe, без CUDA/GPU-заявлений для Neural Core; старый Acer Aspire V3-771 manual pending), описание `docs/GENERAL_AGENT_V2.md`; проектный документ языковой модели без кода `docs/KENGA_LANGUAGE_MODEL.md`; CI: новый smoke step и `general-v2-research` job | `examples/general_agent_v2.kenga`, `examples/general_agent_v2_smoke.kenga`, `scripts/general_v2_*.py`, `scripts/general-v2-*.sh/.cmd`, `docs/GENERAL_AGENT_V2.md`, `docs/GENERAL_AGENT_V2_BENCH.json`, `docs/GENERAL_AGENT_V2_HARDWARE.json`, `docs/KENGA_LANGUAGE_MODEL.md`, `.github/workflows/ci.yml`, документация |
| **Stage 3: Kenga Agent Runtime**: `examples/agent_runtime.kenga` — один исходник без импортов для WASM/native lite/more-VM: Agent Core loop, Memory Engine (`memory_version=1`, facts/history/context/снимок), State Engine (явные состояния/переходы/трасса), Tool Runtime (JSON-реестр, локальные `calc`/`memory.read`/`remember`, лимиты), Neural Core (локальная фиксированно-точечная ReLU-сеть `neural.score` 2→2→1 на чистой Kenga), Host Capability Interface (`host_invoke` для `model.infer`/`clock.now` из fixture, без сети/файлов в WASM), структурированный JSON-ответ, детерминизм, перезапуск по JSON-снимку, лимиты steps/tool calls/facts/history; WASM memory 16→64 pages (1→4 MiB), boxing typed-list → dyn; 16 smoke-примеров WASM↔lite + тройной паритет `agent_json`/`json_tree`/`agent_runtime`; документация `docs/AGENT_RUNTIME.md` и честная матрица сред | `examples/agent_runtime.kenga`, `docs/AGENT_RUNTIME.md`, `kenga/emit/wasm.kenga`, `scripts/wasm-smoke.{sh,cmd}`, `docs/WASM.md`, `docs/LANGUAGE.md`, `README.md` |
| **more-VM parity + agent_json + матрица сред**: Map/JSON runtime в more-VM на чистой Kenga (tagged map/маркеры bool/null, `json_parse`/`json_encode`/`json_field`/`json_at`/`json_has`/`json_len`/`json_i64`/`json_f64`/`json_str`/`dyn_*`, truthiness/`==`, `println`/`to_str`, исправлен разбор f64-литералов); `examples/agent_json.kenga` исполняется без изменений в WASM/lite/more-VM с побайтово одинаковым выводом (вложенный JSON → изменения → JSON-снимок → отчёт); в документации отдельная матрица возможностей трёх сред | `kenga/compiler/more.kenga`, `examples/agent_json.kenga`, `scripts/wasm-smoke.{sh,cmd}`, `docs/WASM.md`, `README.md`, `docs/LANGUAGE.md` |
| **Packed int8** (`pack_i8`/`qdot_packed`/`qdot_i8_packed`) во всех живых диалектах; реальная упаковка 7 int8/word | `stdlib/quant.kenga`, CI bench smoke |

## 3.14 (2026-12-14)

Второй заход по сахару и паритету диалектов.

| Конструкция | Где | Пример |
|---|---|---|
| тернарник `c ? a : b` | lite C, more, `bc_src_c`, `lower_kv`, `lower_c` | `sugar.kenga` |
| строковый `match` | lite C, more, `bc_src_c`, `lower_c` | `sugar.kenga` |
| деструктуризация в бэкендах | `bc_src_c`, `lower_kv`, `lower_c` | `bc-run` smoke |
| `to_str(f64)` с дробной частью | more (в хосте уже был `%g`) | `v=0.1` вместо `v=0` |
| `stdlib/quant.kenga` (int8) | все диалекты | `quant_living.kenga` |
| `qdot_i8` (нативный int8-dot, 0 мс против 31 мс) | lite C, more, `bc_src_c`, `lower_c`, `lower_kv` | `quant_living.kenga` |
| невязкий perf-gate в CI | lite C | `qdot_perf_gate.kenga` |
| `qdot_batch` + SIMD-ядро для больших N | все диалекты | `qdot_batch_bench.kenga` |
| Rust в CI — информационный job, не гейт | CI | `ci.yml` |
| сайт: таблица паритета 5 движков | GitHub Pages | `docs/index.html` |
| `stdlib/nn.kenga` — MLP на чистом Kenga | все диалекты | `nn_mlp.kenga` |
| user-site хаб экосистемы | GitHub Pages | `germannm3.github.io` |
| conv1d / pool / RNN-cell / batch в `stdlib/nn` | все диалекты | `nn_layers.kenga` |
| Release без Rust: `kenga` собран из C99-хоста | `.github/workflows/release.yml` | 4 архива |
| CLI: `version` / `help` / `emit-c` / `build` / `demo` | self-host C99-хост | CI smoke |
| `\r` в лексерах lower_c / lower_kv / bc_src_c (CRLF-исходники) | все lower-бэкенды | CI «CRLF source» |
| `bc_src_c` работает без `_bc_path.txt` (чистый клон) | bc-бэкенд | `bc_src_c ok` |
| `match` в `lower_kv` | `lower_kv` | self-check эмиттера |
| релиз **3.14**, сайт, индекс примеров | `docs/` | — |
| site на GitHub Pages | `docs/index.html`, `.github/workflows/pages.yml` | — |

Свой компилятор переписан на своём же сахаре: 27 мест `let ar = f(); x = ar[0]; …`
стали `let (x, …) = f();`, self-host `kenga-more ok` зелёный.

## lite / more / bc (2026-12-06)

Синтаксический сахар и файловый I/O на всех живых диалектах.

| Конструкция | Где | Пример |
|---|---|---|
| интерполяция `"a${x}b"` (`$$` → `$`) | lite C, more, `bc_src_c`, `lower_kv`, `lower_c` | `sugar.kenga` |
| деструктуризация `let (a, b) = e` | lite C, more | `sugar.kenga` |
| `append_file(path, data)` | lite C, more, `bc_src_c`, `lower_kv` | `sugar.kenga` |
| `\r` в строках + CRLF-исходники | lite C, more, `bc_src_c`, `lower_kv`, `lower_c` | — |

`kenga-lite selftest ok (107 cases)`; `kenga-more ok` (внутренний набор `run_lite`).

## lite / more (2026-08-30)

То, чем живут `kenga-lite run` и self-host, не Rust-парсер.

| Конструкция | Где | Лаба |
|---|---|---|
| `slice` / `index_of` / `starts_with` / `split` | lite C, more, `bc_src_c` | `str_lab.kenga` |
| `map_*` / `json_set` | more | `map_lab.kenga` |
| `match` i64 | lite C, more, `lite.kenga` | `match_lab.kenga` |
| `match` по строке | more | `match_str.kenga` |
| unit `enum` | lite C, more | `enum_lab.kenga` |
| `+=` / `for … step` | lite C, more, `bc_src_c` | `step_lab.kenga` |
| `for i in a..b` + `break`/`continue` | `kenga/compiler/lite.kenga` | сам файл, `main` |
| host I/O + Telegram | lite / more | `telegram_bot.kenga`, `net_lite.kenga` |

Ниже — старый лог Rust-ветки `b6fe466` (desktop/match/enum). Колонка **kenga-lite** там про C-host 2024-го, не про сегодняшний `lite.kenga`.

Новые конструкции, вошедшие в мерж `b6fe466` (ветка desktop/match/enum поверх main).
Источники: `git log --oneline -30`, diff `src/parser.rs`, `src/ast.rs`, `tests/lang.rs`.

Легенда статусов: **parser** — принимает ли Rust-парсер; **VM** — lowering в байткод
(`src/compiler.rs`, исполнение через `kenga::vm`); **emit-c** — C99-бэкенд
(`src/codegen.rs`); **kenga-lite** — самохостинг (`examples/selfhost/kenga_lite.kenga`
→ `bootstrap/kenga_lite.c`).

## Сводная таблица

| Конструкция | Пример | Commit | parser | VM | emit-c | kenga-lite |
|---|---|---|---|---|---|---|
| match-оператор (arms + bindings) | см. ниже | `07c20b8`, `4d806ae` | OK | ✗ (`compiler.rs`: «match bytecode lowering is not implemented») | OK (`d17ba9f`) | ✗ |
| Disambiguation scrutinee `{` | `match x { ... }` | `d2e8eab` | OK | — | — | — |
| return без значения в arm | `=> { return; }` | `a603207` | OK | ✗ | OK | ✗ |
| enum с payload | см. ниже | `8d70fbe`, `4e2217c` | OK | ✗ (декларация игнорируется) | OK (`390b170`) | ✗ |
| Вариантные литералы Some/None | `Some { value: n }`, `None` | `6e9ba7e` | OK | ✗ | OK | ✗ |
| union-типы | `union U { x: i64 }` | `fb50182` | OK (как struct) | как struct | как struct | ✗ |
| Bounded arrays | `let xs: array<i64, 8>` | `fb50182` | OK (→ `Type::List`) | как list | как list | ✗ |
| Generic fn pointers | `ptr<fn(i64) -> i64>` | `dbc6ec4` | OK (→ `Type::Named`) | как named | вызов не эмитится | ✗ |
| Generic Option | `Option<i64>` | `dbc6ec4` | OK (→ `Type::Named`) | как named | tagged payload | ✗ |
| Квалифицированные типы | `Renderer::Framebuffer` / `Renderer.Framebuffer` | `a78f239` | OK | как named | как named | ✗ |
| Ссылки `&` / `&mut self` | `fn m(&mut self)` | `a78f239` | OK (ABI-transparent) | receiver = i64 | handle | ✗ |
| Stepped ranges | `for i in 0..10 step 2` | `aec6185` | OK | обычный range | OK | ✗ |
| Compound assignments | `x += 1; y *= 2;` | `1ed6871` | OK (+,-,*,/) | OK | OK | частично |
| Desktop polling (`while let`) | `while let Some(e) = poll()` | `1ed6871` | OK (sugar) | условие = `poll()` | то же | ✗ |
| Import aliases | `import "gfx.kenga" as Gfx;` | `02a6920` | OK (валидация) | import плоский | — | ✗ |
| Скалярные касты | `value as float` | `a78f239` | OK (аннотация съедается) | coercion в VM | coercion | ✗ |
| const-элементы | `const MAX = 10;` | `9f25d36` | OK | ✗ | ✗ | ✗ |
| impl-блоки + методы | `impl R { fn draw(&mut self) }` | `9f25d36` | OK | методы как fn | как fn | ✗ |
| Вызовы методов через точку | `obj.draw(x);` | `9f25d36` | OK → `Call` | как вызов fn | как вызов fn | ✗ |
| Static calls через `::` | `Type::make(3);` | `9f25d36` | OK → `Call` | как вызов fn | как вызов fn | ✗ |
| Опциональные `;` | `let x = 1` (без `;`) | `9f25d36` | OK (**laxity!**) | — | — | источник бага juxtaposition |
| Port I/O intrinsics | `asm_inb(port)`, `asm_outw(p, v)` | `0e258c2` | OK (builtin) | ✗ | inline asm x86 | ✗ |
| Hex/bin литералы | `0x20`, `0b1010` | `0e258c2` | OK | OK | OK | ✗ |

## Примеры синтаксиса

### match с arms/bindings (`07c20b8`, `4d806ae`; codegen `d17ba9f`, `390b170`)

```kenga
enum Option {
    Some { value: i64 },
    None,
}

fn classify(o: Option) -> i64 {
    match o {
        Option::Some { v } => {
            return v * 2;
        }
        None => {
            return 0;
        }
    }
}
```

Паттерны: `_` (wildcard), `Path::Variant { b1, b2 }` (bindings). Разделитель arm —
необязательная `,`. Scrutinee может быть только идентификатором или выражением;
`{` после него трактуется однозначно как начало arms (`d2e8eab`). `return;` без
значения внутри arm разрешён (`a603207`). В байткод **не** понижается:
`Stmt::Match` даёт ошибку «match bytecode lowering is not implemented».

### enum с payload (`8d70fbe`, `4e2217c`)

```kenga
enum Shape {
    Point,
    Circle { r: f64 },
    Rect { w: i64, h: i64 },
}
```

Вариант без payload и с payload `{ field: Type }`. emit-c хранит payload в
слотах `KVal.u.payload[0..3]` (`kval_payload_i64`), тег — по имени варианта.

### Вариантные литералы (`6e9ba7e`)

```kenga
let s = Option::Some { value: 5 };   // квалифицированная форма
let n = None;                        // голый None
let t = Some { value: 7 };           // неквалифицированная форма
```

### union / bounded arrays / generic указатели (`fb50182`, `dbc6ec4`)

```kenga
union Pixel { r: i64, g: i64 }          // парсится как struct (portable ABI)

fn sum(xs: array<i64, 8>) -> i64 { ... }   // → list фиксированной ёмкости
fn apply(f: ptr<fn(i64) -> i64>, x: i64) -> i64 { ... }
fn maybe(v: Option<i64>) -> Option<i64> { ... }
```

### Квалифицированные типы, ссылки, касты (`a78f239`)

```kenga
fn load(fb: Renderer::Framebuffer) -> i64 { ... }   // тоже Renderer.Framebuffer
fn push(&mut self, v: i64) -> i64 { ... }           // method receiver
let y = x as float;                                  // скалярный каст (аннотация)
```

### Stepped ranges (`aec6185`)

```kenga
for i in 0..20 step 3 {
    total = total + i;
}
```

### Compound assignments (`1ed6871`)

```kenga
acc += delta;
acc -= 1;
acc *= k;
acc /= 2;
```

Работают для целей `Name`, `Index[..]`, `Field..`.

### Desktop polling (`1ed6871`)

```kenga
while let Some(event) = poll() {
    handle(event);
}
```

Sugar: паттерн `Some(binding)` съедается, условием становится `poll()` —
option-подобный poll в текущем ABI — скалярное условие.

### Import aliases (`02a6920`)

```kenga
import "renderer.kenga" as Renderer;
```

Импорты сейчас флэттятся драйвером; алиас валидируется и сохраняется в AST.

### const / impl / методы (`9f25d36`)

```kenga
const MAX_LEVEL = 9;

impl Counter {
    fn bump(&mut self) -> i64 {
        self.n += 1;
        return self.n;
    }
}
// вызов: c.bump();  или static: Vec::make(3);
```

### Port I/O intrinsics (`0e258c2`)

```kenga
@intrinsic fn kf_get_boot_info() -> i64;

let status: i64 = asm_inb(0x60);      // inb/inw/inl — 1 аргумент
asm_outb(0x20, 0x11);                 // outb/outw/outl — порт, значение
```

emit-c генерирует inline asm с constraints `'a'/'Nd'`; `@intrinsic`-функции
эмитятся как extern-прототипы с `k_`-mangling.

## Регрессия: ослабление парсера (важно для Factory)

`optional_semicolon` (`9f25d36`) сделало `;` необязательным, из-за чего блок
парсится «по одному выражению»: `return 5 5;` принимается как два стейтмента
(`return 5;` затем голое `5`), а `return a b + 9;` молча компилируется
самохостным **kenga-lite** (`bootstrap/kenga_lite.c`). Регрессионные тесты:
`tests/parser_laxity.rs` (помечены `#[ignore]` до починки).
