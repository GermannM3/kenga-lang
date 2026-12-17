# Kenga Native Model — M3-B Repair Loop (ветка `lm-poc-m3b`)

Отдельная ветка/worktree `lm-poc-m3b` от `lm-poc-m3`; Stage 5.9 Memory Economics,
M3-A и исторические ветки не изменяются. Протокол до кода:
`docs/KENGA_LM_M3B_PROTOCOL.md`.

## 1. Итог

**Gate M3-B НЕ выполнен.** На held-out 20 задач:
- первая greedy-попытка: `pass@1 = 0.00` (0/20; у M3-A было 0.10 — деградация);
- условие **A** (structured feedback, до 3 попыток): `pass@<=3 = 0.00` (0/20),
  new templates T5/T6 = 0/8;
- условие **B** (resample control, те же seed'ы, нейтральный маркер): `pass@<=3
  = 0.05` (1/20), new templates T5/T6 = 1/8 (задача `(T5,K=9)` на попытке 2,
  `a + 9 * b`);
- `Δ = A − B = −0.05`: диагностика не улучшила исправление; контроль без
  диагностики решил одну задачу случайно. Это честный отрицательный результат.

## 2. Что реализовано

- **Модель:** Kenga-native context-window LM, `V=31` (25 токенов M3-A + FB/FE/
  COMPILE/TEST/NEG/BAR), `C=24`, `D=6`, `H=32` (ReLU), softmax; **5849
  параметров**. Checkpoint fixed-point JSON.
- **Train traces:** только 24 train-задачи M3-A (исключая val и held-out test);
  144 трассы: 24 neutral (`[FB FE]`), 24 compile-error (`[FB COMPILE FE]`),
  72 wrong-K (диагностика: индекс упавшего теста + signed expected/actual
  stdout), 24 wrong-template. Prepare-скрипт детерминирован; test-задачи
  отсутствуют (проверка `no_test_tasks_in_traces`).
- **Обучение:** 9000 SGD-шагов, lr=0.02 (после NaN при lr=0.05; стабилизация
  зафиксирована в протоколе), loss только по 7 target-токенам; веса затем
  заморожены, online-обновлений по held-out нет.
- **Цикл:** greedy первая попытка → реальное исполнение `kenga-lite run --lite`
  с тестовым harness → диагностика из реального exit code/stderr и первого
  упавшего теста (expected/actual stdout, без исходника тестов) → попытка 2–3
  seeded sampling (temperature=1.0, LCG, одинаковые seed'ы A/B) → снова
  реальное исполнение.
- Grammar-mask не использовался; внешних ML-фреймворков/LLM нет.

## 3. Метрики

| Метрика | A: feedback | B: resample control |
|---|---:|---:|
| `pass@1` (greedy) | 0.00 (0/20) | 0.00 (0/20) |
| `pass@<=2` | 0.00 (0/20) | 0.05 (1/20) |
| `pass@<=3` | **0.00 (0/20)** | **0.05 (1/20)** |
| exact match per task | 0.00 | 0.05 |
| T5/T6 new templates pass@<=3 | 0/8 | 1/8 |
| попыток исполнено | 60 | 60 |
| сгенерировано токенов | 420 | 420 |
| infer wall time (сумма вызовов) | ~559 ms | ~440 ms |

Обе условия имели одинаковые `k=3`, одинаковые seed'ы на задачу×попытку,
одинаковую модель/checkpoint и одинаковое число попыток; различался только
контекст: структурированная диагностика (A) vs нейтральный `[FB FE]` (B).
Lite/more greedy consistency на 4 задачах: токены совпали
(lite ~30.5 ms, more ~2574 ms). Все 20 initial и все 60+60 попыток реально
компилировались/исполнялись; structural checks — true.

## 4. Время и стоимость

- prepare train traces + train: train ~14.1 с (9000 шагов, lite);
- A infer ~0.56 с (сумма), B infer ~0.44 с; исполнение всех программ через
  `kenga-lite` — отдельные процессы, входит в общий прогон runner (~18 с);
- checkpoint ~39.6 КБ fixed-point JSON;
- lite/more consistency: 4 задачи greedy, `more` ~2.57 с.

## 5. Честная интерпретация и ограничения

- M3-B не показал, что модель **использует** диагностику: A=0/20 хуже B=1/20
  (случайное совпадение на T5/K=9). Более того, дообучение на 144 синтетических
  repair-трассах ухудшило greedy `pass@1` относительно M3-A (0.00 vs 0.10).
- Возможные причины (не проверялись подгонкой по test): переобучение на 24
  train-задачах, слишком малый словарь/контекст для арифметики expected/actual,
  отсутствие механизма копирования/attention, синтетические wrong-трассы не
  покрывают реальные ошибки модели.
- M3-C (Prophet-сохранение успешных решений и перенос на новые задачи) не
  реализован и не заявляется. Grammar-mask ablation не заявлялась.
- Старый Acer Aspire V3-771 — manual pending; GPU/Neural Core не заявлялись;
  Stage 5.9 Memory Economics в main не смешивается с Native Model M3-B.
