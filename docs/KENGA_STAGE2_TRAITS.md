# Kenga Stage 2.2 — Traits / Static Dispatch Contract (2026-12-19)

Статус: **реализован вертикальный срез Stage 2.2 — Gate `STAGE2-TRAITS`**.
Поверх Stage 2.1 Generics и Stage 2.0 typed collections; legacy и
L0–OOP-A не изменены. Следующий срез — `Option`/`Result`/pattern matching,
trait-диспетчеризация на абстрактном `T` (bounds + dispatch) и типизированные
neural/tensor-примитивы.

## 1. Синтаксис

```kenga
trait Show {
    fn show(self: Self) -> str;
}

trait Eq {
    fn eq(self: Self, other: Self) -> i64;
    fn label(self: Self) -> str;
}

struct Point { x: i64, y: i64 }

impl Show for Point {
    export fn show(self: Point) -> str {
        return "(" + to_str(self.x) + "," + to_str(self.y) + ")";
    }
}

impl<T> Describe for Box<T> { ... }     // generic trait impl

fn keep<T: Show>(x: T) -> T { return x; }
fn keep_both<T: Show + Eq>(x: T) -> T { return x; }
```

- `trait Name { [export] fn method(self: Self, ...) -> Ret; ... }` — opt-in
  compile-time контракт; допускается `export trait` (для других модулей),
  `Self` — тип реализации. Тело в trait-объявлении отсутствует.
- `impl Trait for Struct { ... }` и `impl<T> Trait for Box<T> { ... }` —
  реализация контракта. Все методы trait обязаны присутствовать с
  совместимой сигнатурой (с подстановкой `Self -> target_ty`), лишние методы
  запрещены; impl должен находиться в модуле struct'а (как OOP-A).
- Методы trait-impl компилируются в обычные OOP-A-методы структуры
  (`__oop_m_<sid>_<name>`), поэтому вызов `p.show()`/`p.eq(q)` — статическая
  диспетчеризация по конкретному типу receiver'а без runtime-таблиц.
- Trait-объявления и `impl Trait for ...` полностью удаляются из backend-
  исходника (compile-time only); работают совместно с inherent `impl Struct`.
- `fn f<T: Trait1 + Trait2>(...)` — bounds на параметрах типа generic-функции
  (до 4 bounds на параметр). При вызове после вывода типов проверяется, что
  каждый конкретный фактический тип реализует требуемый trait (включая
  generic-структуры по базовому шаблону).
- `impl<T> Trait for Box<T>` регистрирует реализацию для базового шаблона
  `Box` и доступна для любого `Box<...>`.

## 2. Семантика и ограничения Stage 2.2

- **Concrete static dispatch**: `p.show()` разрешается в
  `__oop_m_<sid>_show(...)` по статическому типу `Point`/`Box<i64>`.
- **Compile-time contract**: при `impl Trait for S` проверяются наличие всех
  методов trait, отсутствие лишних, типы параметров и возврата с подстановкой
  `Self`.
- **Bounds at call site**: `keep<T: Show>(p)` для `Point`, реализующего
  `Show`, проходит; `keep(5)` и `keep(not_impl)` дают `L2-TRAIT-BOUND`.
  Forwarding bound из другой generic-функции поддерживается для параметров
  типа (`T` с тем же bound).
- **Ограничения (честно)**:
  - trait-методы на **абстрактном** `T` внутри тела generic-функции
    (`fn f<T: Show>(x:T) { x.show(); }`) пока не поддерживаются — нужна
    статическая trait-диспетчеризация/мономорфизация; bounds пока проверяются
    на call-site'ах и в сигнатурах.
  - generic traits (`trait Foo<T>`) и bounds на generic-структурах
    (`struct Box<T: Show>`) в этом срезе не поддерживаются:
    `L2-TRAIT-SYNTAX`; generic bounds допустимы на generic-функциях.
  - `Self` вложенно в generic-контейнерах (`fn get(self: Self) -> List<Self>`)
    не тестировался/не гарантирован; базовые `Self`-параметры работают.
  - Отрицательные bound-тесты компилируются до backend'а; positive
    generic-bound-на-struct тесты (`trait_generic_bound`, `trait_multi_bounds`)
    помечены `optional_envs: ["wasm"]`: WASM MVP не боксует OOP-struct в `dyn`
    (type-erased `T`); статус `unsupported`, не `pass`. На lite/more/native
    они зелёные.
  - Trait-impl без `export` метода остаётся приватным для вызовов из других
    модулей (стандартное OOP-A правило).

## 3. Канонические ошибки

Формат прежний: `kenga: compile error[<CODE>]: module '<m>' line <n>: ...`.

- `L2-TRAIT-UNKNOWN` — неизвестный/приватный trait в `impl Trait for ...`,
  `impl`/bound-выражении, неизвестный trait в `<T: ...>`;
- `L2-TRAIT-DUP` — дубликат trait, метода trait, повторный
  `impl Trait for Struct`;
- `L2-TRAIT-MISSING` — отсутствует обязательный метод trait;
- `L2-TRAIT-EXTRA` — лишний метод в trait-impl;
- `L2-TRAIT-SIG` — несовпадение сигнатуры метода с trait (self/параметры/
  return/arity), неверный `self: Self` в trait;
- `L2-TRAIT-BOUND` — фактический тип не реализует bound generic-функции
  (включая scalar `i64` и struct без impl);
- `L2-TRAIT-SYNTAX` — generic trait / bounds на generic struct в этом срезе.

## 4. Gate `language-gate-stage2-traits`

- `scripts/language_gate_stage2_traits_manifest.json` — 21 тест: 7 positive
  (5 required all-env + 2 optional WASM), 14 negative compile-error;
- `scripts/language_gate_stage2_traits.py`, `tests/conformance_stage2_traits/`
  (`trait_show_point`, `trait_eq_label`, `trait_generic_struct`,
  `trait_with_inherent`, `trait_cross_module`, `trait_generic_bound`,
  `trait_multi_bounds`; ошибки unknown/duplicate/missing/extra/signature/
  param/self/generic-trait/struct-bound/bound-not-impl/bound-scalar/
  unknown-bound/method-duplicate);
- `docs/LANGUAGE_GATE_STAGE2_TRAITS_REPORT.json` — **82/82 required pass**,
  2 optional WASM `unsupported` (не pass), 0 fail/skipped/input/budget;
- CI job `language-gate-stage2-traits`.

Stage 1 typed IR, L0–OOP-A, Stage 2.0 collections, Stage 2.1 generics,
self-host fixpoint и wasm-smoke остаются зелёными (`bootstrap/kenga_l2.c`
137 885 байт < 140 000 бюджета).

## 5. Дальше

- trait method dispatch на абстрактном `T` (bounds) через статическую
  мономорфизацию/словари;
- `Option`/`Result` + pattern matching и typed error contract;
- typed tensor/neural primitives для направления «живых нейросетей»;
- KVC KV0.7 (Lean spike/pilots) параллельно.
