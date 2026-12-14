"""Round 19 local disk costs and lifecycle checks. No model calls."""

import gc
import json
import os
import tempfile
import time
import tracemalloc
from concurrent.futures import ThreadPoolExecutor
from contextlib import closing
from threading import Barrier
from unittest.mock import patch

from kvgit import Snapshot
from monkeyfs import VirtualFS
from nontainer import Store
from nontainer.commons import Commons

from .library_options import calendar_options, communication_options


def holds(store):
    return {key for key in store.repo.branches if key.startswith("@store/commons/")}


def publish(store, sid, files, size):
    with store.open(sid) as ws:
        path = "/workspace/shared/" + sid + "/"
        ws.files.fs.write_many(
            {
                path + "ABOUT.md": b"Arithmetic package",
                path + "__init__.py": b"n=1",
                **{path + f"file{i}": os.urandom(size) for i in range(files)},
            }
        )
        return ws.commit()


def measure(op, action, heads):
    reads = []
    raw = Snapshot._raw_many

    def observed(snapshot, keys):
        data = raw(snapshot, keys)
        if snapshot.commit in heads:
            reads.extend(len(v) for k, v in data.items() if VirtualFS._is_vfs_key(k))
        return data

    with patch.object(Snapshot, "_raw_many", observed):
        t = time.perf_counter()
        value = action()
        ms = round(1000 * (time.perf_counter() - t), 3)
    print(
        json.dumps({"op": op, "ms": ms, "reads": len(reads), "bytes": sum(reads)}),
        flush=True,
    )
    return value, len(reads)


def run(n, files=1, size=128, concurrency=0):
    print(json.dumps({"providers": n, "files": files, "size": size}), flush=True)
    with tempfile.TemporaryDirectory() as td, Store(td + "/repo") as store:
        ids = [f"kit{i}" for i in range(n)]
        heads = {publish(store, sid, files, size) for sid in ids}

        def make(viewer="reader"):
            return Commons(
                store,
                viewer=viewer,
                sessions=ids,
                **calendar_options(),
                **communication_options(),
            )

        v, count = measure("open", make, heads)
        assert count == 0
        with closing(v), store.open("reader", mounts=v.mounts) as ws:
            v.register(ws)

            def invoke(command):
                result = ws.terminal(command)
                assert result, result
                return result.stdout

            def notice():
                with ws.turn(inbox=ws.inbox()) as turn:
                    return turn.opening(woken=False)

            assert measure("no pins", notice, heads)[1] == 0
            for cmd in (
                "ws-commons ls",
                "ws-commons search arithmetic",
                "cat /commons/kit0/__init__.py",
                "ws-lib install kit0",
            ):
                measure(cmd, lambda cmd=cmd: invoke(cmd), heads)
            assert len(holds(store)) == n
            assert not measure("one pin", notice, heads)[0]
            assert measure("same pin", notice, heads)[1] == 0
            assert not holds(store)
            with store.open("kit0") as owner:
                owner.files.write("shared/kit0/CHANGELOG.md", "new behavior")
                heads.add(owner.commit())
            assert "new behavior" in measure("changed pin", notice, heads)[0]
            assert not measure("already seen", notice, heads)[0]
        assert not holds(store)
        # Isolate each first access from preceding operations.
        for cmd in (
            "ws-commons search arithmetic",
            "cat /commons/kit0/__init__.py",
            "ws-lib install kit0",
        ):
            with (
                closing(make("cold")) as view,
                store.open("cold", mounts=view.mounts) as ws,
            ):
                view.register(ws)
                measure("fresh " + cmd, lambda cmd=cmd: invoke(cmd), heads)
        gc.collect()
        tracemalloc.start()
        with closing(make()) as view:
            assert len(view.mounts["/commons"].fs.list("/")) == n
            used, peak = tracemalloc.get_traced_memory()
            print(
                json.dumps(
                    {
                        "retained_MiB": round(used / 2**20, 3),
                        "peak_MiB": round(peak / 2**20, 3),
                    }
                ),
                flush=True,
            )
        tracemalloc.stop()
        assert not holds(store)
        if concurrency:
            barrier = Barrier(concurrency)

            def reader(index):
                with closing(make(f"read{index}")) as view:
                    fs = view.mounts["/commons"].fs
                    assert len(fs.list("/")) == n
                    barrier.wait(timeout=90)
                    return fs.read("/kit0/__init__.py")

            with ThreadPoolExecutor(max_workers=concurrency) as pool:
                result, _ = measure(
                    "parallel " + str(concurrency),
                    lambda: list(pool.map(reader, range(concurrency))),
                    heads,
                )
                assert result == [b"n=1"] * concurrency
        assert not holds(store)
        with closing(make()) as view:
            fs = view.mounts["/commons"].fs
            assert len(fs.list("/")) == n
            store.delete("kit0", min_age=0)
            store.repo.gc(min_age=0, deep=True)
            assert fs.read("/kit0/__init__.py") == b"n=1"
        assert not holds(store)
        store.repo.gc(min_age=0, deep=True)
        with closing(make()) as view:
            assert "kit0" not in view.mounts["/commons"].fs.list("/")
        assert not holds(store)
        print(json.dumps({"gc": "passed"}), flush=True)


if __name__ == "__main__":
    for n in [10, 100, 1000]:
        run(n, concurrency=4)
    run(10, files=100)
    run(10, size=4 * 1024**2)
