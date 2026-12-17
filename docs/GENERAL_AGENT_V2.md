# Stage 5.5 — Kenga General Agent V2: валидация и оптимизация

`examples/general_agent_v2.kenga` — отдельный артефакт Stage 5.5 без импортов и
внешних моделей/API, один и тот же исходник для **WASM**, native **lite** и
**more-VM**. Исторические Stage 4/4.1/5 артефакты (`examples/general_agent.kenga`,
`docs/GENERAL_AGENT*.md/json`, `examples/living_agent*.kenga`) не изменялись.

- Компактный CI smoke Stage 5.5: `examples/general_agent_v2_smoke.kenga`
  (`scripts/general-v2-smoke.sh/.cmd`, < 5 c на среду, проверяет detector,
  signed value formula, softmax-3 probe, serialize/restore equivalence и
  четырёхпольный parity; native Prophet-мост проверяется отдельно).
- Pilot-сетка коэффициентов + validation детектора (401–403, только validation split5):
  `scripts/general-v2-pilot.sh/.cmd` (`python scripts/general_v2_runner.py --mode pilot`).
- Extended research (20 seed 401–420, pilot + sharded final, WASM/lite/more):
  `scripts/general-v2-research.sh/.cmd`.
- Host-бенчмарк, memory breakdown и изолированные Pareto-замеры:
  `scripts/general_v2_bench.py` → `docs/GENERAL_AGENT_V2_BENCH.json`.
- Отдельная hardware-валидация (не входит в parity):
  `scripts/general-v2-hardware.sh/.cmd` (`scripts/general_v2_hardware.py`) →
  `docs/GENERAL_AGENT_V2_HARDWARE.json`.
- Дизайн-документ языковой модели (без кода, отдельно от Stage 5.5):
  `docs/KENGA_LANGUAGE_MODEL.md`.

## 1. Протокол Stage 5.5

### 1.1 Transfer: совместимость + связанные задачи + детектор

Сохранены 6 Stage-5-совместимых целей (`geom_combo`, `tabular_1d`, `logic_xor`,
`logic_and`, `logic_composite`, `iris_binary`) и добавлены связанные задачи:
`geom_v_shift` (id 8), `geom_v_down` (id 9), `logic_or` (id 10),
`logic_nand` (id 11), `logic_ctx_or` (id 12). Итого 11 целей на seed;
source-навыки — `geom_v` (task 1) и `logic_and` (task 4).

Детектор переноса использует **только validation-сигналы** (закрытый test split3
никогда не читается для решения): `feature_similarity_permille`, начальная
validation accuracy источника, loss до/после короткого probe и `probe_val_gain_permille`.
Probe-бюджет фиксирован: 1 эпоха = 16 шагов на задачу; стоимость probe публикуется
отдельно (`probe_steps_total/mean`) и не скрывается. Порог детектора заморожен
по pilot validation (401–403, split5): `gain >= 83`, `source_val >= 916`,
`similarity >= 633` (правило выбиралось только по validation: TP=1, FP=0, TN=30,
FN=2 на 33 validation-парах). Закрытый test split3 оценивается после заморозки
на 20 seed; публикуются TP/FP/TN/FN, precision, recall, F1, FPR, FNR, стоимость
probe и сравнение стратегии с always-from-scratch, always-fine-tune и oracle.

### 1.2 Отдельный 3-классовый Iris softmax-MLP

Полный Fisher Iris (150 строк, 3 класса) — **отдельный** эксперимент, не смешанный
с бинарным Iris и не входящий в detector metrics: 3-выходовая softmax-аппроксимация
Q=1024, 90/30/30 стратифицированный split, seeds 401–403.

### 1.3 Continual: 5 согласованных вариантов

Ровно 5 вариантов: `fixed_small_h2` (H=2), `fixed_medium_h4` (H=4),
`fixed_medium_large_h6` (H=6), `fixed_large_h8` (H=8), `adaptive_h2_to_h8`
(H=2→8, попытки роста H+2 с откатом). Одинаковые seed/данные, replay-ёмкость
20*ntrain, memory budget 8192 байт, лимит шагов: 32 шага на фазу × 4 фазы = 128
шагов для всех; adaptive делит те же 32 шага на pre/candidate/remaining и считает
пробные шаги кандидата внутри бюджета. Для каждого варианта выполняется
save/restore после каждой фазы (segmented) и сравнение с continuous: публикуются
`equivalent_to_continuous` и `restored_every_phase`.

### 1.4 Self-Improvement: pilot-сетка и две стратегии

V(a) = G_new − λ·R_loss − μ·C_compute − ν·C_memory, где компоненты
нормированы: G=pred_gain_permille/1000, R=pred_retention_loss_permille/1000,
C_compute=steps/step_budget, C_memory=snapshot_bytes/memory_budget. В отчёте
коэффициенты и V масштабированы ×1000; отрицательные фактические gain и
retention delta **не обрезаются** и публикуются со знаком.

Pilot-сетка 36 комбинаций: λ∈{0,0.25,0.5,1} (scaled 0,250,500,1000),
μ,ν∈{0,0.01,0.05} (scaled 0,10,50) на validation seeds 401–403, split5,
ntrain/nval/ntest=8/8/8, epochs=1, step_budget=16, memory_budget=4096, max_episodes=8.
Закрытый test split3 в pilot не используется. Заморожены две стратегии:
- **quality**: max mean_quality = (retention+new_skill)/2 (tie: retention, lower cost, order);
- **cost**: min cost = steps/(4*step_budget) + snapshot/memory_budget среди
  комбинаций с quality ≥ floor(0.90 * best_quality).
После заморозки коэффициентов оцениваются 4 политики на свежих closed split3:
`quality_strategy`, `cost_strategy`, `always_fine_tune` (forced), `always_grow` (forced).

## 2. Результаты extended research (20 seed 401–420, closed split3)

Pilot (401–403, validation-only, 36 комбинаций): quality выбрал (λ,μ,ν)=(250,0,0), mean_quality=791‰, retention=812‰, cost=1260;
cost выбрал (λ,μ,ν)=(250,50,50), quality=739‰, cost=1087 при пороге 711‰; замороженные константы совпали: quality_match=1, cost_match=1.

### 2.1 Transfer

Задач: 11 на seed × 20 seed = 220 task-instance.

| Задача | Семейство | zero-shot | fine-tune | partial-freeze | cross-domain | from-scratch | FT gap | CD gap | verdicts P/N/Neg | source skill после FT |
|---|---|---:|---:|---:|---:|---:|---:|---:|---|---:|
| `geom_combo` | stage5_compat | 765.0 | 940.0 | 850.0 | 932.5 | 935.0 | 5.0 | -2.5 | 4/11/5 | 772.5 |
| `geom_v_down` | geometry_related | 830.0 | 870.0 | 887.5 | 862.5 | 862.5 | 7.5 | 0.0 | 8/6/6 | 820.0 |
| `geom_v_shift` | geometry_related | 732.5 | 872.5 | 785.0 | 847.5 | 857.5 | 15.0 | -10.0 | 7/8/5 | 755.0 |
| `iris_binary` | stage5_compat | 620.0 | 892.5 | 680.0 | 920.0 | 992.5 | -100.0 | -72.5 | 0/2/18 | 547.5 |
| `logic_and` | stage5_compat | 995.0 | 995.0 | 995.0 | 1000.0 | 1000.0 | -5.0 | 0.0 | 0/19/1 | 995.0 |
| `logic_composite` | stage5_compat | 485.0 | 900.0 | 692.5 | 900.0 | 940.0 | -40.0 | -40.0 | 1/12/7 | 590.0 |
| `logic_ctx_or` | logic_related | 652.5 | 987.5 | 797.5 | 977.5 | 977.5 | 10.0 | 0.0 | 3/16/1 | 755.0 |
| `logic_nand` | logic_related | 2.5 | 980.0 | 1000.0 | 1000.0 | 980.0 | 0.0 | 20.0 | 5/13/2 | 2.5 |
| `logic_or` | logic_related | 670.0 | 997.5 | 917.5 | 987.5 | 1000.0 | -2.5 | -12.5 | 0/19/1 | 690.0 |
| `logic_xor` | stage5_compat | 260.0 | 815.0 | 765.0 | 945.0 | 950.0 | -135.0 | -5.0 | 1/7/12 | 357.5 |
| `tabular_1d` | stage5_compat | 775.0 | 970.0 | 970.0 | 975.0 | 972.5 | -2.5 | 2.5 | 0/19/1 | 832.5 |

Средние по всем task-instance: zero-shot **617.0**,
fine-tune **929.1**, partial-freeze **849.1**,
cross-domain **940.7**, from-scratch **951.6**;
fine_tune_gap_mean = -22.5‰,
cross_domain_gap_mean = -10.9‰.

Детектор (замороженные пороги на validation; оценка на закрытом split3):
- confusion closed test: TP=2, FP=6, TN=185, FN=27;
- precision=0.2500, recall=0.0690, F1=0.1081, FPR=0.0314, FNR=0.9310;
- validation confusion on eval task instances (val split2): {'tp': 2, 'fp': 6, 'tn': 174, 'fn': 38, 'definition': 'predicted_transfer vs validation_true_transfer (val split2) on evaluated task instances'};
- pilot validation rule check (split5, 33 pairs, closed split3 never read): TP=1, FP=0, TN=30, FN=2, precision=1.0000, recall=0.3333, F1=0.5000;
- probe compute: 16.0 шагов/задача (total 3520);
- mean accuracy: detector strategy **952.0‰**, always-from-scratch **951.6‰**, always-fine-tune **929.1‰**, oracle **964.1‰**, zero-shot **617.0‰**;
- strategy vs always-from-scratch: 0.5‰, vs always-fine-tune: 23.0‰.

По семействам (mean detector strategy / always-from-scratch):
- `stage5_compat`: n=120, fine-tune=918.8‰, from-scratch=965.0‰, strategy=964.6‰, always-fs=965.0‰, true positives closed=6, predicted positives=5.
- `geometry_related`: n=40, fine-tune=871.2‰, from-scratch=860.0‰, strategy=863.8‰, always-fs=860.0‰, true positives closed=15, predicted positives=3.
- `logic_related`: n=60, fine-tune=988.3‰, from-scratch=985.8‰, strategy=985.8‰, always-fs=985.8‰, true positives closed=8, predicted positives=0.

### 2.2 Отдельный 3-классовый Iris

Seeds [401, 402, 403], отдельный эксперимент (не смешан с binary Iris): mean train 977.0‰, val 1000.0‰, test 966.0‰ (mean correct 29.0/30), params 35.0; per-seed: seed 401 test 29/30 (966‰); seed 402 test 29/30 (966‰); seed 403 test 29/30 (966‰).

### 2.3 Continual (5 согласованных вариантов)

Бюджеты: `{'phase_step_budget': 32, 'memory_budget_bytes': 8192, 'same_data_seed': True, 'same_replay': True, 'adaptive_trial_steps_in_budget': True}`.

| Вариант | A | B | C | A' | final test mean‰ | hidden final | params | steps | max snapshot B | accepted/attempts | within memory | continuous-equivalent | restored every phase |
|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|---|---:|---|---|
| `fixed_small_h2` | 17.4 | 9.7 | 13.2 | 17.5 | 721.0 | 2.0 | 13.0 | 128.0 | 1465.5 | 0/0 | да | да | да |
| `fixed_medium_h4` | 17.6 | 10.7 | 14.4 | 17.9 | 757.1 | 4.0 | 25.0 | 128.0 | 1547.3 | 0/0 | да | да | да |
| `fixed_medium_large_h6` | 17.9 | 10.8 | 14.4 | 18.0 | 762.9 | 6.0 | 37.0 | 128.0 | 1630.0 | 0/0 | да | да | да |
| `fixed_large_h8` | 18.1 | 11.0 | 14.2 | 18.0 | 764.8 | 8.0 | 49.0 | 128.0 | 1707.3 | 0/0 | да | да | да |
| `adaptive_h2_to_h8` | 17.4 | 10.0 | 15.3 | 17.2 | 749.8 | 4.4 | 27.4 | 128.0 | 2135.4 | 24/80 | да | да | да |

Pareto-метрики continual включают retention, steps, params, snapshot bytes, а также
измеренные на host (lite, 3 повтора, медиана wall, максимум peak RSS) значения.
Для wall-clock/RSS каждый вариант запускался изолированно на seed 401 через
config-фильтр (тот же алгоритм); средние extended-метрики — в таблице выше:

| Вариант | final test‰ | final phase retention‰ | steps | params | max snapshot B | peak RSS MiB | wall ms |
|---|---:|---:|---:|---:|---:|---:|---:|
| `fixed_small_h2` | 562 | 562 | 128 | 13 | 1456 | 5.71 | 22.6 |
| `fixed_medium_h4` | 762 | 762 | 128 | 25 | 1548 | 5.71 | 24.2 |
| `fixed_medium_large_h6` | 687 | 687 | 128 | 37 | 1626 | 5.72 | 25.7 |
| `fixed_large_h8` | 687 | 687 | 128 | 49 | 1717 | 5.64 | 24.1 |
| `adaptive_h2_to_h8` | 775 | 775 | 128 | 13 | 2032 | 5.71 | 21.9 |

### 2.4 Self-Improvement (после заморозки коэффициентов)

Pilot-сетка (36 комбинаций, только validation split5); полные строки также в JSON:

| λ_q | μ_q | ν_q | mean quality‰ | mean retention‰ | mean new skill‰ | mean steps | mean max snapshot B | cost_scaled | within memory |
|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| 0 | 0 | 0 | 692 | 718 | 666 | 50 | 1815 | 1224 | 1 |
| 0 | 0 | 10 | 692 | 718 | 666 | 50 | 1815 | 1224 | 1 |
| 0 | 0 | 50 | 692 | 718 | 666 | 50 | 1815 | 1224 | 1 |
| 0 | 10 | 0 | 692 | 718 | 666 | 50 | 1815 | 1224 | 1 |
| 0 | 10 | 10 | 692 | 718 | 666 | 50 | 1815 | 1224 | 1 |
| 0 | 10 | 50 | 692 | 718 | 666 | 50 | 1815 | 1224 | 1 |
| 0 | 50 | 0 | 692 | 718 | 666 | 50 | 1815 | 1224 | 1 |
| 0 | 50 | 10 | 692 | 718 | 666 | 50 | 1815 | 1224 | 1 |
| 0 | 50 | 50 | 692 | 718 | 666 | 50 | 1815 | 1224 | 1 |
| 250 | 0 | 0 | 791 | 812 | 770 | 50 | 1966 | 1260 | 1 |
| 250 | 0 | 10 | 791 | 812 | 770 | 50 | 1966 | 1260 | 1 |
| 250 | 0 | 50 | 791 | 812 | 770 | 50 | 1966 | 1260 | 1 |
| 250 | 10 | 0 | 791 | 812 | 770 | 50 | 1966 | 1260 | 1 |
| 250 | 10 | 10 | 791 | 812 | 770 | 50 | 1966 | 1260 | 1 |
| 250 | 10 | 50 | 791 | 812 | 770 | 50 | 1966 | 1260 | 1 |
| 250 | 50 | 0 | 713 | 739 | 687 | 42 | 1872 | 1113 | 1 |
| 250 | 50 | 10 | 713 | 739 | 687 | 42 | 1872 | 1113 | 1 |
| 250 | 50 | 50 | 739 | 770 | 708 | 40 | 1893 | 1087 | 1 |
| 500 | 0 | 0 | 791 | 812 | 770 | 50 | 1966 | 1260 | 1 |
| 500 | 0 | 10 | 791 | 812 | 770 | 50 | 1966 | 1260 | 1 |
| 500 | 0 | 50 | 791 | 812 | 770 | 50 | 1966 | 1260 | 1 |
| 500 | 10 | 0 | 791 | 812 | 770 | 50 | 1966 | 1260 | 1 |
| 500 | 10 | 10 | 791 | 812 | 770 | 50 | 1966 | 1260 | 1 |
| 500 | 10 | 50 | 791 | 812 | 770 | 50 | 1966 | 1260 | 1 |
| 500 | 50 | 0 | 713 | 739 | 687 | 42 | 1872 | 1113 | 1 |
| 500 | 50 | 10 | 713 | 739 | 687 | 42 | 1872 | 1113 | 1 |
| 500 | 50 | 50 | 739 | 770 | 708 | 40 | 1893 | 1087 | 1 |
| 1000 | 0 | 0 | 791 | 812 | 770 | 50 | 1966 | 1260 | 1 |
| 1000 | 0 | 10 | 791 | 812 | 770 | 50 | 1966 | 1260 | 1 |
| 1000 | 0 | 50 | 791 | 812 | 770 | 50 | 1966 | 1260 | 1 |
| 1000 | 10 | 0 | 791 | 812 | 770 | 50 | 1966 | 1260 | 1 |
| 1000 | 10 | 10 | 791 | 812 | 770 | 50 | 1966 | 1260 | 1 |
| 1000 | 10 | 50 | 791 | 812 | 770 | 50 | 1966 | 1260 | 1 |
| 1000 | 50 | 0 | 713 | 739 | 687 | 42 | 1872 | 1113 | 1 |
| 1000 | 50 | 10 | 713 | 739 | 687 | 42 | 1872 | 1113 | 1 |
| 1000 | 50 | 50 | 739 | 770 | 708 | 40 | 1893 | 1087 | 1 |

Final closed-test политики (seed 401–420):

| Политика | coeffs (λ,μ,ν) | final retention‰ | final new skill‰ | test total correct (mean) | steps | params | max snapshot B | accepted/rollback/refused | neg actual gain / neg ret delta | mean actual gain‰ | mean actual ret delta‰ |
|---|---|---:|---:|---:|---:|---:|---:|---|---:|---:|---:|
| `quality_strategy` | 250,0,0 | 782.9 | 712.5 | 62.6 | 100.8 | 27.4 | 4114.4 | 46/27/7 | 3/0 | 77.1 | 34.5 |
| `cost_strategy` | 250,50,50 | 784.1 | 706.2 | 62.8 | 91.2 | 28.6 | 4418.6 | 48/19/13 | 5/0 | 80.2 | 40.8 |
| `always_fine_tune` | 0,0,0 | 765.4 | 697.5 | 61.2 | 112.0 | 13.0 | 4414.6 | 53/27/0 | 8/0 | 79.2 | 46.5 |
| `always_grow` | 0,0,0 | 794.0 | 717.5 | 63.5 | 104.0 | 41.8 | 4241.9 | 48/27/5 | 5/0 | 101.0 | 24.4 |

Изолированные host-замеры политик (seed 401, lite, 3 повтора) для Pareto
с peak RSS/wall; extended-средние по 20 seed — в таблице выше:

| Политика | retention‰ | new skill‰ | steps | params | max snapshot B | peak RSS MiB | wall ms |
|---|---:|---:|---:|---:|---:|---:|---:|
| `quality_strategy` | 812 | 750 | 112 | 13 | 2695 | 5.60 | 21.9 |
| `cost_strategy` | 875 | 825 | 48 | 25 | 4027 | 5.55 | 21.7 |
| `always_fine_tune` | 837 | 900 | 112 | 13 | 4094 | 5.59 | 20.8 |
| `always_grow` | 737 | 725 | 112 | 37 | 3937 | 5.55 | 20.1 |

### 2.5 Свежий subset 404–420 (без pilot-overlap seed 401–403)

Основной результат — все 20 seed 401–420 (ни один seed не выброшен).
Дополнительно ниже приведён subset 404–420, который не участвовал в pilot-сетке:
- transfer methods mean‰: fine-tune 935.6, partial-freeze 855.6, cross-domain 943.0, from-scratch 951.3;
- detector closed test: TP=1, FP=6, TN=154, FN=26, precision=0.1429, recall=0.0370, F1=0.0588, strategy=951.6‰, always-from-scratch=951.3‰;
- continual final mean‰: `fixed_small_h2` 725.5; `fixed_medium_h4` 759.2; `fixed_medium_large_h6` 770.4; `fixed_large_h8` 772.6; `adaptive_h2_to_h8` 752.6;
- self policies retention/new skill‰: `quality_strategy` 788.0/725.0; `cost_strategy` 781.4/704.4; `always_fine_tune` 760.8/683.8; `always_grow` 794.5/711.8.

## 3. Parity: четыре независимых поля на среду

Для каждой среды публикуются `raw_bytes`, `normalized_bytes` (только CRLF→LF),
`canonical_json_bytes` (sorted keys, compact separators, UTF-8) и `canonical_sha256`.
Обязательные проверки: равенство длин canonical JSON, равенство SHA-256,
равенство canonical содержимого и нормализованного содержимого; raw-размеры
публикуются рядом и не скрываются нормализацией.

### 3.1 Default source (`examples/general_agent_v2.kenga`, pilot+final seed401+iris3)

| Среда | raw_bytes | normalized_bytes | canonical_json_bytes | canonical_sha256 | wall_ms | peak RSS MiB |
|---|---:|---:|---:|---|---:|---:|
| wasm | 140058 | 140058 | 140025 | `7a8168563312f063a6e984a61ca28c4468317026fd835535050d5ede2a08aa55` | 293.9 | 489.3 |
| lite | 140060 | 140058 | 140025 | `7a8168563312f063a6e984a61ca28c4468317026fd835535050d5ede2a08aa55` | 647.7 | 59.1 |
| more | 140060 | 140058 | 140025 | `7a8168563312f063a6e984a61ca28c4468317026fd835535050d5ede2a08aa55` | 149438.9 | 230.9 |

Checks: `{"canonical_json_lengths_equal": true, "canonical_sha256_equal": true, "canonical_json_content_equal": true, "normalized_content_equal": true, "raw_bytes_preserved_in_report": true}`; ok=True.

### 3.2 Extended run (pilot + 10 shards по 2 seed, 3 среды на процесс)

Фактическое время полного extended runner (все среды, pilot + 10 shard-процессов): 888.1 c (~14.8 мин), в пределах бюджета 25–30 мин, поэтому выбраны seeds 401–420 (не 401–410).

Combined parity ok=True, processes=11; checks=
`{"canonical_json_lengths_equal": true, "canonical_sha256_equal": true, "canonical_json_content_equal": true, "normalized_content_equal": true, "per_process_parity_equal": true, "raw_bytes_preserved_in_report": true}`.

| Среда | raw_bytes (сумма процессов) | normalized_bytes | canonical_json_bytes (merged) | canonical_sha256 (merged) |
|---|---:|---:|---:|---|
| wasm | 1216783 | 1216783 | 1198268 | `4a71531f05ac3bf5580c096c1d4e786d46a08048ecd68aa72ac0b9f8f4abf8d5` |
| lite | 1216805 | 1216783 | 1198268 | `4a71531f05ac3bf5580c096c1d4e786d46a08048ecd68aa72ac0b9f8f4abf8d5` |
| more | 1216805 | 1216783 | 1198268 | `4a71531f05ac3bf5580c096c1d4e786d46a08048ecd68aa72ac0b9f8f4abf8d5` |

Пилотный процесс и каждый shard отдельно прошли четыре проверки; sharding —
вынужденная мера из-за фиксированного 512 MiB bump-аллокатора без GC
(в одном процессе 20 seed не помещаются), при этом менялись только
config-литералы (`cfg_run_pilot`, `cfg_eval_seeds`, `cfg_filter_*`), логика
одна и та же. Полные per-shard проверки — в `docs/GENERAL_AGENT_V2_BENCH.json`.

### 3.3 Smoke

`scripts/general-v2-smoke.sh/.cmd` проверяет четырёхпольный parity для
`examples/general_agent_v2_smoke.kenga` и отдельно native Prophet bridge.

| Среда | raw_bytes | normalized_bytes | canonical_json_bytes | canonical_sha256 |
|---|---:|---:|---:|---|
| wasm | 585 | 585 | 546 | `2beecfd420370b25a98f2e1497ee98287cd3bd9fd70911191835b867a5a692b2` |
| lite | 587 | 585 | 546 | `2beecfd420370b25a98f2e1497ee98287cd3bd9fd70911191835b867a5a692b2` |
| more | 587 | 585 | 546 | `2beecfd420370b25a98f2e1497ee98287cd3bd9fd70911191835b867a5a692b2` |

Checks: canonical_json_lengths_equal=true, canonical_sha256_equal=true,
canonical_json_content_equal=true, normalized_content_equal=true,
raw_bytes_preserved_in_report=true; ok=true. Полный smoke-скрипт с native
bridge укладывается в < 5 c на среду.

## 4. Память и host-бенчмарк

Baseline сохранён без оптимизаций: chunked-буферы эмиттера и **512 MiB**
(8192 pages) WASM linear memory не менялись; оптимизация памяти в Stage 5.5
не заявляется. Инструментирование: экспортированная global `kenga_heap` и
опциональные `KENGA_WASM_MEM_STATS=1` в `scripts/wasm-run.mjs` (только телеметрия).

- WASM default process: emit_ms=4022.5, wall=293.9 ms, peak RSS=489.3 MiB;
- lite: wall=647.7 ms, peak RSS=59.1 MiB;
- more: wall=149438.9 ms, peak RSS=230.9 MiB.

WASM memory breakdown (реальные измеренные поля):

| Компонент | Значение | Комментарий |
|---|---:|---|
| Linear memory reserved | 536870912 B (512 MiB) | фиксированный baseline, bump allocator |
| Bump allocator heap before/after | 65536 → 468460939 B | экспортированная global `kenga_heap` |
| Bump allocated за процесс | 468395403 B | весь процесс pilot+final seed401+iris3, без free |
| Модель/веса (логически, max) | 195 B | `model_memory_bytes` из отчёта |
| Snapshots (логически, max) | 4094 B | `max_snapshot_bytes` из отчёта |
| Prophet episodes/state (сериализовано, max) | 2884 B | `prophet.serialized_bytes` |
| Replay capacity | 320 values | 20*ntrain значений (fixed-point JSON), не упакованные байты |
| Временные буферы + накладные расходы bump | 468391309 B | bump allocated минус max snapshot; включает все transient JSON/eval/feature-буферы, удерживаемые без GC |
| Node.js RSS до/после | 36143104 → 509927424 B | heapUsed 4859200 → 4743264 B |
| Static region nonzero bytes | 8921 B | первые 64 KiB (данные модуля/статические строки) |

Node.js + WASM runtime + linear memory + bump allocator измерены напрямую;
логические model/weights, replay/Prophet и snapshots взяты из отчёта;
остаток bump-аллокации — временные буферы и boxed-накладные расходы, которые
bump-аллокатор без GC удерживает до конца процесса. Никаких скрытых изменений
бенчмарка или memory limit не производилось.

## 5. Hardware validation (отдельно от parity)

- CPU reference: status=ok, wall_ms=9.827.
- Существующий OpenCL GEMM probe: status=ok, lines=['OPENCL_GEMM size=64 reps=20 used_gpu=1 cpu_ms=3.065 gpu_ms=133.138 max_abs_err=0', 'OPENCL_GEMM size=128 reps=5 used_gpu=1 cpu_ms=8.104 gpu_ms=3.389 max_abs_err=0', 'OPENCL_PROBE ok'];
  это только отдельный GEMM-путь (`rt_matmul_cl.kenga`), **не** агентский MLP и не Neural Core на GPU; новый CUDA backend не добавлялся.
- nvidia-smi snapshot: ['NVIDIA GeForce GTX 1660 SUPER, 610.88, 6144 MiB, 37.36 W, 25, 3 %'] (мгновенные счётчики, не интеграл энергии).
- Old Acer Aspire V3-771: status=`manual_run_required`, ssh_access=False, validation_claimed=False;
  текущие i7-7700K/GTX 1660 SUPER результаты **никогда** не выдаются за проверку старого ноутбука.
  Ручная команда: `bash scripts/general-v2-hardware.sh` (или `scripts\general-v2-hardware.cmd`) на старом устройстве.

## 6. Честные ограничения

- Пилотные seed 401–403 перекрываются с extended 401–420; поэтому дополнительно
  опубликован subset 404–420. Ни один seed не скрыт и не удалён.
- Задачи маленькие синтетические + Iris; 20 seed — описательная статистика, не
  заявление статистической значимости или общего интеллекта.
- Extended run требует sharding (2 seed/процесс) из-за bump-аллокатора без GC и
  фиксированных 512 MiB; это документировано и не меняет алгоритм.
- Детектор имеет честные FP/FN; его precision/recall/F1 на закрытом test
  опубликованы как есть; стоимость probe-шагов включена в отчётность.
- Метрики Pareto включают измеренные peak RSS и wall-clock (lite, 3 повтора) и
  логические retention/new skills/steps/params/snapshot; победитель не навязывается.
- `more-VM` медленнее lite/WASM; все времена/память реальные, без экстраполяций.
- `docs/KENGA_LANGUAGE_MODEL.md` — только архитектурный проект без кода;
  результаты Stage 5.5 и языковой модели не смешиваются.
