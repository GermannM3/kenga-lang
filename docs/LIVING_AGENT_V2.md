# Stage 4.1 — Kenga Living Intelligence: методологическая коррекция

`examples/living_agent_v2.kenga` — отдельный протокол Stage 4.1. Исторический
Stage 4 (`examples/living_agent.kenga`, `docs/LIVING_AGENT.md`,
`docs/LIVING_AGENT_BENCH.json`) **не изменён** и остаётся воспроизводимым
артефактом; его результаты не смешиваются с новыми.

## Что исправлено в Stage 4.1

1. **`A_guard` отделён от `A_test`.**
   - `A_guard` — phase-A split=4, 32 сбалансированных примера; используется
     **только** для acceptance/rollback кандидатов роста (retention-guard).
   - `A_test` — phase-A split=3, 48 примеров; полностью закрыт для обучения,
     replay и любых решений адаптации. Используется только в финальной оценке
     отчёта (включая accuracy A до drift — report-only, без влияния на решения).
   - `B_val` (split=2, 24) по-прежнему используется для plateau/acceptance;
     `B_test` (split=3, 48) — только для финального отчёта.
   - В истории адаптаций `living_agent_v2` поля `retention_before/after`
     означают именно `A_guard`; финальный закрытый `A_test` публикуется
     отдельно как `retention_a`.
2. **Свежие seed 201–205.** Протокол, гиперпараметры и seed заморожены до
   прогона; пилотная разработка шла на seed 1–5 и в отчёт не входит.
3. **Raw / normalized / canonical bytes.** Parity-скрипты и host-бенчмарк
   публикуют отдельно реальные размеры вывода каждой среды (`raw_bytes`),
   размеры после минимальной нормализации CRLF→LF (`normalized_bytes`) и
   размер/ SHA-256 canonical JSON (sorted keys, compact separators). Никакие
   различия новых строк не скрываются.
4. **Остальная модель и бюджеты повторяют Stage 4 без изменений:**
   `i64` Q=1024 MLP 2→H→1 ReLU, hinge margin 1024, SGD+momentum (`lr_q=100`,
   `mu_q=512`), старт `H=2`, рост `H+2` до scratch-лимита 8, max params 4096,
   replay capacity 256, max history 32, max snapshot 262144 байт, те же 4
   контрольные группы (`baseline`, `online`, `replay`, `living`), те же фазы
   A/B, те же 8/10 эпох и 3 кандидатные эпохи, правило принятия кандидата
   (улучшение B_val или >1% снижение loss при равной accuracy; retention-guard
   не ниже incumbent).

## Протокол и данные

- Phase A (left domain `x<=0`): V-граница `label = 1`, если
  `y > -abs(x+500)+250`.
- Phase B (right domain `x>=0`, concept drift): XOR-граница
  `label = 1`, если `(x>500) != (y>0)`.
- Отдельные PRNG seed/split для всех наборов; replay хранит только phase-A
  train (32 примера). `A_guard` (32) и закрытый `A_test` (48) генерируются
  разными split-кодами.
- Снимок памяти — версионированный JSON с `schema_version=1`,
  `model_version=1`, `facts.protocol_version=2`, architecture, weights,
  momentum, replay_buffer, facts, metrics, adaptation_history, checksum;
  валидация отклоняет truncated / wrong version / missing fields / limits /
  bad replay / checksum mismatch. `run_validation_tests` проверяет все эти
  отказы; полный и промежуточный снимки восстанавливаются в каждом run.

### Команды

```bash
# быстрый CI smoke (1 seed, 4 контроля + accept/rollback, < 5 c/среда)
bash scripts/living-v2-smoke.sh       # scripts\living-v2-smoke.cmd

# полный research run (5 seeds 201-205 x 4 группы)
bash scripts/living-v2-research.sh    # scripts\living-v2-research.cmd

# host benchmark Stage 4.1
python scripts/living_bench.py --example examples/living_agent_v2.kenga \
  --benchmark-name living_agent_v2_host --json-out docs/LIVING_AGENT_V2_BENCH.json
```

Новые файлы Stage 4.1: `examples/living_agent_v2.kenga`,
`examples/living_agent_v2_smoke.kenga`, `docs/LIVING_AGENT_V2.md`,
`docs/LIVING_AGENT_V2_BENCH.json`, `scripts/living-v2-*`,
`scripts/living_parity.py`.

## Результаты Stage 4.1 (5 seeds 201–205 × 4 группы)

Сводка (композитные accuracy по 240 примерам на группу; retention закрытого
`A_test` — 240, retention `A_guard` — 160):

| Группа | Acc A до drift (closed) | Retention A_test (closed) | Retention A_guard | Acc B (closed) | Σ steps | params mean/max | hidden max | adaptations |
|---|---:|---:|---:|---:|---:|---:|---:|---:|
| baseline | 550‰ (132/240) | 550‰ (132/240) | 531‰ (85/160) | 529‰ (127/240) | 0 | 9 / 9 | 2 | 0 / 0 |
| online | 842‰ (202/240) | 688‰ (165/240) | 669‰ (107/160) | 671‰ (161/240) | 2880 | 9 / 9 | 2 | 0 / 0 |
| replay | 842‰ (202/240) | 842‰ (202/240) | 825‰ (132/160) | 604‰ (145/240) | 4480 | 9 / 9 | 2 | 0 / 0 |
| **living** | 842‰ (202/240) | **963‰ (231/240)** | **931‰ (149/160)** | **754‰ (181/240)** | 6592 | 20 / 25 | 6 | **7 / 11** |

По seed (closed A_test / A_guard / B_test из 48/32/48; финальный `H`; accepted/attempts):

| seed | baseline test/guard/B | online test/guard/B | replay test/guard/B | living test/guard/B | living H | acc/att |
|---:|---:|---:|---:|---:|---:|---:|
| 201 | 24 / 16 / 24 | 46 / 30 / 31 | 46 / 29 / 24 | 47 / 30 / 36 | 6 | 2 / 3 |
| 202 | 41 / 26 / 28 | 24 / 16 / 31 | 46 / 27 / 27 | 46 / 27 / 27 | 2 | 0 / 3 |
| 203 | 25 / 17 / 32 | 43 / 26 / 33 | 45 / 29 / 32 | 46 / 30 / 41 | 4 | 1 / 1 |
| 204 | 24 / 16 / 25 | 28 / 19 / 34 | 41 / 31 / 31 | 45 / 32 / 42 | 6 | 2 / 2 |
| 205 | 18 / 10 / 18 | 24 / 16 / 32 | 24 / 16 / 31 | 47 / 30 / 35 | 6 | 2 / 2 |

Парные разности по 5 seed (среднее ± SD по примерам; closed A_test / B_test из 48):

- living − online: retention **+13.2 ± 10.5 из 48 (+27.5 п.п.)**, B
  **+4.0 ± 4.95 (+8.3 п.п.)**; на seed 202 B на 4 примера ниже online;
- living − replay: retention **+5.8 ± 9.73 (+12.1 п.п.)**, B
  **+7.2 ± 5.07 (+15.0 п.п.)**; B не хуже replay на всех 5 seed;
- living − baseline: retention **+19.8 ± 8.9 (+41.2 п.п.)**, B
  **+10.8 ± 7.43 (+22.5 п.п.)**.
- По `A_guard`: living − replay **+3.4 ± 5.94 из 32 (+10.6 п.п.)**,
  living − online **+8.4 ± 6.11 (+26.2 п.п.)**.

Честные наблюдения:

- seed 202: все 3 попытки роста отклонены (`H` остался 2), Living совпал с
  Replay (guard 27, B 27); это нормальное поведение механизма;
- 7 из 11 попыток приняты, 4 отклонены с откатом; детальная история — в
  `report_json` и `docs/LIVING_AGENT_V2_BENCH.json`;
- n=5 — пилот; эффекты описательные, без заявления о доказанной
  статистической значимости;
- `A_guard` и закрытый `A_test` дают разные абсолютные числа (разные split
  seed), но направление эффекта сохраняется; это как раз показывает, почему
  смешивать их в одном acceptance-наборе было методологически неверно.

## Raw / normalized / canonical parity bytes

`scripts/living-v2-smoke.sh` и `scripts/living-v2-research.sh` вызывают
`scripts/living_parity.py` и печатают JSON с тремя числами на среду:
`raw_bytes`, `normalized_bytes`, `canonical_json_bytes` + SHA-256 canonical
JSON. Нормализация — только CRLF→LF; canonical JSON — `json.dumps` с
отсортированными ключами и компактными разделителями. В отчёте ниже — фактические
значения этого прогона (WASM-вывод использует LF, lite/more на Windows — CRLF,
поэтому raw-размеры отличаются, normalized и canonical совпадают):

| Среда | raw_bytes | normalized_bytes | canonical_json_bytes | canonical JSON SHA-256 |
|---|---:|---:|---:|---|
| WASM | 27681 | 27681 | 24865 | `6f8dfb38e01dace61b563cab94b50e4ac14827160f91c23702e5459df6897837` |
| lite | 27689 | 27681 | 24865 | `6f8dfb38e01dace61b563cab94b50e4ac14827160f91c23702e5459df6897837` |
| more | 27689 | 27681 | 24865 | `6f8dfb38e01dace61b563cab94b50e4ac14827160f91c23702e5459df6897837` |

`all_raw_bytes_equal=false`, `all_normalized_bytes_equal=true`, `canonical_json_equal=true`; вся тройка даёт один SHA-256 `6f8dfb38e01dace61b563cab94b50e4ac14827160f91c23702e5459df6897837`. Быстрый v2 smoke:
WASM raw 1920 / lite,more raw 1922; normalized 1920 у всех; canonical JSON 1881 байт, SHA-256 `e28590c095623ba9deb40c41b34984c0a8194c931640b51e2dede056df430742`.

Проверено также `scripts/living-v2-research.sh` с закэшированным `KENGA_LIVING_V2_HEX` (тот же canonical SHA-256, все три среды) и host-бенчмарк ниже (независимый emit и прогон).

## Host benchmark Stage 4.1

Фактические измерения `scripts/living_bench.py` (машина: Windows 11 x64,
Intel Core i7-7700K, 32 GiB RAM, Python 3.14.2, Node.js host для WASM).
Сырые данные — `docs/LIVING_AGENT_V2_BENCH.json`.

### Полный эксперимент `living_agent_v2.kenga` (5 seeds × 4 группы)

| Среда | wall_ms | peak RSS MiB | raw bytes | normalized bytes | canonical JSON bytes |
|---|---:|---:|---:|---:|---:|
| wasm | 89.506 | 53.820 | 27681 | 27681 | 24865 |
| lite | 188.483 | 5.977 | 27689 | 27681 | 24865 |
| more | 18045.004 | 46.094 | 27689 | 27681 | 24865 |

`wasm_emit.emit_ms = 116613.3` (полный emit не переиспользован). Во всех трёх средах сводки групп совпадают (canonical JSON equal).

### Изолированные fixed-point probes (тот же kernel, что в `living_probe_*`)

| Probe | Среда | count | wall_ms | startup_ms | kernel_ms | ns/op | peak RSS MiB |
|---|---|---:|---:|---:|---:|---:|---:|
| train | wasm | 200000 | 79.383 | 57.924 | 21.459 | 107.29 | 37.598 |
| train | lite | 200000 | 926.321 | 9.574 | 916.747 | 4583.74 | 4.645 |
| train | more | 3000 | 1256.977 | 84.373 | 1172.604 | 390868.00 | 7.656 |
| infer | wasm | 500000 | 80.133 | 65.029 | 15.104 | 30.21 | 37.699 |
| infer | lite | 500000 | 910.612 | 23.088 | 887.524 | 1775.05 | 4.609 |
| infer | more | 20000 | 2973.683 | 30.240 | 2943.443 | 147172.15 | 6.094 |

Вывод probes: `train` — `TRAIN_PROBE=200000:-30:200000` (lite/WASM) и `TRAIN_PROBE=3000:-30:3000` (more); `infer` — `INFER_PROBE=0:500000` (lite/WASM) и `INFER_PROBE=0:20000` (more). Это реальные измеренные значения, не нормализованные под ожидания.

Примечания:

- как и в Stage 4, WASM/Node RSS включает процесс Node.js; lite/more — отдельные
  процессы;
- raw и normalized размеры полного вывода публикуются в
  `docs/LIVING_AGENT_V2_BENCH.json` (`raw_output_bytes`,
  `normalized_output_bytes`, `canonical_json_bytes`,
  `canonical_json_sha256`); raw-размеры lite/more и WASM отличаются только
  переводами строк;
- полный emit `living_agent_v2.kenga` занимает ~116.6 секунд — это стоимость
  чисто-кенговского эмиттера на большом исходнике, отдельная задача
  оптимизации компилятора; быстрый smoke эмитится ~1.6 с и укладывается в
  бюджет < 5 с на среду;
- old-CPU и GPU-замеры в этом проходе не подменяются текущей машиной; для
  железа подготовлены отдельные воспроизводимые прогоны и честные пометки.

## Ограничения и связь со Stage 5

Stage 4.1 исправляет методологию, но остаётся тем же маленьким синтетическим
2D-экспериментом с одной MLP. Stage 5 (`examples/general_agent.kenga`) проверяет
перенос, continual-обучение и self-improvement на разных задачах, с общей
памятью, переносимым Prophet-совместимым слоем и отдельным нативным
Prophet-мостом; старые артефакты Stage 4 / 4.1 при этом не переписываются.
