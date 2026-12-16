#!/usr/bin/env node
// Minimal JS host for Kenga -> WebAssembly MVP output (no C, no wasm toolchain).
// Usage: node scripts/wasm-run.mjs program.wasm.hex
import fs from "node:fs";

const path = process.argv[2];
if (!path) {
  console.error("usage: node scripts/wasm-run.mjs program.wasm.hex");
  process.exit(2);
}
const text = fs.readFileSync(path, "utf8").trim();
if (!/^[0-9a-fA-F]+$/.test(text) || text.length % 2 !== 0) {
  console.error("wasm-run: expected even-length hex file");
  process.exit(2);
}
const bytes = Buffer.from(text, "hex");
if (bytes.length < 8 || bytes.readUInt32LE(0) !== 0x6d736100) {
  console.error("wasm-run: bad wasm magic");
  process.exit(2);
}

let mem = null;
const out = (s) => process.stdout.write(s);
const env = {
  print_i64(x, nl) {
    out(BigInt.asIntN(64, x).toString());
    if (nl) out("\n");
  },
  print_f64(x, nl) {
    out(String(x));
    if (nl) out("\n");
  },
  print_str(ptr, nl) {
    if (!mem) return;
    const u8 = new Uint8Array(mem.buffer);
    const p = ptr >>> 0;
    const len = (u8[p - 4] | (u8[p - 3] << 8) | (u8[p - 2] << 16) | (u8[p - 1] << 24)) >>> 0;
    out(Buffer.from(mem.buffer, p, len).toString("utf8"));
    if (nl) out("\n");
  },
};

try {
  const { instance } = await WebAssembly.instantiate(bytes, { env });
  mem = instance.exports.memory;
  if (!instance.exports.main) {
    console.error("wasm-run: module has no exported main");
    process.exit(1);
  }
  const r = instance.exports.main();
  if (typeof r === "bigint") {
    const code = Number(BigInt.asIntN(64, r) & 0xffffffffn);
    if (code !== 0) process.exitCode = code;
  }
} catch (e) {
  console.error("wasm-run: " + (e && e.message ? e.message : String(e)));
  process.exit(1);
}
