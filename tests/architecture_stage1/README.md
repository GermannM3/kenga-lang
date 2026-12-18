# Architecture Stage 1 fixtures — Kenga Typed IR

`golden/*.ir.json` — эталонный вывод `kenga-lite emit-ir` для фикстур из
`scripts/architecture_stage1_manifest.json`:

- `oop_nested.ir.json` — `tests/conformance_oop_a/positive/nested_access_assign.kenga`
  (вложенные struct'ы, flat-leaf layout, методы, cross-module импорт);
- `oop_private.ir.json` — `tests/conformance_oop_a/positive/private_inside.kenga`
  (private-поля, private-методы, экспорт);
- `l2_real_indexer.ir.json` — `tests/apps_l2_2/file_indexer/main.kenga`
  (реальное multi-module приложение, capability-аннотации `argv`/`files`);
- `l2_nested_graph.ir.json` — `tests/conformance_l2/modules/nested_graph.kenga`
  (граф модулей, функции, выражения);
- `legacy.ir.json` — `tests/conformance/types/i64_bounds.kenga`
  (legacy fallback: `dialect: "legacy"`, `modules: []`).

Golden обновляется только осознанно:

```
python scripts/architecture_stage1.py --update-golden --skip-regression
```

и затем обязательно проверяется полным прогоном без `--update-golden`:

```
python scripts/architecture_stage1.py --json-out docs/ARCHITECTURE_STAGE1_REPORT.json
```

Схема и инварианты spans описаны в `docs/KENGA_TYPED_IR_STAGE1.md`.
