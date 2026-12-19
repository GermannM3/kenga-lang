# Kenga Stage 2.1 — Generics `fn` / `struct` / `impl` (2026-12-19)

Статус: **реализован вертикальный срез Stage 2.1 — Gate
`STAGE2-GENERICS`**. Production-семантика существующих L0–OOP-A и Stage 2.0
typed collections сохранена; legacy-исходники не затронуты. Следующий срез
Stage 2.2 — traits/static bounds, `Option`/`Result`/pattern matching.

## 1. Синтаксис (module-диалект, opt-in)

```kenga
fn id<T>(x: T) -> T { return x; }

struct Box<T> { value: T }

impl<T> Box<T> {
    export fn get(self: Box<T>) -> T { return self.value; }
    export fn replace(self: Box<T>, v: T) -> Box<T> {
        return Box<T> { value: v };
    }
}

fn wrap<T>(v: T) -> Box<T> { return Box<T> { value: v }; }

fn main() -> i64 {
    let a: i64 = id(5);                       // T = i64
    let s: str = id("hi");                    // T = str
    let b: Box<i64> = wrap(9);                // Box<i64>
    println(b.get());                         // i64
    let c: Box<i64> = b.replace(11);          // Box<i64>
    c.value = 12;                             // field assignment
    let p: Pair<i64, str> = Pair<i64, str> { first: 7, second: "hi" };
    return a;
}
```

- `struct Name<T1, ...>` — до 4 параметров типа; поле может иметь тип
  параметра (`value: T`), generic-коллекцию (`List<T>`/`Map<K,V>`) или
  другой generic-инстанс.
- `impl<T1, ...> Name<T1, ...> { ... }` — generic-методы; receiver обязан быть
  `self: Name<T1, ...>` с теми же параметрами в порядке объявления.
- `fn f<T1, ...>(...) -> ...` — generic-функции; параметры типа выводятся из
  фактических типов аргументов при вызове (унификация по сигнатуре).
- Generic-типы используются в аннотациях `let`, параметрах/возвратах функций,
  методов, полях struct'ов, вложенных generic-типах (`Box<Box<i64>>`,
  `Box<List<i64>>`) и в `Box<T> { value: ... }` литералах.
- Generic-символы экспортируются/импортируются между модулями наравне с
  обычными (`export struct Box<T>`, `export fn id<T>`, `m::id(5)`,
  `m::wrap(9)`, тип `Box<i64>` из экспортированного шаблона).

## 2. Статическая семантика

Front-end `bootstrap/kenga_l2.c`:

- создаёт уникальные type-параметры (`L2_TY_TPARAM_*`) и generic-инстансы
  (`Box<i64>`, `Pair<i64, str>`, `List<T>`, ...);
- при вызове generic-функции унифицирует фактические типы аргументов с
  шаблоном сигнатуры, проверяет согласованность (например `pair(1, "a")` для
  `T,T` — ошибка), требует выводимости всех параметров и подставляет
  результат в возвращаемый тип;
- при вызове generic-метода подставляет параметры типа из типа receiver'а
  (`Box<i64>.get() -> i64`, `Box<str>.get() -> str`) и проверяет аргументы по
  подставленным типам;
- при доступе к полю/присваивании подставляет тип поля через параметры
  экземпляра (`Box<i64>.value: i64`, `Pair<i64,str>.first: i64`);
- generic-типы остаются точными в IR (`kenga-ir`): сигнатуры/поля/типы
  выражений содержат `Box<i64>`, `Pair<i64, str>`, `List<T>` и т.д.;
- generic-структуры поддерживают те же OOP-A правила private/exported,
  value-copy helper'ы, запрет рекурсии по значению
  (`OOP-RECURSIVE-STRUCT`), проверку полей/методов/аргументов.

## 3. Runtime representation: type erasure

Для совместимости со всеми 4 существующими backend'ами без переписывания
кодогенерации используется **type erasure**:

- абстрактный type-параметр `T` в backend-исходнике заменяется на `dyn`
  (`fn id<T>(x:T)->T` → `fn id(x: dyn) -> dyn`; `let y:T = x` → `let y: dyn`);
- `Box<T>` — один runtime-шаблон `struct Box { f0: dyn }`; generic-инстансы
  `Box<i64>`/`Box<str>` используют один и тот же runtime layout, различаясь
  только статическим типом во front-end'е;
- `List<T>`/`Map<K,V>` по-прежнему понижаются в `list`/`map`;
- подстановка параметров на call-site'ах и проверка типов выполняются
  статически во front-end'е; backend получает `dyn`/`list`/`map`/базовый
  struct и существующие dynamic Value-операции;
- copy-helper'ы generic-структур генерируются для базового runtime-struct'а
  (как для OOP-A).

Это осознанный компромисс Stage 2.1: статический контракт сохраняется, но
runtime-значения type-параметров — динамические (нет мономорфизации и
специализированных машинных типов). Мономорфизация/оптимизация под конкретные
типы — отдельный шаг после memory/backend-плана.

## 4. Ограничения Stage 2.1 (честно)

- В **теле** generic-функции/метода над абстрактным `T` разрешены передача,
  хранение в `Box<T>`/`List<T>`, возврат, доступ к полю/методу; операторы
  вроде `x + 1` над абстрактным `T` пока не разрешены (нужны trait-bounds
  Stage 2.2). `return x`/`let y:T = x`/`self.value` работают.
- Максимум 4 параметра типа; `Map`-ключ по-прежнему только `i64`/`str`
  (абстрактный `T` как ключ `Map<T,V>` запрещён до bounds/constraints).
- Type erasure через `dyn` означает динамическое runtime-представление
  абстрактных параметров; для generic-структур с `T` layout — один leaf `dyn`
  (несколько generic-полей/вложенные generic-структуры сохраняют flat-leaf
  позиции шаблона).
- WASM MVP по-прежнему не поддерживает list-параметры/возвраты функций:
  `generic_list_params` (`fn first<T>(xs: List<T>)`) помечен
  `optional_envs: ["wasm"]` и даёт **`unsupported`** (не pass), на
  lite/more/native — зелёный. Остальные generic-тесты проходят на всех 4
  средах.
- Generic-функции с явным указанием type-аргументов (`id<i64>(x)`) пока не
  имеют отдельного синтаксиса: вывод из аргументов обязателен; если параметр
  не встречается в аргументах (например `fn zero<T>() -> i64`), вызов
  отклоняется `L2-TYPE-GENERIC-ARG`.

## 5. Канонические ошибки

- `L2-TYPE-GENERIC-ARITY` — неверное число/дубли/структура параметров типа:
  `struct Box<T>` без `<...>`, `Box<i64, str>`, `impl Box<i64>`, `<T,T>`,
  лишний `>`, пустой список и т.п.
- `L2-TYPE-GENERIC-ARG` — недопустимый аргумент типа (`Box<list>`),
  несогласованность вывода (`pair(1,"a")`), невозможность вывести параметр
  (`zero()`).
- Ошибки несовместимости типов на конкретных позициях сохраняют прежние
  коды: `L2-TYPE-LET`, `L2-TYPE-ARG`, `L2-TYPE-RETURN`, `L2-TYPE-ASSIGN`.
- OOP-A-коды для generic-структур/методов: `OOP-RECURSIVE-STRUCT`,
  `OOP-FIELD-TYPE`, `OOP-METHOD-ARG`, `OOP-METHOD-RECEIVER`,
  `OOP-UNKNOWN-FIELD/METHOD`, `OOP-PRIVATE-*`, `OOP-DUP-*`.
- Формат прежний: `kenga: compile error[<CODE>]: module '<m>' line <n>: ...`,
  одинаковый на всех 4 средах до backend'а.

## 6. Gate `language-gate-stage2-generics`

Артефакты:

- `scripts/language_gate_stage2_generics_manifest.json` — 21 тест: 6 positive
  (5 required all-env + 1 optional WASM), 15 negative compile-error;
- `scripts/language_gate_stage2_generics.py` — раннер/отчёт (golden stdout
  parity, canonical error parity + `error_code`, wall/RSS/source-лимиты,
  `unsupported` никогда не pass);
- `tests/conformance_stage2_generics/{positive,errors,fixtures}` — generic
  identity/choose, Box<T>, Pair<A,B> swap, nested `Box<Box<i64>>` /
  `Box<List<i64>>`, cross-module generics, generic List<T> params; ошибки
  arity/inference/return/impl/recursive/field/method/receiver/unknown-param;
- `docs/LANGUAGE_GATE_STAGE2_GENERICS_REPORT.json` — **83/83 required pass**,
  1 optional WASM `unsupported` (не pass), 0 fail/skipped/input/budget;
- CI job `language-gate-stage2-generics`.

Существующие Stage 1 typed IR, L0–OOP-A, Stage 2.0 typed collections,
self-host fixpoint и wasm-smoke остаются зелёными; `bootstrap/kenga_l2.c`
бюджет Stage 1 поднят до 140000 байт (фактически ~126 KB после generics).

## 7. Дальше (Stage 2.2)

- traits/interfaces и generic bounds (`fn f<T: Show>`), статическая
  диспетчеризация, compile-time contract tests;
- операции над generic-значениями через bounds/traits (арифметика/сравнение
  по контракту);
- `Option`/`Result` и pattern matching, typed errors;
- при необходимости — мономорфизация/специализированные runtime-типы поверх
  формальной семантики памяти Stage 3.
