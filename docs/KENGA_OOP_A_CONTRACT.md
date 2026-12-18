# Kenga OOP-A — Struct Methods Contract

Дата: **2026-12-18**. Gate **OOP-A** (Struct Methods), отдельный Language-трек.
L2.2 заморожен тегом `language-gate-l2.2` (`8f750e7`).

## 1. Область и синтаксис

OOP-A расширяет только `module`-файлы (opt-in); legacy `struct` в файлах без
`module` не меняется.

```kenga
module geom;

export struct Inner { a: i64, b: i64 }

export struct Outer {
    p: Inner,
    n: i64,
    private secret: i64
}

impl Inner {
    export fn sum(self: Inner) -> i64 { return self.a + self.b; }
}

impl Outer {
    export fn total(self: Outer) -> i64 { return self.p.a + self.p.b + self.n; }
    fn hidden_helper(self: Outer) -> i64 { return self.secret; }
    export fn reveal(self: Outer) -> i64 { return self.hidden_helper(); }
}
```

- `[export] struct Name { field: type, private field: type }`; поля по
  умолчанию публичные, `private` скрывает поле. `export struct` нужен для
  использования типа из другого модуля.
- `impl Name { [export] fn method(self: Name, ...) -> T { ... } }` — методы с
  явным `self: Name`; `export` делает метод публичным. `impl` разрешён только
  в модуле-владельце типа (несколько `impl`-блоков допустимы). `impl` не
  наследуется и не открывает virtual/override.
- Вызовы: `p.method(args)` / `self.method(args)` — статическая компиляция в
  mangled-функцию `__oop_m_<type>_<method>(self, args)`. Методы могут вызывать
  другие методы, включая рекурсивные.
- Типы полей: `i64`, `f64`, `str`, `dyn` и вложенные struct-типы. Рекурсивное
  вложение по значению запрещено (`OOP-RECURSIVE-STRUCT`).
- Вложенные поля: `o.p.a` (чтение) и `o.p.a = v` (запись); вложенные литералы
  `Outer { p: Inner { a: 1, b: 2 }, n: 3 }`.
- Приёмник метода — struct-переменная/параметр/`self`; извлечение вложенной
  подструктуры `let p: Inner = o.p` и вызовы на произвольных выражениях
  отложены. `json_encode`/`json_*` на struct запрещены
  (`OOP-JSON-UNSUPPORTED`).

## 2. Форма структуры и value-семантика

- Struct — **не** сахар над `map`: front-end проверяет поля/типы и
  раскладывает вложенные структуры в компиляторно-определённые flat-leaf поля
  backend-структуры; backend получает настоящий `struct` с известными
  полями и типами.
- OOP-A structs имеют **value-семантику**: `let b = a`, присваивание,
  передача аргументов и возврат из функций/методов копируют значение.
  Для этого front-end генерирует copy-хелперы `__oop_copy_<id>` и оборачивает
  копии в `let`/присваиваниях/аргументах/возвратах; вызов метода копирует
  receiver (кроме `self` внутри метода). Мутация локальной копии не меняет
  оригинал.
- Legacy `struct` без `module` сохраняет прежнее поведение.

## 3. Типы, приватность, ошибки

- Проверяются: типы полей в литералах/присваиваниях, типы параметров/возврата
  методов, арность методов, receiver-тип, приватность полей/методов/структур,
  дубликаты полей/методов/структур, рекурсивные структуры, `impl` не в своём
  модуле.
- Приватные поля/методы доступны только внутри модуля-владельца; из другого
  модуля — `OOP-PRIVATE-FIELD` / `OOP-PRIVATE-METHOD`. Приватная структура
  снаружи — `OOP-PRIVATE-STRUCT`.
- Ошибки имеют канонический вид (до запуска backend’а):
  ```
  kenga: compile error[OOP-...]: module '<name>' line <N>: <message>
  ```
  exit 1, пустой stdout, одинаковый stderr на `wasm/lite/more/native`.
  Коды: `OOP-SYNTAX`, `OOP-DUP-STRUCT`, `OOP-DUP-FIELD`, `OOP-DUP-METHOD`,
  `OOP-UNKNOWN-FIELD`, `OOP-PRIVATE-FIELD`, `OOP-UNKNOWN-METHOD`,
  `OOP-PRIVATE-METHOD`, `OOP-METHOD-RECEIVER`, `OOP-METHOD-ARITY`,
  `OOP-METHOD-ARG`, `OOP-METHOD-RETURN`, `OOP-METHOD-SIG`,
  `OOP-FIELD-TYPE`, `OOP-MISSING-FIELD`, `OOP-RECURSIVE-STRUCT`,
  `OOP-JSON-UNSUPPORTED`, `OOP-IMPL-MODULE`, `OOP-UNKNOWN-STRUCT`,
  `OOP-PRIVATE-STRUCT`.

## 4. Вне OOP-A

Наследование, virtual/override, динамический полиморфизм, интерфейсы/traits,
статические/ассоциированные функции, конструкторы сверх литералов,
`list`/`map`-поля, рекурсивные по значению структуры, JSON-сериализация
структур, GC/ownership, вложенная подструктура как самостоятельное значение
и произвольные chained-receiver вызовы. L0–L2.2 и self-host fixpoint остаются
обязательными.
