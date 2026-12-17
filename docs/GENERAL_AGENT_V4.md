# Stage 5.7 — Memory-Driven Learning: фактор 2×2 и фиксированные H=2/H=4 против H=8

`examples/general_agent_v4.kenga` — отдельный артефакт Stage 5.7 без импортов и
внешних зависимостей, один исходник для **WASM**, native **lite** и **more-VM**.
Исторические Stage 4/4.1/5/5.5/5.6 (`general_agent*.kenga` v1–v3, `living_agent*.kenga`,
их docs/JSON) не изменялись. Протокол: `docs/MEMORY_DRIVEN_LEARNING_PROTOCOL.md`.

- Компактный CI smoke: `examples/general_agent_v4_smoke.kenga`
  (`scripts/general-v4-smoke.sh/.cmd`, <5 c/среда, memory probes, четыре поля parity,
  native Prophet bridge отдельно).
- Pilot validation-only: `scripts/general-v4-pilot.sh/.cmd` (seeds 601–603, split5).
- Extended: `scripts/general-v4-research.sh/.cmd` (pilot + 601–620, split3, shards).
- Host benchmark/parity: `python scripts/general_v4_bench.py` → `docs/GENERAL_AGENT_V4_BENCH.json`.
- Hardware отдельно: `scripts/general-v4-hardware.sh/.cmd` → `docs/GENERAL_AGENT_V4_HARDWARE.json`.

## 1. Протокол

Новые задачи, не встречавшиеся в v3: **A**=`geom_peak_center` (id13),
**B**=`logic_implies` (15), **C**=`tabular_band` (17), **D**=`geom_rise_line` (14),
**E**=`logic_xor3` (16). Train/val/closed-test = 8/8/8; равный бюджет 24 шага/фаза
(120 на прогон); memory cap **8192 B**, k=8; **рост архитектуры запрещён**; память —
только **episodic** (без разбавления facts/procedural/replay).

**Фактор 2×2 (Storage × Retrieval):** `store_all_nearest`, `store_all_utility`,
`store_selected_nearest`, `store_selected_utility`, плюс контроль `no_memory`.
`store_all` хранит все train-эпизоды; `store_selected` — по 2 лучших на класс по
score `wrong*10000+surprise` (до обучения). `nearest` — top-k по L1 к среднему
train текущей фазы; `utility` — score `-L1 + phase_val_gain`, где `phase_val_gain`
— validation-прирост фазы-источника (split2 до/после её обучения, без closed test).

**Capacity:** фиксированные `H=2` (13 params) и `H=4` (25) с `store_selected_utility`
против `H=8` (49) без памяти; `H=8 + memory` — reference. Равные 120 шагов и memory cap.

## 2. Extended результаты (20 seed 601–620, closed split3)

### 2.1 Фактор 2×2 (H=2, episodic memory)

| Ячейка | final seen‰ | old retention‰ | new skill‰ | Δ final vs no_memory | memory B | items | retrieval P/R‰ | storage P/R‰ |
|---|---:|---:|---:|---:|---:|---:|---|---|
| `no_memory` | 598.8 | 599.6 | 596.5 | — | 134.8 | 0.0 | 0.0/0.0 | 0.0/0.0 |
| `store_all_nearest` | 557.5 | 564.4 | 546.8 | -41.2 | 1003.2 | 40.0 | 73.0/146.7 | 400.0/1000.0 |
| `store_all_utility` | 563.8 | 585.2 | 531.1 | -35.0 | 1002.5 | 40.0 | 80.9/162.3 | 400.0/1000.0 |
| `store_selected_nearest` | 562.5 | 572.8 | 546.8 | -36.2 | 570.4 | 20.0 | 142.0/500.0 | 400.0/500.0 |
| `store_selected_utility` | 586.2 | 581.1 | 593.7 | -12.5 | 570.1 | 20.0 | 142.0/500.0 | 400.0/500.0 |

**Главные эффекты фактора (среднее по уровням):**
- хранение (`selected − all`): final seen 13.8‰, old 2.1‰, new skill 31.3‰;
- извлечение (`utility − nearest`): final seen 15.0‰, old 14.6‰, new skill 15.6‰;
- interaction (`selected_utility − остальные`): final seen 25.0‰, old 7.0‰, new skill 52.1‰.

Честная интерпретация: оба фактора и их сочетание **положительны относительно наивной памяти**:
`store_selected_utility` (586.25‰) лучше `store_all_nearest` (557.5‰) на +28.75‰ final
seen и +46.9‰ new skill, memory bytes меньше. Но **ни одна ячейка памяти не превзошла
no_memory (598.75‰)** на новых задачах и seed — положительный эффект episodic из v3
не воспроизвёлся на новых задачах как превосходство над отсутствием памяти;
организация памяти сокращает вред/улучшает вклад, но не делает опыт безусловно полезным.

### 2.2 Capacity Efficiency (фиксированные модели, рост запрещён)

| Ячейка | params | final seen‰ | old retention‰ | new skill‰ | Δ final vs h8_no_memory | memory B | snapshot B |
|---|---:|---:|---:|---:|---:|---:|---:|
| `h2_with_memory` | 13.0 | 586.2 | 581.1 | 593.7 | -16.2 | 570.1 | 699.1 |
| `h4_with_memory` | 25.0 | 620.0 | 614.4 | 627.9 | 17.5 | 569.4 | 782.9 |
| `h8_no_memory` | 49.0 | 602.5 | 576.6 | 640.4 | — | 135.3 | 511.8 |
| `h8_with_memory` | 49.0 | 600.0 | 576.9 | 634.1 | -2.5 | 568.8 | 950.1 |

Результат неоднозначный и публикуется как есть:
- `H=4 + организованная память` (**620.0‰**) **превзошла** `H=8 без памяти` (**602.5‰**)
  на 17.5‰ final seen, главным образом за счёт
  old retention (37.7‰); по new skill H=8
  без памяти всё ещё выше (640.35‰ против 627.85‰ у H=4+M).
- `H=2 + память` (**586.25‰**) не догнала H=8 без памяти (-16.2‰ final seen).
- `H=8 + память` (**600.0‰**) не дала выигрыша над H=8 без памяти (-2.5‰).
То есть при фиксированной архитектуре и равных шагах/памяти средняя модель H=4 с
отобранным опытом может обойти большую без опыта по итоговому удержанию, но маленькая
H=2 — пока нет; это не доказывает общую замену ёмкости памятью.

### 2.3 Свежий subset 604–620

Все 20 seed 601–620 — основной результат; subset 604–620 (без pilot-overlap)
приведён как проверка устойчивости, ни один seed не исключён:
- Factorial final seen: `no_memory` 595.6; `store_all_nearest` 558.8; `store_all_utility` 560.3; `store_selected_nearest` 558.8; `store_selected_utility` 588.2;
- Capacity final seen: `h2_with_memory` 588.2 (params 13.0); `h4_with_memory` 589.7 (params 25.0); `h8_no_memory` 585.3 (params 49.0); `h8_with_memory` 583.8 (params 49.0).

### 2.4 Pilot validation-only 601–603 (split5, closed split3 не читается)

Pilot: `pilot_validation_split5`, eval_split=5, seeds=[601, 602, 603].
| Factorial | final seen‰ | old‰ | new‰ |
|---|---:|---:|---:|
| `no_memory` | 616.7 | 569.0 | 687.3 |
| `store_all_nearest` | 533.3 | 486.0 | 604.0 |
| `store_all_utility` | 533.3 | 486.0 | 604.0 |
| `store_selected_nearest` | 550.0 | 500.0 | 625.0 |
| `store_selected_utility` | 550.0 | 500.0 | 625.0 |

Pilot использовался только для проверки стабильности на validation; closed split3 не читался.

## 3. Parity (четыре независимых поля на среду)

### 3.1 Default source (`examples/general_agent_v4.kenga`, seed 601, split3)

| Среда | raw_bytes | normalized_bytes | canonical_json_bytes | canonical_sha256 | wall_ms | peak RSS MiB |
|---|---:|---:|---:|---|---:|---:|
| wasm | 9847 | 9847 | 9814 | `97c0a5bb1fb524be0456d8b641c5ed6ba6aebd38bf1a46cc458b293deae66d9d` | 80.1 | 66.5 |
| lite | 9849 | 9847 | 9814 | `97c0a5bb1fb524be0456d8b641c5ed6ba6aebd38bf1a46cc458b293deae66d9d` | 33.7 | 7.1 |
| more | 9849 | 9847 | 9814 | `97c0a5bb1fb524be0456d8b641c5ed6ba6aebd38bf1a46cc458b293deae66d9d` | 4142.5 | 29.6 |

Checks: `{"canonical_json_lengths_equal": true, "canonical_sha256_equal": true, "canonical_json_content_equal": true, "normalized_content_equal": true, "raw_bytes_preserved_in_report": true}`; ok=True. Emit: 762.2 ms.

### 3.2 Extended (pilot + 10 shards по 2 seed)

Runner wall: 91.7 c; parity ok=True, processes=11; checks=`{"canonical_json_lengths_equal": true, "canonical_sha256_equal": true, "canonical_json_content_equal": true, "normalized_content_equal": true, "per_process_parity_equal": true, "raw_bytes_preserved_in_report": true}`.

| Среда | raw_bytes (сумма) | normalized_bytes | canonical_json_bytes (merged) | canonical_sha256 (merged) |
|---|---:|---:|---:|---|
| wasm | 208425 | 208425 | 194176 | `407c74666adfee1f50a5a813f3d32d308bb144ceeddd1fee97b2a4982cdb2f34` |
| lite | 208447 | 208425 | 194176 | `407c74666adfee1f50a5a813f3d32d308bb144ceeddd1fee97b2a4982cdb2f34` |
| more | 208447 | 208425 | 194176 | `407c74666adfee1f50a5a813f3d32d308bb144ceeddd1fee97b2a4982cdb2f34` |

Sharding по 2 seed; per-shard parity все true; полные per-shard данные — в `GENERAL_AGENT_V4_BENCH.json`.

### 3.3 Smoke

| Среда | raw_bytes | normalized_bytes | canonical_json_bytes | canonical_sha256 |
|---|---:|---:|---:|---|
| wasm | 651 | 651 | 612 | `4bf0fd5538f1b4de37694f47f2c1e748a1e1d9ae054ab0fa672ea09f671d719b` |
| lite | 653 | 651 | 612 | `4bf0fd5538f1b4de37694f47f2c1e748a1e1d9ae054ab0fa672ea09f671d719b` |
| more | 653 | 651 | 612 | `4bf0fd5538f1b4de37694f47f2c1e748a1e1d9ae054ab0fa672ea09f671d719b` |

Checks canonical length/SHA-256/content/normalized content/raw preserved = true; ok=true.

## 4. Память и host-бенчмарк

Baseline сохранён: chunked emitter, 512 MiB WASM linear memory, без оптимизаций.

| Среда | wall_ms | peak RSS MiB | emit_ms |
|---|---:|---:|---:|
| wasm | 80.1 | 66.5 | 762.2 |
| lite | 33.7 | 7.1 | — |
| more | 4142.5 | 29.6 | — |

WASM breakdown default seed 601 (9 условий: factorial+capacity):

- linear memory reserved: **536870912 B (512 MiB)**;
- bump allocator heap: 65536 → 26335110 B; bump allocated **26269574 B (~25.05 MiB)**;
- logical memory max: 998 B (cap 8192 B); snapshot max: 1119 B;
- retained temporary/allocator overhead: 26268576 B;
- Node RSS до/после: 36151296 → 65794048 B.

## 5. Hardware validation (отдельно от parity)

- CPU reference v4 smoke: status=ok, wall_ms=9.915.
- Existing OpenCL GEMM probe: status=ok; lines=['OPENCL_GEMM size=64 reps=20 used_gpu=1 cpu_ms=3.056 gpu_ms=134.561 max_abs_err=0', 'OPENCL_GEMM size=128 reps=5 used_gpu=1 cpu_ms=7.963 gpu_ms=2.921 max_abs_err=0', 'OPENCL_PROBE ok'];
  только отдельный GEMM-путь (`rt_matmul_cl.kenga`), не агентский MLP и не Neural Core на GPU; CUDA не добавлялся.
- nvidia-smi snapshot: ['NVIDIA GeForce GTX 1660 SUPER, 610.88, 6144 MiB, 24.01 W, 25, 3 %'] (мгновенные счётчики, не интеграл энергии).
- Old Acer Aspire V3-771: status=`manual_run_required`, ssh_access=False, validation_claimed=False;
  i7-7700K/GTX 1660 SUPER — текущая машина, не old-hardware валидация.

## 6. Выводы и ограничения

- **Фактор 2×2:** отбор хранения (+13.75‰ final seen, +31.3‰ new skill) и utility-извлечение
  (+15.0‰ final seen) положительны относительно наивной памяти; их сочетание лучше всех
  ячеек памяти. Но **no_memory остаётся выше** на новых задачах: польза episodic из v3
  не воспроизвелась как превосходство над отсутствием памяти.
- **Capacity:** `H=4 + организованная память` (620.0‰) обошла `H=8 без памяти` (602.5‰)
  по final seen/retention, но уступает по new skill; `H=2 + память` не догнала H=8;
  `H=8 + память` выигрыша не дала. Это частичный, а не универсальный результат.
- Закрытый test не используется для обучения/utility/selection; pilot 601–603 — только split5.
- 20 seed, малые синтетические задачи и фиксированный бюджет: описательная статистика,
  не статистическая значимость и не общее доказательство замены ёмкости опытом.
- Sharding 2 seed/процесс и неизменный baseline 512 MiB сохранены; extended прошёл за
  91.7 c (<=25–30 мин), поэтому выбраны seeds 601–620.
- Old Acer manual pending; Neural Core GPU не заявляется; Stage 5.7 отделён от Native Model.
