# Язык Kenga — справочник

Версия хоста: **3.15.x**. Канон без Rust: `bootstrap/` + **`kenga/`**.  
История замены Rust: `docs/REPLACE_RUST.md`. Путь свободы: `docs/INDEPENDENCE.md`. Smoke: `scripts/freedom-smoke.cmd`.  
Kenga→C без Rust codegen: `kenga/emit/lower_c.kenga` (см. `docs/LEARN.md` §7).

## Запуск

```bash
kenga run file.kenga
kenga run --lite file.kenga   # C99 bootstrap, подмножество
kenga eval 'println(1+2)'
kenga emit-c file.kenga -o out.c
kenga emit-wasm file.kenga -o out.hex
kenga build file.kenga -o app
kenga chat minds/agent.km
kenga demo
```

## Типы

| Тип | Примечание |
|---|---|
| `i64` | целое |
| `f64` | вещественное |
| `bool` | `true` / `false` |
| `str` | `"текст"` |
| `list` | `[1, 2, x]` — гетерогенный на полном VM |
| `Tensor` | плотный f64, shape + data |
| `Memory` | Prophet mind |
| `struct Name { … }` | поля |
| `void` | только у `return` без значения |

## Синтаксис

```kenga
fn name(a: i64, b: i64) -> i64 { … }
let x: i64 = 1;
let y = x + 2;
x = x + 1;
if cond { … } else { … }
while cond { … }
for i in 0..n { … }
for i in 0..n step 2 { … }
for v in xs { … }
x += 1;
match n { 0 => { … } _ => { … } }
enum Color { Red, Green }
break; continue;
return expr;
import "path.kenga";
struct Point { x: i64, y: i64 }
let p = Point { x: 1, y: 2 };
p.x = 3;
on "tick"(n: i64) { emit("tick", n + 1); }
let (a, b) = pair();            // деструктуризация списка
let (x: i64, y: i64) = [1, 2];  // аннотации типов допустимы
println("sum=${a + b}");        // интерполяция строк
println("cost $$5");            // $$ — литеральный "$"
let label = a > b ? "a" : "b";  // тернарник
match label { "a" => { … } _ => { … } }   // match по строкам
```

Операторы: `+ - * / %` · `== != < <= > >=` · `&& ||` · `!` · `-` (unary) · битовые `& | ^ ~` · сдвиги `<< >>`.  
Лексика: `&` и `|` одиночные читаются как bitwise; `&&` и `||` — логические (различает лексер по соседству).
Префиксы (от высшего приоритета к низшему): `unary: - ! ~` → `* / %` → `+ -` → `<< >>` → `< <= > >=` → `== !=` → `&` → `^` → `|` → `&&` → `||`.
Внутри одной Kenga-программы можно смешивать: `0xF0 | 0x0F & 0xFF` — `&` выше `|`, поэтому сначала `0x0F & 0xFF = 0x0F`, потом `0xF0 | 0x0F = 0xFF`.
`%` — только `i64`. Битовые — только `i64` (на f64 дают type error в codegen).
Тест: `examples/selfhost/bitops.kenga` и `examples/selfhost/hex_lab.kenga` (lite, more, lower_c, bc_src_c).  
`&&` / `||` коротко замыкаются: lite C VM, more и `bc_src_c` — JMPF (правый операнд не считается, если уже ясно); `lower_c` — C `&&`/`||`. `%` — только `i64`.

Комментарии: `//` и `/* … */`.

## Встроенные (общее)

`print` `println` `len` `push` `assert` `typeof` `round` `ord` `to_str` `input`  
`slice` `index_of` `starts_with` `split`  
`map_new` `map_get` `map_set` `map_has` `json_set`  
`now_ms` `sleep_ms` `sweep`  
`listen` `emit` `pump` `pending` `after_ms`  
`argc` `arg` `file_exists` `read_file` `write_file` `append_file` `read_line`  
`getenv` `http_request` `json_get` `json_escape` `url_encode` `html_text`

## Строки

```kenga
slice("abcdef", 1, 4)        // "bcd"  — [start, end)
slice(xs, 1, 3)              // подсписок; lite/more
index_of("hello", "ll")      // 2, нет — -1
starts_with("/start", "/")   // 1/0
split("a,b,c", ",")          // ["a","b","c"]; sep "" — по символам
```

Интерполяция: `"a${x}b"` компилируется в `("a" + to_str(x) + "b")` — без ручных
конкатенаций. Внутри `${…}` любое выражение (`"${a + b}"`, `"${f(x)}"`).
Литеральный доллар — `$$`. Экранирование: `\n` `\t` `\r` `\"` `\\`.
Исходники с CRLF (Windows) читаются на всех диалектах. f64 в интерполяции печатается
с дробной частью (до 6 знаков, хвостовые нули убираются) — `0.1`, а не `0`.

```kenga
let name = "kenga";
println("hi ${name}!");       // hi kenga!
println("sum=${2 + 3}");      // sum=5
println("cost $$5");          // cost $5
let (a, b) = pair();          // деструктуризация: a = xs[0], b = xs[1]
```

Тест: `examples/selfhost/sugar.kenga` (lite C-хост и полный VM дают одинаковый вывод).

## stdlib (Kenga-модули, работают на всех движках)

| Модуль | Что внутри |
|---|---|
| `stdlib/str.kenga` | `parse_i64`, `parse_f64`, `trim`, `lower`, `upper`, `ends_with`, `contains`, `repeat`, `replace`, `pad_left`, `pad_right`, `clip`, `split_lines`, `has_word`, `load_text`, `append_line` |
| `stdlib/math.kenga` | `abs`, `abs_f`, `min`, `max`, `clamp`, `sign`, `is_even`, `floor_i`, `ceil_i`, `sqrt_f`, `pow_i`, `gcd` |
| `stdlib/list.kenga` | `sum`, `product`, `min_of`, `max_of`, `reverse`, `has_value`, `index_of_val`, `range`, `sort_asc`, `unique`, `join` |
| `stdlib/dict.kenga` | портативный словарь `[k, v]`: `dict_new/set/get/get_or/has/del/keys/values/len/merge` |
| `stdlib/quant.kenga` | int8: `pick_scale`, `quantize`, `dequantize`, `qdot`, `qdot_i8`, `qdot_batch`, `pack_i8`, `qdot_packed`, `qdot_batch_packed`, `qdot_i8_packed`, `argmax`, `topk` |
| `stdlib/nn.kenga` | MLP: `nn_init`, `nn_train_step`, `nn_predict`, `nn_act`, `nn_sse`, `nn_conv1d`, `nn_pool1d`, `nn_tanh`, `nn_rnn_step`, `nn_predict_batch` |
| `stdlib/mind.kenga` | пророческая память (см. `examples/selfhost/str_stdlib.kenga`) |
| `stdlib/ppm_out.kenga` | запись PPM-картинок |

Импорт: `import "../stdlib/str.kenga";` (путь относительно файла; импорт flatten'ится).
Самопроверка: `examples/stdlib_kit.kenga` (assert'ы на все функции; работает на more-VM и в нативном `kenga build`).

Лёгкий инференс: `stdlib/quant.kenga` — int8-квантизация списков в чистом Kenga
(`pick_scale` / `quantize` / `dequantize` / `qdot` / `qdot_scaled` / `argmax` / `topk`),
работает на всех диалектах без новых опкодов: 1 байт на вес в квантованном формате
вместо 8 (f64). В Kenga-списке элемент — 16-байтовый KVal, поэтому для реальной
экономии RAM есть `pack_i8(xs)` (7 знаковых int8 в один i64-word, ~7× меньше
элементов списка) и `qdot_packed(a, b)` / `qdot_batch_packed(rows, w)` /
`qdot_i8_packed` (во всех живых диалектах). Замеры памяти и скорости: `docs/BENCH.md`.
Нативный быстрый путь `qdot_i8(a, b)` (lite C-хост, more-VM, bc → native, lower_c,
lower_kv) считает скалярное произведение в SIMD-дружелюбном C-цикле (`restrict` +
vectorize hints): `qdot_fast()` / `qdot_scaled_fast()`; для больших N —
`qdot_batch(rows, w)`. Пример с онлайн-обучением и концепт-дрейфом:
`examples/ml/quant_living.kenga` (память 24→3 байта, native-dot 0 мс), упаковка:
`examples/ml/quant_packed.kenga`, пакетный замер: `examples/ml/qdot_batch_bench.kenga`.

Нейросети целиком на Kenga: `stdlib/nn.kenga` — мини-фреймворк (`nn_init` / `nn_train_step`
/ `nn_predict` / `nn_act` / `nn_sse`) поверх tape autograd; веса — обычные тензоры с
`save_tensor` / `load_tensor`. Пример `examples/ml/nn_mlp.kenga`: MLP 2→3→1 учится
до нулевой ошибки и сохраняет веса без внешних библиотек. Есть и слои:
`nn_conv1d` / `nn_pool1d` / `nn_tanh` / `nn_rnn_step` / `nn_predict_batch`
(пример `examples/ml/nn_layers.kenga`, одинаковый вывод на lite и more).
`examples/ml/nn_xor.kenga` — нелинейная XOR через MLP 2→4→1: 4/4 после обучения.
Живой рост и дрейф: `examples/ml/living_grow.kenga` — сеть стартует с 1 скрытого
нейрона, на плато растёт до 2, решает XOR, после инверсии меток (drift) замороженная
сеть даёт 0/4, а онлайн-дообучение возвращает 4/4 за 99 эпох без перезапуска.

`slice` на строке — memcpy в C (lite / `bc_src_c`), не конкатенация по буквам.
Тест: `examples/selfhost/str_lab.kenga`.

```kenga
let m = map_new();
m = map_set(m, "chat", "7");
map_get(m, "chat")              // "7"
json_set("{}", "text", "hi")    // дописывает ключ в объект
match cmd { "/start" => { … } _ => { … } }
```

## Сеть и JSON

```kenga
getenv("TELEGRAM_BOT_TOKEN")                    // "" если нет
http_request("GET", url, "", "")                // тело ответа; сбой → "ERR: …"
http_request("POST", url, body, "Content-Type: application/json")
json_get(doc, "result.0.message.text")          // "" если нет
json_set(doc, key, val)                         // more: дописать поле в объект
json_escape(s)                                  // для сборки JSON-строки
url_encode(s)                                   // a b → a%20b
html_text(s)                                    // снять теги и &amp; / &lt; / …
```

HTTPS есть (WinHTTP на Windows, `curl` на Unix). Long poll — `http_request` + `after_ms` + `pump`.  
Бот сначала ищет в `minds/tg_memory.txt` (все реплики чата + пары `вопрос | ответ`). В сеть (DuckDuckGo / Wikipedia) лезет только если в памяти пусто и это вопрос или `search:`.  
Параллельно тихий 16-d Пророк (`learn` / `foresee` / `save_mind` → `minds/tg_prophet.km`): ответ идёт из файла, потом один шаг по соседним репликам. Явное `remember:` — два шага.  
`json_set` собирает тело `sendMessage`. Пример: `examples/telegram_bot.kenga`. Smoke без сети: `examples/selfhost/net_lite.kenga`.  
VPS (systemd): `docs/VPS.md`.

## Таймеры

Это не потоки. Один VM, очередь событий.

```kenga
on "tick"(n: i64) {
    if n < 3 { after_ms(20, "tick", n + 1); }
}
fn main() -> i64 {
    after_ms(0, "tick", 1);
    while pending() > 0 {
        pump(8);
        sleep_ms(20);
    }
    return 0;
}
```

`after_ms(ms, event, value)` кладёт событие на потом. `pump` сначала сбрасывает
просроченные таймеры, потом handlers. `pending` считает и очередь, и таймеры.
Тест: `examples/async_tick.kenga`.

## Тензоры

```kenga
tensor(2, 3)                 // нули
t_from([2, 3], […])          // shape + flat data
t_get(t, i) / t_set(t, i, v)
t_shape(t) / t_fill(t, v)
t_add / t_sub / t_mul        // elementwise
t_scale(t, s) / t_sum(t)
t_matmul(a, b)               // rank-2
t_dot(u, v)                  // rank-1 → f64
t_reshape(t, […])
t_mean(t)                    // spatial / global mean
t_sgd_step(w, x, y, lr)      // один шаг MSE для W@x≈y
load_ppm("a.ppm")            // → [h,w,3] в 0..1
load_wav("a.wav")            // PCM16 → [n] в -1..1
```

## Prophet / Memory

```kenga
let mind = memory();
// memory_config(dim, threshold, …) — см. примеры
learn(mind, x, y);
predict(mind, x);
unroll(mind, x, n);
foresee / foresee_n / surprise
remember / remember_next / recall
consolidate(mind);
mem_stats(mind);
save_mind(mind, "minds/x.km");
load_mind("minds/x.km");
```

World-model: residual MLP `y = x + Δ`.

## Lite (без Rust)

Поддерживает: `fn` `let` `while` **`for` / `break` / `continue`** `if`/`else`/`else if`,  
i64, f64, `0x`/`0b`, bitwise `& | ^ ~ << >>`, `round`, `assert`, строки (`slice`/`index_of`/`starts_with`/`split`), списки, `print`/`println`, `struct`, type annotations (игнор),  
**Prophet Memory** + **Tensor** (`tensor` / `t_from` / `t_matmul` / `t_add` / `load_ppm` / `load_wav` / …),
tape `ag_*`, `sweep`, `now_ms` wall clock, `sleep_ms`, `foresee_n`.

Тот же диалект на VM **`more.kenga`**: birth→24, `print`/`sleep_ms`, `learn`/`predict`/`unroll`/`remember_next`/`foresee_n`, `examples/prophet.kenga`, `mlp_autograd.kenga`, `examples/ml/kenga_net.kenga`, `examples/selfhost/vision_more.kenga`, `examples/ml/living_multimodal.kenga`, `examples/ml/word_lm.kenga`.

```bash
bash bootstrap/build.sh
kenga run --lite examples/hello.kenga
kenga run --lite examples/prophet.kenga
kenga run --lite examples/ml/tensor_core.kenga
kenga chat --lite minds/multi.km
kenga run --lite examples/native_lists.kenga
kenga run --lite examples/agent.kenga
kenga run --lite examples/selfhost/for_lite.kenga
```

Пока на полном more-VM: GPU / production-scale path. Tape на lite: `docs/TAPE_LITE.md`.

## emit-c / build

`lower_c` → C99: i64, f64, list, struct, for/if, events, `println`/`print`, `round`, `typeof`/`to_str`, `&&` `||` `!` `%`, `sleep_ms`, `now_ms`.  
`lower_kv` → tagged KVal C, тот же диалект + str/ord + `now_ms` + Memory + Tensor/tape как lite (включая CE: `ag_softmax`/`ag_log`/`ag_neg`/`ag_sum`).  
`bc_src_c` → bytecode C VM: то же плюс birth/net/agent + `now_ms`.

`kenga emit-c` и `kenga build` **сами выбирают бэкенд**: если исходник использует
KV-возможности (tensor/`t_*`, `ag_*`, memory, файлы, map, split/slice, `qdot_i8`,
HTTP/JSON) — берётся `lower_kv`; иначе `lower_c`. Явно: `--kv`.
`kenga build in.kenga -o app` компилирует и линкует через `gcc`/`cc` (`-Ibootstrap/generated`).
`to_str` в `lower_kv` диспетчеризуется по KVal-тегу в рантайме (i64/f64/str/…):
`"x=${xs[0]}"` с f64-значением печатает `0.5`, а не `0`.

## Map + JSON runtime + деревья (WASM, lite, more-VM)

```kenga
let m = map_new();
m = map_set(m, "team", "core");
m = map_set(m, "total", 44);
println(map_get(m, "team"));       // core (missing key -> "")
println(map_has(m, "total"));      // 1
println(len(m));                    // 2 (map count)

let doc = json_parse("{\"name\":\"ann\",\"active\":true,\"pts\":[1,2]}");
let name: str = json_str(json_field(doc, "name")); // ann
let active = json_field(doc, "active");
if active { println("active"); }                    // bool truthiness
println(active == true);                            // 1
let pts = json_field(doc, "pts");
println(json_i64(json_at(pts, 1)));                 // 2
println(json_eq(doc, json_parse(json_encode(doc)))); // 1 — глубокое сравнение

let matrix = [[1, 2], [3, 4]];
println(json_encode(matrix));                       // [[1,2],[3,4]]
let rows = json_field(doc, "pts");
json_set_at(rows, 0, 9);                            // изменить элемент массива на месте
```

- Map: `map_new` `map_set` `map_get` `map_has` + `len(map)`; ключи/значения —
  скаляры, строки, вложенные map/dyn; порядок вставок сохраняется; отсутствующий
  ключ: `map_get` → `""`.
- JSON: `json_parse` → динамическое значение (объект = map, массив = список/dyn-список,
  строки/числа/`true`/`false`/`null` сохраняют тип); `json_encode` — обратно в JSON;
  доступ: `json_field` `json_has` `json_at` `json_len` `json_i64` `json_f64`
  `json_str` (алиасы `dyn_*`); отсутствующий `json_field` → `null`
  (`json_encode` → `"null"`, `json_len` → `0`, `if`/`== true/false` работают).
- Дерево и сравнение: `json_eq(a, b)` — глубокое сравнение (объекты без учёта
  порядка ключей, массивы с учётом порядка, числа i64/f64); `json_set_at(list, i, v)`
  — замена элемента массива на месте (изменение видно в исходном документе);
  вложенные списки литералами `[[1,2],[3]]` и смешанные `[1,"a",2.5]` (в WASM
  вложенные/смешанные литералы становятся dyn-list kind 23, доступ через
  `json_len`/`json_at`/`json_i64`/`json_str`/`json_f64`).
- `struct`: `struct Point { x: i64, y: i64 }`, литералы `Point { x: 3, y: 4 }`,
  чтение/присваивание полей (`p.x`, `p.x = 6`), параметры/возврат функций.
  WASM поддерживает поля `i64/f64/str/dyn/map`; lite — только `i64`-поля; more —
  динамические. Конверсия struct ↔ JSON в общем исходнике — явными функциями
  (`point_from_json`/`point_to_json` в `examples/json_tree.kenga`); прямой
  `json_encode(struct)` не портативен (WASM — объект, lite — ошибка, more — массив).
- **Где работает:** WASM (`emit-wasm`), нативный lite-хост (`kenga-lite run --lite`,
  standalone-бинарь без `more.kenga` — и default `run`) и more-VM (default `run`
  в клоне). `examples/agent_json.kenga`, `examples/json_tree.kenga`,
  `examples/agent_runtime.kenga`, `examples/living_agent.kenga`, `examples/living_agent_smoke.kenga`,
  `examples/living_agent_v2.kenga`, `examples/living_agent_v2_smoke.kenga`,
  `examples/general_agent.kenga` и `examples/general_agent_smoke.kenga`, а также Stage 5.5
  `examples/general_agent_v2.kenga`, `examples/general_agent_v2_smoke.kenga`, `examples/general_agent_v3.kenga`,
  `examples/general_agent_v3_smoke.kenga`, `examples/general_agent_v4.kenga` и `examples/general_agent_v4_smoke.kenga` исполняются
  во всех трёх с одинаковым canonical JSON-выводом (raw-байты могут отличаться только
  CRLF/LF); проверяется `scripts/wasm-smoke.sh`, `scripts/living-smoke.sh`,
  `scripts/living-v2-smoke.sh`, `scripts/general-smoke.sh` и `scripts/general-v2-smoke.sh` и `scripts/general-v3-smoke.sh` и `scripts/general-v4-smoke.sh`
  (быстрый CI smoke < 5 c/среда), а также `scripts/living-research.sh` /
  `scripts/living-v2-research.sh` / `scripts/general-research.sh` /
  `scripts/general-v2-pilot.sh` + `scripts/general-v2-research.sh` /
  `scripts/general-v3-pilot.sh` + `scripts/general-v3-research.sh` /
  `scripts/general-v4-pilot.sh` + `scripts/general-v4-research.sh`. Native Prophet-мосты `living_prophet_bridge.kenga` и
  `general_prophet_bridge.kenga` — lite/more отдельно, не в parity-отчёте.
- **Различия сред (честно):** полного паритета нет. WASM не умеет файлы/сеть/
  `enum`/`match`/события/`import`, legacy `json_get`/`json_set`/`json_escape`,
  `list`-параметры; more-VM: `\uXXXX` — printable ASCII + `\n`/`\r`/`\t`,
  `\b`/`\f`/не-ASCII → `?`, свой f64-формат (6 знаков после запятой); lite struct
  только `i64`-поля. Полная матрица — в `docs/WASM.md`.
- **Ограничения общие:** `dyn`-арифметика/сравнения требуют скалярного операнда
  или явного `json_i64`/`json_f64`/`json_str`; `dyn`/`dyn` арифметика и `< > <= >=`
  для `dyn` не поддержаны; прямая вложенная индексация `xs[i][j]` для dyn-списков
  в WASM не поддержана (`json_at(xs[i], j)`); целые > i64 не поддержаны; нет GC;
  в WASM состояние агента сохраняется JSON-снимком в памяти/выводе, не файлом.

## emit-wasm (WebAssembly без C)

`kenga/emit/wasm.kenga` — эмиттер WebAssembly (MVP) на самом Kenga: **без C-компилятора,
без C-рантайма и без `lower_c`/`lower_kv`**. Пишет `.wasm` как hex-текст; запуск через
`scripts/wasm-run.mjs` в Node/браузере:

```bash
kenga emit-wasm examples/hello.kenga -o hello.hex
node scripts/wasm-run.mjs hello.hex
```

Поддержано: `i64`, `f64` (арифметика/сравнения/`round`/печать/`to_str`, смешанные
i64/f64), `str`, однородные списки `list` и вложенные/смешанные списки (литералы,
`len`, `xs[i]`, `xs[i]=v`, `push`, `slice`, `for x in xs`, `json_len`/`json_at`),
Map runtime (`map_new`/`map_set`/`map_get`/`map_has`, `len`), JSON runtime
(`json_parse`/`json_encode`/`json_field`/`json_at`/`json_has`/`json_len`/`json_i64`/
`json_f64`/`json_str`/`json_eq`/`json_set_at`, алиасы `dyn_*`), bool/null и
truthiness, `struct` (объявление, литералы, поля, присваивание, параметры/возврат;
поля `i64/f64/str/dyn/map`), `fn`/рекурсия, `let`/присваивание/`+=`,
`if`/`else if`/`else`, `while`, `for i in a..b [step k]`, `break`/`continue`,
`return`, `println`/`print`, `assert`, bitwise/сравнения/логика, `0x`/`0b`.
Демо: `wasm_nn.kenga`, `wasm_report.kenga`, `wasm_map.kenga`, `wasm_data.kenga`,
и единые **`examples/agent_json.kenga`** (JSON-снимок состояния),
**`examples/json_tree.kenga`** (вложенные списки, struct ↔ JSON, `json_eq`,
`json_set_at`, обход дерева) и **`examples/agent_runtime.kenga`** (Stage 3 Agent
Runtime: память, State Engine, Tool Runtime, Neural Core, Host Capability
Interface, лимиты, перезапуск по JSON-снимку; см. `docs/AGENT_RUNTIME.md`) — один
исходник для WASM, lite и more-VM с побайтово одинаковым выводом; Stage 4 —
`examples/living_agent.kenga` (локальный fixed-point i64 Q1024 MLP, replay,
адаптация с откатом, версионированный JSON-снимок; см.
`docs/LIVING_AGENT.md`), `examples/living_agent_smoke.kenga` (быстрый CI smoke),
а также Stage 4.1 `examples/living_agent_v2.kenga` / `examples/living_agent_v2_smoke.kenga`
(A_guard acceptance vs закрытый A_test, seeds 201–205, raw/normalized/canonical bytes;
см. `docs/LIVING_AGENT_V2.md`), а также Stage 5 `examples/general_agent.kenga` /
`examples/general_agent_smoke.kenga` (Transfer, Continual A→B→C→A', Self-Improvement
V-политика и ablations, портируемый Prophet-совместимый слой; см.
`docs/GENERAL_AGENT.md`), а также Stage 5.5 `examples/general_agent_v2.kenga` /
`examples/general_agent_v2_smoke.kenga`, а также Stage 5.6
`examples/general_agent_v3.kenga` / `examples/general_agent_v3_smoke.kenga`
(Experience Intelligence: Memory Value, Selection, Capacity Efficiency;
см. `docs/GENERAL_AGENT_V3.md`, протокол `docs/EXPERIENCE_INTELLIGENCE_PROTOCOL.md`),
а также Stage 5.7 `examples/general_agent_v4.kenga` / `examples/general_agent_v4_smoke.kenga`
(Memory-Driven Learning: 2×2 storage×retrieval, фиксированные H=2/H=4 против H=8; см.
`docs/GENERAL_AGENT_V4.md`, протокол `docs/MEMORY_DRIVEN_LEARNING_PROTOCOL.md`) (расширенный Transfer/detector, отдельный
Iris-3 softmax, 5 continual-вариантов, 36-сетка Self-Improvement и две стратегии;
raw/normalized/canonical/SHA-256; см. `docs/GENERAL_AGENT_V2.md`; проект LM без кода —
`docs/KENGA_LANGUAGE_MODEL.md`). Smoke: 16 примеров WASM↔lite + тройной паритет
`agent_json`/`json_tree`/`agent_runtime`; Stage 4 smoke —
`scripts/living-smoke.sh/.cmd`, Stage 4.1 — `scripts/living-v2-smoke.sh/.cmd`,
Stage 5 — `scripts/general-smoke.sh/.cmd`, Stage 5.5 — `scripts/general-v2-smoke.sh/.cmd` /
`general-v2-pilot.sh/.cmd` / `general-v2-research.sh/.cmd`, Stage 5.6 —
`scripts/general-v3-smoke.sh/.cmd` / `general-v3-pilot.sh/.cmd` /
`general-v3-research.sh/.cmd`, Stage 5.7 — `scripts/general-v4-smoke.sh/.cmd` /
`general-v4-pilot.sh/.cmd` / `general-v4-research.sh/.cmd`; Prophet-мосты `examples/living_prophet_bridge.kenga`
и `examples/general_prophet_bridge.kenga`
— lite/more (в WASM нет `Memory`/Prophet builtins). Пока нет в WASM: `list`-параметры, `xs[i] += v`,
прямая вложенная индексация `xs[i][j]` для dyn-списков, `dyn`-арифметика без
скалярного операнда, legacy `json_get/json_set/json_escape`, интерполяция
`${...}`, `enum`/`match`, события, `import`, файлы/сеть, GC; прямой
`json_encode(struct)` не портативен (используйте функции конверсии); неподдерживаемое
даёт `wasm emit error: ...`. Таблица различий WASM/lite/more-VM — в
`docs/WASM.md`; подробности и JS ABI там же.



## Примеры по темам

| Тема | Файл |
|---|---|
| Hello | `examples/hello.kenga` |
| Showcase | `examples/showcase.kenga` |
| Struct | `examples/native_struct.kenga` |
| World-model | `examples/ml/world_model.kenga` |
| Тензоры | `examples/ml/tensor_core.kenga` |
| SGD | `examples/ml/train_sgd.kenga` |
| Autograd tape | `examples/ml/autograd_tape.kenga` |
| MLP + tape | `examples/ml/mlp_autograd.kenga` |
| Softmax tape | `examples/ml/softmax_tape.kenga` |
| else if / transpose | `examples/control_elif.kenga` |
| Vision | `examples/ml/vision_ppm.kenga` |
| Fusion | `examples/ml/fusion.kenga` |
| Prophet | `examples/prophet.kenga` (и на `--lite`) |
| Lite | `examples/selfhost/*_lite.kenga` |
| HTTP / JSON | `examples/selfhost/net_lite.kenga` |
| Строки | `examples/selfhost/str_lab.kenga` |
| Telegram-бот | `examples/telegram_bot.kenga` — файл + Пророк, учит с чата; сеть если не слышал |
| Таймеры | `examples/async_tick.kenga` |
| more tensors / tape / vision | `examples/selfhost/tensor_more.kenga`, `tape_more.kenga`, `vision_more.kenga` |
| more print / learn / unroll | `examples/selfhost/print_more.kenga`, `learn_more.kenga`, `unroll_more.kenga`, `foresee_n_more.kenga` |
| more Prophet | `examples/selfhost/prophet_more.kenga`, `examples/prophet.kenga` |

Учить по шагам: `docs/LEARN.md` · упражнения: `docs/EXERCISES.md`.
