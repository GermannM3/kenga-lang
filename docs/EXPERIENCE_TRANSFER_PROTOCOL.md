# Stage 5.8 — Experience Transfer: протокол

Статус: **протокол до интерпретации результатов**. Отдельный артефакт
`examples/general_agent_v5.kenga`; исторические v1–v4 и Stage 4/4.1/5/5.5/5.6/5.7
не изменяются. Kenga Agent Intelligence и Native Model остаются раздельными.

## 1. Вопрос

Даёт ли маленькая модель с памятью **устойчивый** выигрыш на *transfer* против
большей модели без памяти, и окупается ли это по байтам/мс/шагам? Primary-метрика —
средняя accuracy на независимых transfer-задачах (тот же навык, изменённая
surface-задача), а не old retention.

## 2. Новые задачи (не встречавшиеся в v3/v4)

Train/val/closed-test = 8/8/8; равный бюджет 24 шага на фазу; memory cap 8192 B;
max_episodes 64; k=8; рост архитектуры запрещён; fixed-point i64 Q=1024 MLP.

**Experience phases (4 фазы, 96 шагов; используются для накопления памяти):**
18 `exp_geom_a` (geometry, `y > -abs(x-100)+450`), 19 `exp_logic_majority`
(`majority(x,y,c0)`), 20 `exp_tab_left` (`x > -250`), 21 `exp_geom_d`
(`y > -abs(x+250)+350`).

**Independent new tasks (3, новая acquisition, unseen rules/surface):**
22 `ind_geom` (`y > -abs(x+500)+300`), 23 `ind_logic` (`yb != c1b`),
24 `ind_tabular` (`x > 350`).

**Modified-surface transfer tasks (3, тот же навык, изменённая surface):**
25 `transfer_geom` (V-boundary shifted: `y > -abs(x-400)+450`),
26 `transfer_logic` (`majority(y,c0,c1)` — тот же majority-of-3 на другом наборе
признаков), 27 `transfer_tabular` (порог `y > -250` на другой координате).

После 4 experience-фаз базовая модель клонируется для каждой из 6 target-задач и
дообучается 24 шага (с memory injection на каждом 3-м шаге для memory-условий),
после чего оценивается closed test target-задачи и old retention на 4 experience-
задачах. `transfer_primary_permille` = среднее по задачам 25–27;
`independent_new_permille` = среднее по 22–24; `old_retention_permille` = среднее
old retention по клонам; `base_old_retention_permille` — до target-дообучения.
Итого шагов на прогон: `96 + 6*24 = 240` для всех условий.

## 3. Prophet-совместимый portable memory backend

Вся память Stage 5.8 — переносимый Prophet-совместимый JSON-слой (не native
builtins внутри parity): episodes с `phase/task/x/label/surprise/importance`,
consolidation в facts (средние по phase+label), recall/retrieval top-k по
distance/importance, serialize/restore. `prophet_portable_validation` проверяет
serialize/restore/consolidate/retrieve. Native Prophet bridge
(`examples/general_prophet_bridge.kenga`) проверяется отдельно на lite/more и не
входит в parity-отчёт.

Память накапливается из train-примеров 4 experience-фаз (с предсказанием модели до
обучения фазы); на target-задачах retrieval использует только эту experience-память
(без closed test). Три корзины retrieval:
- `h4_useful`: эпизоды того же домена, что target-задача, ближайшие top-k;
- `h4_irrelevant`: эпизоды **другого** домена (намеренно нерелевантные);
- `h4_conflicting`: эпизоды того же домена с **инвертированными метками**
  (намеренно конфликтующий опыт).
Плюс `h4_no_memory` и `h8_no_memory`.

## 4. Условия и жёсткий критерий успеха

5 условий: `h4_no_memory`, `h4_useful`, `h4_irrelevant`, `h4_conflicting`,
`h8_no_memory` (H=4 params=25; H=8 params=49; одинаковые 240 шагов).

**Gate (фиксируется в docs/bench):**
1. `h4_useful.transfer_primary >= h8_no_memory.transfer_primary`;
2. `h4_conflicting.transfer_primary <= h4_useful.transfer_primary`
   (конфликтующий опыт не лучше полезного);
3. `h4_useful` дешевле `h8_no_memory` хотя бы по одной измеренной оси:
   full logical footprint (`params_bytes_logical + memory_bytes`) **или**
   checkpoint bytes; host wall/RSS публикуются отдельно (в WASM нет `now_ms`,
   поэтому детерминированный parity-отчёт не содержит таймера, а lookups/step и
   retrieval items точные).
Если `independent_new` снова лучше у `no_memory` — это фиксируется как
ограничение области (memory помогает retention/transfer, не pure acquisition).

**Стоимость:** `params_bytes_logical`, `memory_bytes`, `checkpoint_bytes`,
`prophet.serialized_bytes`, `total_logical_bytes`, `retrieval_calls`,
`retrieval_items_total`, `lookups_total`, `lookups_per_target_step`,
плюс host peak RSS/wall в bench JSON (per-condition wall в детерминированный отчёт не входит).

## 5. Seeds, parity, cold restart, hardware

- **Pilot:** seeds **701–703**, только validation split5; closed split3 не читается.
- **Extended:** seeds **701–720** closed split3, если прогон ≤25–30 мин; fresh
  subset **704–720** публикуется дополнительно, ни один seed не скрывается.
- Основной отчёт — один исходник WASM/lite/more, четыре независимых поля parity
  (`raw_bytes`, `normalized_bytes`, `canonical_json_bytes`, `canonical_sha256`);
  raw-размеры публикуются; baseline 512 MiB/chunked emitter не меняются;
  прозрачный sharding 2 seed/процесс.
- **Cold restart:** отдельный lite/more-тест процессами: JSON-снимок
  post-experience модели и Prophet-памяти передаётся в новый процесс (без файлового
  I/O в основном parity-исходнике), target-метрики сравниваются с continuous.
- Hardware отдельно: OpenCL GEMM probe — только отдельный путь; старый Acer
  Aspire V3-771 manual pending; без CUDA/Neural Core GPU-заявлений.
- Native Model M3-A в этой ветке не смешивается; Prophet остаётся в плане M3-C.
