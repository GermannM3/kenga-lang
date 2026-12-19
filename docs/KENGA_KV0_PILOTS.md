# Kenga KV0 Pilots — формальные спецификации и контракты (KV0.6)

Статус: **черновик KV0**. Три пилотные функции написаны на существующем
Kenga-подмножестве (`List<i64>`, `i64`, `while` — Stage 2.0, без изменения
компилятора) и лежат в `experiments/kv0/pilots/`. Контракты ниже —
проектные (см. `docs/KENGA_CONTRACTS_V0.md`), ещё не являются синтаксисом
компилятора. Обязательства — в `experiments/kv0/obligations/*.po.json`.

Общая модель v0: `i64` — 64-битное знаковое слово с wrap-арифметикой и
trap при делении/остатке на 0; `List<i64>` — конечная последовательность,
`xs[i]` вне `[0, len(xs))` — trap; арифметика в контрактах — математические
целые `Int`, поэтому переполнение исключается предусловиями.

---

## 1. `sum_list(xs: List<i64>) -> i64`

Код: `experiments/kv0/pilots/sum_list.kenga`.

### Математическая спецификация

$$
\operatorname{spec\_sum}(\text{xs}) =
\begin{cases}
0, & \text{len}(\text{xs}) = 0 \\
\text{xs}[0] + \operatorname{spec\_sum}(\text{xs}[1..]), & \text{иначе}
\end{cases}
$$

Домен: `xs` — конечный список; `len(xs) <= 1000`; все элементы лежат в
`[-10^12, 10^12]`; сумма элементов представима в `i64` (для оценки
`1000 * 10^12 = 10^15 < 2^63`, но предусловие `sum_fits_i64(xs)` остаётся
явным контрактом).

### Draft-контракт

```kenga
fn sum_list(xs: List<i64>) -> i64
    requires { 0 <= len(xs) && len(xs) <= 1000 }
    requires { forall i: i64. 0 <= i && i < len(xs) ==> -1000000000000 <= xs[i] && xs[i] <= 1000000000000 }
    requires { sum_fits_i64(xs) }
    ensures  { result == spec_sum(xs) }
    #[total]
{
    let s: i64 = 0;
    let i: i64 = 0;
    while i < len(xs) {
        s = s + xs[i];
        i = i + 1;
    }
    return s;
}
```

Loop invariant (цикл на `while`): `0 <= i && i <= len(xs)` и
`s == spec_sum(xs[0..i])`; measure/вариант: `len(xs) - i` (неотрицателен,
убывает на 1). Нужны obligations: well-formed предусловий, `no_trap` для
`xs[i]` и `i < len(xs)`, invariant entry/preserved/exit, termination,
postcondition.

### Тестовые/граничные кейсы

- `[]` → `0`; `[1,2,3]` → `6`; `[-1, 1]` → `0`; `[10^12]` (граница) →
  `10^12`; длина `1000` из единиц → `1000`; нарушение границы/`len` —
  ошибка предусловия (не входит в домен).
- Существующий smoke: `kenga-lite run --lite experiments/kv0/pilots/sum_list.kenga`
  печатает `6`.

---

## 2. `find_index(xs: List<i64>, key: i64) -> i64`

Код: `experiments/kv0/pilots/find_index.kenga`.

### Математическая спецификация

Результат `r` — индекс первого вхождения `key` в `xs`, либо `-1`, если
`key` не встречается:

- `r == -1 ==> forall i: i64. 0 <= i && i < len(xs) ==> xs[i] != key`;
- `0 <= r && r < len(xs) ==> xs[r] == key`;
- `0 <= r && r < len(xs) ==> forall i: i64. 0 <= i && i < r ==> xs[i] != key`
  (первое вхождение).

Домен: `xs` — конечный список; `len(xs) <= 1000` (для termination/длины
доказательства; семантика не требует ограничения, но `#[total]` с явным
вариантом и буфером позволяет доказать завершение; для KV0 фиксируем
`len(xs) <= 1000`).

### Draft-контракт

```kenga
fn find_index(xs: List<i64>, key: i64) -> i64
    requires { 0 <= len(xs) && len(xs) <= 1000 }
    ensures  { result == -1 ==> forall i: i64. 0 <= i && i < len(xs) ==> xs[i] != key }
    ensures  { 0 <= result && result < len(xs) ==> xs[result] == key }
    ensures  { 0 <= result && result < len(xs) ==> forall i: i64. 0 <= i && i < result ==> xs[i] != key }
    #[total]
{
    let i: i64 = 0;
    while i < len(xs) {
        if xs[i] == key {
            return i;
        }
        i = i + 1;
    }
    return -1;
}
```

Loop invariant: `0 <= i && i <= len(xs)` и
`forall j: i64. 0 <= j && j < i ==> xs[j] != key`; variant `len(xs) - i`.
Нужны obligations: well-formed, `no_trap` индексации, invariant
entry/preserved/exit, termination, три `ensures` (с учётом раннего `return`).

### Тестовые/граничные кейсы

- `[]`, key `1` → `-1`; `[1,2,3]`, key `2` → `1`; `[1,2,2]`, key `2` →
  `1` (первое вхождение); `[5]`, key `5` → `0`; отсутствие `99` → `-1`;
  `[10^12, -10^12]`, key `-10^12` → `1`.
- Существующий smoke: `find_index(xs, 20)` → `1`, `find_index(xs, 99)` →
  `-1`.

---

## 3. `reverse_list(xs: List<i64>) -> List<i64>`

Код: `experiments/kv0/pilots/reverse_list.kenga`.

### Математическая спецификация

`result` — список той же длины, с обратным порядком:

- `len(result) == len(xs)`;
- `forall i: i64. 0 <= i && i < len(xs) ==> result[i] == xs[len(xs) - 1 - i]`.

Домен: `xs` — конечный список с `len(xs) <= 1000`; при `len(xs) == 0`
начальное `j = -1` и цикл не выполняется.

### Draft-контракт

```kenga
fn reverse_list(xs: List<i64>) -> List<i64>
    requires { 0 <= len(xs) && len(xs) <= 1000 }
    ensures  { len(result) == len(xs) }
    ensures  { forall i: i64. 0 <= i && i < len(xs) ==> result[i] == xs[len(xs) - 1 - i] }
    #[total]
{
    let out: List<i64> = list_new<i64>();
    let j: i64 = len(xs) - 1;
    while j >= 0 {
        out = push(out, xs[j]);
        j = j - 1;
    }
    return out;
}
```

Loop invariant: `-1 <= j && j < len(xs)`, `len(out) == len(xs) - 1 - j`, и
для всех `k` в `[0, len(out))`: `out[k] == xs[len(xs)-1-k]`. Variant:
`j + 1` (убывает на 1, неотрицателен). Ограничение `len <= 1000` даёт
отсутствие переполнения `j`/`len - 1` и индексов; `push` не индексирует
вне списка. Нужны obligations: well-formed, invariant
entry/preserved/exit, termination, отсутствие wrap-ошибок в `j`/`len`,
постусловия.

### Тестовые/граничные кейсы

- `[]` → `[]`; `[1]` → `[1]`; `[1,2,3]` → `[3,2,1]`; `[5,5]` → `[5,5]`;
  `[10^12, -10^12]` → `[-10^12, 10^12]`; длина `1000` — граница домена.
- Round-trip свойство `reverse_list(reverse_list(xs)) == xs` — естественное
  расширение KV2, не входит в KV0 (потребует равенства списков в логике).
- Существующий smoke печатает `3`, `2`, `1`.

---

## 4. Общие assumptions и границы KV0

- **i64**: двухкомплементарный wrap для `+ - * -`; `/`/`%` — усечение к
  нулю, `INT64_MIN/-1 = INT64_MIN`, `INT64_MIN%-1 = 0`; деление на 0 — trap.
  В контрактах KV0 математическая сумма/сравнения используются только в
  области предусловий, исключающих переполнение.
- **List<T>**: логическая модель — конечная последовательность; runtime
  handle/алиасинг не входят в контрактную модель v0. `len` не может быть
  отрицательным; `xs[i]` вне диапазона — trap.
- **Pure core**: функции не читают/не пишут внешнее состояние, не вызывают
  I/O/print/assert; `main`/smoke-тесты — вне доказанных obligations (они
  проверяют только совместимость с текущим runtime).
- **Trust boundary KV0**: frontend/ручной перевод в obligations и внешний
  checker считаются доверенными; сам KV0 не доказывает корректность
  backend'ов/runtime/CPU/Linux.
- **Не доказано в KV0**: спецификация не проверяется на полноту относительно
  намерения автора; `sum_fits_i64` и математические предикаты должны быть
  ревьюированы человеком; цепочка source→obligation остаётся trusted до KV1.

## 5. Критерии приёмки KV0.6

- [x] Три функции на существующем Kenga-подмножестве, smoke-запуск на lite.
- [x] Для каждой зафиксированы математическая спецификация, draft-контракт,
  loop invariant/variant, граничные случаи и assumptions.
- [x] Сформированы `experiments/kv0/obligations/*.po.json` в формате
  `docs/KENGA_PROOF_OBLIGATIONS_V0.md` (без ложных `checked_by`).
- [ ] KV0.7: реальная проверка выбранным checker'ом и отчёт KV0.
