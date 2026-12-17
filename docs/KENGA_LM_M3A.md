# Kenga Native Model — M3-A Functional Learning (ветка `lm-poc-m3`)

Отдельная ветка/worktree `lm-poc-m3` от `lm-poc-m2`; Stage 5.8 Experience
Transfer, Stage 5.6/5.7 и M1/M2 не изменяются. Native Model и Kenga Agent
Intelligence не смешиваются. Протокол до кода: `docs/KENGA_LM_M3A_PROTOCOL.md`.

## 1. Цель и критерий

Не улучшать loss LM, а получить **held-out `pass@1 > 0`** на коротких
исполняемых программах из закрытого Kenga-подмножества. Успех не считается
запоминанием train: held-out программы не входят в train, каждая генерация
реально исполняется через `kenga-lite run --lite` с тестовым harness.

**Итог M3-A: критерий выполнен — held-out `pass@1 = 0.10` (2/20).**
Но результат узкий: решены 2/12 новых комбинаций `(template, K)` для виденных
шаблонов T1–T4; новые шаблоны T5/T6 — 0/8; validation — 0/4. Это минимальный
положительный сигнал работоспособности замкнутого контура «токены → чистая
генерация → исполнение → проверка», а не полезная кодогенерация.

## 2. Мини-DSL и сплиты

Все программы — корректные Kenga-функции:

```
fn solve(a: i64, b: i64) -> i64 { return EXPR; }
```

Шаблоны: T1 `a + b + K`, T2 `a - b + K`, T3 `a * b + K`, T4 `a + K * b`;
held-out новые шаблоны T5 `a + b * K`, T6 `a - K * b`; `K ∈ 0..9`.

- **Train:** 24 задачи — T1–T4, кроме val и held-out test комбинаций.
- **Validation:** 4 задачи `(T1,1),(T2,2),(T3,4),(T4,0)` — только контроль,
  в train/test не входят.
- **Held-out test:** 20 задач — 12 новых комбинаций `(template,K)` для T1–T4
  (по 3 на шаблон) + 8 задач новых шаблонов T5/T6 (`K ∈ {1,4,7,9}`).
- Train/val/test попарно не пересекаются (проверено в
  `docs/KENGA_LM_M3A_RESULTS.json`).

## 3. Токенизатор, модель, генерация

- Собственный закрытый словарь из 25 токенов: PAD, T1–T6, цифры D0–D9,
  `a`, `b`, `+`, `-`, `*`, `;`, `}`, SEP. Encode/decode — явное отображение;
  `generated_expr` в отчёте сверяется с независимым декодером runner'а.
- Модель: Kenga-native context-window neural LM — embeddings `V=25 × D=6`,
  контекст `C=12`, один hidden-слой `H=32` (ReLU), softmax-голова;
  **3311 параметров**.
- Prompt: `[T_i, D_K, SEP]`; target: 7 токенов выражения. Обучение: 6000 SGD
  шагов, lr=0.05, loss только по target-токенам, train-задачи only.
- Генерация: **чистый greedy argmax по softmax без grammar-mask**, 7 токенов;
  никакого поиска по train/LLM/ML-фреймворков.
- Checkpoint: fixed-point JSON (`minds/_kenga_lm_m3a/m3a_ckpt.json`); lite/more
  infer загружают его; более slow more-VM используется только для infer.

## 4. Измеренные результаты

| Метрика | Значение |
|---|---:|
| train loss | 0.121463 |
| val loss | 0.615902 |
| held-out test loss | 0.929351 |
| initial 100-step mean loss | 2.85729 |
| train tasks / val / held-out | 24 / 4 / 20 |
| held-out solved (реально исполнено) | **2 / 20** |
| held-out `pass@1` | **0.10** |
| held-out `exact_match` | 0.10 |
| val solved | 0 / 4 |
| held-out seen-template combos T1–T4 | 2 / 12 |
| held-out new templates T5/T6 | 0 / 8 |

Решённые held-out примеры: `(T2, K=8)` → `a - b + 8`, `(T3, K=3)` →
`a * b + 3`; обе программы скомпилированы и прошли 4 тестовых вызова
(`solve(3,4)`, `solve(-2,5)`, `solve(0,0)`, `solve(7,-3)`), exit 0, stdout
совпал с эталонной семантикой.

Wall-time: lite train **~5.5 с**, lite infer **~0.26 с**, more-VM infer
**~18.0 с**. Checkpoint restore: lite/more infer loss близок (<1e-3) и
сгенерированные токены test-задач совпадают между train, lite infer и more
infer. Все реальные исполнения 20/20 test-задач и 4/4 val-задач выполнены;
`ok=true` по всем проверкам
`docs/KENGA_LM_M3A_RESULTS.json`.

## 5. Честные ограничения

- Pass@1=0.10 — минимальный сигнал; на новых шаблонах T5/T6 и validation
  модель не обобщает (0/8 и 0/4). Это не доказательство полезной
  кодогенерации и не M3-C.
- Константа `K` копируется/предсказывается только для части unseen-комбинаций;
  train loss 0.12 против test 0.93 показывает переобучение на 24 train-задачах.
- M3-B (repair по stderr/exit, повторный запуск) и M3-C (сохранение успешных
  решений через Prophet) в M3-A не реализованы и не заявляются.
- Старый Acer Aspire V3-771 — manual pending; GPU/Neural Core не
  используются; внешние ML-фреймворки/LLM не используются.
- Stage 5.8 Experience Transfer в main не смешивается с Native Model M3-A.
