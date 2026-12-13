"""Time construction and first access to an opt-in commons on a local disk store."""

import gc
import os
import statistics
import tempfile
import time
import tracemalloc
from contextlib import closing

from nontainer import Store
from nontainer.commons import Commons


def measure(store, ids, label):
    def make():
        return Commons(store, sessions=ids, viewer="me")

    def one(op):
        v = make()
        if op == "list":
            assert len(v.mounts["/commons"].fs.list("/")) == len(ids)
        if op == "read":
            assert v.mounts["/commons"].fs.read("/s0/ABOUT.md") == b"A summary"
        return v

    def release(v):
        # The original prototype had no lifetime API.
        if hasattr(v, "close"):
            v.close()

    for op in ["open", "list", "read"]:
        release(one(op))
        timings = []
        for _ in range(5):
            gc.collect()
            t = time.perf_counter()
            v = one(op)
            timings.append((time.perf_counter() - t) * 1000)
            release(v)
            del v
        gc.collect()
        tracemalloc.start()
        v = one(op)
        used, peak = tracemalloc.get_traced_memory()
        tracemalloc.stop()
        release(v)
        print(
            label,
            len(ids),
            op,
            round(statistics.median(timings), 3),
            round(used / 2**20, 3),
            round(peak / 2**20, 3),
            flush=True,
        )


def run(n, files, size):
    with (
        tempfile.TemporaryDirectory() as td,
        closing(Store(path=td + "/store")) as store,
    ):
        ids = []
        for i in range(n):
            name = "s" + str(i)
            prefix = "shared/" + name + "/"
            with store.open(name) as w:
                fs = w.files.fs
                m = {
                    "/workspace/" + prefix + f"file{j}": os.urandom(size)
                    for j in range(files)
                }
                m["/workspace/" + prefix + "ABOUT.md"] = b"A summary"
                fs.write_many(m)
                w.commit()
            ids.append(name)
        measure(store, ids, (files, size))


if __name__ == "__main__":
    import nontainer

    print(nontainer.__file__)
    print(
        "files and bytes per provider | providers | operation | ms | retained MiB | peak MiB"
    )
    run(100, 1, 128)
    run(10, 100, 128)
    run(10, 1, 4 * 1024**2)
