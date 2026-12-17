# Kenga Native Model — M2 PoC (byte-level BPE, 3 архитектуры, code tasks)

Статус: **M2 PoC выполнен в отдельной ветке/worktree `lm-poc-m2`** (от
`lm-poc-m0-m1`); Stage 5.6/5.7 и M1-артефакты не изменялись и не смешиваются.
Протокол M2: `docs/KENGA_LM_M2_PROTOCOL.md`.

## 1. Что реализовано

- **Byte-level BPE на Kenga** (`examples/ml/kenga_lm_m2.kenga`): 64 мержа на
  train-префиксе 2048 байт, словарь **320** токенов (256 байт + 64 мержа);
  собственный encode/decode через `bytes255.bin` (обход NUL-терминации
  `read_file`), проверен roundtrip на raw UTF-8 train/val/closed-test
  (включая русский текст): **1/1/1**; сжатие train **2.5 байта/токен**.
- **Корпус v2:** raw UTF-8 без ASCII-нормализации, собственные файлы репозитория
  (MIT), дедупликация SHA-256, файловые сплиты по `hash("v2:"+path)%10`:
  **train 297 файлов / 2 241 549 B**, **val 32 / 262 227 B**,
  **closed_test 41 / 221 224 B**; манифест
  `docs/KENGA_LM_CORPUS_V2_MANIFEST.json`; M1-манифест сохранён отдельно.
- **Три архитектуры на одном корпусе/BPE/сплитах/бюджете** (`D=16`, context=4,
  480 train-токенов × 3 эпохи = **1440 шагов**, lr=0.05, CPU-first lite):
  `small_transformer` (causal self-attention последнего запроса с фиксированными
  Q/K-проекциями; обучаются embeddings и softmax-голова; Q/K учитываются в
  total_params отдельно),
  `state_space_recurrent` (`h_t = 0.75*h_{t-1} + E[id_t]`; embeddings+голова),
  `kenga_structured_retrieval` (разреженная хеш-таблица 1024×16 + голова;
  capacity/active раздельно).
- **Checkpoint/восстановление** для каждой архитектуры (fixed-point JSON ints
  scale 1e6) и lite/more inference/generation; `restore_ok=1` везде.
- **5 закрытых code-задач** (3 Python + 2 Kenga), не входящих в train:
  `py_add`, `py_square`, `py_is_even`, `kenga_add`, `kenga_square`;
  продолжение генерируется моделью (12 BPE-токенов, детерминированный sampled
  seed), затем runner реально исполняет собранный файл (`python` для Python,
  `kenga-lite run --lite` для Kenga) и проверяет тест; публикуются
  `pass@1`, `exact_match`, ошибки и точные байты (hex/ascii).
- Оркестрация: `scripts/prepare_kenga_lm_corpus_v2.py`,
  `scripts/kenga_lm_m2_runner.py`, `scripts/kenga-lm-m2.sh/.cmd`; результаты —
  `docs/KENGA_LM_M2_RESULTS.json`.

## 2. Фактические результаты

### 2.1 Loss/perplexity и параметры (lite CPU, 1440 шагов)

| Архитектура | train loss / ppl | val loss / ppl | closed_test loss / ppl | trainable / total params | active values | checkpoint B |
|---|---:|---:|---:|---:|---:|---:|
| `small_transformer` | 4.8548 / 128.36 | 5.6434 / 282.43 | 4.9268 / 137.94 | 10 560 / 11 072 | 11 072 | 66 086 |
| `state_space_recurrent` | 4.7566 / 116.35 | 5.6384 / 281.01 | 4.8308 / 125.31 | 10 560 / 10 560 | 10 560 | 66 865 |
| `kenga_structured_retrieval` | 4.8540 / 128.25 | 5.6432 / 282.37 | 4.9274 / 138.03 | 5 440 / 21 824 | 11 376 (371 bucket) | 73 659 |

Infer-префикс 32 токена (совпадает lite/more): val/test loss —
transformer 5.245594/4.741884, recurrent 5.261914/4.627948,
structured 5.245330/4.743052. M2 намеренно не масштабирует параметры:
все архитектуры компактные (~10–22k), сравнение представлений на равном
бюджете, не заявление о большой LLM.

### 2.2 Code-задачи (реальное исполнение)

| Архитектура | exact_match | pass@1 | исполнено задач |
|---|---:|---:|---:|
| `small_transformer` | 0.0 | 0.0 | 5/5 |
| `state_space_recurrent` | 0.0 | 0.0 | 5/5 |
| `kenga_structured_retrieval` | 0.0 | 0.0 | 5/5 |

Все 15 продолжений реально собраны в файлы и запущены (Python/Kenga); ни одно
не прошло тест и не совпало с ожидаемым. Примеры сгенерированных строк
(`completion_ascii`) — бессвязные символы; это честный отрицательный результат
малого бюджета/архитектур M2, а не скрывается. При этом сами задачи, harness,
исполнение и метрики работают и воспроизводимы.

### 2.3 Генерация текста и lite/more согласованность

Sampled-генерация 24 токена из `fn main` (lite) даёт неосмысленные, но
непустые последовательности; more-VM для code-задач (8 токенов) побайтово
совпадает с lite infer; lite infer loss совпадает с more (delta < 0.01),
различие full-train и infer loss объясняется разным числом eval-токенов (64 vs 32).

### 2.4 Время (host, i7-7700K, CPU-only, без GPU)

- lite full (BPE + 3 архитектуры training/eval/checkpoint/generation):
  **14 636.7 ms**;
- lite infer (3 checkpoint load + eval + code gen): **552.0 ms**;
- more-VM infer: **43 544.3 ms** (~43.5 c; более медленный VM, обучение не на нём).

## 3. Проверки (`docs/KENGA_LM_M2_RESULTS.json`)

`tokenizer_roundtrip_utf8=true`, `byte_level_bpe_64_merges=true`,
`three_architectures=true`, `equal_steps_1440=true`,
`checkpoint_restore_all=true`, `lite_more_val_loss_close=true`,
`lite_more_test_loss_close=true`, `lite_more_code_prefix_all=true`,
`lite_infer_more_code_equal=true`, `real_code_execution_all_tasks=true`; `ok=true`.

## 4. Честные ограничения

- BPE обучен на ограниченном train-префиксе (2048 байт, 64 мержа) — PoC, не
  полноценный токенизатор.
- Модели крошечные (~10–22k параметров), обучение 1440 шагов; loss/perplexity
  далеки от полезной LM, code pass@1=0; увеличения параметров в M2 сознательно нет.
- `small_transformer` — одно-запросный causal self-attention с фиксированными
  Q/K и обучаемыми embeddings/головой (упрощённый baseline, не полный многослойный
  Transformer); Q/K учитываются в total_params отдельно.
- Переносимость байтовых строк проверена на lite/more; NUL-байт в декодере
  заменяется на `?` (в текстовом корпусе NUL отсутствует).
- Полноценный Agent Runtime coder-loop (исправление/сохранение опыта) остаётся
  M3; M2 лишь реально исполняет сгенерированные ответы на мини-задачах.
- Старый Acer Aspire V3-771 — manual pending; текущая машина не old-hardware;
  GPU не используется; внешних ML-фреймворков/LLM нет.
- Результаты Stage 5.6/5.7 и Native Model остаются раздельными; ветка `lm-poc-m2`.
