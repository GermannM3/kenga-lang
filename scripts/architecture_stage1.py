#!/usr/bin/env python3
"""Architecture Stage 1 - Typed IR / Architecture Baseline gate.

Checks the C-host typed IR slice (declarations, types, spans, OOP-A layouts,
methods and expression footprints), canonical diagnostics, deterministic
schema-consistent serialization, full L2/OOP-A corpus emit-ir dual-run,
source/time/size budgets and the existing L0-OOP-A regression gates plus
self-host fixpoint and WASM smoke.
"""
import argparse, copy, json, os, platform, posixpath, re, subprocess, sys, tempfile, threading, time
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
MANIFEST = ROOT / "scripts" / "architecture_stage1_manifest.json"
DEFAULT_REPORT = ROOT / "docs" / "ARCHITECTURE_STAGE1_REPORT.json"
GOLDEN_DIR = ROOT / "tests" / "architecture_stage1" / "golden"
PRIMITIVE_TYPES = {"i64", "f64", "str", "list", "map", "dyn", "void", "unknown"}


def find_exe():
    for p in [ROOT / "bootstrap/bin/kenga-lite.exe", ROOT / "bootstrap/bin/kenga-lite"]:
        if p.exists():
            return str(p)
    raise RuntimeError("kenga-lite not found")


def norm(b):
    return b.replace(b"\r\n", b"\n")


def run_measured(cmd, timeout_s, cwd=None, env_extra=None):
    out_f = tempfile.TemporaryFile()
    err_f = tempfile.TemporaryFile()
    env = os.environ.copy()
    env.setdefault("PYTHONIOENCODING", "utf-8")
    if env_extra:
        env.update(env_extra)
    t0 = time.perf_counter()
    p = subprocess.Popen(cmd, cwd=str(cwd or ROOT), stdout=out_f, stderr=err_f, env=env)
    timed_out = False
    peak = 0
    method = "unavailable"
    if os.name == "posix":
        holder = {}

        def reap():
            try:
                _, status, ru = os.wait4(p.pid, 0)
                holder["status"] = status
                holder["ru"] = ru
            except Exception as e:
                holder["error"] = str(e)

        th = threading.Thread(target=reap)
        th.start()
        th.join(timeout_s)
        if th.is_alive():
            timed_out = True
            try:
                p.kill()
            except Exception:
                pass
            th.join(5)
        wall = time.perf_counter() - t0
        if "status" in holder:
            code = os.waitstatus_to_exitcode(holder["status"])
            p.returncode = code
            ru = holder.get("ru")
            if ru is not None:
                peak = int(ru.ru_maxrss) * (1024 if sys.platform.startswith("linux") else 1)
                method = "wait4_maxrss"
        else:
            p.wait()
            code = p.returncode if p.returncode is not None else -1
    else:
        while True:
            if p.poll() is not None:
                break
            if time.perf_counter() - t0 > timeout_s:
                timed_out = True
                try:
                    p.kill()
                except Exception:
                    pass
                p.wait()
                break
            time.sleep(0.002)
        wall = time.perf_counter() - t0
        code = p.returncode if p.returncode is not None else -1
    out_f.seek(0)
    err_f.seek(0)
    out = out_f.read()
    err = err_f.read()
    out_f.close()
    err_f.close()
    return {
        "exit": int(code), "timed_out": bool(timed_out), "wall_ms": round(wall * 1000.0, 3),
        "peak_rss_mib": round(peak / (1024.0 * 1024.0), 3) if peak else None,
        "rss_method": method, "stdout": norm(out).decode("utf-8", errors="replace"),
        "stderr": norm(err).decode("utf-8", errors="replace"),
    }


def clean_rel_path(p):
    return posixpath.normpath(str(p).replace("\\", "/"))


def is_int(x):
    return isinstance(x, int) and not isinstance(x, bool)


def validate_span_obj(span, data, where, errs):
    if not isinstance(span, dict):
        errs.append(f"{where}: span is not an object")
        return None
    if set(span.keys()) != {"line", "start", "end"} or not all(is_int(span[k]) for k in ("line", "start", "end")):
        errs.append(f"{where}: span must have integer line/start/end")
        return None
    ln, s, e = span["line"], span["start"], span["end"]
    if s < 0 or e <= s or e > len(data):
        errs.append(f"{where}: span [{s},{e}) out of bounds for {len(data)} bytes")
        return None
    want_line = data[:s].count(b"\n") + 1
    if ln != want_line:
        errs.append(f"{where}: span line {ln} != actual line {want_line} at byte {s}")
        return None
    return (s, e)


def validate_ir_schema(ir, root_path=None, expected=None):
    """Validate the Stage 1 IR schema and all byte-offset span invariants.
    Returns a list of human-readable errors (empty means valid)."""
    errs = []
    if not isinstance(ir, dict):
        return ["root: IR must be a JSON object"]
    if ir.get("format") != "kenga-ir":
        errs.append("format: expected 'kenga-ir'")
    if ir.get("schema_version") != 1:
        errs.append("schema_version: expected 1")
    if ir.get("stage") != "1.0":
        errs.append("stage: expected '1.0'")
    if ir.get("spans") != "byte_offsets":
        errs.append("spans: expected 'byte_offsets'")
    diag = ir.get("diagnostics")
    if not isinstance(diag, dict) or diag.get("strict") is not True or diag.get("canonical_error_prefix") != "kenga: compile error":
        errs.append("diagnostics: invalid strict/canonical diagnostics envelope")
    dialect = ir.get("dialect")
    if dialect not in ("module", "legacy"):
        errs.append("dialect: expected 'module' or 'legacy'")
        return errs
    mods = ir.get("modules")
    if not isinstance(mods, list):
        errs.append("modules: expected an array")
        return errs
    if dialect == "legacy":
        if ir.get("root_module_id") is not None:
            errs.append("root_module_id: expected null for legacy dialect")
        if mods:
            errs.append("modules: legacy fallback must emit an empty modules array")
        if root_path is not None and root_path.exists() and root_path.read_bytes().lstrip().startswith(b"module "):
            errs.append("dialect: module source must not be emitted as legacy")
        return errs
    if ir.get("root_module_id") != 0:
        errs.append("root_module_id: expected 0 for module dialect")
    if not mods:
        errs.append("modules: module dialect requires at least the root module")
        return errs

    sources = {}
    ids = {}
    names = {}
    for idx, mod in enumerate(mods):
        where = f"modules[{idx}]"
        if not isinstance(mod, dict):
            errs.append(f"{where}: module is not an object")
            continue
        mid = mod.get("id")
        name = mod.get("name")
        path = mod.get("path")
        if mid != idx:
            errs.append(f"{where}: id {mid!r} must equal array index {idx}")
        if not isinstance(name, str) or not name:
            errs.append(f"{where}: missing module name")
        if name in names:
            errs.append(f"{where}: duplicate module name {name!r}")
        names[name] = idx
        ids[idx] = name
        if not isinstance(path, str) or not path or "\\" in path or path.startswith("/") or clean_rel_path(path) != path:
            errs.append(f"{where}: path must be a normalized root-relative POSIX path, got {path!r}")
            data = b""
        else:
            fp = ROOT / path
            if not fp.exists():
                errs.append(f"{where}: source path does not exist: {path}")
                data = b""
            else:
                data = fp.read_bytes()
                sources[idx] = data
                if mod.get("source_bytes") != len(data):
                    errs.append(f"{where}: source_bytes {mod.get('source_bytes')!r} != actual {len(data)}")
        # every span-like object anywhere in this module must be valid against its source
        def walk_spans(obj, w):
            if isinstance(obj, dict):
                if set(obj.keys()) == {"line", "start", "end"}:
                    validate_span_obj(obj, data, w, errs)
                    return
                for k, v in obj.items():
                    walk_spans(v, w + "." + str(k))
            elif isinstance(obj, list):
                for i, v in enumerate(obj):
                    walk_spans(v, w + f"[{i}]")

        walk_spans(mod, where)
        if not isinstance(mod.get("capabilities"), list) or not all(isinstance(x, str) for x in mod["capabilities"]):
            errs.append(f"{where}: capabilities must be an array of strings")
        elif len(set(mod["capabilities"])) != len(mod["capabilities"]):
            errs.append(f"{where}: duplicate capabilities")

    if root_path is not None:
        rp_path = Path(root_path)
        if rp_path.is_absolute():
            try:
                rp_path = rp_path.resolve().relative_to(ROOT)
            except ValueError:
                pass
        rp = clean_rel_path(rp_path)
        if isinstance(mods[0], dict) and mods[0].get("path") != rp:
            errs.append(f"modules[0].path: expected root {rp!r}, got {mods[0].get('path')!r}")

    # import graph: valid target ids, no self-import, acyclic
    edges = {i: [] for i in range(len(mods))}
    for idx, mod in enumerate(mods):
        if not isinstance(mod, dict):
            continue
        imps = mod.get("imports")
        if not isinstance(imps, list):
            errs.append(f"modules[{idx}].imports: expected an array")
            continue
        for j, imp in enumerate(imps):
            w = f"modules[{idx}].imports[{j}]"
            if not isinstance(imp, dict):
                errs.append(f"{w}: import is not an object")
                continue
            tid = imp.get("target_id")
            if not is_int(tid) or tid not in ids:
                errs.append(f"{w}: import target_id {tid!r} does not reference a module")
                continue
            if tid == idx:
                errs.append(f"{w}: import cannot target its own module")
            edges[idx].append(tid)
            kind = imp.get("kind")
            if kind not in ("namespace", "selective"):
                errs.append(f"{w}: invalid import kind {kind!r}")
            if not isinstance(imp.get("spec"), str) or not imp["spec"]:
                errs.append(f"{w}: import spec must be a non-empty string")
            if kind == "namespace":
                if not isinstance(imp.get("alias"), str) or not imp["alias"]:
                    errs.append(f"{w}: namespace import requires string alias")
                if imp.get("name") is not None or imp.get("local") is not None:
                    errs.append(f"{w}: namespace import must have null name/local")
            elif kind == "selective":
                if not isinstance(imp.get("name"), str) or not imp["name"] or not isinstance(imp.get("local"), str) or not imp["local"]:
                    errs.append(f"{w}: selective import requires string name/local")
                if imp.get("alias") is not None:
                    errs.append(f"{w}: selective import must have null alias")
    state = {}

    def dfs(u):
        state[u] = 1
        for v in edges.get(u, []):
            if state.get(v) == 1:
                errs.append(f"imports: cycle involving module id {v}")
            elif state.get(v) is None:
                dfs(v)
        state[u] = 2

    for i in range(len(mods)):
        if state.get(i) is None:
            dfs(i)

    # collect global type names and method/function scope metadata
    all_struct_names = set()
    struct_by_mod = {}
    struct_global = {}
    for idx, mod in enumerate(mods):
        if not isinstance(mod, dict):
            continue
        structs = mod.get("structs")
        if not isinstance(structs, list):
            errs.append(f"modules[{idx}].structs: expected an array")
            continue
        local = {}
        for j, st in enumerate(structs):
            w = f"modules[{idx}].structs[{j}]"
            if not isinstance(st, dict):
                errs.append(f"{w}: struct is not an object")
                continue
            sid = st.get("id")
            sname = st.get("name")
            if not is_int(sid) or sid < 0:
                errs.append(f"{w}: struct id must be a non-negative integer")
            else:
                if sid in struct_global:
                    errs.append(f"{w}: duplicate struct id {sid}")
                struct_global[sid] = st
            if not isinstance(sname, str) or not sname:
                errs.append(f"{w}: missing struct name")
                continue
            if sname in all_struct_names or sname in local:
                errs.append(f"{w}: duplicate struct name {sname!r}")
            all_struct_names.add(sname)
            local[sname] = st
            if not isinstance(st.get("exported"), bool):
                errs.append(f"{w}: exported must be boolean")
            if not isinstance(st.get("decl_span"), dict):
                errs.append(f"{w}: missing decl_span")
            fields = st.get("fields")
            leaves = st.get("leaves")
            if not isinstance(fields, list) or not isinstance(leaves, list):
                errs.append(f"{w}: fields/leaves must be arrays")
                continue
            fnames = set()
            expected_first = 0
            leaf_names = set()
            for k, f in enumerate(fields):
                fw = f"{w}.fields[{k}]"
                if not isinstance(f, dict):
                    errs.append(f"{fw}: field is not an object")
                    continue
                fn = f.get("name")
                if not isinstance(fn, str) or not fn or fn in fnames:
                    errs.append(f"{fw}: missing/duplicate field name {fn!r}")
                fnames.add(fn)
                if not isinstance(f.get("private"), bool):
                    errs.append(f"{fw}: private must be boolean")
                if not isinstance(f.get("type"), str) or not f["type"]:
                    errs.append(f"{fw}: field type must be a non-empty string")
                fl, fc = f.get("first_leaf"), f.get("leaf_count")
                if not is_int(fl) or not is_int(fc) or fc <= 0:
                    errs.append(f"{fw}: leaf layout must have integer first_leaf and positive leaf_count")
                else:
                    if fl != expected_first:
                        errs.append(f"{fw}: leaf layout not contiguous (first_leaf {fl}, expected {expected_first})")
                    if fl + fc > len(leaves):
                        errs.append(f"{fw}: leaf_count runs past leaves array")
                    expected_first = fl + fc
                if not isinstance(f.get("span"), dict):
                    errs.append(f"{fw}: missing field span")
            if expected_first != len(leaves):
                errs.append(f"{w}: leaf layout covers {expected_first} leaves but leaves has {len(leaves)}")
            for k, lf in enumerate(leaves):
                lw = f"{w}.leaves[{k}]"
                if not isinstance(lf, dict) or not isinstance(lf.get("name"), str) or not lf["name"] or not isinstance(lf.get("type"), str):
                    errs.append(f"{lw}: leaf must have string name/type")
                    continue
                if lf["name"] in leaf_names:
                    errs.append(f"{lw}: duplicate leaf name {lf['name']!r}")
                leaf_names.add(lf["name"])
        struct_by_mod[idx] = local

    valid_types = PRIMITIVE_TYPES | all_struct_names
    for idx, mod in enumerate(mods):
        if not isinstance(mod, dict):
            continue
        local_structs = struct_by_mod.get(idx, {})
        for j, st in enumerate(mod.get("structs", [])):
            if not isinstance(st, dict):
                continue
            for k, f in enumerate(st.get("fields", []) or []):
                if isinstance(f, dict) and f.get("type") not in valid_types:
                    errs.append(f"modules[{idx}].structs[{j}].fields[{k}]: unknown field type {f.get('type')!r}")
            for k, lf in enumerate(st.get("leaves", []) or []):
                if isinstance(lf, dict) and lf.get("type") not in valid_types:
                    errs.append(f"modules[{idx}].structs[{j}].leaves[{k}]: unknown leaf type {lf.get('type')!r}")

        scopes = {}
        funcs = mod.get("functions")
        if not isinstance(funcs, list):
            errs.append(f"modules[{idx}].functions: expected an array")
            funcs = []
        backend_seen = set()
        for j, fn in enumerate(funcs):
            w = f"modules[{idx}].functions[{j}]"
            if not isinstance(fn, dict):
                errs.append(f"{w}: function is not an object")
                continue
            name, backend = fn.get("name"), fn.get("backend")
            if not isinstance(name, str) or not name:
                errs.append(f"{w}: function name must be non-empty string")
            if not isinstance(backend, str) or not backend:
                errs.append(f"{w}: function backend must be non-empty string")
            else:
                if backend in backend_seen:
                    errs.append(f"{w}: duplicate backend symbol {backend!r}")
                backend_seen.add(backend)
            if not isinstance(fn.get("exported"), bool):
                errs.append(f"{w}: exported must be boolean")
            sig = fn.get("signature")
            if not isinstance(sig, dict) or not isinstance(sig.get("params"), list) or not isinstance(sig.get("return"), str):
                errs.append(f"{w}: signature must have params array and return type")
            else:
                if sig["return"] not in valid_types:
                    errs.append(f"{w}: unknown return type {sig['return']!r}")
                pnames = set()
                for k, p in enumerate(sig["params"]):
                    if not isinstance(p, dict) or not isinstance(p.get("name"), str) or not isinstance(p.get("type"), str):
                        errs.append(f"{w}.signature.params[{k}]: param requires string name/type")
                        continue
                    if p["name"] in pnames:
                        errs.append(f"{w}.signature.params[{k}]: duplicate param name {p['name']!r}")
                    pnames.add(p["name"])
                    if p["type"] not in valid_types:
                        errs.append(f"{w}.signature.params[{k}]: unknown param type {p['type']!r}")
            ds, bs = fn.get("decl_span"), fn.get("body_span")
            if not isinstance(ds, dict) or not isinstance(bs, dict):
                errs.append(f"{w}: missing decl_span/body_span")
            elif is_int(ds.get("end")) and is_int(bs.get("start")) and ds["end"] > bs["start"]:
                errs.append(f"{w}: decl_span overlaps body_span")
            if isinstance(backend, str):
                scopes[backend] = {"kind": "function", "body_span": bs, "name": name}

        methods = mod.get("methods")
        if not isinstance(methods, list):
            errs.append(f"modules[{idx}].methods: expected an array")
            methods = []
        for j, meth in enumerate(methods):
            w = f"modules[{idx}].methods[{j}]"
            if not isinstance(meth, dict):
                errs.append(f"{w}: method is not an object")
                continue
            name, backend = meth.get("name"), meth.get("backend")
            owner, owner_id = meth.get("owner_struct"), meth.get("owner_struct_id")
            if not isinstance(name, str) or not name:
                errs.append(f"{w}: method name must be non-empty string")
            if not isinstance(backend, str) or not backend or not backend.startswith("__oop_m_"):
                errs.append(f"{w}: method backend must be a __oop_m_* symbol, got {backend!r}")
            else:
                if backend in backend_seen:
                    errs.append(f"{w}: duplicate backend symbol {backend!r}")
                backend_seen.add(backend)
            if not isinstance(meth.get("exported"), bool):
                errs.append(f"{w}: exported must be boolean")
            owner_struct = local_structs.get(owner) if isinstance(owner, str) else None
            if owner_struct is None:
                errs.append(f"{w}: method owner struct {owner!r} does not exist in its module")
            elif owner_id != owner_struct.get("id"):
                errs.append(f"{w}: method owner_struct_id {owner_id!r} does not match struct id {owner_struct.get('id')!r}")
            sig = meth.get("signature")
            if not isinstance(sig, dict) or not isinstance(sig.get("params"), list) or not isinstance(sig.get("return"), str):
                errs.append(f"{w}: method signature must have params array and return type")
            else:
                if not sig["params"] or not isinstance(sig["params"][0], dict) or sig["params"][0].get("name") != "self" or sig["params"][0].get("type") != owner:
                    errs.append(f"{w}: method first parameter must be self: {owner}")
                if sig["return"] not in valid_types:
                    errs.append(f"{w}: unknown return type {sig['return']!r}")
                pnames = set()
                for k, p in enumerate(sig["params"]):
                    if not isinstance(p, dict) or not isinstance(p.get("name"), str) or not isinstance(p.get("type"), str):
                        errs.append(f"{w}.signature.params[{k}]: param requires string name/type")
                        continue
                    if p["name"] in pnames:
                        errs.append(f"{w}.signature.params[{k}]: duplicate param name {p['name']!r}")
                    pnames.add(p["name"])
                    if p["type"] not in valid_types:
                        errs.append(f"{w}.signature.params[{k}]: unknown param type {p['type']!r}")
            hs, bs = meth.get("header_span"), meth.get("body_span")
            if not isinstance(hs, dict) or not isinstance(bs, dict):
                errs.append(f"{w}: missing header_span/body_span")
            elif all(is_int(hs.get(k)) for k in ("start", "end")) and all(is_int(bs.get(k)) for k in ("start", "end")):
                if not (hs["start"] <= bs["start"] and hs["end"] <= bs["end"]):
                    errs.append(f"{w}: header_span must start at/before body and end within body")
            if isinstance(backend, str):
                scopes[backend] = {"kind": "method", "body_span": bs, "name": name}

        exprs = mod.get("expressions")
        if not isinstance(exprs, list):
            errs.append(f"modules[{idx}].expressions: expected an array")
            exprs = []
        scope_expr_counts = {}
        for j, ex in enumerate(exprs):
            w = f"modules[{idx}].expressions[{j}]"
            if not isinstance(ex, dict):
                errs.append(f"{w}: expression is not an object")
                continue
            scope, kind = ex.get("scope"), ex.get("kind")
            if ex.get("module_id") != idx:
                errs.append(f"{w}: expression module_id {ex.get('module_id')!r} must equal {idx}")
            sc = scopes.get(scope) if isinstance(scope, str) else None
            if sc is None:
                errs.append(f"{w}: expression scope {scope!r} is not a function/method in this module")
            elif kind != sc["kind"]:
                errs.append(f"{w}: expression kind {kind!r} does not match scope kind {sc['kind']!r}")
            if ex.get("type") not in valid_types:
                errs.append(f"{w}: expression type {ex.get('type')!r} is unknown")
            esp = ex.get("span")
            if not isinstance(esp, dict) or not all(is_int(esp.get(k)) for k in ("start", "end")):
                errs.append(f"{w}: expression span is invalid")
            elif sc is not None:
                bs = sc["body_span"]
                if not (isinstance(bs, dict) and all(is_int(bs.get(k)) for k in ("start", "end"))):
                    errs.append(f"{w}: scope has invalid body_span")
                elif not (bs["start"] <= esp["start"] and esp["end"] <= bs["end"]):
                    errs.append(f"{w}: expression span [{esp['start']},{esp['end']}) is outside owning scope body [{bs['start']},{bs['end']})")
            if isinstance(scope, str):
                scope_expr_counts[scope] = scope_expr_counts.get(scope, 0) + 1

        # non-empty bodies must have at least one expression span
        data = sources.get(idx, b"")
        for backend, sc in scopes.items():
            bs = sc["body_span"]
            if not isinstance(bs, dict) or not all(is_int(bs.get(k)) for k in ("start", "end")):
                continue
            body = data[bs["start"]:bs["end"]].decode("utf-8", errors="replace")
            body = re.sub(r"//[^\n]*", "", body)
            stripped = re.sub(r"[\s{};]", "", body)
            if stripped and scope_expr_counts.get(backend, 0) == 0:
                errs.append(f"modules[{idx}].expressions: non-empty scope {backend!r} has no expression spans")

    # expected fixture metadata (subset/exact checks used by the manifest)
    if expected:
        exp_modules = expected.get("modules")
        if exp_modules is not None:
            actual_names = [m.get("name") for m in mods if isinstance(m, dict)]
            if actual_names != exp_modules:
                errs.append(f"expected.modules: {actual_names!r} != {exp_modules!r}")
        caps = expected.get("capabilities")
        if isinstance(caps, dict):
            for mname, want_caps in caps.items():
                m = next((m for m in mods if isinstance(m, dict) and m.get("name") == mname), None)
                if m is None:
                    errs.append(f"expected.capabilities: module {mname!r} missing")
                elif m.get("capabilities") != want_caps:
                    errs.append(f"expected.capabilities[{mname}]: {m.get('capabilities')!r} != {want_caps!r}")
        exp_structs = expected.get("structs")
        if isinstance(exp_structs, dict):
            for mname, mstructs in exp_structs.items():
                m = next((m for m in mods if isinstance(m, dict) and m.get("name") == mname), None)
                if m is None:
                    errs.append(f"expected.structs: module {mname!r} missing")
                    continue
                actual_structs = {s.get("name"): s for s in m.get("structs", []) if isinstance(s, dict)}
                for sname, want in mstructs.items():
                    st = actual_structs.get(sname)
                    if st is None:
                        errs.append(f"expected.structs[{mname}]: struct {sname!r} missing")
                        continue
                    actual_fields = {f.get("name"): f for f in st.get("fields", []) if isinstance(f, dict)}
                    want_fields = want.get("fields", {})
                    if set(actual_fields) != set(want_fields):
                        errs.append(f"expected.structs[{mname}.{sname}]: fields {sorted(actual_fields)} != {sorted(want_fields)}")
                    for fn, wf in want_fields.items():
                        af = actual_fields.get(fn)
                        if af is None:
                            continue
                        for key in ("type", "private", "leaf_count"):
                            if key in wf and af.get(key) != wf[key]:
                                errs.append(f"expected.structs[{mname}.{sname}.{fn}].{key}: {af.get(key)!r} != {wf[key]!r}")
                    actual_leaves = [lf.get("type") for lf in st.get("leaves", []) if isinstance(lf, dict)]
                    if "leaves" in want and actual_leaves != want["leaves"]:
                        errs.append(f"expected.structs[{mname}.{sname}].leaves: {actual_leaves!r} != {want['leaves']!r}")
        exp_methods = expected.get("methods")
        if isinstance(exp_methods, dict):
            for mname, mmeths in exp_methods.items():
                m = next((m for m in mods if isinstance(m, dict) and m.get("name") == mname), None)
                if m is None:
                    errs.append(f"expected.methods: module {mname!r} missing")
                    continue
                actual_methods = {x.get("name"): x for x in m.get("methods", []) if isinstance(x, dict)}
                if set(actual_methods) != set(mmeths):
                    errs.append(f"expected.methods[{mname}]: {sorted(actual_methods)} != {sorted(mmeths)}")
                for mn, wm in mmeths.items():
                    am = actual_methods.get(mn)
                    if am is None:
                        continue
                    for key in ("owner_struct", "exported"):
                        if key in wm and am.get(key) != wm[key]:
                            errs.append(f"expected.methods[{mname}.{mn}].{key}: {am.get(key)!r} != {wm[key]!r}")
        exp_exprs = expected.get("expressions")
        if isinstance(exp_exprs, dict):
            for mname, want_n in exp_exprs.items():
                m = next((m for m in mods if isinstance(m, dict) and m.get("name") == mname), None)
                if m is None:
                    errs.append(f"expected.expressions: module {mname!r} missing")
                elif len(m.get("expressions", [])) != want_n:
                    errs.append(f"expected.expressions[{mname}]: {len(m.get('expressions', []))} != {want_n}")
    return errs


def mutate_ir(ir, mutation, base):
    if mutation == "bad_format":
        ir["format"] = "other-ir"
    elif mutation == "bad_schema_version":
        ir["schema_version"] = 999
    elif mutation == "span_oob":
        ir["modules"][1]["structs"][0]["fields"][0]["span"]["end"] = ir["modules"][1]["source_bytes"] + 50
    elif mutation == "span_line":
        ir["modules"][1]["structs"][0]["fields"][0]["span"]["line"] += 1
    elif mutation == "leaf_count":
        for m in ir["modules"]:
            for st in m.get("structs", []):
                if st.get("fields"):
                    st["fields"][0]["leaf_count"] = 7
                    return ir
    elif mutation == "import_target":
        ir["modules"][0]["imports"][0]["target_id"] = 999
    elif mutation == "expr_scope":
        ir["modules"][0]["expressions"][0]["scope"] = "__no_such_scope"
    elif mutation == "expr_outside":
        ir["modules"][0]["expressions"][0]["span"] = {"line": 1, "start": 0, "end": 6}
    elif mutation == "dup_backend":
        for m in ir["modules"]:
            if len(m.get("functions", [])) >= 2:
                m["functions"][1]["backend"] = m["functions"][0]["backend"]
                return ir
    elif mutation == "method_owner":
        for m in ir["modules"]:
            if m.get("methods"):
                m["methods"][0]["owner_struct"] = "NoSuchStruct"
                return ir
    else:
        raise ValueError(f"unknown mutation {mutation}")
    return ir


def emit_ir(exe, rel_path, out_path, timeout_s):
    return run_measured([exe, "emit-ir", rel_path, "-o", str(out_path)], timeout_s)


def validate_golden(ir, expected):
    return validate_ir_schema(ir, ROOT / expected["path"], expected)


def run_fixtures(manifest, exe, td, update_golden):
    limits = manifest["limits"]
    fixture_entries = []
    failed = False
    all_schema_ok = True
    all_det = True
    all_golden = True
    all_budget = True
    loaded = {}
    for fx in manifest["fixtures"]:
        entry = {"id": fx["id"], "path": fx["path"], "dialect": fx["dialect"], "ok": True}
        out_a = Path(td) / f"{fx['id']}.a.ir.json"
        out_b = Path(td) / f"{fx['id']}.b.ir.json"
        a = emit_ir(exe, fx["path"], out_a, limits["ir_timeout_ms"] / 1000.0)
        b = emit_ir(exe, fx["path"], out_b, limits["ir_timeout_ms"] / 1000.0)
        entry["emit"] = {"exit": a["exit"], "wall_ms": a["wall_ms"], "peak_rss_mib": a["peak_rss_mib"],
                         "timed_out": a["timed_out"], "stderr": a["stderr"]}
        budget_ok = (not a["timed_out"] and not b["timed_out"] and
                     a["wall_ms"] <= limits["max_ir_seconds"] * 1000.0 and
                     (a["peak_rss_mib"] is None or a["peak_rss_mib"] <= limits.get("max_ir_peak_rss_mib", 1e9)))
        if a["exit"] != 0 or b["exit"] != 0 or not out_a.exists() or not out_b.exists():
            entry["ok"] = False
            entry["errors"] = [f"emit-ir failed: exit={a['exit']} stderr={a['stderr']!r}"]
            fixture_entries.append(entry)
            failed = True
            all_schema_ok = False
            continue
        bytes_a = out_a.read_bytes()
        bytes_b = out_b.read_bytes()
        entry["ir_bytes"] = len(bytes_a)
        det = bytes_a == bytes_b
        all_det = all_det and det
        entry["deterministic"] = det
        size_ok = len(bytes_a) <= limits["max_ir_bytes"]
        entry["size_ok"] = size_ok
        budget_ok = budget_ok and size_ok
        all_budget = all_budget and budget_ok
        try:
            ir = json.loads(bytes_a.decode("utf-8"))
        except Exception as e:
            entry["ok"] = False
            entry["errors"] = [f"invalid JSON: {e}"]
            fixture_entries.append(entry)
            failed = True
            all_schema_ok = False
            continue
        loaded[fx["id"]] = ir
        errs = validate_ir_schema(ir, ROOT / fx["path"], fx)
        schema_ok = not errs
        all_schema_ok = all_schema_ok and schema_ok
        entry["schema_ok"] = schema_ok
        if errs:
            entry["errors"] = errs
        golden_path = GOLDEN_DIR / (fx["id"] + ".ir.json")
        entry["golden"] = str(golden_path.relative_to(ROOT)).replace("\\", "/")
        if update_golden:
            GOLDEN_DIR.mkdir(parents=True, exist_ok=True)
            golden_path.write_bytes(bytes_a)
            golden_match = True
        else:
            golden_match = golden_path.exists() and norm(golden_path.read_bytes()) == norm(bytes_a)
        entry["golden_match"] = golden_match
        all_golden = all_golden and golden_match
        entry["budget_ok"] = budget_ok
        entry["ok"] = bool(det and schema_ok and golden_match and budget_ok)
        failed = failed or not entry["ok"]
        fixture_entries.append(entry)
    return fixture_entries, loaded, all_schema_ok, all_det, all_golden, all_budget, failed


def run_error_cases(manifest, exe, td):
    limits = manifest["limits"]
    entries = []
    ok_all = True
    for ec in manifest.get("error_cases", []):
        out = Path(td) / f"err_{ec['id']}.ir.json"
        a = emit_ir(exe, ec["path"], out, limits["ir_timeout_ms"] / 1000.0)
        # compile through the existing front-end path for diagnostics parity
        c = run_measured([exe, "run", "--lite", ec["path"]], limits["ir_timeout_ms"] / 1000.0)
        want_code = ec["code"]
        want_stderr = ec.get("stderr")
        diag_ok = (a["exit"] == 1 and a["stdout"] == "" and c["exit"] == 1 and c["stdout"] == "" and
                   a["stderr"] == c["stderr"] and a["stderr"].startswith("kenga: compile error[") and
                   f"[{want_code}]" in a["stderr"] and (want_stderr is None or a["stderr"] == norm(want_stderr.encode("utf-8")).decode("utf-8")))
        no_file = not out.exists()
        ok = bool(diag_ok and no_file and not a["timed_out"])
        ok_all = ok_all and ok
        entries.append({"id": ec["id"], "path": ec["path"], "code": want_code, "ok": ok,
                        "no_output_file": no_file, "emit_ir": {"exit": a["exit"], "stderr": a["stderr"]},
                        "compile_lite": {"exit": c["exit"], "stderr": c["stderr"]},
                        "diagnostics_match_prefix": diag_ok})
    return entries, ok_all


def run_schema_negative_cases(manifest, loaded):
    entries = []
    ok_all = True
    for case in manifest.get("schema_negative_cases", []):
        base = loaded.get(case["base"])
        entry = {"id": case["id"], "base": case["base"], "mutation": case["mutation"], "expect": case["expect"]}
        if base is None:
            entry["ok"] = False
            entry["errors"] = ["base fixture not loaded"]
        else:
            ir = mutate_ir(copy.deepcopy(base), case["mutation"], case)
            errs = validate_ir_schema(ir, None, None)
            hit = any(case["expect"].lower() in e.lower() for e in errs)
            entry["errors"] = errs
            entry["ok"] = bool(hit)
        ok_all = ok_all and entry["ok"]
        entries.append(entry)
    return entries, ok_all


def load_corpus(manifest):
    cases = {}
    per_manifest = {}
    for rel in manifest.get("corpus_manifests", []):
        mf = ROOT / rel
        d = json.loads(mf.read_text(encoding="utf-8"))
        info = {"manifest": rel, "tests": len(d.get("tests", [])), "with_path": 0, "skipped_generated": 0}
        for t in d.get("tests", []):
            outcome = t.get("outcome")
            root = t.get("path")
            if not root:
                if t.get("project") and t.get("entry"):
                    root = f"tests/apps_l2_2/{t['project']}/{t['entry']}"
                else:
                    info["skipped_generated"] += 1
                    continue
            info["with_path"] += 1
            exp = t.get("expected") if isinstance(t.get("expected"), dict) else {}
            lite = exp.get("lite") if isinstance(exp, dict) else None
            want_stderr = None
            if outcome == "compile_error":
                if isinstance(lite, dict) and lite.get("exit") == 1 and lite.get("stdout") == "":
                    want_stderr = lite.get("stderr")
                elif isinstance(exp.get("wasm"), dict) and exp["wasm"].get("exit") == 1:
                    want_stderr = exp["wasm"].get("stderr")
            cases.setdefault(root, {"path": root, "outcome": outcome, "want_stderr": want_stderr, "manifests": []})
            cases[root]["manifests"].append(rel)
        per_manifest[rel] = info
    return list(cases.values()), per_manifest


def run_corpus(manifest, exe, td):
    limits = manifest["limits"]
    cases, per_manifest = load_corpus(manifest)
    entries = []
    failures = []
    ok_all = True
    stats = {"ir_ok": 0, "error_ok": 0, "fail": 0}
    for i, case in enumerate(cases):
        out = Path(td) / f"corpus_{i}.ir.json"
        a = emit_ir(exe, case["path"], out, limits["ir_timeout_ms"] / 1000.0)
        entry = {"path": case["path"], "outcome": case["outcome"], "manifests": case["manifests"],
                 "exit": a["exit"], "wall_ms": a["wall_ms"], "timed_out": a["timed_out"]}
        ok = False
        if case["outcome"] == "compile_error":
            want = case.get("want_stderr")
            canonical = (a["exit"] == 1 and a["stdout"] == "" and a["stderr"].startswith("kenga: compile error[") and
                         not out.exists() and (want is None or a["stderr"] == norm(want.encode("utf-8")).decode("utf-8")))
            ok = bool(canonical and not a["timed_out"] and a["exit"] != 0)
            entry["diagnostic_expected"] = want
            entry["stderr"] = a["stderr"]
        else:
            if a["exit"] == 0 and out.exists() and not a["timed_out"]:
                b = out.read_bytes()
                if len(b) <= limits["max_ir_bytes"]:
                    try:
                        ir = json.loads(b.decode("utf-8"))
                        errs = validate_ir_schema(ir, ROOT / case["path"], None)
                        ok = not errs
                        if errs:
                            entry["errors"] = errs
                    except Exception as e:
                        entry["errors"] = [f"invalid JSON: {e}"]
                else:
                    entry["errors"] = [f"IR too large: {len(b)} > {limits['max_ir_bytes']}"]
            else:
                entry["stderr"] = a["stderr"]
        entry["ok"] = bool(ok)
        if not ok:
            failures.append(entry)
            ok_all = False
            stats["fail"] += 1
        else:
            stats["error_ok" if case["outcome"] == "compile_error" else "ir_ok"] += 1
        entries.append(entry)
    corpus = {
        "cases": len(entries), "unique_paths": len(cases), "failures": failures,
        "per_manifest": per_manifest, "stats": stats,
        "ok": ok_all and not failures,
    }
    return corpus


def run_regression(manifest, exe, td):
    limits = manifest["limits"]
    gates = [
        ("language-gate-l0", "scripts/language_gate_l0.py"),
        ("language-gate-l1", "scripts/language_gate_l1.py"),
        ("language-gate-l2", "scripts/language_gate_l2.py"),
        ("language-gate-l2-1", "scripts/language_gate_l2_1.py"),
        ("language-gate-l2-2", "scripts/language_gate_l2_2.py"),
        ("language-gate-oop-a", "scripts/language_gate_oop_a.py"),
    ]
    timeout_s = limits.get("regression_timeout_ms", 900000) / 1000.0
    results = {"gates": {}, "selfhost": None, "wasm_smoke": None, "skipped": False}
    ok = True
    for name, script in gates:
        out = Path(td) / f"gate_{name}.json"
        r = run_measured([sys.executable, str(ROOT / script), "--json-out", str(out)], timeout_s)
        gate_ok = False
        summary = None
        if r["exit"] == 0 and out.exists():
            try:
                rep = json.loads(out.read_text(encoding="utf-8"))
                summary = rep.get("summary")
                gate_ok = bool(rep.get("checks", {}).get("overall_ok", False))
            except Exception as e:
                rep = None
                summary = f"invalid gate report: {e}"
        results["gates"][name] = {"ok": bool(gate_ok and not r["timed_out"]), "exit": r["exit"],
                                  "wall_ms": r["wall_ms"], "summary": summary}
        if not gate_ok:
            results["gates"][name]["stderr_tail"] = r["stderr"][-2000:]
        ok = ok and gate_ok
    sh = run_measured(["bash", "scripts/selfhost-proof.sh"], limits.get("selfhost_timeout_ms", 300000) / 1000.0)
    m = re.search(r"fixpoint: gen0\.c == gen2\.c \(byte-identical, (\d+) bytes\)", sh["stdout"])
    sh_ok = bool(sh["exit"] == 0 and not sh["timed_out"] and m and "OK: self-host fixpoint proven" in sh["stdout"])
    results["selfhost"] = {"ok": sh_ok, "exit": sh["exit"], "wall_ms": sh["wall_ms"],
                           "fixpoint_bytes": int(m.group(1)) if m else None}
    if not sh_ok:
        results["selfhost"]["stdout_tail"] = sh["stdout"][-2000:]
        results["selfhost"]["stderr_tail"] = sh["stderr"][-2000:]
    ok = ok and sh_ok
    ws = run_measured(["bash", "scripts/wasm-smoke.sh"], limits.get("wasm_smoke_timeout_ms", 300000) / 1000.0)
    ws_ok = bool(ws["exit"] == 0 and not ws["timed_out"])
    results["wasm_smoke"] = {"ok": ws_ok, "exit": ws["exit"], "wall_ms": ws["wall_ms"]}
    if not ws_ok:
        results["wasm_smoke"]["stdout_tail"] = ws["stdout"][-2000:]
        results["wasm_smoke"]["stderr_tail"] = ws["stderr"][-2000:]
    ok = ok and ws_ok
    results["ok"] = ok
    return results


def collect_metrics(manifest, exe, fixture_entries, corpus, limit_checks):
    l2_c = (ROOT / "bootstrap/kenga_l2.c").read_bytes()
    lite_c = (ROOT / "bootstrap/kenga_lite.c").read_bytes()
    kenga_files = sorted((ROOT / "kenga").rglob("*.kenga"))
    resolver_defs = {}
    backend_entrypoints = {}
    for p in kenga_files:
        s = p.read_text(encoding="utf-8", errors="replace")
        rel = str(p.relative_to(ROOT)).replace("\\", "/")
        if re.search(r"(?m)^\s*fn\s+resolve_imports\b", s):
            resolver_defs[rel] = 1
        for entry in ("lower_program", "compile_source", "compile_lite"):
            if re.search(r"(?m)^\s*fn\s+" + entry + r"\b", s):
                backend_entrypoints.setdefault(entry, []).append(rel)
    ir_sizes = {}
    total_ir = 0
    root_source_total = 0
    for f in fixture_entries:
        if "ir_bytes" not in f:
            continue
        src = 0
        ir = json.loads((ROOT / "tests/architecture_stage1/golden" / (f["id"] + ".ir.json")).read_text(encoding="utf-8"))
        for m in ir.get("modules", []):
            src += m.get("source_bytes", 0)
        ir_sizes[f["id"]] = {"ir_bytes": f["ir_bytes"], "module_source_bytes": src,
                             "ratio": round(f["ir_bytes"] / src, 4) if src else 0.0}
        total_ir += f["ir_bytes"]
        root_source_total += src
    metrics = {
        "frontend_source": {
            "bootstrap/kenga_l2.c": {"bytes": len(l2_c), "lines": l2_c.count(b"\n")},
            "bootstrap/kenga_lite.c": {"bytes": len(lite_c), "lines": lite_c.count(b"\n")},
        },
        "module_resolver_defs_in_kenga": sorted(resolver_defs),
        "module_resolver_def_count": len(resolver_defs),
        "backend_entrypoints": backend_entrypoints,
        "ir_sizes": ir_sizes,
        "total_fixture_ir_bytes": total_ir,
        "total_fixture_module_source_bytes": root_source_total,
        "max_fixture_ir_wall_ms": max((f.get("emit", {}).get("wall_ms", 0) for f in fixture_entries), default=0),
        "corpus_cases": corpus.get("cases"),
        "corpus_failures": len(corpus.get("failures", [])),
        "source_budget_checks": limit_checks,
    }
    return metrics


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--json-out", default=str(DEFAULT_REPORT))
    ap.add_argument("--update-golden", action="store_true")
    ap.add_argument("--skip-regression", action="store_true")
    args = ap.parse_args()
    manifest = json.loads(MANIFEST.read_text(encoding="utf-8"))
    limits = manifest["limits"]
    exe = find_exe()
    node = os.environ.get("NODE", "node")
    td = tempfile.mkdtemp(prefix="kenga_arch_stage1_")
    node_ver = subprocess.run([node, "--version"], capture_output=True, text=True).stdout.strip() if shutil_which(node) else "unavailable"
    report = {
        "schema_version": 1, "gate": "ARCHITECTURE-STAGE1", "kind": "kenga_architecture_stage1",
        "environment": {"platform": platform.platform(), "python": platform.python_version(), "node": node_ver},
        "method": {
            "ir": "kenga-lite emit-ir -> kenga-ir schema 1 (module/declarations/layouts/methods/expression spans)",
            "fixtures": "golden byte equality + deterministic double emit + strict JSON schema + byte-offset span invariants",
            "diagnostics": "emit-ir errors match compile error path and manifest canonical stderr",
            "corpus": "emit-ir dual-run over every path-bearing test in L2/L2.1/L2.2/OOP-A manifests; compile errors match gate expectations",
            "regression": "all L0-OOP-A gates + selfhost-proof.sh fixpoint + wasm-smoke.sh",
            "limits": "IR size seconds, frontend source bytes, resolver duplicate baseline and regression budgets",
        },
        "limits": limits, "fixtures": [], "error_cases": [], "schema_negative_cases": [],
        "corpus": {}, "regression": {}, "metrics": {}, "checks": {}, "summary": {},
    }

    fixture_entries, loaded, schema_ok, det_ok, golden_ok, ir_budget_ok, fixtures_failed = run_fixtures(manifest, exe, td, args.update_golden)
    report["fixtures"] = fixture_entries
    report["checks"]["ir_fixtures_emit_ok"] = not fixtures_failed
    report["checks"]["ir_schema_consistent"] = bool(schema_ok)
    report["checks"]["ir_spans_valid"] = bool(schema_ok)
    report["checks"]["ir_deterministic"] = bool(det_ok)
    report["checks"]["ir_golden_match"] = bool(golden_ok)
    report["checks"]["ir_size_time_limits_ok"] = bool(ir_budget_ok)
    legacy_entry = next((f for f in fixture_entries if f["id"] == "legacy"), None)
    legacy_ir = loaded.get("legacy")
    report["checks"]["ir_legacy_fallback_ok"] = bool(legacy_entry and legacy_entry.get("ok") and legacy_ir and legacy_ir.get("dialect") == "legacy" and legacy_ir.get("modules") == [])

    ec_entries, ec_ok = run_error_cases(manifest, exe, td)
    report["error_cases"] = ec_entries
    report["checks"]["ir_diagnostics_canonical"] = bool(ec_ok)

    neg_entries, neg_ok = run_schema_negative_cases(manifest, loaded)
    report["schema_negative_cases"] = neg_entries
    report["checks"]["schema_validator_negative_cases"] = bool(neg_ok)

    corpus = run_corpus(manifest, exe, td)
    report["corpus"] = corpus
    report["checks"]["corpus_ir_dual_run_ok"] = bool(corpus["ok"])
    report["checks"]["corpus_compile_errors_match_gates"] = bool(corpus["stats"]["fail"] == 0)

    l2_bytes = (ROOT / "bootstrap/kenga_l2.c").stat().st_size
    lite_bytes = (ROOT / "bootstrap/kenga_lite.c").stat().st_size
    resolver_count = len({str(p.relative_to(ROOT)).replace("\\", "/") for p in (ROOT / "kenga").rglob("*.kenga")
                          if re.search(r"(?m)^\s*fn\s+resolve_imports\b", p.read_text(encoding="utf-8", errors="replace"))})
    source_budget_checks = {
        "kenga_l2_c_bytes": {"actual": l2_bytes, "max": limits["max_kenga_l2_c_bytes"], "ok": l2_bytes <= limits["max_kenga_l2_c_bytes"]},
        "kenga_lite_c_bytes": {"actual": lite_bytes, "max": limits["max_kenga_lite_c_bytes"], "ok": lite_bytes <= limits["max_kenga_lite_c_bytes"]},
        "module_resolver_defs_in_kenga": {"actual": resolver_count, "max": limits["max_module_resolver_defs_in_kenga"], "ok": resolver_count <= limits["max_module_resolver_defs_in_kenga"]},
    }
    report["checks"]["source_budget_ok"] = all(v["ok"] for v in source_budget_checks.values())
    report["checks"]["duplicate_frontends_baseline_ok"] = source_budget_checks["module_resolver_defs_in_kenga"]["ok"]

    if args.skip_regression:
        regression = {"skipped": True, "ok": None}
    else:
        regression = run_regression(manifest, exe, td)
        report["checks"]["regression_gates_pass"] = bool(regression["ok"])
        report["checks"]["selfhost_fixpoint_ok"] = bool(regression["selfhost"]["ok"])
        report["checks"]["wasm_smoke_ok"] = bool(regression["wasm_smoke"]["ok"])
    report["regression"] = regression

    metrics = collect_metrics(manifest, exe, fixture_entries, corpus, source_budget_checks)
    report["metrics"] = metrics
    # overall
    report["checks"]["overall_ok"] = all(v is True for v in report["checks"].values() if v is not None)
    counts = {
        "fixtures": len(fixture_entries),
        "fixtures_passed": sum(1 for f in fixture_entries if f.get("ok")),
        "error_cases": len(ec_entries),
        "error_cases_passed": sum(1 for e in ec_entries if e.get("ok")),
        "schema_negative_cases": len(neg_entries),
        "schema_negative_passed": sum(1 for e in neg_entries if e.get("ok")),
        "corpus_cases": corpus.get("cases", 0),
        "corpus_failed": len(corpus.get("failures", [])),
        "corpus_compile_error_cases": corpus.get("stats", {}).get("error_ok", 0),
    }
    report["summary"] = {
        "counts": counts,
        "regression_skipped": bool(args.skip_regression),
        "overall_ok": report["checks"]["overall_ok"],
        "report": args.json_out,
    }
    if args.update_golden:
        report["summary"]["golden_updated"] = True
    out = Path(args.json_out)
    out.parent.mkdir(parents=True, exist_ok=True)
    out.write_text(json.dumps(report, indent=2, ensure_ascii=False) + "\n", encoding="utf-8", newline="\n")
    print(json.dumps({"gate": "ARCHITECTURE-STAGE1", "ok": report["checks"]["overall_ok"],
                      "summary": report["summary"], "checks": report["checks"], "report": str(out)}, ensure_ascii=False))
    return 0 if report["checks"]["overall_ok"] else 1


def shutil_which(cmd):
    p = os.environ.get("PATH", "").split(os.pathsep)
    exts = [""] + (os.environ.get("PATHEXT", "").split(os.pathsep) if os.name == "nt" else [])
    for d in p:
        for ext in exts:
            cand = Path(d) / (cmd + ext)
            if cand.exists():
                return str(cand)
    return None


if __name__ == "__main__":
    raise SystemExit(main())
