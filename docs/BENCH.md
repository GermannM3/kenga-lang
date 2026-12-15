# Kenga NN benchmark: живые сети на слабом CPU

Честный замер **малых живых моделей** (не LLM и не GPU-тренировка): что Kenga
реально выигрывает у Python/NumPy/PyTorch на edge/старом CPU, а где проигрывает.

Воспроизведение из корня репозитория (Windows PowerShell / Linux / macOS):

```bash
python scripts/bench_nn.py --reps 3
```

Скрипт сам собирает native-бинари (`kenga build --kv ...`), компилирует C-эталон,
замеряет wall time и пиковый RSS отдельных процессов и печатает таблицы ниже.
`numpy`/`torch`/`psutil`/`gcc` опциональны: чего нет — честно пропускается.

## Стенд и условия

- **Машина:** Windows 11 (10.0.26100), x86_64, без GPU; Python 3.14.2;
  Kenga 3.15.0 (C99 host, `bootstrap/bin/kenga-lite.exe`, 271 872 байт);
  gcc 16.1.0 `-O2`; NumPy и PyTorch 2.10.0+cu128 установлены (CPU-режим, 1 поток).
- **Время:** wall time процесса целиком (включая cold start/import), медиана 3 прогонов.
- **RSS:** пиковый working set процесса, опрос каждые 5 мс (`psutil`), медиана 3 прогонов;
  короткие пики могут слегка недооцениваться.
- **Iris:** MLP 4→10→3, f64, softsign, MSE, Iris 150 строк (`examples/ml/assets/iris.csv`).
  Kenga / pure Python / NumPy-online: один и тот же online SGD, 180 эпох, lr=0.035.
  NumPy-batch и PyTorch-batch: full-batch, lr подобран (0.7 / 1.0), цикл до первой
  точности ≥147/150 (525 / 550 эпох); в PyTorch время включает импорт.
- **qdot:** 64 строки × 2048 dim × 2000 повторов = **262.1M MAC**, точный int8-арифметика,
  контрольная сумма `225708800000` у всех реализаций. Kenga `qdot_i8` работает по
  спискам Kenga (KVal/i64), C-эталон — по упакованным `int8_t`, NumPy/PyTorch — `int32`
  matvec; время Python включает импорт.
- **Living:** XOR 2 входа; сеть стартует с 1 скрытого нейрона, растёт до 2 на плато,
  решает 4/4; затем метки инвертируются (concept drift): замороженная сеть 0/4,
  онлайн-дообучение возвращает 4/4. Алгоритм совпадает с pure Python эталоном.

## 1. Iris MLP (f64, обучение с нуля)

| Реализация | wall median | peak RSS | результат | примечание |
|---|---:|---:|---|---|
| Kenga host (release binary, `--lite`) | 831.8 ms | 4.6 MiB | `iris rows=150 acc=147/150` | online SGD 180 эпох, host VM |
| **Kenga native (`emit-c --kv` + gcc)** | **139.1 ms** | **4.0 MiB** | `iris rows=150 acc=147/150` | тот же алгоритм, native бинарь |
| Pure Python (stdlib) | 627.3 ms | 12.9 MiB | `iris ref=pure acc=147/150` | тот же online SGD 180 эпох |
| NumPy (тот же online SGD) | 769.4 ms | 27.5 MiB | `iris ref=numpy_online acc=147/150` | per-sample цикл, numpy-массивы |
| NumPy (vectorized batch, time-to-target) | 156.0 ms | 27.6 MiB | `iris ref=numpy_batch acc=147/150 epochs=525` | full-batch lr=0.7 |
| PyTorch CPU (vectorized batch, 1 поток) | 3.59 s | 572.9 MiB | `iris ref=torch_batch acc=147/150 epochs=550` | full-batch lr=1.0; включает импорт |

Что это значит честно:
- **Kenga native выигрывает end-to-end** у pure Python (4.5×), NumPy-online (5.5×),
  NumPy-batch (1.1×) и PyTorch (25×) на этой малой задаче.
- **RSS:** 4.0 MiB против 12.9 (Python), 27.5 (NumPy), 573 (PyTorch).
- **Но:** если NumPy уже импортирован, сам vectorized batch считается ~30–40 мс
  (вычтя 122 мс импорта из 156 мс) — то есть **сырой BLAS быстрее Kenga примерно в 3–4×**;
  Kenga берёт cold start, памятью и отсутствием зависимостей. PyTorch на крошечной
  модели медленный из-за накладных расходов (2.3 с импорт + ~1.3 с цикл).
- Kenga host VM (832 мс) медленнее native в ~6× и лишь немного обгоняет pure Python;
  для perf-задач нужен `kenga build` (но для сборки native нужны `kenga/emit/*.kenga`,
  т.е. репозиторий или бандл backend'ов; standalone release-бинарь запускает demo через host VM).

## 2. int8 qdot batch (инференс)

| Реализация | wall median | peak RSS | checksum | примечание |
|---|---:|---:|---|---|
| Kenga host (`--lite`) | 394.6 ms | 6.9 MiB | `225708800000` | 64×2048×2000 |
| **Kenga native** | **234.7 ms** | **5.9 MiB** | `225708800000` | compiled C loop по KVal-спискам |
| Kenga host packed (7 int8/word) | 371.7 ms | 6.8 MiB | `225708800000` | упакованные веса |
| Kenga native packed (7 int8/word) | 390.3 ms | 5.9 MiB | `225708800000` | ядро распаковывает байты |
| C (`-O2`, packed `int8_t`) | **105.4 ms** | 3.8 MiB | `225708800000` | эталон «близко к металлу» |
| NumPy `int32` matvec | 263.1 ms | 27.8 MiB | `225708800000` | включает импорт/сумму |
| PyTorch `int32` matvec (1 поток) | 2.43 s | 488.8 MiB | `225708800000` | включает импорт/сумму |

Итог:
- **Kenga native (234.7 мс) быстрее NumPy end-to-end (263.1 мс) и PyTorch (2.43 с)**
  при RSS 5.9 MiB против 27.8 / 488.8 MiB.
- **C-эталон быстрее Kenga в ~2.2×** (105 мс против 235 мс) — сырой throughput
  уступаем, это честное поражение. Если вычесть импорт NumPy (~122 мс), его matvec
  ~140 мс — тоже быстрее Kenga native.
- Упаковка int8 (7 значений в i64) экономит память, но **замедляет** qdot: native packed
  390 мс против 235 мс unpacked; это осознанный trade-off для старого железа.

## 3. Реальная память int8: упакованные веса

`stdlib/quant.kenga`: `pack_i8(xs)` кладёт **7 знаковых int8 в один i64-word**
(один элемент Kenga-списка = 16-байтовый KVal), `qdot_packed(a, b)` /
`qdot_i8_packed` считает dot по упакованным словам, `qdot_batch_packed` — батч.
`examples/ml/quant_packed.kenga` проверяет точное совпадение с `qdot_i8` на 100 значениях.

Замер `examples/ml/bench_i8mem_*.kenga` (1.4M квантованных значений, native Kenga):

| Хранилище | wall | peak RSS | байт в списке весов | элементов |
|---|---:|---:|---:|---:|
| unpacked: 1 значение = 1 KVal | 23.9 ms | 33.3 MiB | 22 400 000 | 1 400 000 |
| **packed: 7 значений = 1 KVal-word** | **13.2 ms** | **6.4 MiB** | **3 200 000** | 200 000 |

- **Вес-список уменьшается ровно в 7×** (22.4 МБ → 3.2 МБ), сумма значений совпадает.
- Полный RSS процесса: 33.3 → 6.4 MiB (в ~5.2×; остальное — базовый рантайм/аллокатор).
- Это не теоретические 8 байт→1 байт: Kenga-слово всё ещё KVal (16 байт на 7 значений
  ≈ 2.29 байт/вес), зато **реально** в текущем рантайме и работает во всех живых
  диалектах (lite, more, bc, lower_c, lower_kv). Для 8 байт/значение нужен отдельный
  packed-buffer тип (следующий шаг, если понадобится).

## 4. Живые сети: рост + concept drift

`examples/ml/living_grow.kenga` — детерминированный сценарий:

- рождается с `hidden=1`;
- на плато (10 эпох, accuracy 2/4) **сама растёт** до `hidden=2`;
- решает XOR 4/4 за 58 эпох;
- после drift (инверсия меток) замороженная сеть даёт `0/4`;
- онлайн-дообучение без перезапуска возвращает `4/4` за 99 эпох, `hidden=2`.

| Реализация | wall median | peak RSS | результат |
|---|---:|---:|---|
| Kenga host (`--lite`) | 16.3 ms | 5.5 MiB | `XOR solved: 4/4 hidden=2 epochs=58; frozen=0/4; recovered_epoch=99` |
| **Kenga native** | **9.6 ms** | **2.0 MiB** | то же |
| Pure Python (тот же алгоритм) | 35.6 ms | 12.8 MiB | `xor=4/4 hidden=2 epochs=58 frozen=0/4 after_drift=4/4 recovered=99` |

Это не замена PyTorch для обучения больших сетей; это демонстрация «живого» цикла:
мало памяти, рост по необходимости, адаптация на потоке без offline-retrain.

## 5. Cold start и установка

| Запуск | wall median | peak RSS | примечание |
|---|---:|---:|---|
| Kenga `version` | **7.1 ms** | **2.0 MiB** | один бинарь, zero install |
| Python `-c pass` | 29.0 ms | 10.9 MiB | голый интерпретатор |
| Python `import numpy` | 121.6 ms | 25.6 MiB | только импорт |
| Python `import torch` (1 поток) | 2.30 s | 485.9 MiB | только импорт |

Размеры на диске (этот стенд):
- Kenga: release `kenga-linux-x86_64.tar.gz` — **148 521 байт**, `kenga-windows-x86_64.zip`
  — 233 009 байт; `kenga_demo.kenga` — 11 442 байта; ассетов pip/cargo нет.
- NumPy site-packages: **32.1 MiB** (1320 файлов).
- PyTorch site-packages: **4360.4 MiB** (4.36 GiB, 13 704 файла; установлен wheel с CUDA-либами).
- Python exe: 103.8 KiB, но нужен сам интерпретатор и окружение; Kenga-бинарь самодостаточен.

Killer demo из release без клона: `kenga run kenga_demo.kenga` — ~0.9 с на host VM,
147/150 f64 и 147/150 int8 `qdot_i8` (см. README).

## Победы и поражения (сводно)

**Побеждаем (на малых живых моделях, слабый CPU):**
- zero-dependency cold start: 7 мс / 2 MiB и один бинарь ~150–270 КБ против 32 MiB NumPy
  и 4.36 GiB PyTorch; демо запускается одной командой без pip/CUDA/git clone;
- Iris online-обучение native: 139 мс / 4 MiB против Python 627 мс / 12.9 MiB,
  NumPy-online 769 мс / 27.5 MiB, PyTorch 3.59 с / 573 MiB;
- qdot native: 235 мс / 5.9 MiB против NumPy end-to-end 263 мс / 27.8 MiB и
  PyTorch 2.43 с / 489 MiB, checksum совпадает;
- реальная упаковка int8: вес-список 22.4 → 3.2 МБ (7×), RSS 33.3 → 6.4 MiB;
- living-цикл: рост 1→2 нейрона, XOR 4/4, drift 0/4 → 4/4 онлайн за 99 эпох,
  9.6 мс native против 35.6 мс pure Python.

**Проигрываем / ограничения:**
- сырой qdot против C (`int8_t`, `-O2`): 235 мс против 105 мс (~2.2× медленнее);
- vectorized Iris batch: NumPy-вычисление после импорта ~30–40 мс против ~130 мс Kenga
  native (Kenga выигрывает только end-to-end за счёт cold start);
- packed qdot медленнее unpacked (390 против 235 мс) — цена распаковки; packed — для
  памяти, не для пиковой скорости;
- Kenga host VM заметно медленнее native (Iris 832 против 139 мс, qdot 395 против 235 мс);
- нет ARM/Raspberry Pi замера в этом прогоне, нет GPU/больших моделей, нет pretrained zoo;
- int8-упаковка 7 байт/слово (2.29 байт/вес), не 1 байт/вес;
- PyTorch здесь не настраивался под максимальную скорость (простейший full-batch SGD);
  это честное сравнение «из коробки», а не выжимание MKL/oneDNN.

**Вывод:** на классе «живая малая сеть на старом CPU» Kenga уже конкурентоспособна
и выигрывает по памяти/старту/зависимостям, а по Iris/living — и по end-to-end времени;
на сыром throughput против C/BLAS остаётся проигрыш, и это не «свалка» больших
фреймворков для дата-центров — это другой класс задач.
