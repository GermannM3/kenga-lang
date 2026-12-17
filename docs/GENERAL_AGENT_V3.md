# Stage 5.6 — Experience Intelligence: Memory Value, Selection, Capacity Efficiency

`examples/general_agent_v3.kenga` — отдельный артефакт Stage 5.6 без импортов и
внешних зависимостей, один исходник для **WASM**, native **lite** и **more-VM**.
Исторические Stage 4/4.1/5/5.5 (`examples/general_agent*.kenga`, `docs/GENERAL_AGENT*`,
`examples/living_agent*.kenga`) не изменялись. Протокол зафиксирован до кода:
`docs/EXPERIENCE_INTELLIGENCE_PROTOCOL.md`.

- Компактный CI smoke: `examples/general_agent_v3_smoke.kenga`
  (`scripts/general-v3-smoke.sh/.cmd`, <5 c/среда, memory select/forget/equal-budget probes,
  четыре поля parity, native Prophet bridge отдельно).
- Pilot validation-only: `scripts/general-v3-pilot.sh/.cmd` (seeds 501–503, split5).
- Extended: `scripts/general-v3-research.sh/.cmd` (pilot + seeds 501–520, split3, shards).
- Host benchmark/parity summary: `python scripts/general_v3_bench.py` →
  `docs/GENERAL_AGENT_V3_BENCH.json`.
- Отдельная hardware-валидация: `scripts/general-v3-hardware.sh/.cmd` →
  `docs/GENERAL_AGENT_V3_HARDWARE.json`.
- Native Model protocol отдельно: `docs/KENGA_LANGUAGE_MODEL_M0_M1_PROTOCOL.md`
  (реализация PoC — отдельная ветка/worktree, не смешана со Stage 5.6).

## 1. Протокол

Фазы: **A**=`geom_v`, **B**=`logic_xor`, **C**=`tabular_1d`, **D**=`geom_v_shift`,
**E**=`logic_ctx_or`; split train/val/closed-test = 8/8/8; бюджет **24 шага/фаза**
(120 шагов на прогон), memory cap **8192 B**, max_episodes 40, replay cap 16, k=8.
В условиях с памятью каждое третье обновление берётся из извлечённой памяти;
closed test split3 используется только для финальных метрик, pilot — только split5.

**Memory Value (8 условий):** `no_memory`, `irrelevant_memory` (самые далёкие),
`episodic_memory`, `facts_memory`, `replay_memory`, `procedural_memory`, `all_memory`,
`oracle_memory` (same-domain фильтр, верхняя оценка).

**Experience Selection (5 политик):** `keep_everything`, `similarity_topk`,
`value_gated` (wrong или surprise≥512), `value_gated_merge_forget` (+слияние facts,
забывание episodic старше 4 фаз, FIFO replay), `oracle_selection`.

**Capacity Efficiency (4 ячейки):** `h2_with_memory` (H=2, policy 11),
`h4_with_memory` (H=4), `h8_no_memory` (H=8, пустая память), `h8_with_memory` (H=8).
Равные шаги (120) и memory cap (8192 B); params и snapshot/memory публикуются раздельно.

## 2. Extended результаты (20 seeds 501–520, closed split3)

### 2.1 Memory Value

| Условие | final seen‰ | old retention‰ | new skill‰ | Δ final vs no_memory | Δ old | Δ new | memory B | snapshot B | retrieval P/R‰ | storage P/R‰ |
|---|---:|---:|---:|---:|---:|---:|---:|---:|---|---|
| `no_memory` | 657.5 | 599.5 | 743.5 | — | — | — | 185.0 | 316.1 | 0.0/0.0 | 0.0/0.0 |
| `irrelevant_memory` | 612.5 | 581.0 | 659.1 | -45.0 | -18.6 | -84.3 | 1776.8 | 1909.8 | 242.1/322.6 | 400.0/1000.0 |
| `episodic_memory` | 722.5 | 672.7 | 796.6 | 65.0 | 73.2 | 53.1 | 1021.8 | 1151.7 | 88.6/177.9 | 400.0/1000.0 |
| `facts_memory` | 661.2 | 603.9 | 746.8 | 3.8 | 4.3 | 3.2 | 375.2 | 505.6 | 200.0/1000.0 | 0.0/0.0 |
| `replay_memory` | 718.8 | 662.1 | 803.0 | 61.2 | 62.5 | 59.5 | 541.5 | 673.6 | 0.0/0.0 | 0.0/0.0 |
| `procedural_memory` | 656.2 | 612.2 | 721.6 | -1.2 | 12.7 | -21.9 | 393.4 | 526.4 | 200.0/1000.0 | 0.0/0.0 |
| `all_memory` | 646.2 | 599.8 | 715.5 | -11.2 | 0.2 | -28.1 | 1776.8 | 1909.0 | 62.1/83.0 | 400.0/1000.0 |
| `oracle_memory` | 638.8 | 597.5 | 699.8 | -18.8 | -2.0 | -43.7 | 1776.8 | 1910.0 | 1000.0/666.0 | 400.0/1000.0 |

Все 20 seeds, все условия: `within_memory_budget=true`, `restore_ok=true`, steps=120.
Честная картина: **episodic_memory** и **replay_memory** дают положительный вклад
(65.0‰ и 61.2‰ к final seen),
**facts_memory** около нуля (3.8‰), **procedural_memory** -1.2‰; **all_memory** -11.2‰ и **oracle_memory** -18.8‰ хуже no_memory
(смешивание типов и same-domain фильтр не гарантируют пользу).
**irrelevant_memory** наносит вред: -45.0‰ final seen
(new skill -84.3‰), что подтверждает:
нерелевантный опыт хуже отсутствия опыта. Retrieval precision/recall считаются против
same-domain oracle-метки (не против общей полезности), поэтому у replay они 0 при
положительном вкладе — это ограничение метрики, а не скрытая победа.

### 2.2 Experience Selection

| Политика | final seen‰ | old‰ | new‰ | Δ final vs keep_everything | memory B | retrieval P/R‰ | storage P/R‰ | consolidations | merged samples | forgotten items |
|---|---:|---:|---:|---:|---:|---|---|---:|---:|---:|
| `keep_everything` | 666.2 | 628.9 | 721.8 | — | 1776.8 | 70.0/93.4 | 400.0/1000.0 | 10.0 | 40.0 | 24.0 |
| `similarity_topk` | 660.0 | 610.1 | 734.2 | -6.2 | 1378.2 | 59.0/118.5 | 400.0/1000.0 | 0.0 | 0.0 | 24.0 |
| `value_gated` | 642.5 | 595.5 | 712.3 | -23.8 | 1655.6 | 85.5/97.7 | 443.9/978.0 | 9.8 | 35.5 | 19.5 |
| `value_gated_merge_forget` | 641.2 | 610.3 | 687.4 | -25.0 | 1515.7 | 79.3/98.5 | 437.1/978.0 | 9.8 | 36.1 | 28.1 |
| `oracle_selection` | 643.8 | 624.7 | 671.8 | -22.5 | 1776.8 | 1000.0/666.0 | 400.0/1000.0 | 10.0 | 40.0 | 24.0 |

Честно: ни одна из политик не превзошла `keep_everything` по final seen;
`similarity_topk` -6.2‰, `value_gated` -23.8‰, `value_gated_merge_forget` -25.0‰, `oracle_selection` -22.5‰.
Value-gated немного повышает storage precision, но downstream падает;
value_gated_merge_forget уменьшает память и забывает ~28 items, но не даёт выигрыша.
Selection по-прежнему не умеет надёжно отличать полезный опыт от бесполезного.

### 2.3 Capacity Efficiency

| Ячейка | params | final seen‰ | old retention‰ | new skill‰ | Δ final vs h8_no_memory | memory B | snapshot B |
|---|---:|---:|---:|---:|---:|---:|---:|
| `h2_with_memory` | 13.0 | 641.2 | 610.3 | 687.4 | -36.2 | 1515.7 | 1645.6 |
| `h4_with_memory` | 25.0 | 670.0 | 606.0 | 765.4 | -7.5 | 1471.3 | 1686.0 |
| `h8_no_memory` | 49.0 | 677.5 | 612.1 | 774.8 | — | 185.0 | 562.2 |
| `h8_with_memory` | 49.0 | 708.8 | 626.8 | 831.0 | 31.2 | 1431.3 | 1809.8 |

Главный отрицательный результат Stage 5.6: при равных шагах и memory cap
маленькая H=2+память (641.2‰) **не догоняет**
H=8 без памяти (677.5‰; разрыв -36.2‰).
H=4+память (670.0‰) близка к H=8 без памяти (разрыв -7.5‰), но не превосходит её;
H=8+память лучший (708.8‰, 31.2‰ к H=8 без памяти).
То есть в этом протоколе память помогает при достаточной ёмкости, но **не заменяет**
архитектурную ёмкость для маленькой модели. Все 4 ячейки: within budget/restore ok.

### 2.4 Свежий subset 504–520 (без pilot-overlap)

Основной результат — все 20 seeds 501–520; ниже subset 504–520 исключительно как
проверка устойчивости (ни один seed не выброшен):
- Memory Value final seen: no_memory 648.5, episodic 727.9, replay 710.3, facts 650.0, all 655.9, irrelevant 605.9;
- Selection final seen: `keep_everything` 658.8; `similarity_topk` 651.5; `value_gated` 650.0; `value_gated_merge_forget` 633.8; `oracle_selection` 629.4;
- Capacity final seen: `h2_with_memory` 633.8 (params 13.0); `h4_with_memory` 663.2 (params 25.0); `h8_no_memory` 673.5 (params 49.0); `h8_with_memory` 711.8 (params 49.0).

### 2.5 Pilot validation-only 501–503 (split5, closed split3 не читается)

Pilot: `pilot_validation_split5`, eval_split=5, seeds=[501, 502, 503].
| Memory Value | final seen‰ | old‰ | new‰ |
|---|---:|---:|---:|
| `no_memory` | 708.3 | 624.3 | 833.0 |
| `irrelevant_memory` | 650.0 | 555.3 | 791.7 |
| `episodic_memory` | 691.7 | 610.7 | 812.3 |
| `facts_memory` | 750.0 | 666.0 | 875.0 |
| `replay_memory` | 775.0 | 694.0 | 895.7 |
| `procedural_memory` | 641.7 | 583.0 | 729.0 |
| `all_memory` | 616.7 | 513.7 | 770.7 |
| `oracle_memory` | 675.0 | 569.0 | 833.0 |

Pilot использовался только для проверки стабильности контролей/memory cap на validation;
closed split3 не читался и коэффициенты под него не подбирались.

## 3. Parity (четыре независимых поля на среду)

### 3.1 Default source (`examples/general_agent_v3.kenga`, seed 501, split3)

| Среда | raw_bytes | normalized_bytes | canonical_json_bytes | canonical_sha256 | wall_ms | peak RSS MiB |
|---|---:|---:|---:|---|---:|---:|
| wasm | 17102 | 17102 | 17069 | `12e83c74213b7edc2f74610ad8975e1cacd3c4e39eeb0634a58d9377fa268df6` | 125.4 | 186.9 |
| lite | 17104 | 17102 | 17069 | `12e83c74213b7edc2f74610ad8975e1cacd3c4e39eeb0634a58d9377fa268df6` | 64.6 | 11.9 |
| more | 17104 | 17102 | 17069 | `12e83c74213b7edc2f74610ad8975e1cacd3c4e39eeb0634a58d9377fa268df6` | 9937.1 | 43.5 |

Checks: `{"canonical_json_lengths_equal": true, "canonical_sha256_equal": true, "canonical_json_content_equal": true, "normalized_content_equal": true, "raw_bytes_preserved_in_report": true}`; ok=True. Emit: 942.0 ms.

### 3.2 Extended (pilot + 10 shards по 2 seed)

Runner wall: 263.5 c; parity ok=True, processes=11; checks=`{"canonical_json_lengths_equal": true, "canonical_sha256_equal": true, "canonical_json_content_equal": true, "normalized_content_equal": true, "per_process_parity_equal": true, "raw_bytes_preserved_in_report": true}`.

| Среда | raw_bytes (сумма) | normalized_bytes | canonical_json_bytes (merged) | canonical_sha256 (merged) |
|---|---:|---:|---:|---|
| wasm | 374341 | 374341 | 359251 | `181824aa37334cb33b3baaeaac3713a4f322e0ecb2c3650542f8f55c8099afc9` |
| lite | 374363 | 374341 | 359251 | `181824aa37334cb33b3baaeaac3713a4f322e0ecb2c3650542f8f55c8099afc9` |
| more | 374363 | 374341 | 359251 | `181824aa37334cb33b3baaeaac3713a4f322e0ecb2c3650542f8f55c8099afc9` |

Sharding: 10 shards по 2 seed; менялись только config-литералы; per-shard parity все true;
полные per-shard данные — в `docs/GENERAL_AGENT_V3_BENCH.json`.

### 3.3 Smoke

| Среда | raw_bytes | normalized_bytes | canonical_json_bytes | canonical_sha256 |
|---|---:|---:|---:|---|
| wasm | 651 | 651 | 612 | `b96da6b2a43d51ac328e702f5171812a7b0e23459f751d625191d07546325039` |
| lite | 653 | 651 | 612 | `b96da6b2a43d51ac328e702f5171812a7b0e23459f751d625191d07546325039` |
| more | 653 | 651 | 612 | `b96da6b2a43d51ac328e702f5171812a7b0e23459f751d625191d07546325039` |

Checks: canonical_json_lengths_equal/canonical_sha256_equal/canonical_json_content_equal/
normalized_content_equal/raw_bytes_preserved_in_report = true; ok=true.

## 4. Память и host-бенчмарк

Baseline сохранён: chunked emitter, 512 MiB WASM linear memory, без оптимизаций.

| Среда | wall_ms | peak RSS MiB | emit_ms |
|---|---:|---:|---:|
| wasm | 125.4 | 186.9 | 942.0 |
| lite | 64.6 | 11.9 | — |
| more | 9937.1 | 43.5 | — |

WASM breakdown default seed 501 (pilot+17 условий, все 3 эксперимента):

- linear memory reserved: **536870912 B (512 MiB)**;
- bump allocator heap: 65536 → 152539480 B; bump allocated **152473944 B (~145.4 MiB)**;
- logical memory max: 1773 B (cap 8192 B); snapshot max: 1929 B;
- retained temporary/allocator overhead: 152472171 B;
- Node RSS до/после: 36233216 → 192163840 B.

## 5. Hardware validation (отдельно от parity)

- CPU reference v3 smoke: status=ok, wall_ms=10.181.
- Existing OpenCL GEMM probe: status=ok; lines=['OPENCL_GEMM size=64 reps=20 used_gpu=1 cpu_ms=3.045 gpu_ms=142.163 max_abs_err=0', 'OPENCL_GEMM size=128 reps=5 used_gpu=1 cpu_ms=7.979 gpu_ms=2.940 max_abs_err=0', 'OPENCL_PROBE ok'];
  это только отдельный GEMM-путь (`rt_matmul_cl.kenga`), **не** агентский MLP и не Neural Core на GPU;
  новый CUDA backend не добавлялся.
- nvidia-smi snapshot: ['NVIDIA GeForce GTX 1660 SUPER, 610.88, 6144 MiB, 37.19 W, 26, 13 %'] (мгновенные счётчики, не интеграл энергии).
- Old Acer Aspire V3-771: status=`manual_run_required`, ssh_access=False, validation_claimed=False;
  текущие i7-7700K/GTX 1660 SUPER результаты **никогда** не выдаются за проверку старого ноутбука.

## 6. Выводы и ограничения

- **Опыт не равен знаниям:** episodic/replay дают реальный положительный вклад (+65/+61‰),
  но «вся память сразу» и oracle-filter хуже no_memory; нерелевантная память вредна (−45‰).
- **Experience Selection не решила задачу выбора:** ни одна политика не превзошла keep_everything;
  value-gated повышает precision хранения, но снижает downstream-качество; oracle-selection
  также проиграла — same-domain фильтр не равен полезности.
- **Capacity Efficiency — отрицательный результат для маленькой модели:** H=2+память не догнала
  H=8 без памяти; H=4+память близка, но не превзошла; H=8+память лучший. Память пока не
  компенсирует архитектурную ёмкость в этом протоколе.
- **Память и parity:** baseline 512 MiB сохранён; default bump 152.5 MB; extended 20 seeds
  прошёл за 263.5 c (<=25–30 мин), поэтому выбраны 501–520;
  four-field parity true на default, extended и smoke.
- Правила: closed test не читается в pilot/training/selection; negative результаты и
  ограничения метрик опубликованы; old Acer manual pending; Neural Core GPU не заявляется.
- Native Model PoC в отдельной ветке/worktree, протокол M0/M1 —
  `docs/KENGA_LANGUAGE_MODEL_M0_M1_PROTOCOL.md`; результаты Stage 5.6 и LM не смешиваются.
