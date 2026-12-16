# Stage 5 — Kenga General Agent: Transfer → Continual → Self-Improvement → Hardware

`examples/general_agent.kenga` — единый исходный файл Stage 5 без импортов и внешних
моделей/API. Один и тот же исходник исполняется в **WASM**, native **lite** и
**more-VM** с одинаковым canonical JSON-отчётом (raw-байты могут отличаться только
CRLF/LF). Stage 4/4.1 артефакты (`living_agent*.kenga`, `docs/LIVING_AGENT*.md/json`)
не изменялись.

- Компактный CI smoke: `examples/general_agent_smoke.kenga`
  (`scripts/general-smoke.sh/.cmd`, < 5 c на среду).
- Полный research-прогон: `scripts/general-research.sh/.cmd`.
- Host-бенчмарк: `scripts/general_bench.py` → `docs/GENERAL_AGENT_BENCH.json`.
- Отдельная hardware-валидация: `scripts/general-hardware.sh/.cmd` →
  `docs/GENERAL_AGENT_HARDWARE.json` (не смешивается с parity-отчётом).
- Нативный Prophet-мост: `examples/general_prophet_bridge.kenga` (lite/more only);
  переносимый Prophet-совместимый слой находится внутри `general_agent.kenga`
  и участвует в triple parity. Нативный мост **не** входит в parity-отчёт.
- Замеры: `docs/GENERAL_AGENT_BENCH.json`; отдельно `docs/GENERAL_AGENT_HARDWARE.json`.

## Общая модель и память

Общее исполнение всех этапов — компактная фиксированная сеть `i64 Q=1024`:
4 входа → H скрытых ReLU-нейронов → 1 выход, hinge margin 1024, SGD+momentum
(`lr_q=100`, `mu_q=512`), явное арифметическое округление сдвигами. Параметров
`6*H+1` (H=2 → 13, H=4 → 25, H=8 → 49); старт H=2 (кроме fixed H=8), рост H+2 до 8.
Общая версионированная JSON-память: веса, momentum, replay-буфер фиксированной
ёмкости с активной длиной, факты/эпизоды Prophet, история, checksum. Восстановление
проверяет schema/checksum/размеры массивов; повреждённый снимок отклоняется.

### Задачи Stage 5.1

| id | задача | домен | правило |
|---:|---|---|---|
| 1 | `geom_v` (источник) | geometry_2d | `y > -abs(x+300)+200` |
| 2 | `tabular_1d` | tabular_1d | `x > 100` (одномерный признак) |
| 3 | `logic_xor` | logic_bits | `(x>0) != (y>0)` |
| 4 | `logic_and` (источник) | logic_bits | `(x>0) && (y>0)` |
| 5 | `logic_composite` | logic_bits | `(x>0 && y>0) != (c0>0)` |
| 6 | `geom_combo` | geometry_2d | V-граница **и** `x>0` (новая комбинация выученных признаков) |
| 7 | `iris_binary` | iris_tabular4 | встроенный Fisher Iris, строки 51–150 (versicolor=0 / virginica=1), признаки в `[-1000,1000]`, 60/20/20 train/val/test |

Iris — бинарный поднабор (не 3-классовая задача), чтобы использовать ту же
одновыходную модель без скрытых оговорок; это явно ограничивает выводы.

**Протокол Transfer (seed 301–303, train/val/test = 16/12/20, source_epochs=8,
target_epochs=6, target threshold = 750‰ val):**
- Два source-навыка обучаются с нуля на task 1 (`geom_v`) и task 4 (`logic_and`).
- Основной источник (`primary_source`) для geometry/iris/tabular — `geom_v`,
  для logic-задач — `logic_and`; `cross_source` — источник из другого домена.
- Методы: `zero_shot` (исходная модель без обучения), `fine_tune` (все веса),
  `partial_freeze` (обучается только выходной слой), `cross_domain` (fine-tune
  из cross-source), `from_scratch` (свежая модель, те же эпохи/шаги).
- Метрики: accuracy до/после, `fine_tune_gap_vs_scratch`, `cross_domain_gap_vs_scratch`,
  `steps_to_target` (шаги обновления до первого достижения 750‰ на val, -1 если
  не достигнуто), сохранение исходного навыка (`source_skill_permille`), params,
  `model_memory_bytes`.
- **Fine-tuning называется переносом только при положительном gap vs from-scratch.**
  Нулевой/отрицательный gap честно публикуется как neutral/negative transfer.

### Замеренные результаты Transfer (среднее по 3 seed × 20 примеров)

| Задача | zero-shot | fine-tune | partial-freeze | cross-domain | from-scratch | FT gap | CD gap | verdicts (P/N/Neg) | источник до→после |
|---|---:|---:|---:|---:|---:|---:|---:|---|---:|
| `geom_combo` | 750 | 900 | 850 | 900 | 883 | +17 | +17 | 1 / 2 / 0 | 750 → 800 |
| `tabular_1d` | 833 | 967 | 967 | 950 | 950 | +17 | 0 | 1 / 2 / 0 | 833 → 850 |
| `logic_xor` | 217 | 833 | 683 | 817 | 817 | +17 | 0 | 1 / 1 / 1 | 217 → 183 |
| `logic_and` | 1000 | 1000 | 1000 | 933 | 1000 | 0 | -67 | 0 / 3 / 0 | 1000 → 1000 |
| `logic_composite` | 533 | 867 | 550 | 783 | 900 | -33 | -117 | 2 / 0 / 1 | 533 → 617 |
| `iris_binary` | 667 | 883 | 717 | 917 | 1000 | -117 | -83 | 0 / 0 / 3 | 667 → 533 |

Средние по всем задачам/seed (‰): zero-shot **667**, fine-tune **908**,
partial-freeze **794**, cross-domain **883**, from-scratch **925**.
Итог честный: **fine-tuning в среднем немного хуже from-scratch** (908 vs 925),
несмотря на отдельные положительные переносы (`geom_combo`, `logic_xor`/`composite`
на части seed). Negative transfer особенно заметен на Iris (fine-tune 883 против
1000 from-scratch; gap −117‰) и на `logic_composite` seed 303. Partial freeze
в среднем слабее полного fine-tune (794). `steps_to_target`: fine-tune достиг
цели в 17/18 случаев (среднее 20.7 шага), partial-freeze 12/18 (16.0),
cross-domain 18/18 (16.0), from-scratch 18/18 (22.2). Source skill после
fine-tune: `geom_v` 800–850, `logic_and` 1000; на Iris source skill деградирует
до 533 (ещё один признак отрицательного переноса).

## Stage 5.2 — Continual: A → B → C → A'

Фазы: **A** = `geom_v` (task 1), **B** = `logic_xor` (task 3),
**C** = `tabular_1d` (task 2), **A'** = снова `geom_v` на свежих данных
(новый seed-поток, сплиты отдельные; закрытый test фазы A хранится отдельно).
Seed 301–303, train/val/test = 16/12/20, epochs=3. Retention оценивается по
закрытым test-наборам всех уже виденных фаз, в конце — среднее по A/B/C/A'.

Контрольные группы:
1. `naive_online` — H=2, без replay;
2. `replay` — H=2, replay-буфер всех прошлых фаз;
3. `fixed_architecture` — H=8 фиксированно с самого старта + replay (контроль
   «большая фиксированная модель вместо адаптивного роста»);
4. `living` — H=2→8, replay + попытки роста H+2 с проверкой current val и
   retention-guard по прошлым фазам (split=4), откат при ухудшении;
5. `living_prophet` — то же + переносимый Prophet-совместимый слой:
   surprise-gated эпизоды, importance, консолидация фактов, приоритетный
   retrieval прошлых эпизодов вместо циклического replay (бюджет шагов тот же).

**Save/restore после каждой фазы:** для каждой группы выполняются два прогона —
continuous и segmented, где после каждой фазы состояние сериализуется в JSON,
восстанавливается (checksum, веса, momentum, replay, Prophet-память) и
продолжается обучение. Сравниваются финальная подпись состояния и итоговые
accuracy; все 15 пар прогонов (5 групп × 3 seed) дали
`equivalent_to_continuous=true` и `restored_every_phase=true`.

### Результаты Continual (среднее по 3 seed, correct из 20 на фазу)

| Группа | A | B | C | A' | final mean‰ | H final | steps | max snapshot B | growth acc/att | Prophet ep/retr | save/restore |
|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---|
| naive_online | 17.67 | 10.33 | 8.67 | 14.33 | 637 | 2.0 | 192 | 1098 | 0 / 0 | 0 / 0 | 3/3 eq |
| replay | 18.33 | 10.00 | 15.67 | 18.33 | 779 | 2.0 | 336 | 1468 | 0 / 0 | 0 / 0 | 3/3 eq |
| fixed_architecture | 18.33 | 11.33 | 17.00 | 19.00 | **820** | 8.0 | 336 | 1715 | 0 / 0 | 0 / 0 | 3/3 eq |
| living | 17.67 | 10.33 | 15.00 | 18.33 | 766 | 2.0 | 368 | 1754 | **0 / 6** | 0 / 0 | 3/3 eq |
| living_prophet | 18.00 | 10.33 | 17.00 | 17.67 | 787 | 2.67 | 368 | 5740 | **1 / 6** | 48 / 144 | 3/3 eq |

Честные наблюдения:
- `naive_online` сильно забывает прошлые фазы (C 8.67/20, среднее 637‰).
- replay поднимает retention до 779‰; фиксированная H=8 модель выигрывает
  среднее **820‰** — живой рост в этой конфигурации не превзошёл fixed architecture.
- `living`: все 6 попыток роста отклонены retention-guard (candidate не улучшал
  val или снижал guard), поэтому поведение близко к replay (766‰).
- `living_prophet`: 1 из 6 ростов принят (seed 303, H 2→4), но в среднем
  Prophet-ретрив не улучшил итог (787‰) и увеличил snapshot (5740 B из-за
  эпизодов/фактов). Это отрицательный результат для данной маленькой задачи,
  он не скрывается.
- `fixed_architecture` выше living/living_prophet по среднему retention —
  требование «growth losing to fixed model must be reported» выполнено.

## Stage 5.3 — Self-Improvement: детерминированная политика и ablations

Политика **без meta-selector / без обученного контроллера**: на каждой фазе
потока A→B→C→A' вычисляются детерминированные оценки действий
`use_memory`, `fine_tune`, `grow`, `refuse` по формуле

```
V(a) = G_new(a) - lambda * R_loss(a) - mu * C_compute(a) - nu * C_memory(a)
```

В полном режиме `lambda=1, mu=30, nu=25`; действие применяется только если
`V>0` **и** проходит retention-guard (retention по guard-наборам прошлых фаз
не снижается), иначе rollback/refuse. `use_memory` — 1 эпоха по извлечённым
эпизодам Prophet-памяти (без текущих меток), `fine_tune` — обучение на текущей
фазе с replay/наблюдением в Prophet, `grow` — H+2 + обучение, `refuse` — без
обновления. Прогнозы `G_new/R_loss` — явные формулы от текущего room/retention/
покрытия памяти, а не «магический оракул»; фактические gain/loss/стоимость
замеряются после действия.

Ablations: `no_cost` (μ=ν=0), `no_retention_guard` (λ=0, guard выключен),
`always_fine_tune` (принудительный fine-tune, guard включён), `always_grow`
(принудительный рост, guard включён), `full_policy`.

### Результаты Self-Improvement (среднее/сумма по 3 seed × 4 фазы)

| Политика | A | B | C | A' | final retention‰ | H | steps | max snapshot B | accepted/roll/ref/val-rej | actions | neg gain | ret drops |
|---|---:|---:|---:|---:|---:|---:|---:|---:|---|---|---:|---:|
| no_cost | 16.67 | 12.00 | 19.00 | 18.33 | 825 | 5.33 | 181.3 | 5421 | 8 / 2 / 2 / 2 | 3 ft, 7 grow, 2 ref | 2 | 0 |
| no_retention_guard | 17.00 | 8.67 | 16.67 | 17.00 | 741 | 2.0 | 160.0 | 5476 | 9 / 0 / 3 / 3 | 9 ft, 3 ref | 1 | 3 |
| always_fine_tune | 18.00 | 11.00 | 13.67 | 18.00 | 758 | 2.0 | 224.0 | 5488 | 8 / 4 / 0 / 0 | 12 ft | 1 | 0 |
| always_grow | 17.00 | 14.33 | 17.33 | 19.00 | **846** | 6.0 | 224.0 | 3796 | 6 / 6 / 0 / 0 | 12 grow | 1 | 0 |
| full_policy | 18.33 | 10.33 | 16.67 | 18.00 | 791 | 2.0 | **93.3** | 5542 | 6 / 1 / 5 / 5 | 3 ft, 4 mem, 0 grow, 5 ref | 0 | 0 |

Честные наблюдения:
- `full_policy` резко дешевле (93 шага против 224 у always_*), не имел
  отрицательных фактических gain и retention-drop событий, но по retention
  уступил `always_grow` (791 против 846) и `no_cost` (825).
- `always_fine_tune` показывает, что fine-tune без value-фильтра может
  ухудшать текущую accuracy (1 отрицательный фактический gain) и получает
  4 rollback из 12 решений.
- `no_retention_guard` получил 3 retention-drop события и худшую retention
  среди части политик (741) — guard реально что-то предотвращает, но
  стоимость/выгода не всегда в пользу полной политики.
- `full_policy` ни разу не выбрал `grow`: при заданных μ/ν оценка роста не
  выиграла у памяти/fine-tune/refuse; `no_cost` выбирал рост 7 раз. Это
  честный результат выбранных весов, а не подгонка под красивую таблицу.

## Переносимый Prophet-совместимый слой и нативный мост

В `general_agent.kenga` реализованы **совместимые по ролям**, но не
бит-идентичные нативному Prophet функции: `prophet_new`, `prophet_observe`
(surprise-gate по `|target-out|` + importance), `prophet_consolidate`
(прототипы фактов по phase/label), `prophet_retrieve` (L1-близость +
importance), сериализация/восстановление JSON, `prophet_summary`.
Валидация в отчёте: `ok=1`, `serialize_restore_equal=1`, 2 эпизода, 2 факта,
1 gated, 2 консолидации, 5 элементов retrieval, `serialized_bytes=422`.
Использование в continual/self-improvement видно в полях `prophet` и
`retrievals`.

Нативный мост `examples/general_prophet_bridge.kenga` использует настоящие
builtins `Memory`/`foresee`/`remember`/`consolidate`/`recall`/`surprise` и
исполняется только на lite/more (в WASM этих builtins нет). Он проверяется
отдельно в `scripts/general-smoke.sh/.cmd` и **не смешивается** с
triple-parity JSON-отчётом `general_agent.kenga`. Совпадение ролей
(episodes/facts/surprise/importance/consolidation/recall/serialize) не означает
идентичности форматов или алгоритмов.

## Raw / normalized / canonical parity

`scripts/general-research.sh` и `scripts/general-smoke.sh` вызывают
`scripts/living_parity.py` и публикуют отдельно raw/normalized/canonical байты.
Нормализация — только CRLF→LF; canonical JSON — sorted keys, compact separators.
Фактический полный research-отчёт:

| Среда | raw_bytes | normalized_bytes | canonical_json_bytes | canonical JSON SHA-256 |
|---|---:|---:|---:|---|
| WASM | 108595 | 108595 | 108565 | `c82dcab0f49ffb868f932611ab1b625fbcd35f0ab9c2fd870c86bf7947bceab7` |
| lite | 108597 | 108595 | 108565 | `c82dcab0f49ffb868f932611ab1b625fbcd35f0ab9c2fd870c86bf7947bceab7` |
| more | 108597 | 108595 | 108565 | `c82dcab0f49ffb868f932611ab1b625fbcd35f0ab9c2fd870c86bf7947bceab7` |

`all_raw_bytes_equal=false`, `all_normalized_bytes_equal=true`, `canonical_json_equal=true`; SHA-256 `c82dcab0f49ffb868f932611ab1b625fbcd35f0ab9c2fd870c86bf7947bceab7`. Небольшая разница raw-размеров — только CRLF/LF.

Компактный smoke (`examples/general_agent_smoke.kenga`): WASM raw 509,
lite/more raw 511, normalized 509, canonical JSON 473 байта, SHA-256
`8f96f66c808bd63b628a330ef6bf8f4251195eb87354d440938e0ac4535a5291`.
Время smoke: lite 0.013 c, more 0.703 c, WASM emit 0.312 c + Node run 0.082 c
(каждая среда укладывается в бюджет < 5 c; полный smoke-скрипт с native
Prophet bridge — ~1.7 c).

## Stage 5.4 — Hardware validation (отдельно от parity)

### CPU reference (текущая машина, НЕ old hardware)

`docs/GENERAL_AGENT_BENCH.json` — реальные измерения полного
`general_agent.kenga` на Windows 11 x64, Intel Core i7-7700K (8 logical CPU),
32 GiB RAM, Python 3.14.2, Node.js. Компиляция (`emit_ms`) измеряется отдельно;
WASM-эмиттер теперь использует memory 8192 pages = 512 MiB bump-heap
(см. `docs/WASM.md`): полный Stage 5-отчёт в WASM требует ~419 MiB (438.9 МБ) из-за
bump-аллокатора без GC при сериализации снимков; это честная цена и она
видна в peak RSS.

| Среда | wall_ms | peak RSS MiB | raw bytes | normalized bytes | canonical JSON bytes |
|---|---:|---:|---:|---:|---:|
| wasm | 243.202 | 457.785 | 108595 | 108595 | 108565 |
| lite | 357.437 | 38.703 | 108597 | 108595 | 108565 |
| more | 123692.579 | 159.590 | 108597 | 108595 | 108565 |

`wasm_emit.emit_ms = 2029.6` (полный emit, измерен отдельно; memory 8192 pages = 512 MiB). Полный прогон more-VM занимает 123.693 c — существенно медленнее lite/WASM. SHA-256 всех трёх одинаков.

| Probe | Среда | count | wall_ms | startup_ms | kernel_ms | ns/op | throughput ops/s | peak RSS MiB |
|---|---|---:|---:|---:|---:|---:|---:|---:|
| train | wasm | 100000 | 96.164 | 60.036 | 36.128 | 361.28 | 2767936.2 | 38.543 |
| train | lite | 100000 | 462.600 | 8.929 | 453.671 | 4536.71 | 220424.1 | 4.648 |
| train | more | 1500 | 875.331 | 65.009 | 810.322 | 540214.67 | 1851.1 | 7.742 |
| infer | wasm | 300000 | 94.649 | 65.760 | 28.889 | 96.30 | 10384216.0 | 38.363 |
| infer | lite | 300000 | 707.492 | 12.891 | 694.601 | 2315.34 | 431902.0 | 4.613 |
| infer | more | 10000 | 1440.193 | 29.991 | 1410.202 | 141020.20 | 7091.2 | 6.195 |

Вывод probes: `train` `GEN_TRAIN_PROBE=100000:53:100000` (wasm/lite) и `GEN_TRAIN_PROBE=1500:86:1500` (more); `infer` `GEN_INFER_PROBE=88169:300000` (wasm/lite) и `GEN_INFER_PROBE=2940:10000` (more). Значения — фактические замеры; startup вычтен.

### GPU / OpenCL — отдельный путь, без CUDA и без влияния на parity

Проверен существующий путь: `kenga/emit/rt_matmul_cl.kenga` +
`bootstrap/generated/rt_matmul_cl.inc.c` (Windows dynamic `OpenCL.dll`,
GEMM `t_matmul`); в `kenga/README.md` он помечен как leftover emit и **не
интегрирован** в lite/more/emit-wasm агента. Новый CUDA backend не добавлялся;
семантика и parity агента не менялись. Отдельно скомпилированный probe
(`scripts/general_hardware_opencl_probe.c`) вызывает существующий
`tl_gemm_cl` и сверяет с CPU-эталоном:

- GTX 1660 SUPER, драйвер 610.88, OpenCL.dll 3.0.6.0, `nvidia-smi` доступен;
- `size=64 reps=20`: CPU 3.07 ms, GPU 150.0 ms (первый вызов включает
  инициализацию OpenCL), `used_gpu=1`, max_abs_err=0;
- `size=128 reps=5`: CPU 8.38 ms, GPU 3.17 ms (после прогрева), max_abs_err=0;
- `nvidia-smi` snapshot (реальные счётчики, мгновенные, не интеграл энергии):
  `NVIDIA GeForce GTX 1660 SUPER, 610.88, 6144 MiB, 31.32 W, 32 C, 13 %`.
  Интегрированная энергия не измерялась и не выдумывалась.
- Все эти GPU-числа относятся только к существующему GEMM OpenCL probe;
  **агент MLP на GPU не исполнялся**, parity-отчёт GPU не затрагивает.

### Old Acer Aspire V3-771 — manual pending, без SSH

Доступа по SSH к старому Acer Aspire V3-771 нет; в `docs/GENERAL_AGENT_HARDWARE.json`
статус `manual_run_required`, `validation_claimed=false`. Результаты
i7-7700K/GTX 1660 SUPER **никогда** не выдаются за валидацию старого ноутбука.
Для ручного воспроизводимого прогона на нём (после копирования репозитория или
release-архива вручную) выполнить:

```bash
# Windows: bootstrap\build.cmd затем scripts\general-hardware.cmd
bash scripts/general-hardware.sh
# сохранить docs/GENERAL_AGENT_HARDWARE.json как docs/GENERAL_AGENT_HARDWARE_OLD_ACER.json
# и отдельно: bash scripts/general-smoke.sh ; bash scripts/general-research.sh
# полный CPU-бенчмарк на старом ноутбуке (не перезаписывая файлы текущей машины):
python scripts/general_bench.py --json-out docs/GENERAL_AGENT_BENCH_OLD_ACER.json
```

Только после ручного запуска на Acer и копирования его собственного JSON можно
будет заполнить old-hardware колонку; до тех пор она остаётся pending.

## Ограничения и честность

- n=3 seed — пилот; средние и различия описательные, без заявления
  статистической значимости.
- Задачи маленькие синтетические + бинарный поднабор Iris; это не бенчмарк
  общего интеллекта и не замена большим датасетам.
- Fine-tuning не назван переносом там, где нет выигрыша vs from-scratch;
  neutral/negative transfer, провал partial-freeze, проигрыш living
  фиксированной архитектуре, ухудшение living_prophet и невыбор grow полной
  политикой опубликованы как есть.
- WASM bump allocator не освобождает память; поэтому Stage 5 поднял memory
  эмиттера до 512 MiB (и это видно в RSS/памяти). Компактный smoke мал и
  быстр, но использует тот же эмиттер.
- `more-VM` остаётся существенно медленнее lite; все замеры wall-clock/RSS
  реальные, без экстраполяций.
