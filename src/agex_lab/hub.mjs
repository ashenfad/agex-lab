// One throwaway agex-studio Hub, driven by hub.py over JSON lines on stdin
// and stdout. The Hub's code comes from the checkout named on the command line.
import { rm } from "node:fs/promises";
import { join, resolve } from "node:path";
import { createInterface } from "node:readline";
import { setTimeout as delay } from "node:timers/promises";
import { pathToFileURL } from "node:url";

const [checkout, root] = process.argv.slice(2).map((path) => resolve(path));
const from = (path) => import(pathToFileURL(join(checkout, path)).href);
const MAX_OUTPUT = 16_000; // what the Hub's own agents ask for
const directory = join(root, "hub");

// stdout carries the protocol. Whatever the Hub prints goes to stderr.
const write = process.stdout.write.bind(process.stdout);
const say = (message) => write(JSON.stringify(message) + "\n");
console.log = console.info = console.debug = console.error;

// -- the spending guard --------------------------------------------------

class Refused extends Error {}
const asked = new Map();
let asks = 0;
let closing = false;
let gone = false; // nobody is left to answer

function ask(kind, details) {
    if (gone || (closing && kind === "reserve")) return Promise.reject(new Refused("The Hub is closing"));
    const id = ++asks;
    const answer = Promise.withResolvers();
    asked.set(id, answer);
    say({ ask: id, kind, ...details });
    return answer.promise;
}

/** `provider`, asking hub.py before each request and telling it what each
 *  reply cost. A request with no reply is never settled, so it keeps its
 *  reservation. */
function guarded(provider, session) {
    return {
        name: provider.name,
        transient: (error) => !(error instanceof Refused) && provider.transient(error),
        describe: (error) => error instanceof Refused ? error.message : provider.describe?.(error) ?? null,
        async *stream(messages, tools, settings, options = {}) {
            options.signal?.throwIfAborted();
            const maxTokens = Math.min(settings.maxTokens ?? MAX_OUTPUT, MAX_OUTPUT);
            const parts = messages.flatMap((message) => message.parts);
            const call = await ask("reserve", {
                session, max_output: maxTokens,
                bytes: Buffer.byteLength(JSON.stringify([messages, tools])),
                images: parts.reduce((n, part) => n + (part.kind === "image" ? 1 : part.images?.length ?? 0), 0),
            });
            for await (const event of provider.stream(messages, tools, { ...settings, maxTokens }, options)) {
                if (event.kind === "Reply") await ask("settle", { call, usage: event.message.usage ?? null });
                yield event;
            }
        },
    };
}

// -- the web ---------------------------------------------------------------

const requests = [];

/** A `fetch` that knows only the saved pages, by address without its hash. */
function savedPages(pages) {
    return async (input, init = {}) => {
        if (init.mode === "no-cors") throw new Error("not a browser");
        const url = new URL(typeof input === "string" ? input : input.url ?? input);
        url.hash = "";
        const method = (init.method ?? "GET").toUpperCase();
        const page = ["GET", "HEAD"].includes(method) && Object.hasOwn(pages, url.href) ? pages[url.href] : null;
        requests.push({ url: url.href, method, saved: page !== null });
        if (!page) throw new Error(`no saved page for ${method} ${url.href}`);
        // Response takes nothing but null for a status without a body, such as 204.
        return new Response(method === "HEAD" || !page.body ? null : Buffer.from(page.body, "base64"), {
            status: page.status, headers: { "content-type": page.type },
        });
    };
}

// -- the Hub -----------------------------------------------------------------

const resources = new AsyncDisposableStack();
let now, runtime, store, reader, tester, approvals;

async function registryFor({ script, model, provider }) {
    const { ScriptedProvider, aiSdk } = await from("node_modules/agex-ts/dist/index.js");
    if (model) {
        const { createRegistry } = await from("headless/providers/registry.mjs");
        const registry = createRegistry({ ...provider, HUB_MODEL: model });
        // `router` would let the agent's web and media tools spend unguarded.
        return { ...registry, router: undefined, model: (spec, session) => guarded(aiSdk(registry.model(spec, session)), session) };
    }
    // One queue of replies for each session, so their turns may overlap.
    const scripted = new Map();
    const providerFor = (session) => {
        if (!scripted.has(session)) scripted.set(session, new ScriptedProvider(script[session] ?? []));
        return guarded(scripted.get(session), session);
    };
    const spec = "scripted:scripted";
    return {
        defaultModel: spec, providers: [], catalog: async () => [], compaction: null,
        supports: (name) => name === spec, model: (_, session) => providerFor(session),
    };
}

/** Write a session's history. Each step is one commit, and one with a message
 *  is the agent's own, as `ws-git log` lists them. */
const commits = {}; // each seeded session's `ws-git` commits, oldest first

/** `{commit:SESSION:N}` in a file becomes the id of that session's Nth
 *  commit, for sessions seeded earlier. */
function filled(body) {
    const bytes = Buffer.from(body, "base64");
    if (!bytes.includes("{commit:")) return bytes;
    return Buffer.from(bytes.toString().replace(/\{commit:([\w-]+):(\d+)\}/g, (all, name, n) => {
        const id = commits[name]?.[n - 1];
        if (!id) throw new Error(`No commit for ${all}`);
        return id;
    }));
}

async function seed(name, ws, steps, after) {
    commits[name] ??= [];
    for (const [i, { message, files, tag }] of steps.entries()) {
        for (const [path, body] of Object.entries(files)) {
            if (body === null) await ws.files.remove(path);
            else await ws.files.write(path, filled(body));
        }
        if (message !== null) {
            const { exitCode, stdout, stderr } = await ws.terminal(`ws-git commit -m '${message.replaceAll("'", "'\\''")}'`);
            const id = /^\[\S+ ([0-9a-f]+)\]/.exec(stdout)?.[1];
            if (exitCode || !id) throw new Error(`Couldn't commit ${message}: ${stderr || stdout}`);
            commits[name].push(id);
        }
        if (tag) {
            const { exitCode, stderr } = await ws.terminal(`ws-git tag ${tag}`);
            if (exitCode) throw new Error(`Couldn't tag ${tag}: ${stderr}`);
        }
        await ws.autoCommit({ tool: "lab.seed" });
        await after(i + 1);
    }
}

/** Make a session, and the ones forked from it as it goes. */
async function begin(name, ws, sessions, settle) {
    const { title, steps } = sessions[name];
    try {
        await seed(name, ws, steps, async (step) => {
            for (const [to, { fork }] of Object.entries(sessions)) {
                if (fork?.of !== name || fork.after !== step) continue;
                commits[to] = [...commits[name]];
                await begin(to, await ws.fork(to, { inherit: "full" }), sessions, settle);
            }
        });
        await settle(ws, { title, named: true, createdAt: now, updatedAt: now });
    } finally {
        await ws.close();
    }
}

/** The Hub's own `test_app`, in a browser with no way to the web. */
async function appTester() {
    const { createManagedBrowser } = await from("headless/browser/index.js");
    const { serveApps } = await from("headless/apps/apps-page.mjs");
    const managed = createManagedBrowser({ directory, serveApps, dial: async () => { throw new Error("no web here"); } });
    resources.defer(() => managed.close());
    return {
        tools(options) {
            approvals ??= options.asks;
            return managed.tools(options).filter(({ name }) => name === "test_app");
        },
    };
}

/** Take skills out of what the Hub gives its agents, as it opens each session. */
async function withhold(names) {
    const { hubProfile } = await from("headless/agent.mjs");
    const known = new Set(hubProfile({ python: {} }).skills.map(({ name }) => name));
    for (const name of names) if (!known.has(name)) throw new Error(`The Hub has no skill named ${name}`);
    const opens = store.open.bind(store);
    store.open = (session, options) => {
        const skills = options?.profile?.skills?.filter(({ name }) => !names.includes(name));
        return opens(session, skills ? { ...options, profile: { ...options.profile, skills } } : options);
    };
}

/** The Hub's Python, from the folder it's installed in. */
async function openPython(folder) {
    const { findPython } = await from("headless/python/setup.mjs");
    const { Python } = await from("headless/python/program.mjs");
    const installed = await findPython(folder);
    if (!installed) throw new Error(`No Python in ${folder}`);
    const python = new Python(installed);
    resources.defer(() => python.close());
    return python;
}

/** The real web, for `createPackages`, which asks only the package sites. */
async function realPackages(input, init) {
    requests.push({ url: String(input), method: "GET", saved: false });
    return fetch(input, init);
}

async function open({ sessions, pages, chromium, withheld, databases, now: start, python, packages, ...models }) {
    const { openHubStore } = await from("headless/store.mjs");
    const { openRuntime } = await from("headless/runtime.mjs");
    const { noWorker } = await from("headless/check/scripted.mjs");
    const { settleFork } = await from("src/lib/store.js");
    const { Store, wsGit } = await from("node_modules/@agex-ts/world/dist/index.js");
    const { AgexTraces, HARNESS } = await from("node_modules/agex-ts/dist/index.js");
    now = start;
    const network = savedPages(pages);
    const registry = await registryFor(models);
    // `init` makes the directory and fails if there is one, so this can't
    // open a Hub that anybody uses.
    const storage = await openHubStore(directory, { init: true, name: "lab" });
    resources.defer(() => storage.close());
    ({ store } = storage);
    await withhold(withheld);
    // The Hub's own store reads no traces. This one shares its database.
    reader = await Store.open(store.repo.store, { traces: { [HARNESS]: new AgexTraces() } });
    const settle = (ws, meta) => settleFork(ws, meta, undefined, "lab.seed");
    for (const [name, { fork }] of Object.entries(sessions)) {
        if (fork) continue;
        await begin(name, await store.open(name, { profile: { commands: { "ws-git": wsGit } } }), sessions, settle);
    }
    for (const [name, { fork }] of Object.entries(sessions)) {
        if (!commits[name]) throw new Error(`Nothing to fork ${name} from: ${fork.of} has no step ${fork.after}`);
    }
    let runner = noWorker;
    if (chromium) {
        const { createChromiumRunner } = await from("headless/chromium/index.js");
        const { createPackages } = await from("headless/chromium/packages.js");
        runner = createChromiumRunner({ packages: createPackages({ fetch: packages ? realPackages : network }) });
        resources.defer(() => runner.close());
        tester = await appTester();
    }
    const code = python ? { python: await openPython(python) } : {};
    runtime = await openRuntime({ ...storage, ...code, registry, runner, browser: tester, network, scheduling: { now: () => now, interval: 0 } });
    resources.defer(() => runtime.close());
    for (const [name, statements] of Object.entries(databases)) {
        const db = await runtime.apps.database(name);
        for (const sql of statements) await db.query(sql);
    }
    for (const name of Object.keys(sessions)) await runtime.studio.hub.openSession(name);
}

/** Say no to every site asked for. No one is here to allow one, and the
 *  turn would wait. */
async function decline() {
    if (!approvals) return;
    for (const name of await store.sessions()) {
        for (const { id } of await approvals.controls.approvals(name)) await approvals.controls.answer(name, id, false);
    }
}

/** Wait until no turn, delegate, background call or schedule runs, and no
 *  note is about to start one. False once `seconds` pass. */
async function settled(seconds) {
    const deadline = Date.now() + seconds * 1000;
    const idle = async () => !runtime.clock.busy && await runtime.studio.idle();
    while (Date.now() < deadline) {
        if (await idle()) {
            for (const name of await store.sessions()) await runtime.studio.opened(name)?.checkWake();
            if (await idle()) return true;
        }
        await decline();
        await delay(20);
    }
    return false;
}

/** Settle, or stop whatever still runs and say that it was stopped. */
async function finish(seconds) {
    if (await settled(seconds)) return { timed_out: false };
    for (const name of await store.sessions()) if (runtime.studio.opened(name)?.busy) runtime.studio.hub.stop(name);
    if (!await settled(15)) throw new Error("The Hub is still busy after its turns were stopped");
    return { timed_out: true };
}

async function send({ session, prompt, timeout }) {
    const admitted = await runtime.send(session, prompt, crypto.randomUUID());
    if (admitted?.type !== "started") throw new Error(`The Hub didn't start a turn: ${JSON.stringify(admitted)}`);
    return { run_id: admitted.runId, ...await finish(timeout) };
}

async function tick({ now: next, timeout }) {
    if (next < now) throw new Error("The clock only moves forward");
    now = next;
    const fires = await runtime.clock.tick();
    const { timed_out } = await finish(timeout);
    const settledFires = await Promise.all(fires.map(async ({ session, name, result }) => ({ session, name, state: (await result).state })));
    return { fires: settledFires, timed_out };
}

/** Act on a session's saved app as its agent's `test_app` would. */
async function test({ session, actions }) {
    if (!tester) throw new Error("Testing an app needs chromium=True");
    const view = await reader.resolve(session);
    try {
        const reach = { database: (options) => runtime.apps.testCopy(session, options) };
        const [tool] = tester.tools({ ws: view, reach });
        const { text, isError } = await tool.call({ actions });
        return { text, failed: !!isError };
    } finally {
        await view.close();
    }
}

async function query({ session, sql }) {
    return (await (await runtime.apps.database(session)).query(sql)).rows;
}

async function collect() {
    const { readRuns, dumpRun } = await from("node_modules/agex-ts/dist/index.js");
    const { metaOf } = await from("src/lib/store.js");
    const sessions = {};
    for (const name of await reader.sessions()) {
        const view = await reader.resolve(name);
        try {
            const files = {};
            for (const path of await view.files.list(view.root, { recursive: true })) {
                const at = join(view.root, path);
                if (await view.files.fs.isFile(at)) files[path] = Buffer.from(await view.files.read(at)).toString("base64");
            }
            const runs = (await readRuns(view)).map(dumpRun);
            const trace = {};
            if (runs.length) {
                const mount = join(view.root, ".lab-trace");
                await view.files.attach(`${name}@${view.head}`, mount, { trace: true });
                for (const path of await view.files.list(join(mount, ".trace"), { recursive: true })) {
                    const at = join(mount, ".trace", path);
                    if (await view.files.fs.isFile(at)) trace[path] = await view.files.readText(at);
                }
            }
            sessions[name] = { title: (await metaOf(view)).title ?? "", head: view.head, files, runs, trace };
        } finally {
            await view.close();
        }
    }
    return { sessions, requests };
}

let shut;
function shutdown() {
    return shut ??= (async () => {
        closing = true;
        // A turn waiting for an answer that can't come would hold this up.
        if (gone) for (const { reject } of asked.values()) reject(new Refused("The Hub is closing"));
        try { await resources.disposeAsync(); }
        finally { await rm(directory, { recursive: true, force: true }); }
    })();
}

const operations = { open, send, tick, test, query, collect, close: shutdown };
let last = Promise.resolve();
const input = createInterface({ input: process.stdin });
input.on("line", (line) => {
    const message = JSON.parse(line);
    if ("answer" in message) {
        const waiting = asked.get(message.answer);
        asked.delete(message.answer);
        if (message.error !== undefined) waiting?.reject(new Refused(message.error));
        else waiting?.resolve(message.value);
        return;
    }
    const run = async () => {
        const { id, op, ...details } = message;
        try { say({ id, value: await operations[op](details) ?? null }); }
        catch (error) { say({ id, error: String(error?.message ?? error) }); console.error(error); }
    };
    // Closing doesn't wait for its turn: it's how a stuck one ends.
    if (message.op === "close") void run().then(() => write("", () => process.exit(0)));
    else last = last.then(run);
});
// hub.py is gone, however it went. Leave nothing running and nothing behind.
async function abandoned() {
    gone = true;
    setTimeout(() => process.exit(1), 10_000).unref();
    await shutdown().catch(console.error);
    process.exit(1);
}
input.on("close", abandoned);
process.on("SIGTERM", abandoned);
process.on("SIGINT", abandoned);
say({ ready: true });
