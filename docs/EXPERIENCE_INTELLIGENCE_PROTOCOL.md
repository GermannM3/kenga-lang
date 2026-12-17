# Stage 5.6 — Experience Intelligence: протокол эксперимента

Статус: **протокол зафиксирован до кода**. Отдельный артефакт
`examples/general_agent_v3.kenga`; исторические Stage 4/4.1/5/5.5
(`examples/living_agent*.kenga`, `examples/general_agent.kenga`,
`examples/general_agent_v2.kenga` и их docs/JSON) **не изменяются**.

## 1. Цель

Проверить, способна ли Kenga извлекать **пользу** из накопленного опыта, а не
только хранить/увеличивать его объём. Вопросы:

1. **Memory Value:** даёт ли каждый тип памяти измеримый вклад в качество на новых
   задачах и retention, и что делают контроли без памяти и с намеренно
   нерелевантной памятью?
2. **Experience Selection:** какие эпизоды сохранять, объединять, забывать и
   извлекать, и можно ли оценить полезность памяти без утечки closed test?
3. **Capacity Efficiency:** может ли маленькая модель с опытом приблизиться к
   большой без опыта или превзойти её при равном бюджете шагов и памяти?

Первоначальная цель (обычное/старое оборудование, самостоятельное накопление
навыков без постоянного роста модели) не меняется. Отрицательные результаты
публикуются как есть.

## 2. Общая модель и последовательность задач

- Та же компактная fixed-point i64 MLP Q=1024 (`4→H→1`, hinge margin 1024,
  SGD+momentum, `lr_q=100`, `mu_q=512`), детерминированный PRNG.
- Последовательность из **5 фаз** (новые задачи в конце):
  1. `A = geom_v` (task 1) — геометрия;
  2. `B = logic_xor` (task 3) — логика;
  3. `C = tabular_1d` (task 2) — табличная;
  4. `D = geom_v_shift` (task 8) — новая связанная геометрия;
  5. `E = logic_ctx_or` (task 12) — новая связанная логика.
- Сплиты на seed: train/val/closed-test = **8/8/8**. Закрытый test (split 3)
  используется только для финальных метрик после всех фаз; training/retrieval/
  selection/gating используют только train/val (split 1/2).
- Бюджет на фазу: **24 обновления** для всех условий/политик/ячеек. В условиях
  с памятью каждое третье обновление берётся из извлечённой памяти (8 слотов),
  остальные 16 — из текущей задачи; при отсутствии памяти все 24 шага идут по
  текущей задаче. Итог: **120 шагов на прогон** (5×24), одинаково везде.
- Memory cap: **8192 байта** JSON-памяти; лимит эпизодов 40; replay cap 16
  примеров; facts/procedures ограничены числом фаз/задач. Превышение cap
  фиксируется (`within_memory_budget=0`), не скрывается.
- Метрики после всех фаз (closed split 3):
  - `old_retention_permille` — среднее по фазам A,B,C;
  - `new_skill_permille` — среднее по новым D,E;
  - `final_seen_permille` — среднее по всем 5 фазам;
  - accuracy по каждой фазе, `steps`, `params`, `snapshot_bytes`, `memory_bytes`,
    `within_memory_budget`.
- Дополнительно `signed`/отрицательные изменения не обрезаются: публикуются
  дельты относительно `no_memory` со знаком.

## 3. Portable memory model Stage 5.6

Вся память — переносимый JSON (без внешних файлов/сетей), совместимый с идеями
Prophet, но отдельный от Stage 5 portable-слоя:

- **Episodic:** отдельные тренировочные примеры `[x0,x1,x2,x3,label]` с метаданными
  `task`, `phase`, `importance/surprise` (только из train split).
- **Facts:** консолидированные прототипы классов (средние `x` по task+label),
  построенные из train-примеров; счётчик объединений.
- **Replay:** FIFO-буфер последних примеров (cap 16) без facts/procedures.
- **Procedural:** компактные проверенные якоря (по одному train-примеру на класс
  фазы), используемые как повторяемый опыт/процедура; отдельный тип памяти.

Retrieval детерминирован: query — среднее train-признаков текущей фазы; близость —
L1-расстояние; выбираются top-k (k=8 для одного типа, по 2 на тип для `all`).
Retrieval никогда не читает closed test.

## 4. Memory Value (8 условий)

Одинаковые seeds/данные/init/бюджет; различается только память:

| Условие | Что сохраняется | Что извлекается |
|---|---|---|
| `no_memory` | ничего | ничего |
| `irrelevant_memory` | все 4 типа | **самые далёкие** по L1 из всех (намеренно нерелевантная память), k=8 |
| `episodic_memory` | только episodic | top-k ближайших episodic |
| `facts_memory` | только facts (прототипы) | top-k ближайших facts |
| `replay_memory` | только replay FIFO | top-k ближайших replay |
| `procedural_memory` | только procedural якоря | top-k ближайших procedural |
| `all_memory` | все 4 типа | по 2 ближайших из каждого типа (всего ≤8) |
| `oracle_memory` | все 4 типа | **oracle:** только записи с тем же доменом (task domain), top-k ближайших; верхняя оценка, не для развёртывания |

Метрики: качество/retention/new skill; `memory_bytes`, `snapshot_bytes`,
`retrieved_total`, `retrieved_useful` (совпадение домена), `retrieval_precision`,
`retrieval_recall`, `saved_total`, `saved_useful`, `storage_precision`,
`storage_recall`. `utility_permille = condition_final_seen - no_memory_final_seen`
(и аналогично для new/retention) — публикуется со знаком. `irrelevant_penalty`
показывает вред нерелевантного опыта.

## 5. Experience Selection (5 политик)

Политики управляют сохранением, объединением, забыванием и извлечением; закрытый
test не используется. Oracle-полезность эпизода для оценки — только домен,
который встретится в одной из **более поздних** фаз протокола (A/B полезны для
D/E; C/D/E — нет); это метка оценки, а не вход политики.

| Политика | Сохранение | Объединение | Забывание | Извлечение |
|---|---|---|---|---|
| `keep_everything` | все train-примеры во все 4 типа | facts строятся, но без отбрасывания | нет | union nearest top-k |
| `similarity_topk` | только episodic | нет | нет | episodic nearest top-k |
| `value_gated` | только «ценные» примеры (wrong ИЛИ surprise≥512), facts/procedures из них | facts из ценных | нет | union nearest top-k |
| `value_gated_merge_forget` | value-gated | facts объединяются | забывание episodic старше 4 фаз (на 5-й фазе удаляются записи фазы 1), replay FIFO cap 16 | union nearest top-k |
| `oracle_selection` | все примеры | facts строятся | нет | только same-domain (oracle) top-k |

Метрики: `storage_precision` (`saved_useful/saved_total` эпизодов),
`storage_recall` (`saved_useful/useful_generated`), `retrieval_precision`,
`retrieval_recall`, `consolidation_count`, `merged_samples`, `forgotten_items`,
`memory_bytes`, `snapshot_bytes`, downstream `old_retention`, `new_skill`,
`final_seen`; сравнение с oracle и с `keep_everything` публикуется честно.

## 6. Capacity Efficiency (4 ячейки)

Одинаковый step budget (5×24=120), одинаковый memory cap 8192 B, одинаковые
seeds/данные; params и snapshot/memory bytes публикуются раздельно:

1. `h2_with_memory` — H=2 + память (политика `value_gated_merge_forget`);
2. `h4_with_memory` — H=4 + память (та же политика);
3. `h8_no_memory` — H=8 без памяти (`no_memory`, пустая память);
4. `h8_with_memory` — H=8 + память (та же политика).

Сравниваются `old_retention`, `new_skill`, `final_seen`, params (13/25/49),
`memory_bytes`, `snapshot_bytes`, steps=120; фиксируется, сможет ли маленькая
модель с опытом догнать/превзойти большую без опыта или большую с опытом.
Политика памяти для +M ячеек зафиксирована протоколом (не выбирается по closed
test).

## 7. Seeds, pilot и extended

- **Pilot:** seeds **501–503**, только validation split5; тот же аппарат, но
  оценка на split5 (закрытый split3 не читается). Цель — проверить стабильность
  контролей, memory cap и отсутствие утечек; коэффициенты/пороги не подбираются
  под closed test.
- **Extended:** seeds **501–520**; если полный прогон на more-VM укладывается в
  ~25–30 мин — все 20 seeds; иначе 501–510 с честной фиксацией ограничения.
- Публикуется также **fresh subset 504–520** (без pilot-overlap), при этом ни один
  seed не скрывается и не удаляется.
- При необходимости — прозрачный sharding по несколько seed/процесс (тот же
  исходник, меняются только config-литералы), с указанием причины (bump allocator
  без GC, baseline 512 MiB).

## 8. Parity, память, ограничения

- Четыре независимых поля на среду: `raw_bytes`, `normalized_bytes` (CRLF→LF),
  `canonical_json_bytes`, `canonical_sha256`; обязательные проверки равенства
  длины canonical JSON, SHA-256, canonical и normalized содержимого; raw-размеры
  публикуются рядом.
- Baseline эмиттера (chunked buffers) и 512 MiB WASM linear memory не меняются;
  при оптимизации — публиковать до/после отдельно.
- Компактный CI smoke `examples/general_agent_v3_smoke.kenga` (<5 c/среда)
  проверяет memory store/retrieve/forget, равный step budget, parity и
  изоляцию native Prophet bridge; полный прогон — `scripts/general-v3-research.sh`.
- Hardware/old Acer остаётся отдельным: текущий i7-7700K/GTX 1660 SUPER не
  выдаётся за old-hardware; существующий OpenCL GEMM probe не является агентским
  MLP/Neural Core на GPU; Acer Aspire V3-771 — `manual_run_required`.
- Stage 5.6 не смешивается с языковой моделью (`docs/KENGA_LANGUAGE_MODEL*.md`).

## 9. Критерии интерпретации

Успех Stage 5.6 — не обязательно «маленькая модель победила». Обязательный
результат — измеримый ответ:
- даёт ли каждый тип памяти положительный/нулевой/отрицательный вклад;
- насколько вредна нерелевантная память;
- насколько политики селекции приближаются к oracle по precision/recall и
  downstream-качеству при меньшем объёме памяти;
- при каком H и каком опыте маленькая модель догоняет/не догоняет большую при
  равных шагах и memory cap.
