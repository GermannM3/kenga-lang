# WASM target: Kenga → WebAssembly без C-компилятора

`kenga/emit/wasm.kenga` — эмиттер WebAssembly, **написанный на Kenga** и не
использующий C-компилятор, C-рантайм или `lower_c`/`lower_kv`. Он читает `.kenga`
и пишет стандартный `.wasm` (MVP) в виде hex-текста; запускать можно в Node или
браузере через крошечный JS-host (`scripts/wasm-run.mjs`, ~50 строк).

Это второй, независимый от C backend. C остаётся bootstrap-хостом и native-бэкендом
(`kenga-lite`, `emit-c`, `build`), но язык больше не сводится к «Kenga → C»:
один и тот же `.kenga` компилируется либо в C99, либо в WebAssembly силами Kenga.

## Команды

Из клона репозитория:

```bash
bootstrap/bin/kenga-lite emit-wasm examples/hello.kenga -o hello.wasm.hex
node scripts/wasm-run.mjs hello.wasm.hex
# hello from kenga
# 42

# или напрямую эмиттером (без CLI-сабкоманды)
bootstrap/bin/kenga-lite run --lite kenga/emit/wasm.kenga examples/hello.kenga hello.wasm.hex
```

Проверка набора примеров (`hello`, `fact_lite`, `bitops`, `wasm_kit`):

```bash
bash scripts/wasm-smoke.sh
scripts\wasm-smoke.cmd
```

В release-архивах (начиная со следующей сборки; для v3.15.0 ассеты `wasm.kenga` и
`wasm-run.mjs` загружены в Releases отдельно) лежат `wasm.kenga` и `wasm-run.mjs`
плоско, рядом с бинарём; CLI ищет и `kenga/emit/wasm.kenga`, и `wasm.kenga` в текущем
каталоге — поэтому standalone-сценарий работает без клона:

```bash
# новые сборки с CLI-сабкомандой:
./kenga emit-wasm hello.kenga -o hello.hex
node wasm-run.mjs hello.hex

# v3.15.0 release-бинарь (без сабкоманды emit-wasm):
./kenga run wasm.kenga hello.kenga hello.hex
node wasm-run.mjs hello.hex
```

## Что поддерживается (MVP)

- `fn` с параметрами/возвратом, вызовы, рекурсия (forward-вызовы тоже);
- `i64` литералы (decimal, `0x`, `0b`), арифметика `+ - * / %`, сравнения,
  `&& || !`, bitwise `& | ^ ~ << >>`, унарный `-`;
- `f64` литералы (decimal с `.` и `e/E`-экспонентой), арифметика `+ - * /`,
  сравнения/равенство, смешанные i64/f64 операции с промоушеном, `-x`,
  `println`/`print` через `env.print_f64`, `round(f64) -> i64`;
- `str` литералы, локальные переменные/параметры строк (указатель на статическую
  строку в linear memory); `println`/`print` для `i64`, `f64`, `str`;
- однородные списки `list` из `i64`/`f64`/`str`: литералы `[...]`, `len(xs)`, `xs[i]`,
  `xs[i] = v`, `push(xs, v)` (возвращает новый список — пишите `xs = push(xs, v)`);
  пустой `[]` получает тип элемента при первом `push`-присваивании;
- `let` с выводом типа/аннотацией, присваивание, `+= -= *= /=`;
- `if` / `else if` / `else`, `while`, `for i in a..b [step k]` (положительный шаг),
  `break`, `continue`, `return`, `assert`, `true`/`false`;
- комментарии `//` и `/* */`, CRLF.

## Чего пока нет (честно)

- вложенные списки, `for x in xs`, индексация `list`-параметров внутри функций,
  `xs[i] += v`, строковая конкатенация/`slice`/`split`/сравнение строк, `to_str`;
- `struct`/`enum`/`match`, события, `import`, сеть/файлы;
- GC/free: bump-аллокатор (heap со смещения 65536, memory 16 pages = 1 MiB), `push`
  копирует список; локальные имена должны быть уникальны в функции (без shadowing);
- f64 `%`, subnormal-литералы и literals >18 значащих цифр;
- (точность f64 литералов: decimal парсится host-f64 с одним делением на 10^k;
  для обычных чисел совпадает с IEEE double, `0.1+0.2 != 0.3`; очень длинные
  литералы — ограничение, см. выше).
- сборка мусора/динамическая память: строки статические, memory = 4 страницы,
  данные строк с offset 1024 (перед байтами лежит u32 LE длина);
- значения `&&`/`||` вычисляются eagerly (без short-circuit);
- `step` в `for` только положительный.

Для неподдерживаемой конструкции эмиттер печатает `wasm emit error: ...` и
завершается с ошибкой — молчаливого мусора нет.

## Как это устроено

1. `tokenize(src)` — лексер в Kenga: идентификаторы, числа, строки с escape,
   операторы/пунктуация.
2. `parse_functions` — один проход по `fn`: сигнатуры, тела как диапазоны токенов;
   все функции получают индексы заранее (forward/recursion).
3. `parse_stmts`/`parse_expr` — рекурсивный спуск, сразу генерирует байты
   WebAssembly в hex-буфер. Типы отслеживаются для `i64`/`str`; для правил
   приоритетов — отдельные функции на уровень.
4. Структура модуля: Type, Import, Function, Memory (16 pages), Global (heap
   pointer), Export (`memory`, `main`), Code, Data. Импорты JS-host:
   `env.print_i64(i64,i32)`, `env.print_f64(f64,i32)`, `env.print_str(i32,i32)`.
   Внутренние WASM-функции `alloc(i32)->i32` (bump allocator от 65536) и
   `list_push(i32,i64)->i32` эмитятся тем же Kenga-эмиттером; строки лежат в
   статической области с offset 1024 (перед байтами u32 LE длина).
5. `scripts/wasm-run.mjs` — нет C: Node `WebAssembly.instantiate`, три print-функции,
   чтение UTF-8 строк из linear memory по `ptr` (длина — u32 LE в `ptr-4`).

`examples/selfhost/wasm_kit.kenga` — общий тест-набор: рекурсия (`fib`), `while`,
`for`/`step`, `break`/`continue`, `if/else`, compound assign, bitwise, строки,
`assert`; вывод совпадает между lite-VM, more-VM и WebAssembly.
`examples/selfhost/wasm_f64.kenga` и `float_lite.kenga` — f64; `wasm_list.kenga` —
списки/`push`/`xs[i]=v`; `wasm_nn.kenga` — MLP 2→4→1 (softsign, online SGD) учится
XOR 4/4 и целиком исполняется в WebAssembly без C-компилятора и C-рантайма
(`emit-wasm` ~2 КБ, Node ~0.06 с).

## Почему это важно для независимости от C

| Слой | Сейчас |
|---|---|
| Компилятор/VM (more) | Kenga (`kenga/compiler/more.kenga`) |
| Emit в C (`lower_c`/`lower_kv`/`bc_src_c`) | Kenga генерирует C |
| Bootstrap host `kenga-lite` | C99 (нужен компилятор C, чтобы собрать сам хост) |
| Native `kenga build` | C99 + gcc/cc |
| **WASM target (`emit-wasm`)** | **Kenga → .wasm, без C-компилятора и C-рантайма** |
| Запуск WASM | Node / браузер (JS-host ~50 строк) |

То есть C всё ещё нужен для bootstrap-бинаря и native-сборки, но это уже не
единственный путь исполнения и не «язык = C»: WebAssembly-цель полностью написана
на Kenga и не проходит через C-кодогенератор.
