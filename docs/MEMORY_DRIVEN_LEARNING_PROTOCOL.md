# Stage 5.7 — Memory-Driven Learning: протокол

Статус: протокол Stage 5.7 (отдельный артефакт `examples/general_agent_v4.kenga`;
исторические Stage 4/4.1/5/5.5/5.6 не изменяются). Документ фиксирует дизайн до
интерпретации результатов.

## 1. Центральный вопрос

Может ли **небольшая фиксированная модель** с правильно организованным опытом
приблизиться к более крупной модели или превзойти её, **не увеличивая собственную
архитектуру**? Дополнительно:

1. Сохраняется ли польза episodic-памяти на новых задачах и seed?
2. Как разделить пользу **хранения** эпизодов и пользу **механизма извлечения**?
3. Можно ли получить результат H=8 с меньшей моделью за счёт правильного отбора
   и извлечения опыта?

## 2. Задачи и последовательность (новые, не встречавшиеся в v3)

5 фаз; train/val/closed-test = 8/8/8; равный бюджет 24 шага/фазу (120 на прогон);
memory cap 8192 B; k=8; growth архитектуры запрещён; SGD+momentum, fixed-point
i64 Q=1024 MLP `4→H→1`.

| Фаза | id | задача | домен | правило |
|---|---:|---|---|---|
| A | 13 | `geom_peak_center` | geometry | `y > -abs(x) + 350` |
| B | 15 | `logic_implies` | logic | `not(xb) or yb` (`xb==0` или `yb==1`) |
| C | 17 | `tabular_band` | tabular | `-400 < x < 300` |
| D | 14 | `geom_rise_line` | geometry | `y > x - 200` |
| E | 16 | `logic_xor3` | logic | `(xb + yb + cb) % 2 == 1` |

Закрытый split3 используется только в финальном отчёте (final mode); pilot
использует только validation split5 и не читает split3. Utility/retrieval-сигналы
строятся только по train/val.

## 3. Память Stage 5.7: только episodic

Чтобы не смешивать эффект с разбавлением facts/procedural/replay, в Stage 5.7
используется **только episodic-память** (проверенный положительный тип в 5.6).
Эпизод — `[x0,x1,x2,x3,label,task,phase]`, сохраняется из train-сплита.

### 3.1 Фактор 2×2: Storage × Retrieval

| Ячейка | Storage | Retrieval |
|---|---|---|
| `store_all_nearest` | все train-примеры фазы | top-k ближайших по L1 к среднему train текущей фазы |
| `store_all_utility` | все train-примеры | score = `-L1 + phase_val_gain` источника (utility-gated) |
| `store_selected_nearest` | value-selected: по 2 лучших примера на класс (score = `wrong*10000 + surprise` до обучения) | nearest top-k |
| `store_selected_utility` | value-selected | utility-gated (score = `-L1 + phase_val_gain`) |

`phase_val_gain` — изменение validation accuracy (permille) фазы-источника,
вычисленное по split2 до/после её обучения; кандидаты из фазы q получают его
при извлечении. Это обучаемый по validation сигнал полезности, без closed test.
Дополнительный контроль — `no_memory` (H=2, память отключена) и reference
`h8_no_memory` в Capacity.

Метрики: `final_seen_permille` (среднее 5 фаз), `old_retention_permille` (A+B+C),
`new_skill_permille` (D+E), дельты к `no_memory`, factorial main effects
(storage: selected − all; retrieval: utility − nearest; interaction),
storage/retrieval precision/recall (same-domain oracle labels), memory bytes,
snapshot bytes, active items.

### 3.2 Capacity Efficiency (фиксированные модели, без роста)

| Ячейка | H | Память |
|---|---:|---|
| `h2_with_memory` | 2 (13 params) | `store_selected_utility` |
| `h4_with_memory` | 4 (25 params) | `store_selected_utility` |
| `h8_no_memory` | 8 (49 params) | нет |
| `h8_with_memory` | 8 (49 params) | `store_selected_utility` (reference) |

Одинаковые шаги (120), memory cap 8192 B; params и snapshot/memory bytes
публикуются раздельно. Сравниваются `final_seen`, old retention, new skill и
дельты к `h8_no_memory`; результат «маленькая модель + опыт не догнала H=8»
публикуется честно, если он получен.

## 4. Seeds, pilot, extended, parity

- **Pilot:** seeds **601–603**, только validation split5; closed split3 не читается.
- **Extended:** seeds **601–620** closed split3; если прогон more-VM ≤25–30 мин —
  все 20 seeds; fresh subset **604–620** публикуется дополнительно, ни один seed
  не скрывается.
- Прозрачный sharding по 2 seed/процесс при необходимости (тот же исходник,
  меняются только config-литералы), baseline 512 MiB и chunked emitter неизменны.
- Четыре независимых поля parity на среду: `raw_bytes`, `normalized_bytes`
  (CRLF→LF), `canonical_json_bytes`, `canonical_sha256`; обязательные проверки
  длины/SHA-256/canonical/normalized содержимого; raw-размеры публикуются.
- Компактный CI smoke `examples/general_agent_v4_smoke.kenga` (<5 c/среда,
  WASM/lite/more four-field parity, memory probes, native Prophet bridge отдельно);
  pilot/extended скрипты `scripts/general-v4-*.sh/.cmd`; hardware отдельно (OpenCL
  GEMM probe — только отдельный путь, старый Acer Aspire V3-771 manual pending,
  без CUDA/Neural Core GPU-заявлений).
- Stage 5.7 и Native Model остаются раздельными экспериментами и не смешиваются.
