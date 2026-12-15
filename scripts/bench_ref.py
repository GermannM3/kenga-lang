#!/usr/bin/env python3
"""Reference implementations for docs/BENCH.md (stdlib + optional numpy/torch).

Run from repository root:
  python scripts/bench_ref.py iris_pure
  python scripts/bench_ref.py iris_numpy_online
  python scripts/bench_ref.py iris_numpy_batch
  python scripts/bench_ref.py iris_torch_batch
  python scripts/bench_ref.py qdot_numpy
  python scripts/bench_ref.py qdot_torch
  python scripts/bench_ref.py living_pure

The orchestrator scripts/bench_nn.py measures wall time and peak RSS around
these processes. Each mode prints one machine-readable line.
"""
import csv
import os
import sys
import time

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
IRIS = os.path.join(ROOT, "examples", "ml", "assets", "iris.csv")
CLASSES = {"setosa": 0, "versicolor": 1, "virginica": 2}
HID = 10
LR = 0.035
EPOCHS = 180
Q_DIM = 2048
Q_ROWS = 64
Q_REPS = 2000


def load_iris():
    raw = []
    ys = []
    with open(IRIS, encoding="utf-8") as f:
        for r in csv.DictReader(f):
            raw.append([
                float(r["sepal_length"]), float(r["sepal_width"]),
                float(r["petal_length"]), float(r["petal_width"]),
            ])
            ys.append(CLASSES[r["species"]])
    X = [[(d[0] - 5.5) / 3.0, (d[1] - 3.0) / 2.0,
          (d[2] - 3.5) / 3.5, (d[3] - 1.2) / 1.3] for d in raw]
    return X, ys


def init_weights():
    w1 = []
    w2 = []
    seed = 17
    for _ in range(HID * 4):
        seed = (seed * 37 + 11) % 101
        w1.append((seed - 50) * 0.004)
    for _ in range(3 * HID):
        seed = (seed * 37 + 11) % 101
        w2.append((seed - 50) * 0.004)
    # flat w1 is [input][hidden] in Kenga demo; convert to [hidden][4] row-major
    # Demo layout is w1[h*4 + j] (input j of hidden h), w2[k*hid+h].
    return w1, [0.0] * HID, w2, [0.0, 0.0, 0.0]


def order_150():
    order = list(range(150))
    sh = 7
    for i in range(149, 0, -1):
        sh = (sh * 53 + 29) % 1009
        j = sh % (i + 1)
        order[i], order[j] = order[j], order[i]
    return order


def act(x):
    return x / (1.0 + abs(x))


def dact(x):
    d = 1.0 + abs(x)
    return 1.0 / (d * d)


def iris_pure():
    X, ys = load_iris()
    w1, b1, w2, b2 = init_weights()
    order = order_150()
    lr = LR
    for _ in range(EPOCHS):
        for idx in order:
            x = X[idx]
            want = ys[idx]
            zval = [0.0] * HID
            hval = [0.0] * HID
            for h in range(HID):
                z = w1[h * 4] * x[0] + w1[h * 4 + 1] * x[1] + w1[h * 4 + 2] * x[2] + w1[h * 4 + 3] * x[3] + b1[h]
                zval[h] = z
                hval[h] = act(z)
            oval = [0.0, 0.0, 0.0]
            for k in range(3):
                o = b2[k]
                for h in range(HID):
                    o += w2[k * HID + h] * hval[h]
                oval[k] = o
            for k in range(3):
                tgt = 1.0 if k == want else 0.0
                err = oval[k] - tgt
                b2[k] -= lr * err
                for h in range(HID):
                    w2[k * HID + h] -= lr * err * hval[h]
            for h in range(HID):
                g = 0.0
                for k in range(3):
                    tgt = 1.0 if k == want else 0.0
                    g += (oval[k] - tgt) * w2[k * HID + h]
                d = dact(zval[h])
                b1[h] -= lr * g * d
                w1[h * 4] -= lr * g * d * x[0]
                w1[h * 4 + 1] -= lr * g * d * x[1]
                w1[h * 4 + 2] -= lr * g * d * x[2]
                w1[h * 4 + 3] -= lr * g * d * x[3]
    ok = 0
    for i in range(150):
        x = X[i]
        h = [act(w1[hh * 4] * x[0] + w1[hh * 4 + 1] * x[1] + w1[hh * 4 + 2] * x[2] + w1[hh * 4 + 3] * x[3] + b1[hh]) for hh in range(HID)]
        o = [b2[k] + sum(w2[k * HID + hh] * h[hh] for hh in range(HID)) for k in range(3)]
        if max(range(3), key=lambda k: o[k]) == ys[i]:
            ok += 1
    print(f"iris ref=pure acc={ok}/150")


def iris_numpy_online():
    import numpy as np
    X, ys = load_iris()
    X = np.array(X, dtype=np.float64)
    ys = np.array(ys, dtype=np.int64)
    w1, b1, w2, b2 = init_weights()
    w1 = np.array(w1, dtype=np.float64).reshape(HID, 4)
    b1 = np.array(b1, dtype=np.float64)
    w2 = np.array(w2, dtype=np.float64).reshape(3, HID)
    b2 = np.array(b2, dtype=np.float64)
    order = order_150()
    lr = LR
    for _ in range(EPOCHS):
        for idx in order:
            x = X[idx]
            z = w1 @ x + b1
            h = z / (1.0 + np.abs(z))
            o = w2 @ h + b2
            tgt = np.zeros(3)
            tgt[ys[idx]] = 1.0
            err = o - tgt
            b2 -= lr * err
            w2 -= lr * np.outer(err, h)
            g = err @ w2
            d = 1.0 / (1.0 + np.abs(z)) ** 2
            b1 -= lr * g * d
            w1 -= lr * np.outer(g * d, x)
    z = X @ w1.T + b1
    h = z / (1.0 + np.abs(z))
    o = h @ w2.T + b2
    ok = int((o.argmax(axis=1) == ys).sum())
    print(f"iris ref=numpy_online acc={ok}/150")


def iris_numpy_batch():
    import numpy as np
    X, ys = load_iris()
    X = np.array(X, dtype=np.float64)
    ys = np.array(ys, dtype=np.int64)
    w1, b1, w2, b2 = init_weights()
    w1 = np.array(w1, dtype=np.float64).reshape(HID, 4)
    b1 = np.array(b1, dtype=np.float64)
    w2 = np.array(w2, dtype=np.float64).reshape(3, HID)
    b2 = np.array(b2, dtype=np.float64)
    tgt = np.eye(3)[ys]
    lr = 0.7
    epochs = 0
    ok = 0
    while epochs < 2000:
        z = X @ w1.T + b1
        h = z / (1.0 + np.abs(z))
        o = h @ w2.T + b2
        err = (o - tgt) / 150.0
        b2 -= lr * err.sum(axis=0)
        w2 -= lr * err.T @ h
        g = err @ w2
        d = 1.0 / (1.0 + np.abs(z)) ** 2
        b1 -= lr * (g * d).sum(axis=0)
        w1 -= lr * (g * d).T @ X
        epochs += 1
        if epochs % 25 == 0:
            z2 = X @ w1.T + b1
            h2 = z2 / (1.0 + np.abs(z2))
            o2 = h2 @ w2.T + b2
            ok = int((o2.argmax(axis=1) == ys).sum())
            if ok >= 147:
                break
    print(f"iris ref=numpy_batch acc={ok}/150 epochs={epochs}")


def iris_torch_batch():
    import torch
    torch.set_num_threads(1)
    X, ys = load_iris()
    tX = torch.tensor(X, dtype=torch.float64)
    tY = torch.tensor(ys, dtype=torch.long)
    w1, b1, w2, b2 = init_weights()
    w1 = torch.tensor(w1, dtype=torch.float64).reshape(HID, 4).requires_grad_(True)
    b1 = torch.tensor(b1, dtype=torch.float64).requires_grad_(True)
    w2 = torch.tensor(w2, dtype=torch.float64).reshape(3, HID).requires_grad_(True)
    b2 = torch.tensor(b2, dtype=torch.float64).requires_grad_(True)
    tgt = torch.nn.functional.one_hot(tY, 3).double()
    opt = torch.optim.SGD([w1, b1, w2, b2], lr=1.0)
    epochs = 0
    ok = 0
    while epochs < 2000:
        opt.zero_grad()
        z = tX @ w1.T + b1
        h = z / (1.0 + torch.abs(z))
        o = h @ w2.T + b2
        loss = ((o - tgt) ** 2).mean()
        loss.backward()
        opt.step()
        epochs += 1
        if epochs % 25 == 0:
            with torch.no_grad():
                z2 = tX @ w1.T + b1
                h2 = z2 / (1.0 + torch.abs(z2))
                o2 = h2 @ w2.T + b2
                ok = int((o2.argmax(1) == tY).sum())
            if ok >= 147:
                break
    print(f"iris ref=torch_batch acc={ok}/150 epochs={epochs}")


def qdot_numpy():
    import numpy as np
    dim, rowsn, reps = Q_DIM, Q_ROWS, Q_REPS
    w = np.array([(i % 251) - 125 for i in range(dim)], dtype=np.int32)
    row = np.array([((j * 7) % 251) - 125 for j in range(dim)], dtype=np.int32)
    rows = np.tile(row, (rowsn, 1))
    acc = 0
    for _ in range(reps):
        scores = rows @ w  # int32 dot, same arithmetic as qdot_i8
        acc += int(scores.astype(np.int64).sum())
    print(f"qdot ref=numpy checksum={acc}")


def qdot_torch():
    import torch
    torch.set_num_threads(1)
    dim, rowsn, reps = Q_DIM, Q_ROWS, Q_REPS
    w = torch.tensor([(i % 251) - 125 for i in range(dim)], dtype=torch.int32)
    row = torch.tensor([((j * 7) % 251) - 125 for j in range(dim)], dtype=torch.int32)
    rows = row.unsqueeze(0).repeat(rowsn, 1)
    acc = 0
    for _ in range(reps):
        scores = rows @ w
        acc += int(scores.sum(dtype=torch.int64).item())
    print(f"qdot ref=torch checksum={acc}")


def living_pure():
    """Same XOR growth + drift scenario as examples/ml/living_grow.kenga."""
    xs = [[0.0, 0.0], [0.0, 1.0], [1.0, 0.0], [1.0, 1.0]]
    ys = [0, 1, 1, 0]

    def acc(w1, b1, w2, b2, hid, flip):
        ok = 0
        for i in range(4):
            y = ys[i] ^ flip
            o = b2[0]
            for h in range(hid):
                z = w1[h * 2] * xs[i][0] + w1[h * 2 + 1] * xs[i][1] + b1[h]
                o += w2[h] * act(z)
            if (1 if o > 0.5 else 0) == y:
                ok += 1
        return ok

    def train_epoch(w1, b1, w2, b2, hid, flip, lr):
        for i in range(4):
            x0, x1 = xs[i]
            y = ys[i] ^ flip
            zval = [0.0] * hid
            hval = [0.0] * hid
            for h in range(hid):
                z = w1[h * 2] * x0 + w1[h * 2 + 1] * x1 + b1[h]
                zval[h] = z
                hval[h] = act(z)
            o = b2[0] + sum(w2[h] * hval[h] for h in range(hid))
            err = o - y
            b2[0] -= lr * err
            for h in range(hid):
                g = err * w2[h]
                w2[h] -= lr * err * hval[h]
                d = dact(zval[h])
                b1[h] -= lr * g * d
                w1[h * 2] -= lr * g * d * x0
                w1[h * 2 + 1] -= lr * g * d * x1

    hid = 1
    w1, b1, w2, b2 = [0.35, -0.25], [0.10], [0.40], [0.0]
    lr = 0.25
    epochs = 0
    next_grow = 10
    while epochs < 300:
        train_epoch(w1, b1, w2, b2, hid, 0, lr)
        epochs += 1
        ok = acc(w1, b1, w2, b2, hid, 0)
        if ok == 4:
            break
        if epochs >= next_grow and hid < 6:
            w1 += [-1.0, -1.0]
            b1.append(1.5)
            w2.append(0.8)
            hid += 1
            next_grow = epochs + 80
    solved = acc(w1, b1, w2, b2, hid, 0)
    frozen = acc(w1, b1, w2, b2, hid, 1)
    recovered = 0
    for d in range(1, 121):
        train_epoch(w1, b1, w2, b2, hid, 1, lr)
        if acc(w1, b1, w2, b2, hid, 1) == 4:
            recovered = d
            break
    final_ok = acc(w1, b1, w2, b2, hid, 1)
    print(f"living ref=pure xor={solved}/4 hidden={hid} epochs={epochs} frozen={frozen}/4 after_drift={final_ok}/4 recovered={recovered}")


MODES = {
    "iris_pure": iris_pure,
    "iris_numpy_online": iris_numpy_online,
    "iris_numpy_batch": iris_numpy_batch,
    "iris_torch_batch": iris_torch_batch,
    "qdot_numpy": qdot_numpy,
    "qdot_torch": qdot_torch,
    "living_pure": living_pure,
}


def main():
    if len(sys.argv) != 2 or sys.argv[1] not in MODES:
        print("usage: bench_ref.py " + "|".join(MODES), file=sys.stderr)
        return 2
    MODES[sys.argv[1]]()
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
