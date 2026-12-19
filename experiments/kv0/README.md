# KV0 experiment artifacts — Kenga Verified Computing

Это каталог **исследовательских артефактов KV0**, не production-компилятора.
Он не входит в существующие гейты Kenga и не меняет `bootstrap/`/`kenga/`.

- `pilots/*.kenga` — 3 пилотные функции на существующем подмножестве
  (`i64`, `List<i64>`, `while`), проверенные только smoke-запуском через
  `kenga-lite run --lite` (не доказаны).
- `obligations/*.po.json` — proof obligations формата `kenga-po` v0
  (`docs/KENGA_PROOF_OBLIGATIONS_V0.md`). Поля `checked_by` намеренно `null`:
  реальная проверка внешним checker'ом будет в KV0.7.
- `trust_manifest.json` — шаблон trust manifest v0; версия/commit/hash Lean 4
  ещё не зафиксированы (`pending-spike`).

Спецификации и контракты: `docs/KENGA_CONTRACTS_V0.md`,
`docs/KENGA_KV0_PILOTS.md`, `docs/KENGA_PROOF_CHECKER_ADR.md`.
План и критерии выхода: `docs/KENGA_VERIFIED_COMPUTING_ROADMAP.md`.

Проверить smoke пилотов (опционально):

```sh
kenga-lite run --lite experiments/kv0/pilots/sum_list.kenga
kenga-lite run --lite experiments/kv0/pilots/find_index.kenga
kenga-lite run --lite experiments/kv0/pilots/reverse_list.kenga
```
