# Stage 5.8 — Kenga Experience Transfer

Отдельный артефакт `examples/general_agent_v5.kenga`; исторические v1–v4 и
Stage 4/4.1/5/5.5/5.6/5.7 не изменялись. Протокол до кода:
`docs/EXPERIENCE_TRANSFER_PROTOCOL.md`. Kenga Agent Intelligence и Native Model
остаются раздельными.

## 1. Вопрос и жёсткий критерий

Даёт ли H4+память **устойчивый** выигрыш на transfer/held-out задачах против
H8 без памяти и окупается ли это по стоимости? Primary-метрика —
`transfer_primary_permille` (средняя accuracy на независимых transfer-задачах
25–27: тот же навык, изменённая surface); new acquisition (22–24) и old retention
публикуются отдельно. Gate: `h4_useful >= h8_no_memory` по primary **и**
`h4_conflicting <= h4_useful` **и** H4+память дешевле H8 no-memory по bytes или
checkpoint (в детерминированном отчёте нет таймера: `now_ms` недоступен в WASM;
host wall/RSS публикуются отдельно).

**Итог Stage 5.8: жёсткий gate НЕ выполнен.** Провалены primary на extended
(860.2‰ < 874.8‰) и стоимость (3558 B полного logical footprint против 600 B у
H8 no-memory). Conflicting-опыт действительно хуже useful (751.7‰ vs 860.2‰).
Это честный отрицательный результат по основной гипотезе 5.8.

## 2. Задачи и дизайн

`examples/general_agent_v5.kenga`, 10 новых задач 18–27 (не встречались в v3/v4),
train/val/closed-test = 8/8/8, 24 шага на фазу, 4 experience-фазы + 6 target-задач
= 240 шагов у всех условий; memory cap 8192 B; fixed-point MLP H=4 (25 params)
или H=8 (49 params), рост архитектуры запрещён.

- Experience-фазы: 18 `exp_geom_a`, 19 `exp_logic_majority`, 20 `exp_tab_left`,
  21 `exp_geom_d`.
- Independent new acquisition: 22 `ind_geom`, 23 `ind_logic`, 24 `ind_tabular`.
- Modified-surface transfer: 25 `transfer_geom`, 26 `transfer_logic`,
  27 `transfer_tabular`.

Память — переносимый **Prophet-совместимый JSON-бэкенд** (`episodes` с
`surprise`/`importance`, consolidation в `facts`, recall/retrieval, serialize/
restore); `prophet_portable_validation.ok=1` (serialize/restore равны,
consolidate/retrieve работают). Native Prophet bridge (`examples/general_prophet_bridge.kenga`)
проверяется отдельно на lite/more и не входит в parity.

Условия: `h4_no_memory`, `h4_useful`, `h4_irrelevant`, `h4_conflicting`,
`h8_no_memory`. Корзины retrieval: useful — эпизоды того же домена; irrelevant —
другого домена; conflicting — того же домена с инвертированными метками.

## 3. Seeds и результаты

Pilot: 701–703, только validation split5 (closed split3 не читался).
Extended: 701–720, closed split3, 10 прозрачных шардов по 2 seed, 107.8 с;
fresh subset 704–720 публикуется отдельно, ни один seed не скрыт.

### Extended 20 seeds (701–720, closed split3), ‰

| Условие | Transfer primary | Independent new | Old retention | Base old | Memory B | Checkpoint B | Lookups |
|---|---:|---:|---:|---:|---:|---:|---:|
| `h4_no_memory` | 866.35 | 826.75 | 750.40 | 854.30 | 208.0 | 445.1 | 0 |
| `h4_useful` | 860.20 | 770.40 | 765.40 | 854.30 | 3131.6 | 3368.7 | 249.5 |
| `h4_irrelevant` | 849.60 | 757.95 | 775.95 | 854.30 | 3131.6 | 3368.7 | 652.8 |
| `h4_conflicting` | 751.65 | 647.55 | 659.55 | 854.30 | 3131.6 | 3368.7 | 249.5 |
| `h8_no_memory` | **874.80** | 826.75 | 751.75 | 848.15 | 208.0 | 602.2 | 0 |

- **Primary:** `h4_useful` (860.2) ниже `h8_no_memory` (874.8) на −14.6‰ —
  условие gate не выполнено. На pilot (701–703 split5) H4+useful был выше
  (805.0 vs 791.3), но на extended/fresh не воспроизвёлся.
- **Fresh 704–720:** `h4_useful` 860.1 vs `h8_no_memory` 884.6; независимый new
  759.4 vs 813.4. Primary gate снова false.
- **Conflict:** `h4_conflicting` 751.7 сильно хуже `h4_useful` 860.2; на
  independent new 647.6 vs 770.4. Retrieval различает конфликтующий опыт, но
  полезный опыт не даёт выигрыша над `h4_no_memory` (866.4) на transfer.
- **Irrelevant:** 849.6 — между useful и conflicting; старый retention 776.0
  даже чуть выше useful (765.4). Корзины различаются не идеально.
- **Old retention:** useful 765.4 > h4_no_memory 750.4 и h8 751.8 — небольшой
  сигнал в retention, но primary gate не закрыт.

### Стоимость

| Компонент | `h4_useful` | `h8_no_memory` |
|---|---:|---:|
| params logical bytes | 200 | 392 |
| memory bytes (Prophet JSON) | 3131.6 | 208.0 |
| total logical footprint | 3331.6 | 600.0 |
| checkpoint bytes | 3368.7 | 602.2 |
| retrieval calls / target step lookups | 6 / 1.15 | 0 / 0 |

Память в 15× больше разницы параметров H8−H4 (192 B): по байтам H4+память
**дороже** H8 no-memory. Host wall/RSS: полный default-seed прогон
WASM/lite/more = 87.7/38.3/5226.9 ms, peak RSS 57.4/7.4/32.6 MiB; emit
926.8 ms; bump default 16 524 835 B при неизменном baseline 512 MiB.
По стоимости gate false; заявлять «память дешевле масштаба» по 5.8 нельзя.

## 4. Parity и cold restart

- Default seed 701: raw/normalized/canonical = `5292/5292/5259`
  (WASM raw 5292, lite/more raw 5294 из-за CRLF), SHA-256
  `b2069c40742f040b24fe7b2a9667b5ddc8d8235bdc01fd2fee780229da132532`.
- Extended 701–720: raw 104087/104109/104109, normalized 104087,
  canonical 90195, SHA-256
  `39d042e15b5bd57fc9ff4bf2d658f3e8ab8c157300bcd840aeb657f565c1ce8d`;
  все четыре поля и checks parity = true.
- Cold restart: отдельные процессы lite/more загружают JSON-снимок
  post-experience модели и Prophet-памяти; `cold_lite == continuous_lite`,
  `cold_more == continuous_more`, `cold_lite == cold_more` — все true,
  snapshot nonempty true. Метрики после cold restart: transfer 875,
  independent 833, old retention 755, lookups 280, retrieval items 48.
  Основной parity-отчёт без файлового I/O; cold-restart — отдельный
  `docs/GENERAL_AGENT_V5_COLD_RESTART.json`.

## 5. Smoke, bench, hardware

- Smoke: `examples/general_agent_v5_smoke.kenga`, `bash scripts/general-v5-smoke.sh`
  / `.cmd` — четыре поля parity WASM/lite/more, memory probes, separate native
  Prophet bridge, <5 с/среду.
- Pilot: `scripts/general-v5-pilot.sh/.cmd` (701–703 split5).
- Extended: `scripts/general-v5-research.sh/.cmd` (701–720, shard size 2).
- Cold restart: `scripts/general-v5-cold-restart.sh/.cmd`.
- Bench/parity: `docs/GENERAL_AGENT_V5_BENCH.json`.
- Hardware отдельно: `docs/GENERAL_AGENT_V5_HARDWARE.json` — CPU reference +
  существующий OpenCL GEMM probe только отдельным путём; без CUDA/Neural Core
  GPU-заявлений; старый Acer Aspire V3-771 — `manual_run_required`, не проверен.
  Текущий i7-7700K/GTX 1660 SUPER не является old-hardware валидацией.

## 6. Честный вывод

Stage 5.8 не подтвердил жёсткий критерий: на расширенной выборке H4+полезная
память не превзошла H8 no-memory по transfer/held-out, а по байтам/checkpoint
оказалась дороже. Подтверждены только отдельные факты: конфликтующий опыт
действительно ухудшает результат относительно полезного; Prophet-совместимый
переносимый слой и cold restart работают; небольшая retention-тенденция есть.
Гипотеза «опыт как замена ёмкости» остаётся ограниченной и не закрыта; Native
Model M3-A проверяется отдельно на ветке `lm-poc-m3`.
