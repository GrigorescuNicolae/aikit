import assert from "node:assert/strict";
import { join } from "node:path";
import { behavior, expand, isProtected, isUnder } from "./disk_cleanup.ts";

const DAY = 86_400_000;

const write = (path: string, ageDays = 0) => {
  Deno.mkdirSync(join(path, ".."), { recursive: true });
  Deno.writeTextFileSync(path, "x".repeat(1000));
  const t = new Date(Date.now() - ageDays * DAY);
  Deno.utimeSync(path, t, t);
};

const sandbox = (rules: unknown[], never: string[] = []) => {
  const repoDir = Deno.makeTempDirSync();
  const root = join(repoDir, "drive");
  Deno.mkdirSync(root);
  Deno.writeTextFileSync(
    join(repoDir, "rules.json"),
    JSON.stringify({ never, rules }),
  );
  const store: Record<string, Record<string, unknown>> = {};
  const context = {
    repoDir,
    globalArgs: { rulesFile: "rules.json" },
    logger: { info: () => {} },
    readResource: (name: string) => Promise.resolve(store[name] ?? null),
    writeResource: (
      _spec: string,
      name: string,
      data: Record<string, unknown>,
    ) => {
      store[name] = data;
      return Promise.resolve({ name });
    },
  };
  const scan = () =>
    behavior.methods.scan.execute({ root, planId: "p1" }, context);
  const clean = (over: Record<string, unknown> = {}) =>
    behavior.methods.clean.execute(
      { planId: "p1", tiers: "safe", exclude: "", dryRun: false, ...over },
      context,
    );
  const paths = () =>
    (store["plan-p1"].items as { path: string }[]).map((i) =>
      i.path.slice(root.length + 1)
    );
  const statuses = () =>
    Object.fromEntries(
      (store["result-p1"].items as { path: string; status: string }[])
        .map((i) => [i.path.slice(root.length + 1), i.status]),
    );
  return { root, store, scan, clean, paths, statuses };
};

const exists = (path: string) => {
  try {
    Deno.lstatSync(path);
    return true;
  } catch {
    return false;
  }
};

const OBJ = {
  id: "obj",
  tier: "safe",
  description: "obj",
  find: { names: ["obj"], sibling: ["*.csproj"] },
  olderThanDays: 30,
};

Deno.test("isUnder is strict and case-insensitive", () => {
  assert(isUnder(join("a", "B", "c"), join("A", "b")));
  assert(!isUnder(join("a", "b"), join("a", "b")));
  assert(!isUnder(join("a", "bc"), join("a", "b")));
});

Deno.test("isProtected covers the entry, its children and its parents", () => {
  const never = [join("a", "keep")];
  assert(isProtected(join("a", "keep"), never));
  assert(isProtected(join("a", "keep", "x"), never));
  assert(isProtected("a", never));
  assert(!isProtected(join("a", "other"), never));
});

Deno.test("expand returns null for an unset variable", () => {
  assert.equal(expand("%DISK_CLEANUP_UNSET%/x", "r"), null);
  assert.equal(expand("{root}/x", "r"), "r/x");
});

Deno.test("find rule needs the sibling file and the age", async () => {
  const s = sandbox([OBJ]);
  write(join(s.root, "app", "app.csproj"));
  write(join(s.root, "app", "obj", "old.dll"), 40);
  write(join(s.root, "fresh", "fresh.csproj"));
  write(join(s.root, "fresh", "obj", "new.dll"), 1);
  write(join(s.root, "docs", "obj", "old.txt"), 40);
  await s.scan();
  assert.deepEqual(s.paths(), [join("app", "obj")]);
});

Deno.test("scan deletes nothing and clean deletes only the chosen tier", async () => {
  const s = sandbox([
    OBJ,
    { id: "tmp", tier: "confirm", description: "tmp", paths: ["{root}/tmp"] },
  ]);
  write(join(s.root, "app", "app.csproj"));
  write(join(s.root, "app", "obj", "old.dll"), 40);
  write(join(s.root, "tmp", "junk", "a.log"), 40);
  await s.scan();
  assert(exists(join(s.root, "app", "obj")));
  await s.clean();
  assert(!exists(join(s.root, "app", "obj")));
  assert(exists(join(s.root, "tmp", "junk")));
  assert.equal(s.store["result-p1"].deleted, 1);
});

Deno.test("never entries and paths outside the root are not planned", async () => {
  const outside = Deno.makeTempDirSync();
  write(join(outside, "a.log"), 40);
  const s = sandbox(
    [{
      id: "tmp",
      tier: "safe",
      description: "tmp",
      paths: ["{root}/tmp", outside],
    }],
    ["{root}/tmp/keep"],
  );
  write(join(s.root, "tmp", "keep", "a.log"), 40);
  write(join(s.root, "tmp", "junk", "a.log"), 40);
  await s.scan();
  assert.deepEqual(s.paths(), [join("tmp", "junk")]);
});

Deno.test("clean skips excluded and changed items and honours dryRun", async () => {
  const s = sandbox([
    { id: "tmp", tier: "safe", description: "tmp", paths: ["{root}/tmp"] },
  ]);
  for (const d of ["a", "b", "c"]) write(join(s.root, "tmp", d, "x.log"), 40);
  await s.scan();
  write(join(s.root, "tmp", "b", "new.log"));
  await s.clean({ exclude: join(s.root, "tmp", "a"), dryRun: true });
  assert.deepEqual(s.statuses(), {
    [join("tmp", "a")]: "excluded",
    [join("tmp", "b")]: "changed",
    [join("tmp", "c")]: "would-delete",
  });
  assert(exists(join(s.root, "tmp", "c")));
});

Deno.test("clean refuses a plan it was not approved for", async () => {
  const s = sandbox([]);
  await s.scan();
  await assert.rejects(() => s.clean({ planId: "other" }), /No plan other/);
});

Deno.test("blockedBy skips a rule while the process runs", async () => {
  const me = Deno.execPath().split(/[\\/]/).pop()!.replace(/\.exe$/i, "");
  const s = sandbox([
    {
      id: "tmp",
      tier: "safe",
      description: "tmp",
      paths: ["{root}/tmp"],
      blockedBy: [me],
    },
  ]);
  write(join(s.root, "tmp", "junk", "a.log"), 40);
  await s.scan();
  assert.deepEqual(s.paths(), []);
  assert.equal(
    (s.store["plan-p1"].rules as { blocked: boolean }[])[0].blocked,
    true,
  );
});

Deno.test({
  name: "clean removes read-only files",
  ignore: Deno.build.os !== "windows",
}, async () => {
  const s = sandbox([
    { id: "tmp", tier: "safe", description: "tmp", paths: ["{root}/tmp"] },
  ]);
  const file = join(s.root, "tmp", "ro", "x.log");
  write(file, 40);
  await new Deno.Command("attrib", { args: ["+R", file] }).output();
  await s.scan();
  await s.clean();
  assert.deepEqual(s.statuses(), { [join("tmp", "ro")]: "deleted" });
});
