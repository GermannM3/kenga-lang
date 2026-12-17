# Stage 5.9 — Kenga Memory Economics

Отдельный артефакт `examples/general_agent_v6.kenga`; исторические v1–v5 и
Stage 4/4.1/5/5.5/5.6/5.7/5.8 не изменялись. Протокол до кода:
`docs/MEMORY_ECONOMICS_PROTOCOL.md`. Native Model M3-B ведётся отдельной веткой
`lm-poc-m3b` и с 5.9 не смешивается.

## 1. Вопрос и gate

При фиксированном бюджете (params / total state / retrieval cap) даёт ли память
измеримый gain на retention/transfer и окупается ли по байтам? Gate 5.9:
в хотя бы одном equal-budget протоколе `H4+useful >= соответствующего no-memory`
по transfer **или** independent new, **и** `useful > conflicting` на той же
метрике, **и** полный cost report. **Gate проверяется только на extended 20 seed
(801–820); пилот не закрывает gate.**

**Итог Stage 5.9 на extended 20 seeds: gate НЕ выполнен.** Ни один
pre-registered протокол не удовлетворяет условиям. На fresh subset 804–820
(17 seed, без пилотных 801–803) равенство/favorable по independent new на
equal-params возникает (774.1 vs 769.2, conflict 803.6 < 830.5), но на полном
расширенном наборе 801–820 тот же протокол отрицателен (768.4 vs 774.6), поэтому
устойчивого выигрыша нет; ни один seed не скрыт. На default seed 801 одиночный
отчёт тоже даёт формальный trigger по independent_new — это не заменяет 20-seed
gate и публикуется как шум малой выборки.

## 2. Задачи и дизайн

Новые задачи 28–37 (не встречались в v3–v5), 24 шага/фаза, 4 experience-фазы +
6 target-задач = 240 шагов у всех условий; рост архитектуры запрещён; H4 = 25
params (200 B), H8 = 49 params (392 B).

- Experience: 28 `exp_geom_e`, 29 `exp_logic_parity`, 30 `exp_tab_right`,
  31 `exp_geom_f`.
- Independent new: 32 `ind_geom2`, 33 `ind_logic_alt`, 34 `ind_tabular2`.
- Modified-surface transfer: 35 `transfer_geom2`, 36 `transfer_logic2`,
  37 `transfer_tabular2`.

**Память (переносимый компактный Prophet-совместимый JSON):**
- raw episodes (`r=1`): плоский массив `[task,phase,label,x0..x3,importance]`,
  усечение под state-бюджет фиксируется;
- compressed prototypes/facts (`r=2`): 8 квантованных (`/128`) центроидов
  phase×label по 8 i64;
- compact skill (`r=3`): 4 исполняемых линейных правила `[task,w0..w3,b]`,
  eval `sum(wi*xi)+256*b`, применяемые к unlabeled train-примерам целевой задачи.

Retrieval: useful (тот же домен) / irrelevant / conflicting (тот же домен,
инвертированная метка); lookups считаются по сравнениям кандидатов (или
применениям skill), cap на target задачу = cap × target_steps.

## 3. Extended 20 seeds (801–820, closed split3), ‰

| Условие | Transfer primary | Independent new | Old retention | Memory B | Total footprint B | Entries | Lookups | Lookups×1000/step |
|---|---:|---:|---:|---:|---:|---:|---:|---:|
| `h4_no_memory` | 839.15 | 774.60 | 664.15 | 46 | 246 | 0 | 0 | 0 |
| `h8_no_memory` | **862.20** | **789.25** | 665.00 | 46 | 438 | 0 | 0 | 0 |
| `h4_useful_raw_b600` | 795.50 | 776.80 | 649.15 | 376.6 | 576.6 | 13.1 | 103.2 | 716.3 |
| `h4_useful_raw_b1200` | 776.70 | 731.05 | 656.05 | 796.5 | 996.5 | 32.0 | 240.0 | 1666.0 |
| `h4_useful_raw_b2400` | 776.70 | 731.05 | 656.05 | 796.5 | 996.5 | 32.0 | 240.0 | 1666.0 |
| `h4_useful_proto` | 810.05 | 768.40 | 675.80 | 194.1 | 394.1 | 8 | 32.0 | 222.0 |
| `h4_useful_skill` | 785.00 | 737.30 | 653.60 | 101.8 | 301.8 | 4 | 48.0 | 333.0 |
| `h4_conflicting_proto` | 805.95 | 697.45 | 642.00 | 194.1 | 394.1 | 8 | 32.0 | 222.0 |
| `h4_useful_proto_cap0` | 839.15 | 774.60 | 664.15 | 194.1 | 394.1 | 8 | 0 | 0 |
| `h4_useful_proto_cap1` | 810.05 | 768.40 | 675.80 | 194.1 | 394.1 | 8 | 32.0 | 222.0 |
| `h4_useful_proto_cap4` | 810.05 | 768.40 | 675.80 | 194.1 | 394.1 | 8 | 32.0 | 222.0 |

**Протоколы на extended:**
- `equal_state_600_proto`: useful 810.05 vs H8 862.20 (transfer), 768.40 vs
  789.25 (independent) — ниже baseline; conflict 805.95 (полезный выше конфликта
  на 4.1‰ только по transfer, слабо); **fail**.
- `equal_state_600_raw`: 795.50/776.80 vs 862.20/789.25 — ниже; **fail**.
- `equal_state_600_skill`: 785.00/737.30 — ниже; **fail**.
- `equal_state_1200_raw` и `equal_state_2400_raw`: 776.70/731.05 — ниже; **fail**.
- `equal_params_proto` (vs H4 no-memory): 810.05 vs 839.15 transfer, 768.40 vs
  774.60 independent — ниже; **fail** (но old retention 675.8 > 664.15 — узкий
  retention-намёк).
- `equal_params_skill`: 785.00/737.30 vs 839.15/774.60 — ниже; **fail**.
- `equal_RAM_cap2`: как equal_params_proto при cap2 — **fail**.

**Fresh 804–820 (17 seed, отдельно):** `equal_params_proto` independent new
774.12 vs 769.18, conflict 803.65 < 830.47 — формально trigger; transfer
830.47 < 857.41; на полных 20 seed independent 768.40 < 774.60. Пилот 801–803
(split5): proto transfer 708.0 vs H8 722.0, independent 749.7 vs 846.7 — тоже
ниже. Таким образом единственный «положительный» свежий срез исчезает при
добавлении пилотных seed; это ограничение области, не успех.

## 4. Сжатие памяти, стоимость, retrieval cap

- **Сжатие:** raw 32 эпизода = 796.5 B; compressed prototypes = 194.1 B (в 4.1×
  меньше), compact skill = 101.8 B (в 7.8× меньше); при этом proto не хуже raw
  по quality (transfer 810.05 vs 776.70, old 675.8 vs 656.05), то есть сжатие
  выгодно по bytes, но gain всё равно ниже no-memory. При бюджете 600 B raw
  усекается с 32 до 13.1 эпизодов (18.9 отброшено) — потеря качества и
  фиксируется, и публикуется.
- **State footprint:** H8 no-memory = 438 B (392 params + 46 memory envelope) ≤
  600; H4+proto = 394 B ≤ 600 (фактически даже меньше H8); H4+skill = 302 B;
  H4+raw = 577 B (b600) / 997 B (b1200/2400). То есть proto/skill **помещаются**
  в equal-state 600, но качество не даёт gate; raw выходит за 600 при полном
  наборе.
- **Retrieval cap:** grid 0/1/2/4 lookup/target step: cap0 = 839.15 (transfer,
  без извлечения), cap1/2/4 = 810.05/768.40 (идентично, потому что 8
  прототипов укладываются в лимит cap1; cap не становится ограничителем).
  Извлечение прототипов **снижает** transfer с 839.15 до 810.05 и independent с
  774.60 до 768.40; old retention растёт 664.15 → 675.8. Cap2 неотличим от cap1/4.
- **Conflicting:** на proto transfer 805.95 vs useful 810.05 (Δ −4.1‰),
  independent 697.45 vs 768.40 (Δ −71‰), old 642.0 vs 675.8. Направление верное
  (конфликт хуже), но по transfer различие в пределах шума.
- **Cold/restore:** каждый прогон сериализует и восстанавливает snapshot модели +
  памяти, `restore_ok=1` во всех 220 прогонах; отдельный cold-process тест в
  5.9 не заявлялся (он был в 5.8).

## 5. Parity, host, hardware

- Default seed 801: raw/normalized/canonical = `12546/12546/12513`
  (wasm raw 12546, lite/more raw 12548), SHA-256
  `f62c0c8c316ec3725b375f32e45861a773ce751557071acbf78587eb50da8037`.
- Extended 801–820: raw 270934/270956/270956, normalized 270934, canonical
  257157, SHA-256
  `7abd54fb3159459f2e87ed332241471f58a9b3ca0c2f87929c36e1d7ac703594`;
  все проверки четырёх полей parity = true.
- Extended 20 seeds: 10 шардов по 2 seed, 187.6 с.
- Host default: WASM/lite/more 96.2/68.9/8645.4 ms, peak RSS 99.3/10.4/38.8 MiB,
  emit 1148.5 ms; bump baseline и chunked emitter не менялись.
- Hardware отдельно: `docs/GENERAL_AGENT_V6_HARDWARE.json` — существующий
  OpenCL GEMM probe только отдельным путём; без CUDA/Neural Core GPU-заявлений;
  старый Acer Aspire V3-771 — manual pending; текущий i7-7700K/GTX 1660 SUPER
  не old-hardware валидация.

## 6. Честный вывод

Stage 5.9 не подтвердил экономическую оправданность памяти при текущей policy:
на extended 20 seed ни compressed prototypes (194 B), ни compact skill
(102 B), ни raw episodes под 600/1200/2400 B не превзошли соответствующую
no-memory модель по transfer или independent new. Сжатие в 4–8× работает
инженерно (и даже улучшает качество относительно raw), conflicting хуже useful
по independent new, но retrieval поднимает old retention, а не transfer/new.
Отдельный свежий срез 804–820 даёт формальный плюс по independent new на
equal-params, но он не устойчив на полном 801–820; поэтому ветка масштабирования
памяти закрывается до смены retrieval/представления, как зафиксировано в
протоколе.
