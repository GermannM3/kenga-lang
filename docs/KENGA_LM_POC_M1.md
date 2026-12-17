# Kenga Native Model — M1 PoC (CPU-first, Kenga-native, lite/more)

Статус: **M1 PoC выполнен в отдельной ветке/worktree `lm-poc-m0-m1`**;
основной Stage 5.6 (`general_agent_v3`) не изменялся и не смешивается с этим
отчётом. Протокол M0/M1: `docs/KENGA_LANGUAGE_MODEL_M0_M1_PROTOCOL.md`;
общий дизайн: `docs/KENGA_LANGUAGE_MODEL.md`.

## 1. Что реализовано

- Собственный токенизатор на Kenga: `tok_build_alpha`, `lm_lut`,
  `lm_encode_prefix`, `lm_decode` (байтовый/символьный алфавит, построенный по
  train-части корпуса, + `UNK`; BPE-мержи — задача M2).
- Собственная causal-модель на Kenga: **sparse hashed-context softmax LM**
  (разреженная хеш-таблица контекстных эмбеддингов + линейный softmax-выход),
  f64-арифметика, SGD, ручной forward/backward, без PyTorch/TensorFlow/NumPy.
- Обучение и генерация на Kenga (native **lite/more**, CPU-first).
- JSON-checkpoint в fixed-point целых (scale 1e6) для переносимости парсинга
  lite/more; загрузка/сохранение/проверка восстановления.
- Две генерации: greedy и детерминированная sampled (`temperature=1` через
  cumulative probs/LCG); обе опубликованы как есть.
- Простой runtime-check сгенерированного фрагмента (баланс скобок) — только
  M1 smoke; полноценный Agent Runtime execution/repair loop — M3.
- Корпус и манифест: `scripts/prepare_kenga_lm_corpus.py` →
  `docs/KENGA_LM_CORPUS_MANIFEST.json` (файловые train/val/closed-test сплиты,
  лицензии, SHA-256, без пересечений файлов между сплитами).
- Запуск/оркестрация: `scripts/kenga_lm_poc_runner.py`,
  `scripts/kenga-lm-poc.sh/.cmd`; результаты —
  `docs/KENGA_LM_POC_M1_RESULTS.json`.

## 2. Корпус и лицензии

Источник — собственные файлы репозитория `kenga-lang` (docs, examples, kenga
compiler/emit, scripts, README, LICENSE), лицензия репозитория **MIT**.
Дедупликация по SHA-256; сплит по детерминированному хешу пути файла
(`hash%10==0` → closed_test, `==1` → val, иначе train), поэтому файлы не
пересекаются между train/val/closed-test.

Для байтовой/символьной переносимости lite (bytes) и more-VM (chars) в M1
корпус **ASCII-нормализован**: не-ASCII символы заменены на `?`; исходные файлы
репозитория не менялись. Это ограничение M1 честно зафиксировано в манифесте.

Фактические размеры (manifest):

| Сплит | Файлов | Символов | Исходных байт |
|---|---:|---:|---:|
| train | 282 | 1 925 123 | 2 025 418 |
| val | 44 | 359 543 | 381 544 |
| closed_test | 41 | 319 152 | 351 487 |

## 3. Токенизатор

- Тип: `byte_char_train_alpha_with_unk`; алфавит строится по первым 32768
  символам train-файла (собственный Kenga-код), `UNK` добавляется как отдельный id.
- Фактически: vocab size **95** (94 символа алфавита + UNK), `vocab.txt` 94 байта;
  OOV на используемых train/val/test префиксах: **0/0/0**; roundtrip train-префикса
  `train_roundtrip_ok=1`.
- BPE-обучение/мержи не реализованы в M1 (char/byte-level допускается протоколом);
  это следующий шаг M2.

## 4. Модель и обучение

- Архитектура: hashed-context sparse neural LM:
  контекст последних `C=4` токенов → hash в `B=65536` бакетов → вектор
  размерности `D=32` → softmax по словарю `V=95`.
- **Ёмкость параметров:** `B*D + V*D + V` = **2 100 287** параметров (~2.1M,
  в целевом диапазоне 1–5M). Это ёмкость разреженной таблицы: реально
  инициализировано/активно **642 бакета**, **23 679** активных значений
  параметров — разница публикуется явно, чтобы не выдавать ёмкость за плотно
  обученные параметры.
- Бюджет M1: первые **800** train-символов × **3 эпохи** = **2400** обновлений;
  lr=0.05; контекст паддится BOS-токеном; closed test не участвует в обучении.
- Время (host, текущая машина Windows 11, i7-7700K, CPU-only, без GPU):
  - lite training: **3425 ms** (wall), включая токенизацию, eval, checkpoint и
    генерацию;
  - lite infer (load+eval+gen): **94 ms**;
  - more-VM infer (load+eval+gen, 48 eval-символов, 12 шагов генерации): **10243 ms**.

## 5. Результаты (фактические, без округления в пользу модели)

Оценка loss/perplexity (per-token, f64) на ограниченных префиксах:

| Метрика | Значение |
|---|---:|
| train loss (последняя эпоха) | **3.6554** |
| train ppl | **38.68** |
| val loss (192 символа) | **4.3687** |
| val ppl | **78.94** |
| closed_test loss (192 символа) | **4.2488** |
| closed_test ppl | **70.02** |

Infer-префикс 48 символов (одинаково lite/more с точностью отчёта):
val loss **3.99821** / ppl 54.50; closed_test loss **3.61786** / ppl 37.26.
Разница lite и more-VM по loss ≤ 0.01; sampled-префикс совпал побайтово.

**Генерация (prompt `fn main`):**
- greedy 24 шага: `fn main` + 24 пробела — коллапс в самый частый символ;
  это честный отрицательный результат малого бюджета обучения.
- deterministic sampled 24 шага: `fn main4KrentOr t4qt%:ni~giUaih` (lite);
  more-VM sampled 12 шагов: `fn main4KrentOr t4q` — префикс совпадает с lite.
  Это ещё не осмысленный код; M1 лишь доказывает работоспособность цикла
  токенизатор→модель→обучение→генерация→checkpoint на Kenga.
- delimiter-balance smoke сгенерированного текста: 1 (скобки сбалансированы);
  полноценная проверка/исполнение кода через Agent Runtime — M3.

**Checkpoint / Prophet-совместимость:**
- JSON-checkpoint: **153 804** байта, fixed-point i64 scale 1e6 (обход
  lite/more различий парсинга научной нотации f64);
- `restore_ok=1`, `restore_loss_delta=2.38e-08`, `restore_sample_equal=1`;
- это переносимый JSON-снимок состояния модели (Prophet/LM-совместимый
  checkpoint), но ещё **не** нативные Prophet builtins — это отдельный шаг.

## 6. Проверки

`docs/KENGA_LM_POC_M1_RESULTS.json` содержит все проверки и фактические отчёты
lite/more:

- `tokenizer_roundtrip_ok=true`;
- `checkpoint_restore_ok=true`, `checkpoint_sample_equal=true`;
- `lite_more_val_loss_equal=true`, `lite_more_test_loss_equal=true`,
  `lite_more_sampled_prefix_equal=true`;
- `param_capacity_in_1_to_5m=true` (2 100 287);
- `no_oov_train=true`;
- `closed_test_not_used_for_training=true`.

## 7. Честные ограничения

- 2.1M — это ёмкость разреженной таблицы (2 100 287), а активных значений
  23 679; модель **не** является обученным плотным Transformer на 2.1M.
- Обучение — только 2400 обновлений на 800 символах; loss/perplexity далеки от
  полезной языковой модели; val/test выше train (недообучение/переобучение на
  маленьком префиксе).
- Токенизатор char/byte-level без BPE-мержей; корпус ASCII-нормализован для
  M1-переносимости lite/more; это ограничивает русский текст/README.
- Greedy-генерация коллапсирует в пробелы; sampled-текст не является кодом.
- Native Prophet builtins, полноценный Agent Runtime execution/repair loop,
  сравнение 3 архитектур и closed coding tasks — M2/M3, не заявлены здесь.
- Старый Acer Aspire V3-771 остаётся `manual_run_required`; i7-7700K/GTX 1660
  SUPER — текущая машина, не old-hardware валидация; GPU в M1 не использовался
  (существующий OpenCL GEMM probe — отдельный Stage 5.x артефакт).
- Отдельная ветка/worktree: `lm-poc-m0-m1` (не смешана со Stage 5.6).
