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

Замеры и честные победы/поражения (Iris, int8 qdot, packed-память, living drift) против Python/NumPy/PyTorch/C: [docs/BENCH.md](docs/BENCH.md). Справочник: [docs/LANGUAGE.md](docs/LANGUAGE.md) · спека: [docs/SPEC.md](docs/SPEC.md) · self-host: [docs/SELFHOST.md](docs/SELFHOST.md). Дорожная карта языка (отдельный трек, As-is/Target/Gate): [docs/KENGA_LANGUAGE_ROADMAP.md](docs/KENGA_LANGUAGE_ROADMAP.md). Gate L0 (parity 10 программ + CLI/файлы/HTTP): [docs/LANGUAGE_GATE_L0.md](docs/LANGUAGE_GATE_L0.md). Gate L1 (Core Semantics, 18 тестов × 4 среды): [docs/LANGUAGE_GATE_L1.md](docs/LANGUAGE_GATE_L1.md) · [docs/KENGA_CORE_SEMANTICS.md](docs/KENGA_CORE_SEMANTICS.md). Gate L2.0 (Module & Type Contract, 29 тестов × 4 среды): [docs/LANGUAGE_GATE_L2.md](docs/LANGUAGE_GATE_L2.md) · [docs/KENGA_L2_MODULE_TYPE_CONTRACT.md](docs/KENGA_L2_MODULE_TYPE_CONTRACT.md). Gate L2.1 (Runtime Stress, 32 теста × 4 среды): [docs/LANGUAGE_GATE_L2_1.md](docs/LANGUAGE_GATE_L2_1.md) · [docs/KENGA_L2_1_RUNTIME_STRESS.md](docs/KENGA_L2_1_RUNTIME_STRESS.md). Gate L2.2 (Real Programs, 4 приложения × 22 сценария): [docs/LANGUAGE_GATE_L2_2.md](docs/LANGUAGE_GATE_L2_2.md) · [docs/KENGA_L2_2_REAL_PROGRAMS.md](docs/KENGA_L2_2_REAL_PROGRAMS.md). Gate OOP-A (Struct Methods, 31 тест × 4 среды): [docs/LANGUAGE_GATE_OOP_A.md](docs/LANGUAGE_GATE_OOP_A.md) · [docs/KENGA_OOP_A_CONTRACT.md](docs/KENGA_OOP_A_CONTRACT.md).

## WASM без C-компилятора

`kenga/emit/wasm.kenga` — независимый backend, **написанный на Kenga**: он компилирует `.kenga` в стандартный WebAssembly (hex) без C-кодогенерации, C-компилятора и C-рантайма. Запуск — Node/браузер через `scripts/wasm-run.mjs` (~50 строк JS-host):

```bash
kenga emit-wasm examples/hello.kenga -o hello.hex
node scripts/wasm-run.mjs hello.hex
# hello from kenga
# 42
```

**Stage 5 — Kenga General Agent (Transfer → Continual → Self-Improvement → Hardware):** `examples/general_agent.kenga` — один исходник без импортов для WASM, lite и more-VM с общим fixed-point MLP `4→H→1` (Q=1024), версионированным JSON-снимком (веса/momentum/replay/Prophet/checksum) и переносимым Prophet-совместимым слоем (эпизоды, факты, surprise-gate, importance, консолидация, retrieval, serialize/restore; совместимость по ролям, не бит-идентичность нативному Prophet). **5.1 Transfer:** 2D geometry (`geom_v`, новая комбинация `geom_combo`), 1D tabular, logic XOR/AND/composite, бинарный Iris; zero-shot / fine-tune / partial-freeze / cross-domain / from-scratch; честный итог — fine-tune в среднем 908‰ против from-scratch 925‰, есть negative/neutral transfer (Iris −117‰ gap), fine-tuning не называется переносом без выигрыша. **5.2 Continual A→B→C→A':** 5 контролей `naive_online`/`replay`/`fixed_architecture`/`living`/`living_prophet`, retention по всем прошлым фазам, save/restore после каждой фазы с проверкой эквивалентности continuous-run (15/15 пар); fixed H=8 выиграл среднее (820‰) у living (766‰), living_prophet (787‰), replay (779‰) и naive (637‰) — отрицательный результат роста не скрыт. **5.3 Self-Improvement:** детерминированная политика без meta-selector `V(a)=G_new−λR_loss−μC_compute−νC_memory` с retention-guard и ablations `no_cost`/`no_retention_guard`/`always_fine_tune`/`always_grow`/`full_policy`; full_policy дешевле всех (93 шага против 224) и без отрицательных gain/retention-drop, но уступает always_grow по retention (791‰ против 846‰). **5.4 Hardware:** CPU reference — i7-7700K (WASM 243 ms / 458 MiB peak RSS, lite 357 ms / 39 MiB, more 123.7 s / 160 MiB; emit отдельно 2.03 s; probes тренировки/инференса), существующий OpenCL GEMM путь проверен отдельно на GTX 1660 SUPER (max_abs_err=0, GPU vs CPU), новый CUDA backend не добавлялся, old Acer Aspire V3-771 — manual pending (без SSH), i7-7700K не выдаётся за старое железо. Компактный CI smoke — `examples/general_agent_smoke.kenga` (`bash scripts/general-smoke.sh`, lite 0.013 c, more 0.703 c, WASM emit 0.312 c + run 0.082 c, < 5 c/среда); полный research — `bash scripts/general-research.sh`; нативный Prophet-мост — `examples/general_prophet_bridge.kenga` (lite/more, отдельно от parity); `examples/general_agent.kenga` + `examples/living_agent.kenga` + `examples/living_agent_v2.kenga` и их smoke-версии дают одинаковый canonical JSON в трёх средах (raw отличается только CRLF/LF); бенчмарк — `python scripts/general_bench.py` и [docs/GENERAL_AGENT_BENCH.json](docs/GENERAL_AGENT_BENCH.json), hardware — [docs/GENERAL_AGENT_HARDWARE.json](docs/GENERAL_AGENT_HARDWARE.json), описание — [docs/GENERAL_AGENT.md](docs/GENERAL_AGENT.md). Эмиттер WASM получил chunked-буферы (быстрый emit) и memory 8192 pages = 512 MiB под bump-аллокатор полного Stage 5.

**Stage 5.9 — Memory Economics (равные бюджеты state 600/1200/2400 B, equal params, retrieval cap 0/1/2/4):** отдельный `examples/general_agent_v6.kenga` (v1–v5 не менялись), протокол `docs/MEMORY_ECONOMICS_PROTOCOL.md`. Новые задачи 28–37: 4 experience (28–31), 3 independent new (32–34), 3 modified-surface transfer (35–37); 240 шагов; H4 25 params (200 B) vs H8 49 params (392 B). Компактный Prophet-совместимый JSON: raw episodes (`r=1`), compressed prototypes/facts (`r=2`, 8 квантованных центроидов /128), compact executable skill-rule (`r=3`, 4 линейных правила). Seeds: pilot 801–803 только split5, extended 801–820 closed split3 (10 шардов, 187.6 c), fresh 804–820 отдельно. Extended 20 seed: H4 noM transfer 839.15 / independent 774.60; H8 noM 862.20 / 789.25; proto 194.1 B (total 394.1 B) 810.05 / 768.40; skill 101.8 B (total 301.8 B) 785.00 / 737.30; raw b600 376.6 B (13.1 из 32 эпизодов, trunc 18.9) 795.50 / 776.80; raw b1200/b2400 796.5 B 776.70 / 731.05; conflicting proto 805.95 / 697.45; cap0 839.15 / 774.60, cap1/2/4 идентичны proto (8 прототипов помещаются в cap1). Сжатие в 4.1× (proto) и 7.8× (skill) работает инженерно и proto не хуже raw, но **gate 5.9 на extended НЕ выполнен**: ни один equal-budget протокол не даёт useful ≥ no-memory по transfer/independent new одновременно с cost; на fresh 804–820 equal-params proto даёт формальный плюс 774.12 vs 769.18 по independent new, но на полных 20 seed 768.40 vs 774.60 — не устойчиво; ни один seed не скрыт. При этом old retention proto 675.8 > noM 664.15, а cap0 выше cap1/2/4 по transfer (839.15 vs 810.05) — извлечение помогает retention, а не transfer. Snapshot restore_ok=1 во всех 220 прогонах; Prophet portable validation ok. Parity: default raw/normalized/canonical 12546/12546/12513 (SHA `f62c0c8c316ec3725b375f32e45861a773ce751557071acbf78587eb50da8037`), extended raw 270934/270956/270956 normalized 270934 canonical 257157 (SHA `7abd54fb3159459f2e87ed332241471f58a9b3ca0c2f87929c36e1d7ac703594`); baseline 512 MiB не менялся. Host WASM/lite/more 96.2/68.9/8645.4 ms, peak RSS 99.3/10.4/38.8 MiB, emit 1148.5 ms. Smoke `examples/general_agent_v6_smoke.kenga` (`bash scripts/general-v6-smoke.sh/.cmd`), pilot/research `scripts/general-v6-*.sh/.cmd`, bench/parity `docs/GENERAL_AGENT_V6_BENCH.json`, hardware `docs/GENERAL_AGENT_V6_HARDWARE.json`, отчёт `docs/GENERAL_AGENT_V6.md`. Вывод: память при текущей policy не оправдана; ветка масштабирования памяти закрыта до смены retrieval/представления.
**Stage 5.8 - Experience Transfer (Prophet-compatible memory, transfer/held-out, cost, cold restart):** отдельный `examples/general_agent_v5.kenga` (исторические v1-v4 и Stage 4/4.1/5/5.5/5.6/5.7 не менялись), протокол `docs/EXPERIENCE_TRANSFER_PROTOCOL.md`. Новые задачи 18-27: 4 experience-фазы (18-21), 3 независимые new-acquisition (22-24), 3 modified-surface transfer (25-27); 24 шага/фаза, 4 фазы + 6 target = 240 шагов у всех условий; episodic-память через переносимый Prophet-совместимый JSON-слой (episodes/facts/surprise/importance/consolidation/recall/serialize-restore), memory cap 8192 B, фиксированные H4 (25 params) и H8 (49 params), рост запрещён. Условия: `h4_no_memory`, `h4_useful`, `h4_irrelevant`, `h4_conflicting`, `h8_no_memory`; fresh seeds 701-703 pilot только validation split5, extended 701-720 closed split3 (10 шардов по 2 seed, 107.8 c), fresh subset 704-720 отдельно, ни один seed не скрыт. Extended 20 seed: transfer primary h4_useful 860.2‰ vs h8_no_memory 874.8‰ (fresh 860.1 vs 884.6), independent new 770.4 vs 826.75; conflicting 751.7‰ сильно хуже useful 860.2‰ (retrieval различает конфликт), irrelevant 849.6‰; old retention useful 765.4‰ vs h4_noM 750.4‰ / h8 751.8‰. Стоимость: total logical footprint h4_useful 3331.6 B (params 200 + memory 3131.6) vs h8_no_memory 600.0 B (params 392 + memory 208), checkpoint 3368.7 vs 602.2 B, lookups/target step 1.15 vs 0. **Жёсткий gate 5.8 НЕ выполнен:** primary на extended/fresh ниже H8, cost по байтам/checkpoint дороже; pilot 701-703 split5 дал 805.0 vs 791.3, но не воспроизвёлся. Prophet portable validation ok; cold restart отдельными lite/more процессами через JSON-снимок: cold_lite==continuous_lite, cold_more==continuous_more, cold_lite==cold_more (все true; transfer 875, independent 833, old 755, lookups 280). Parity: default seed701 raw/normalized/canonical=5292/5292/5259 (SHA `b2069c40742f040b24fe7b2a9667b5ddc8d8235bdc01fd2fee780229da132532`), extended raw 104087/104109/104109 normalized 104087 canonical 90195 SHA `39d042e15b5bd57fc9ff4bf2d658f3e8ab8c157300bcd840aeb657f565c1ce8d`; baseline 512 MiB/chunked emitter не менялись. Host: WASM/lite/more default 87.7/38.3/5226.9 ms, peak RSS 57.4/7.4/32.6 MiB, emit 926.8 ms; bump 16524835 B. Smoke `examples/general_agent_v5_smoke.kenga` (`bash scripts/general-v5-smoke.sh/.cmd`), pilot/research/cold-restart `scripts/general-v5-*.sh/.cmd`, bench `docs/GENERAL_AGENT_V5_BENCH.json`, cold `docs/GENERAL_AGENT_V5_COLD_RESTART.json`, hardware отдельно `docs/GENERAL_AGENT_V5_HARDWARE.json`, отчёт `docs/GENERAL_AGENT_V5.md`. Native Prophet bridge проверяется отдельно; старый Acer Aspire V3-771 — manual_run_required; текущий i7-7700K/GTX 1660 SUPER не old-hardware валидация; без CUDA/Neural Core GPU-заявлений.
**Stage 5.7 — Memory-Driven Learning (фактор 2×2 Storage × Retrieval и фиксированные H=2/H=4 против H=8):** отдельный `examples/general_agent_v4.kenga` (исторические v1–v3 и Stage 4/4.1/5/5.5/5.6 не изменены), протокол `docs/MEMORY_DRIVEN_LEARNING_PROTOCOL.md`. Новые задачи (13 `geom_peak_center`, 14 `geom_rise_line`, 15 `logic_implies`, 16 `logic_xor3`, 17 `tabular_band`), episodic-only память, равный бюджет 120 шагов, memory cap 8192 B, рост архитектуры запрещён. Фактор 2×2: `store_all/store_selected` × `nearest/utility` (utility по validation-приросту фазы-источника) + `no_memory`; 20 seed 601–620 closed split3 (pilot 601–603 только split5): фактор 2×2: store_selected_utility 586.2‰ лучше store_all_nearest 557.5‰ на +28.75‰, но no_memory 598.8‰ остаётся выше; главные эффекты: хранение +13.8‰, извлечение +15.0‰, interaction +25.0‰; Capacity: H2+M 586.2‰, H4+M 620.0‰, H8 noM 602.5‰, H8+M 600.0‰ (H4+M обошла H8 noM на +17.5‰ final seen, но уступила по new skill; H2+M не догнала). Host: WASM/lite/more default seed601 80.1/33.7/4142.5 ms, peak RSS 66.5/7.1/29.6 MiB, emit 762.2 ms; bump default 26269574 B (~25.05 MiB) при baseline 512 MiB; extended sharded 2 seed/процесс за 91.7 c; default raw/normalized/canonical=9847/9847/9814 (SHA `97c0a5bb1fb524be…`), extended combined raw 208425/208447/208447 normalized 208425 canonical 194176. Smoke `examples/general_agent_v4_smoke.kenga` (`bash scripts/general-v4-smoke.sh/.cmd`, <5 c/среда, memory probes + four-field parity + separate native bridge), pilot `scripts/general-v4-pilot.sh/.cmd`, extended `scripts/general-v4-research.sh/.cmd`, bench/parity `docs/GENERAL_AGENT_V4_BENCH.json`, hardware отдельно `docs/GENERAL_AGENT_V4_HARDWARE.json`, описание `docs/GENERAL_AGENT_V4.md`. Честно: наивная память по-прежнему ниже no_memory; отбор+utility улучшают вклад, H4+M частично обходит H8 noM, H2+M — нет.

**Stage 5.6 — Experience Intelligence (Memory Value → Experience Selection → Capacity Efficiency):** отдельный `examples/general_agent_v3.kenga` (исторические Stage 4/4.1/5/5.5 не изменены), протокол зафиксирован до кода в `docs/EXPERIENCE_INTELLIGENCE_PROTOCOL.md`. 5 фаз A=geom_v→B=logic_xor→C=tabular_1d→D=geom_v_shift→E=logic_ctx_or, равный бюджет 24 шага/фаза (120), memory cap 8192 B. Memory Value (8 условий: no_memory, irrelevant, episodic/facts/replay/procedural раздельно, all, oracle; 20 seed 501–520 closed split3): Memory Value: episodic 65.0‰ и replay 61.2‰ к final seen, facts 3.8‰, procedural -1.2‰, all_memory -11.2‰, oracle -18.8‰, irrelevant -45.0‰; Selection: ни одна политика не превзошла keep_everything; Capacity: H2+M 641.2‰, H4+M 670.0‰, H8 noM 677.5‰, H8+M 708.8‰ — маленькая модель с опытом не догнала H8 без памяти. Все 20 seed и 3 pilot validation-only (501–503 split5): within memory budget/restore ok; pilot closed split3 не читался. Host: WASM/lite/more default seed501 125.4/64.6/9937.1 ms, peak RSS 186.9/11.9/43.5 MiB, emit 942.0 ms; bump allocated default 152473944 B (~145.4 MiB) при неизменном baseline 512 MiB; extended sharded 2 seed/процесс за 263.5 c; default raw/normalized/canonical=17102/17102/17069 (SHA `12e83c74213b7edc…`), extended combined raw 374341/374363/374363 normalized 374341 canonical 359251. Smoke `examples/general_agent_v3_smoke.kenga` (`bash scripts/general-v3-smoke.sh/.cmd`, <5 c/среда, memory select/forget/equal-budget probes + четырёхпольный parity + отдельный native Prophet bridge), pilot `scripts/general-v3-pilot.sh/.cmd`, extended `scripts/general-v3-research.sh/.cmd`, bench/parity `python scripts/general_v3_bench.py` → `docs/GENERAL_AGENT_V3_BENCH.json`, hardware отдельно `scripts/general-v3-hardware.sh/.cmd` → `docs/GENERAL_AGENT_V3_HARDWARE.json` (existing OpenCL GEMM probe без CUDA/Neural Core GPU-заявлений; старый Acer Aspire V3-771 manual pending), описание `docs/GENERAL_AGENT_V3.md`; протокол Native Model M0/M1 — `docs/KENGA_LANGUAGE_MODEL_M0_M1_PROTOCOL.md` (PoC отдельной веткой/worktree, не смешан со Stage 5.6). Честный итог: память/селекция пока не заменяют ёмкость и требуют дальнейшего исследования.

**Stage 5.5 — Kenga General Agent V2 (валидация и оптимизация):** `examples/general_agent_v2.kenga` — отдельный артефакт (исторический Stage 5 не изменён) с расширенным Transfer (11 задач: 6 Stage-5-совместимых + связанные geometry/logic + combo), детектором переноса на validation-сигналах (замороженные пороги, probe-бюджет и его стоимость в отчёте, закрытый test split3, честные precision/recall/F1/FP/FN и сравнение с always-from-scratch), отдельным 3-классовым Iris softmax-MLP, 5 согласованными continual-вариантами (H=2/4/6/8/adaptive, равный лимит шагов, save/restore после каждой фазы), pilot-only сеткой 36 коэффициентов Self-Improvement на validation и двумя замороженными стратегиями (max quality и min cost при quality ≥ 90% лучшего), без обрезки отрицательных actual gain/retention delta. Результаты (20 seed 401–420): Transfer (20 seed): fine-tune 929,1‰ vs from-scratch 951,6‰; детектор на закрытом test: TP/FP/TN/FN=2/6/185/27, precision 0.250, recall 0.069, F1 0.108; strategy 952,0‰ vs always-fs 951,6‰; отдельный 3-классовый Iris test 966,0‰; continual adaptive 749,8‰, fixed H=8 764,8‰ (5 согласованных вариантов, save/restore эквивалентен continuous); self quality/cost retention 782,9‰/784,1‰, new skill 712,5‰/706,2‰; WASM/lite/more default source: 295.5/650.2/142475.1 ms, peak RSS 489.2/59.1/231.1 MiB; bump-allocator default процесса 468395403 B (~446.7 MiB) при неизменном baseline 512 MiB (chunked emitter; оптимизация не заявлялась); parity четырёх полей (raw/normalized/canonical/SHA-256): default source wasm 140058/140058/140025 (SHA `7a8168563312f063…`), extended combined raw 1216783/1216805/1216805, normalized 1216783, canonical 1198268. `examples/general_agent_v2_smoke.kenga` — компактный CI smoke (`bash scripts/general-v2-smoke.sh/.cmd`, < 5 c/среда, четырёхпольный parity + отдельный native Prophet bridge); pilot — `scripts/general-v2-pilot.sh/.cmd`, extended — `scripts/general-v2-research.sh/.cmd`, host-бенчмарк и memory breakdown — `python scripts/general_v2_bench.py` → `docs/GENERAL_AGENT_V2_BENCH.json`, отдельная hardware-валидация (existing OpenCL GEMM probe, без CUDA и без GPU-заявлений для Neural Core; старый Acer Aspire V3-771 остаётся manual pending) — `scripts/general-v2-hardware.sh/.cmd` → `docs/GENERAL_AGENT_V2_HARDWARE.json`, описание — [docs/GENERAL_AGENT_V2.md](docs/GENERAL_AGENT_V2.md). Проектный документ языковой модели без кода — [docs/KENGA_LANGUAGE_MODEL.md](docs/KENGA_LANGUAGE_MODEL.md).

**Stage 5.5 — Kenga General Agent V2 (валидация и оптимизация):** `examples/general_agent_v2.kenga` — отдельный артефакт (исторический Stage 5 не изменён) с расширенным Transfer (11 задач: 6 Stage-5-совместимых + связанные geometry/logic + combo), детектором переноса на validation-сигналах (замороженные пороги, probe-бюджет и его стоимость в отчёте, закрытый test split3, честные precision/recall/F1/FP/FN и сравнение с always-from-scratch), отдельным 3-классовым Iris softmax-MLP, 5 согласованными continual-вариантами (H=2/4/6/8/adaptive, равный лимит шагов, save/restore после каждой фазы), pilot-only сеткой 36 коэффициентов Self-Improvement на validation и двумя замороженными стратегиями (max quality и min cost при quality ≥ 90% лучшего), без обрезки отрицательных actual gain/retention delta. Результаты (20 seed 401–420): Transfer (20 seed): fine-tune 929,1‰ vs from-scratch 951,6‰; детектор на закрытом test: TP/FP/TN/FN=2/6/185/27, precision 0.250, recall 0.069, F1 0.108; strategy 952,0‰ vs always-fs 951,6‰; отдельный 3-классовый Iris test 966,0‰; continual adaptive 749,8‰, fixed H=8 764,8‰ (5 согласованных вариантов, save/restore эквивалентен continuous); self quality/cost retention 782,9‰/784,1‰, new skill 712,5‰/706,2‰; WASM/lite/more default source: 295.5/650.2/142475.1 ms, peak RSS 489.2/59.1/231.1 MiB; bump-allocator default процесса 468395403 B (~446.7 MiB) при неизменном baseline 512 MiB (chunked emitter; оптимизация не заявлялась); parity четырёх полей (raw/normalized/canonical/SHA-256): default source wasm 140058/140058/140025 (SHA `7a8168563312f063…`), extended combined raw 1216783/1216805/1216805, normalized 1216783, canonical 1198268. `examples/general_agent_v2_smoke.kenga` — компактный CI smoke (`bash scripts/general-v2-smoke.sh/.cmd`, < 5 c/среда, четырёхпольный parity + отдельный native Prophet bridge); pilot — `scripts/general-v2-pilot.sh/.cmd`, extended — `scripts/general-v2-research.sh/.cmd`, host-бенчмарк и memory breakdown — `python scripts/general_v2_bench.py` → `docs/GENERAL_AGENT_V2_BENCH.json`, отдельная hardware-валидация (existing OpenCL GEMM probe, без CUDA и без GPU-заявлений для Neural Core; старый Acer Aspire V3-771 остаётся manual pending) — `scripts/general-v2-hardware.sh/.cmd` → `docs/GENERAL_AGENT_V2_HARDWARE.json`, описание — [docs/GENERAL_AGENT_V2.md](docs/GENERAL_AGENT_V2.md). Проектный документ языковой модели без кода — [docs/KENGA_LANGUAGE_MODEL.md](docs/KENGA_LANGUAGE_MODEL.md).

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
