# Stage 5.9 — Memory Economics: протокол (до кода)

Статус: протокол фиксируется до реализации. Отдельный артефакт
`examples/general_agent_v6.kenga`; исторические v1–v5 и Stage 4/4.1/5/5.5/5.6/5.7/5.8
не изменяются. Native Model M3-B ведётся отдельной веткой `lm-poc-m3b` и с 5.9
не смешивается.

## 1. Вопрос и критерий

При **фиксированном** бюджете (params / RAM / total state) даёт ли память
измеримый gain на retention/transfer, и окупается ли она? Если нет — при текущей
policy память не оправдана, масштабирование памяти закрывается до смены
retrieval/представления.

## 2. Новые задачи (не встречавшиеся в v3–v5)

24 шага/фазу, память наблюдает только train 4 experience-фаз; архитектура не
растёт; fixed-point i64 MLP H4 (25 params, 200 B) / H8 (49 params, 392 B).

**Experience-фазы (накопление памяти, 4 задачи):**
28 `exp_geom_e` (`y > -abs(x-150)+420`), 29 `exp_logic_parity`
(`(x+y+c0+c1)%2==1`), 30 `exp_tab_right` (`x>250`), 31 `exp_geom_f`
(`y > -abs(x+120)+430`).

**Independent new (3):** 32 `ind_geom2` (`y > -abs(x-600)+260`), 33 `ind_logic_alt`
(`(x+y+c1)%2==1`), 34 `ind_tabular2` (`x>420`).

**Modified-surface transfer (3):** 35 `transfer_geom2` (`y > -abs(x-300)+480`),
36 `transfer_logic2` (majority of `y,c0,c1`), 37 `transfer_tabular2` (`y>-200`).

Primary-метрика — `transfer_primary_permille` (среднее задач 35–37);
`independent_new_permille` (32–34) и `old_retention_permille` (28–31) отдельно.
Total steps = 4*24 + 6*24 = 240 у всех условий.

## 3. Представления памяти

Переносимый Prophet-совместимый JSON-слой, только компактные короткие ключи:

1. **raw episodes** (`r=1`): плоский массив эпизодов `[task,phase,label,x0..x3,importance]`;
   усечение под бюджет фиксируется (`truncated`).
2. **compressed facts/prototypes** (`r=2`): по одному квантованному (`/128`)
   центроиду на phase×label (8 записей по 8 i64), `consolidations`.
3. **compact skill** (`r=3`): на задачу-источник — исполняемое линейное правило
   `[task,w0,w1,w2,w3,b]` (квантованные веса из разности центроидов), eval
   `score = sum(wi*xi)+256*b`; применение к unlabeled train-примерам целевой
   задачи даёт memorized pseudo-items. Это правило-программа, а не сырой эпизод.

Retrieval-корзины: `useful` (тот же домен), `irrelevant` (другой домен),
`conflicting` (тот же домен, инвертированная метка). Обязательно
`useful > conflicting` на той же метрике. Каждая candidate comparison (или
применение skill к примеру) считается lookup'ом; лимит lookups на target задачу =
cap * target_steps, fixed calls = 1/retrieval target task.

## 4. Бюджеты и условия

- **Equal total state budget:** 600 / 1200 / 2400 B; total footprint =
  `params_bytes_logical + memory_bytes`. H4+память усекается/выбирается под
  остаток бюджета; H8 no-memory = 392+memory(empty) ≤ 600; для бюджета 1200/2400
  его состояние остаётся 600 (неиспользованный бюджет фиксируется).
  Сравнения: H4+useful_rep vs H8 no-memory на каждом бюджете.
- **Equal params:** H4+useful vs H4 no-memory (25 params у обоих).
- **Equal RAM / retrieval cap:** сетка cap `0/1/2/4` lookup на target step
  (общий лимит calls фиксирован), публикуются lookups/step, calls, размер памяти
  и качество под cap.
- Условия (11): `h4_no_memory`, `h8_no_memory`, `h4_useful_raw_b600`,
  `h4_useful_raw_b1200`, `h4_useful_raw_b2400`, `h4_useful_proto` (budget 600,
  cap2), `h4_useful_skill` (budget 600, cap2), `h4_conflicting_proto` (budget 600,
  cap2), `h4_useful_proto_cap0`, `h4_useful_proto_cap1`, `h4_useful_proto_cap4`.

## 5. Seeds, parity, gate

- **Pilot:** seeds **801–803**, только validation split5; closed split3 не читается.
- **Extended:** seeds **801–820** closed split3, шарды по 2 seed; fresh subset
  **804–820** публикуется отдельно; ни один seed не скрывается.
- Основной parity-отчёт — один исходник WASM/lite/more, четыре независимых поля
  (`raw_bytes`, `normalized_bytes`, `canonical_json_bytes`, `canonical_sha256`);
  baseline 512 MiB/chunked emitter не меняются.
- **Gate 5.9:** хотя бы в одном equal-budget протоколе (equal state 600/1200/2400,
  equal params, или equal RAM/cap2) `H4+useful >= соответствующего no-memory` по
  transfer **или** independent new, **и** `useful > conflicting` на той же метрике,
  **и** полный cost_report (memory_bytes, total footprint, checkpoint, retrieval
  calls/lookups, wall) в бюджете. Только на extended 20 seed; пилот не закрывает
  gate. Если gate не выполнен — фиксируется «память при текущей policy не
  оправдана». Grammar/ML-фреймворки/LLM не используются.

## 6. Ограничения

- Hardware отдельно: существующий OpenCL GEMM probe только отдельным путём,
  без CUDA/Neural Core GPU-заявлений; старый Acer Aspire V3-771 — manual pending.
- M3-B repair-loop и Prophet-интеграция в 5.9 не заявляются.
