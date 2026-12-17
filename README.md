<p align="center">
  <img src="assets/banner.jpg" alt="Kenga" width="640"/>
</p>

<p align="center">
  <strong>Kenga</strong> — язык со своим компилятором, VM и выходом в C99/WebAssembly<br/>
  MIT · ~140 KB host · без pip и cargo
</p>

<p align="center">
  <a href="https://github.com/GermannM3/kenga-lang/actions/workflows/ci.yml"><img src="https://github.com/GermannM3/kenga-lang/actions/workflows/ci.yml/badge.svg" alt="CI"/></a>
  <a href="LICENSE"><img src="https://img.shields.io/badge/license-MIT-2ee6d6?labelColor=12151a" alt="MIT"/></a>
  <a href="https://marketplace.visualstudio.com/items?itemName=Kenga-ai.kenga"><img src="https://img.shields.io/visual-studio-marketplace/v/Kenga-ai.kenga?label=VS%20Marketplace&color=5b9dff&labelColor=12151a" alt="VS Marketplace"/></a>
  <a href="https://github.com/GermannM3/kenga-lang/releases"><img src="https://img.shields.io/github/v/release/GermannM3/kenga-lang?include_prereleases&color=5b9dff&labelColor=12151a" alt="release"/></a>
</p>

---

## 30 секунд

```powershell
git clone https://github.com/GermannM3/kenga-lang.git
cd kenga-lang
bootstrap\build.cmd
bootstrap\bin\kenga-lite.exe run examples\hello.kenga
```

Печатает `hello from kenga` и `42`. Хост — C99, ~140 KB. Rust и Python для этого не нужны.

```kenga
fn main() -> i64 {
    println("hello from kenga");
    return 0;
}
```

## 60 секунд: killer demo без клона репозитория

Один release-бинарь + один файл `kenga_demo.kenga` (скачивается ассетом из Release). Внутри — MLP 4→10→3 на встроенном Iris (150 строк), обучение с нуля и int8-инференс через `qdot_i8`, без импортов и stdlib. ~1 секунда.

```bash
curl -LO https://github.com/GermannM3/kenga-lang/releases/latest/download/kenga-linux-x86_64.tar.gz
tar xzf kenga-linux-x86_64.tar.gz
curl -LO https://github.com/GermannM3/kenga-lang/releases/latest/download/kenga_demo.kenga
./kenga run kenga_demo.kenga
```

Windows (PowerShell):

```powershell
Invoke-WebRequest https://github.com/GermannM3/kenga-lang/releases/latest/download/kenga-windows-x86_64.zip -OutFile kenga.zip
Expand-Archive kenga.zip -DestinationPath .
Invoke-WebRequest https://github.com/GermannM3/kenga-lang/releases/latest/download/kenga_demo.kenga -OutFile kenga_demo.kenga
.\kenga.exe run kenga_demo.kenga
```

Ожидаемый хвост: `f64 MLP accuracy: 147/150`, `int8 qdot_i8 accuracy: 147/150`, `kenga demo ok: one binary, one file, no imports`. macOS: `kenga-macos-arm64.tar.gz` / `kenga-macos-x86_64.tar.gz`. Из клона репозитория: `kenga-lite run --lite examples\kenga_demo.kenga` (~1 с; без `--lite` в корне репо demo пойдёт через more-VM и будет медленнее). CI проверяет этот сценарий, копируя бинарь и demo в пустой каталог.

Замеры и честные победы/поражения (Iris, int8 qdot, packed-память, living drift) против Python/NumPy/PyTorch/C: [docs/BENCH.md](docs/BENCH.md). Справочник: [docs/LANGUAGE.md](docs/LANGUAGE.md) · спека: [docs/SPEC.md](docs/SPEC.md) · self-host: [docs/SELFHOST.md](docs/SELFHOST.md).

## WASM без C-компилятора

`kenga/emit/wasm.kenga` — независимый backend, **написанный на Kenga**: он компилирует `.kenga` в стандартный WebAssembly (hex) без C-кодогенерации, C-компилятора и C-рантайма. Запуск — Node/браузер через `scripts/wasm-run.mjs` (~50 строк JS-host):

```bash
kenga emit-wasm examples/hello.kenga -o hello.hex
node scripts/wasm-run.mjs hello.hex
# hello from kenga
# 42
```

**Stage 5 — Kenga General Agent (Transfer → Continual → Self-Improvement → Hardware):** `examples/general_agent.kenga` — один исходник без импортов для WASM, lite и more-VM с общим fixed-point MLP `4→H→1` (Q=1024), версионированным JSON-снимком (веса/momentum/replay/Prophet/checksum) и переносимым Prophet-совместимым слоем (эпизоды, факты, surprise-gate, importance, консолидация, retrieval, serialize/restore; совместимость по ролям, не бит-идентичность нативному Prophet). **5.1 Transfer:** 2D geometry (`geom_v`, новая комбинация `geom_combo`), 1D tabular, logic XOR/AND/composite, бинарный Iris; zero-shot / fine-tune / partial-freeze / cross-domain / from-scratch; честный итог — fine-tune в среднем 908‰ против from-scratch 925‰, есть negative/neutral transfer (Iris −117‰ gap), fine-tuning не называется переносом без выигрыша. **5.2 Continual A→B→C→A':** 5 контролей `naive_online`/`replay`/`fixed_architecture`/`living`/`living_prophet`, retention по всем прошлым фазам, save/restore после каждой фазы с проверкой эквивалентности continuous-run (15/15 пар); fixed H=8 выиграл среднее (820‰) у living (766‰), living_prophet (787‰), replay (779‰) и naive (637‰) — отрицательный результат роста не скрыт. **5.3 Self-Improvement:** детерминированная политика без meta-selector `V(a)=G_new−λR_loss−μC_compute−νC_memory` с retention-guard и ablations `no_cost`/`no_retention_guard`/`always_fine_tune`/`always_grow`/`full_policy`; full_policy дешевле всех (93 шага против 224) и без отрицательных gain/retention-drop, но уступает always_grow по retention (791‰ против 846‰). **5.4 Hardware:** CPU reference — i7-7700K (WASM 243 ms / 458 MiB peak RSS, lite 357 ms / 39 MiB, more 123.7 s / 160 MiB; emit отдельно 2.03 s; probes тренировки/инференса), существующий OpenCL GEMM путь проверен отдельно на GTX 1660 SUPER (max_abs_err=0, GPU vs CPU), новый CUDA backend не добавлялся, old Acer Aspire V3-771 — manual pending (без SSH), i7-7700K не выдаётся за старое железо. Компактный CI smoke — `examples/general_agent_smoke.kenga` (`bash scripts/general-smoke.sh`, lite 0.013 c, more 0.703 c, WASM emit 0.312 c + run 0.082 c, < 5 c/среда); полный research — `bash scripts/general-research.sh`; нативный Prophet-мост — `examples/general_prophet_bridge.kenga` (lite/more, отдельно от parity); `examples/general_agent.kenga` + `examples/living_agent.kenga` + `examples/living_agent_v2.kenga` и их smoke-версии дают одинаковый canonical JSON в трёх средах (raw отличается только CRLF/LF); бенчмарк — `python scripts/general_bench.py` и [docs/GENERAL_AGENT_BENCH.json](docs/GENERAL_AGENT_BENCH.json), hardware — [docs/GENERAL_AGENT_HARDWARE.json](docs/GENERAL_AGENT_HARDWARE.json), описание — [docs/GENERAL_AGENT.md](docs/GENERAL_AGENT.md). Эмиттер WASM получил chunked-буферы (быстрый emit) и memory 8192 pages = 512 MiB под bump-аллокатор полного Stage 5.

**Stage 5.5 — Kenga General Agent V2 (валидация и оптимизация):** `examples/general_agent_v2.kenga` — отдельный артефакт (исторический Stage 5 не изменён) с расширенным Transfer (11 задач: 6 Stage-5-совместимых + связанные geometry/logic + combo), детектором переноса на validation-сигналах (замороженные пороги, probe-бюджет и его стоимость в отчёте, закрытый test split3, честные precision/recall/F1/FP/FN и сравнение с always-from-scratch), отдельным 3-классовым Iris softmax-MLP, 5 согласованными continual-вариантами (H=2/4/6/8/adaptive, равный лимит шагов, save/restore после каждой фазы), pilot-only сеткой 36 коэффициентов Self-Improvement на validation и двумя замороженными стратегиями (max quality и min cost при quality ≥ 90% лучшего), без обрезки отрицательных actual gain/retention delta. Результаты (20 seed 401–420): Transfer (20 seed): fine-tune 929,1‰ vs from-scratch 951,6‰; детектор на закрытом test: TP/FP/TN/FN=2/6/185/27, precision 0.250, recall 0.069, F1 0.108; strategy 952,0‰ vs always-fs 951,6‰; отдельный 3-классовый Iris test 966,0‰; continual adaptive 749,8‰, fixed H=8 764,8‰ (5 согласованных вариантов, save/restore эквивалентен continuous); self quality/cost retention 782,9‰/784,1‰, new skill 712,5‰/706,2‰; WASM/lite/more default source: 295.5/650.2/142475.1 ms, peak RSS 489.2/59.1/231.1 MiB; bump-allocator default процесса 468395403 B (~446.7 MiB) при неизменном baseline 512 MiB (chunked emitter; оптимизация не заявлялась); parity четырёх полей (raw/normalized/canonical/SHA-256): default source wasm 140058/140058/140025 (SHA `7a8168563312f063…`), extended combined raw 1216783/1216805/1216805, normalized 1216783, canonical 1198268. `examples/general_agent_v2_smoke.kenga` — компактный CI smoke (`bash scripts/general-v2-smoke.sh/.cmd`, < 5 c/среда, четырёхпольный parity + отдельный native Prophet bridge); pilot — `scripts/general-v2-pilot.sh/.cmd`, extended — `scripts/general-v2-research.sh/.cmd`, host-бенчмарк и memory breakdown — `python scripts/general_v2_bench.py` → `docs/GENERAL_AGENT_V2_BENCH.json`, отдельная hardware-валидация (existing OpenCL GEMM probe, без CUDA и без GPU-заявлений для Neural Core; старый Acer Aspire V3-771 остаётся manual pending) — `scripts/general-v2-hardware.sh/.cmd` → `docs/GENERAL_AGENT_V2_HARDWARE.json`, описание — [docs/GENERAL_AGENT_V2.md](docs/GENERAL_AGENT_V2.md). Проектный документ языковой модели без кода — [docs/KENGA_LANGUAGE_MODEL.md](docs/KENGA_LANGUAGE_MODEL.md).

**Stage 5.5 — Kenga General Agent V2 (валидация и оптимизация):** `examples/general_agent_v2.kenga` — отдельный артефакт (исторический Stage 5 не изменён) с расширенным Transfer (11 задач: 6 Stage-5-совместимых + связанные geometry/logic + combo), детектором переноса на validation-сигналах (замороженные пороги, probe-бюджет и его стоимость в отчёте, закрытый test split3, честные precision/recall/F1/FP/FN и сравнение с always-from-scratch), отдельным 3-классовым Iris softmax-MLP, 5 согласованными continual-вариантами (H=2/4/6/8/adaptive, равный лимит шагов, save/restore после каждой фазы), pilot-only сеткой 36 коэффициентов Self-Improvement на validation и двумя замороженными стратегиями (max quality и min cost при quality ≥ 90% лучшего), без обрезки отрицательных actual gain/retention delta. Результаты (20 seed 401–420): Transfer (20 seed): fine-tune 929,1‰ vs from-scratch 951,6‰; детектор на закрытом test: TP/FP/TN/FN=2/6/185/27, precision 0.250, recall 0.069, F1 0.108; strategy 952,0‰ vs always-fs 951,6‰; отдельный 3-классовый Iris test 966,0‰; continual adaptive 749,8‰, fixed H=8 764,8‰ (5 согласованных вариантов, save/restore эквивалентен continuous); self quality/cost retention 782,9‰/784,1‰, new skill 712,5‰/706,2‰; WASM/lite/more default source: 295.5/650.2/142475.1 ms, peak RSS 489.2/59.1/231.1 MiB; bump-allocator default процесса 468395403 B (~446.7 MiB) при неизменном baseline 512 MiB (chunked emitter; оптимизация не заявлялась); parity четырёх полей (raw/normalized/canonical/SHA-256): default source wasm 140058/140058/140025 (SHA `7a8168563312f063…`), extended combined raw 1216783/1216805/1216805, normalized 1216783, canonical 1198268. `examples/general_agent_v2_smoke.kenga` — компактный CI smoke (`bash scripts/general-v2-smoke.sh/.cmd`, < 5 c/среда, четырёхпольный parity + отдельный native Prophet bridge); pilot — `scripts/general-v2-pilot.sh/.cmd`, extended — `scripts/general-v2-research.sh/.cmd`, host-бенчмарк и memory breakdown — `python scripts/general_v2_bench.py` → `docs/GENERAL_AGENT_V2_BENCH.json`, отдельная hardware-валидация (existing OpenCL GEMM probe, без CUDA и без GPU-заявлений для Neural Core; старый Acer Aspire V3-771 остаётся manual pending) — `scripts/general-v2-hardware.sh/.cmd` → `docs/GENERAL_AGENT_V2_HARDWARE.json`, описание — [docs/GENERAL_AGENT_V2.md](docs/GENERAL_AGENT_V2.md). Проектный документ языковой модели без кода — [docs/KENGA_LANGUAGE_MODEL.md](docs/KENGA_LANGUAGE_MODEL.md).

**Kenga Native Model — M2 PoC (отдельная ветка `lm-poc-m2` от `lm-poc-m0-m1`, не смешана со Stage 5.6/5.7):** `examples/ml/kenga_lm_m2.kenga` — собственный **byte-level BPE** (64 мержа, vocab 320, UTF-8 roundtrip 1/1/1, сжатие 2.5 байт/токен) на новом raw-UTF-8 корпусе v2 (`docs/KENGA_LM_CORPUS_V2_MANIFEST.json`; M1-манифест сохранён) и **три компактные архитектуры** на равном бюджете (1440 шагов, D=16, context=4): `small_transformer`, `state_space_recurrent`, `kenga_structured_retrieval` (~10–22k параметров; масштабирование сознательно не делалось). Фактические результаты lite: train loss 4.8548/4.7566/4.8540, val 5.6434/5.6384/5.6432, closed_test 4.9268/4.8308/4.9274; checkpoint restore ok; lite/more eval совпадает. 5 закрытых code-задач (3 Python + 2 Kenga) реально исполняются (`python`/`kenga-lite`), но `pass@1=0` и `exact_match=0` у всех трёх архитектур — честный отрицательный результат M2. Время: lite full ~14.6 c, lite infer ~0.55 c, more infer ~43.9 c. Отчёт `docs/KENGA_LM_M2.md`, результаты `docs/KENGA_LM_M2_RESULTS.json`, протокол `docs/KENGA_LM_M2_PROTOCOL.md`; запуск `bash scripts/kenga-lm-m2.sh`. Coder-loop — M3, не заявлен.
**Kenga Native Model - M3-A Functional Learning (ветка `lm-poc-m3` от `lm-poc-m2`, не смешана со Stage 5.8):** `examples/ml/kenga_lm_m3a.kenga` — закрытый Kenga-мини-DSL (`fn solve(a: i64, b: i64) -> i64 { return EXPR; }`, шаблоны T1–T4 train + held-out T5/T6), собственный закрытый словарь 25 токенов, Kenga-native context-window neural LM (embeddings 25×6, context 12, hidden 32 ReLU, softmax; 3311 параметров), 6000 SGD шагов lr=0.05 на 24 train-задачах; чистовая greedy-генерация без grammar-mask. Val=4 задачи (контроль, не train/test), held-out test=20 задач (12 новых комбинаций `(template,K)` для T1–T4 + 8 новых шаблонов T5/T6), сплиты попарно не пересекаются. **Результат:** held-out `pass@1 = 0.10` (2/20: `(T2,K=8)` и `(T3,K=3)`) — обе программы реально исполнены `kenga-lite` с тестами (exit 0, stdout совпал); `exact_match=0.10`; новые шаблоны T5/T6 — 0/8; val — 0/4; train/val/test loss 0.121/0.616/0.929. Checkpoint fixed-point JSON, lite/more infer согласованы (токены совпадают, loss delta <1e-3); lite train ~5.5 c, lite infer ~0.26 c, more infer ~18.0 c. Честно: это минимальный сигнал контура «генерация → исполнение → проверка», не полезная кодогенерация; M3-B repair и M3-C Prophet-память успешных решений — следующие шаги, не заявлены. `bash scripts/kenga-lm-m3a.sh`; отчёт `docs/KENGA_LM_M3A.md`, результаты `docs/KENGA_LM_M3A_RESULTS.json`, протокол `docs/KENGA_LM_M3A_PROTOCOL.md`.
**Kenga Native Model - M3-B Repair Loop (ветка `lm-poc-m3b` от `lm-poc-m3`, не смешана со Stage 5.9):** `examples/ml/kenga_lm_m3b.kenga` — context-window neural LM 5849 параметров (V=31, C=24, D=6, H=32), 9000 SGD-шагов lr=0.02 на 144 синтетических train repair-трассах (24 neutral, 24 compile, 72 wrong-K с реальной диагностикой test index + signed expected/actual stdout, 24 wrong-template; только 24 train-задачи, test в обучении отсутствуют). Замкнутый цикл: greedy → реальное исполнение `kenga-lite` → структурированная диагностика для A / нейтральный маркер `[FB FE]` для B → seeded sampling (те же seed'ы и k=3) → реальное исполнение. **Честный отрицательный результат:** initial greedy `pass@1=0.00` (0/20, хуже M3-A 0.10); A (feedback) `pass@<=3=0.00` (0/20), T5/T6 0/8; B (resample control) `pass@<=3=0.05` (1/20, T5 K=9 на попытке 2), T5/T6 1/8; Δ=A−B=−0.05 — gate M3-B НЕ выполнен, диагностика не улучшила исправление. Lite/more greedy consistency на 4 задачах — токены совпали; train ~14.1 c, A infer ~0.56 c, B infer ~0.44 c, more 4 задачи ~2.57 c; 60+60 попыток реально исполнены. `bash scripts/kenga-lm-m3b.sh`; отчёт `docs/KENGA_LM_M3B.md`, результаты `docs/KENGA_LM_M3B_RESULTS.json`, протокол `docs/KENGA_LM_M3B_PROTOCOL.md`. M3-C Prophet-память успешных решений не заявлена.

**Kenga Native Model — M1 PoC (отдельная ветка `lm-poc-m0-m1`, не смешана со Stage 5.6):** `examples/ml/kenga_lm_poc.kenga` — собственный Kenga-native токенизатор (byte/char+UNK) и разреженная hashed-context softmax LM (ёмкость **2 100 287** параметров: 65536 бакетов × 32 + выход; активных значений 23679 на 642 бакетах) на CPU-first **lite**, с проверкой checkpoint/restore и inference на **more-VM**. Корпус — собственные файлы репозитория (MIT, файловые train/val/closed-test сплиты, дедупликация SHA-256, M1 ASCII-нормализация для переносимости lite/more): `scripts/prepare_kenga_lm_corpus.py` → `docs/KENGA_LM_CORPUS_MANIFEST.json`. Фактический прогон: 2400 шагов (800 символов × 3 эпохи), train loss 3.6554 / ppl 38.68, val loss 4.3687 / ppl 78.94, closed-test loss 4.2488 / ppl 70.02 (ограниченные префиксы); checkpoint restore delta 2.4e-8; lite train ~3.5 c, lite infer ~0.1 c, more infer ~10.4 c. Честно: 2.1M — ёмкость разреженной таблицы, активных значений 23679; greedy-генерация коллапсирует в пробелы, sampled-текст пока не осмысленный код; BPE-мержи, сравнение 3 архитектур, native Prophet и полный Agent Runtime coder-loop — M2/M3. Запуск: `bash scripts/kenga-lm-poc.sh`; отчёт: `docs/KENGA_LM_POC_M1.md`, результаты: `docs/KENGA_LM_POC_M1_RESULTS.json`.

**Stage 4 → 4.1 — Living Intelligence:** исторический `examples/living_agent.kenga` и его результаты сохранены без изменений ([docs/LIVING_AGENT.md](docs/LIVING_AGENT.md), [docs/LIVING_AGENT_BENCH.json](docs/LIVING_AGENT_BENCH.json)). **Stage 4.1** (`examples/living_agent_v2.kenga`) исправляет методологию отдельным протоколом: `A_guard` (split=4) используется только для acceptance/rollback, закрытый `A_test` (split=3) — только в финальном отчёте, свежие seed 201–205, а parity и host-бенчмарк публикуют отдельно `raw_bytes`, `normalized_bytes` и canonical JSON bytes/SHA-256 (минимальная нормализация — только CRLF→LF). Живой агент по-прежнему исполняет один исходник без импортов в WASM, native lite и more-VM с одинаковым canonical JSON-отчётом. Результаты Stage 4.1: Living 75.4% B и 96.3% retention закрытого `A_test` против Replay 60.4%/84.2% и Online 67.1%/68.8% (5 seed × 4 группы, бюджет и остальная модель как в Stage 4); 7 из 11 попыток роста приняты, 4 отклонены с откатом. Быстрый smoke — `examples/living_agent_v2_smoke.kenga` (`bash scripts/living-v2-smoke.sh`, < 5 c на среду); полный прогон — `bash scripts/living-v2-research.sh`; host-замеры — `python scripts/living_bench.py --example examples/living_agent_v2.kenga --benchmark-name living_agent_v2_host --json-out docs/LIVING_AGENT_V2_BENCH.json`, описание — [docs/LIVING_AGENT_V2.md](docs/LIVING_AGENT_V2.md). Старые команды Stage 4 и Prophet-мост `examples/living_prophet_bridge.kenga` (lite/more) остаются доступны.

В репозитории: `bootstrap\bin\kenga-lite.exe emit-wasm examples\agent_runtime.kenga -o agent_runtime.hex` — **Stage 3 Kenga Agent Runtime** (память с версией формата, State Engine, Tool Runtime, локальный Neural Core `neural.score`, Host Capability Interface, лимиты и перезапуск по JSON-снимку; подробности — [docs/AGENT_RUNTIME.md](docs/AGENT_RUNTIME.md)); рядом `json_tree.kenga` — Stage 2 (вложенные typed/dyn-списки, struct ↔ JSON через функции конверсии, `json_eq` глубокое сравнение, `json_set_at`, обход дерева) и `agent_json.kenga` — вложенный JSON → изменения → JSON-снимок → отчёт; `wasm_data.kenga`, `wasm_map.kenga`, `wasm_report.kenga`, `wasm_nn.kenga` (MLP 2→4→1 XOR 4/4). Три контрольных примера — `agent_json`, `json_tree`, `agent_runtime` — единый исходник без изменений для **трёх сред** (WASM, `run --lite`, `run` more-VM) с побайтово одинаковым выводом (после CRLF); проверяется `bash scripts/wasm-smoke.sh` / `scripts\wasm-smoke.cmd` (16 примеров WASM↔lite + тройной паритет). Поддержаны `i64`, `f64`, `str`, однородные/вложенные/смешанные списки, Map runtime (`map_new/set/get/has`, `len`), JSON runtime (`json_parse`/`json_encode`/`json_field`/`json_at`/`json_has`/`json_len`/`json_i64`/`json_f64`/`json_str`/`json_eq`/`json_set_at` + `dyn_*`), bool/null, `to_str(f64)`, struct (в WASM — с объявлением/полями/присваиванием). Честная таблица различий WASM/lite/more-VM — в [docs/WASM.md](docs/WASM.md): полного паритета нет (WASM без файлов/сети/`enum`/`match`/legacy `json_get/json_set`; lite struct — только `i64`-поля; more-VM ограничен в `\uXXXX`/f64-edge; прямой `json_encode(struct)` не портативен — используйте явные функции конверсии). В release v3.15.0 (где ещё нет сабкоманды `emit-wasm`) работает `kenga run wasm.kenga file.kenga file.hex` с ассетами `wasm.kenga` + `wasm-run.mjs` из Releases. CI проверяет WASM-цель, тройной паритет и standalone-раскладку release-архива.

GitHub Linguist ещё не знает `.kenga` (порог: тысячи публичных файлов у разных авторов). TextMate-грамматика уже отдельно: [kenga-grammar](https://github.com/GermannM3/kenga-grammar). Черновик PR: `editors/linguist/`. Полоска «Kenga» на github.com появится после их релиза, не после нашего пуша.

---

## Что это

Язык. Компилятор `kenga/compiler/more.kenga` написан на Kenga. Байткод-VM. Emit в C (`lower_c`, `lower_kv`, `bc_src_c`) и **в WebAssembly** (`kenga/emit/wasm.kenga`, без C-компилятора и C-рантайма). Весь код — в `kenga/` и `bootstrap/`.

Rust из дерева удалён (3.15): сборка, CI, Release и тесты идут только на Kenga + C99-хост. Исходная Rust-реализация сохранена в ветке `rust-legacy` и в истории git (теги ≤ v3.14). C пока остаётся bootstrap-хостом (`kenga_lite.c`) и native-сборкой через gcc/cl, но это уже не единственный путь: WASM-цель полностью написана на Kenga и не проходит через C-кодогенератор.

В языке же: тензоры, tape-autograd, память `remember` / `foresee`, события. Это библиотека рантайма, не отдельный продукт.

---

## Язык

`fn` `let` `if`/`else if` `while` `for`/`step` `break`/`continue` · i64/f64/str/list/struct · `match`/`enum` · `+=` · `& | ^ ~ << >>` · `0x`/`0b` · `slice`/`index_of`/`starts_with`/`split` · `map_*`/`json_set` · import · events · HTTP/JSON · интерполяция `"a${x}b"` · деструктуризация `let (a, b) = e` · тернарник `c ? a : b` · `match` по строкам · int8-квантизация (`stdlib/quant.kenga`) · `append_file`.

Три исполнения одного диалекта: lite C VM, more-VM, bytecode→native (`scripts\bc-run.cmd`); плюс независимая WASM-цель. Дыры и таблица: [docs/DIALECT_GAP.md](docs/DIALECT_GAP.md), актуальная матрица WASM/lite/more-VM: [docs/WASM.md](docs/WASM.md#матрица-возможностей-трёх-сред-честно).

```bat
bootstrap\bin\kenga-lite.exe run examples\selfhost\bitops.kenga
bootstrap\bin\kenga-lite.exe run examples\selfhost\hex_lab.kenga
bootstrap\bin\kenga-lite.exe run examples\selfhost\struct_lite.kenga
bootstrap\bin\kenga-lite.exe run examples\selfhost\str_lab.kenga
bootstrap\bin\kenga-lite.exe run examples\selfhost\net_lite.kenga
```

Telegram-бот (токен в env): `examples/telegram_bot.kenga` — файл + Пророк 16-d, учит с чата. VPS: [docs/VPS.md](docs/VPS.md).

Пророки — модели с телом в файле, которые создаются на самом языке (память, генераторы Kenga-кода, энкодеры 42M на HF): [docs/PROPHETS.md](docs/PROPHETS.md).

C остаётся bootstrap-хостом (`kenga_lite.c` — каркас из ~90 строк includes) и сборкой native через gcc/cl. Независимая от C цель — `emit-wasm` (WebAssembly, без C-компилятора и C-рантайма; см. [docs/WASM.md](docs/WASM.md)).

---

## Установка

```bash
bootstrap\build.cmd          # Windows
bash bootstrap/build.sh      # Linux / macOS / Git Bash
```

Native exe из своего файла (нужен gcc или cl):

```bat
scripts\bc-run.cmd examples\hello.kenga
```

Пересобрать хост: `bootstrap\build.cmd`. Свои программы компилировать в нативный C/exe: `kenga emit-c` / `kenga build` (см. ниже). Chicken-egg работает для обоих компиляторов:
`bootstrap\rebuild-from-kenga.cmd` (lite) и `bootstrap\rebuild-more.cmd` (полный `more.kenga` → C99 → exe, проходит весь self-test `kenga-more ok`). Доказательство фикс-пойнта одной командой: `bash scripts/selfhost-proof.sh` (или `scripts\selfhost-proof.cmd`) — gen1, собранный из Kenga, компилирует `more.kenga` в побайтово тот же C (gen0.c == gen2.c).

CLI `kenga` из [Releases](https://github.com/GermannM3/kenga-lang/releases) — self-host сборка из C99-хоста (`bootstrap/kenga_lite.c`), без Rust. В архиве также `kenga-lite`. Rust-реализация — в ветке `rust-legacy`.

```
kenga run <file.kenga>        # исполнение
kenga eval '<src>'            # выражение
kenga emit-c <in> -o out.c    # Kenga -> C99
kenga emit-wasm <in> -o out.hex # Kenga -> WebAssembly hex (без C)
kenga build <in> -o app       # Kenga -> нативный бинарь
kenga chat [mind.km] [--script file]
kenga demo                    # examples/showcase.kenga
kenga version | help
```

`kenga-lite` — то же самое имя команд (в архивах Release лежат оба: `kenga` и `kenga-lite`).

---

## Дерево

```
kenga/            канон: compiler + emit
bootstrap/        C99 host
examples/         язык, selfhost, упражнения
editors/vscode/   грамматика (VSIX 3.13.0)
stdlib/           модули на Kenga (quant, nn, str, mind, ...)
```

Учить: [docs/LEARN.md](docs/LEARN.md) · упражнения: [docs/EXERCISES.md](docs/EXERCISES.md) · тур: [docs/TOUR.md](docs/TOUR.md) · карта вместо Rust: [docs/REPLACE_RUST.md](docs/REPLACE_RUST.md).

Книга языка: [book/](book/) — хроника, не научная монография.

## Лицензия

[MIT](LICENSE) © Kenga AI / [GermannM3](https://github.com/GermannM3)
