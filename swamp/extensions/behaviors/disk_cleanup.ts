/**
 * Rule-driven disk cleanup. `scan` builds a plan of deletable paths under a
 * root from a rules catalog; `clean` deletes the approved part of that plan.
 *
 * @module
 */
import { z } from "npm:zod@4";
import { join, resolve, sep } from "node:path";

const RuleSchema = z.object({
  id: z.string().regex(/^[a-z0-9-]+$/),
  tier: z.enum(["safe", "confirm"]),
  description: z.string(),
  paths: z.array(z.string()).optional(),
  mode: z.enum(["self", "children"]).default("children"),
  find: z.object({
    names: z.array(z.string()).min(1),
    sibling: z.array(z.string()).optional(),
    maxDepth: z.number().int().positive().default(8),
  }).optional(),
  olderThanDays: z.number().nonnegative().optional(),
  blockedBy: z.array(z.string()).optional(),
});

const CatalogSchema = z.object({
  never: z.array(z.string()),
  rules: z.array(RuleSchema),
});

type Rule = z.infer<typeof RuleSchema>;

const ItemSchema = z.object({
  id: z.string(),
  ruleId: z.string(),
  tier: z.string(),
  path: z.string(),
  bytes: z.number(),
  files: z.number(),
  newest: z.string(),
});

const PlanSchema = z.object({
  id: z.string(),
  root: z.string(),
  createdAt: z.string(),
  totalBytes: z.number(),
  rules: z.array(z.object({
    id: z.string(),
    tier: z.string(),
    description: z.string(),
    blocked: z.boolean(),
    count: z.number(),
    bytes: z.number(),
  })),
  items: z.array(ItemSchema),
});

type Plan = z.infer<typeof PlanSchema>;

const ResultSchema = z.object({
  planId: z.string(),
  cleanedAt: z.string(),
  dryRun: z.boolean(),
  freedBytes: z.number(),
  deleted: z.number(),
  skipped: z.number(),
  failed: z.number(),
  items: z.array(z.object({
    path: z.string(),
    status: z.string(),
    bytes: z.number(),
    error: z.string().optional(),
  })),
});

const GlobalArgsSchema = z.object({
  rulesFile: z.string().default(`rules.${Deno.build.os}.json`)
    .describe("Rules catalog, relative to the repository root; one per OS"),
});

type Context = {
  repoDir: string;
  globalArgs: z.infer<typeof GlobalArgsSchema>;
  logger: { info: (msg: string, props?: Record<string, unknown>) => void };
  readResource?: (name: string) => Promise<Record<string, unknown> | null>;
  writeResource: (
    specName: string,
    name: string,
    data: Record<string, unknown>,
  ) => Promise<{ name: string }>;
};

/** Directories a `find` rule never descends into unless it searches for them. */
const WALK_SKIP = [
  "node_modules",
  ".git",
  "$recycle.bin",
  "system volume information",
];

const norm = (p: string) => resolve(p).toLowerCase();

/** True when `path` is strictly inside `parent`. */
export const isUnder = (path: string, parent: string): boolean => {
  const q = norm(parent);
  return norm(path).startsWith(q.endsWith(sep) ? q : q + sep);
};

/** True when deleting `path` would touch a `never` entry. */
export const isProtected = (path: string, never: string[]): boolean =>
  never.some((n) =>
    norm(path) === norm(n) || isUnder(path, n) || isUnder(n, path)
  );

/** Replaces `{root}` and `%VAR%`; null when a variable is not set. */
export const expand = (template: string, root: string): string | null => {
  let missing = false;
  const out = template
    .replaceAll("{root}", root.endsWith(sep) ? root.slice(0, -1) : root)
    .replace(/%([^%]+)%/g, (_, name) => {
      const v = Deno.env.get(name);
      if (v === undefined) missing = true;
      return v ?? "";
    });
  return missing ? null : out;
};

const matches = (name: string, pattern: string) =>
  pattern.startsWith("*")
    ? name.toLowerCase().endsWith(pattern.slice(1).toLowerCase())
    : name.toLowerCase() === pattern.toLowerCase();

const lstat = (path: string) => {
  try {
    return Deno.lstatSync(path);
  } catch {
    return null;
  }
};

const entries = (dir: string): Deno.DirEntry[] => {
  try {
    return [...Deno.readDirSync(dir)];
  } catch {
    return [];
  }
};

/** Size, file count and newest write time of a path; links are not followed. */
export const measure = (path: string) => {
  const total = { bytes: 0, files: 0, newest: 0 };
  const stack = [path];
  while (stack.length) {
    const p = stack.pop()!;
    const info = lstat(p);
    if (!info || info.isSymlink) continue;
    if (info.isDirectory) {
      for (const e of entries(p)) stack.push(join(p, e.name));
    } else {
      total.bytes += info.size;
      total.files++;
      total.newest = Math.max(total.newest, info.mtime?.getTime() ?? 0);
    }
  }
  return total;
};

const findDirs = (root: string, find: NonNullable<Rule["find"]>): string[] => {
  const found: string[] = [];
  const walk = (dir: string, depth: number) => {
    const list = entries(dir);
    const siblingOk = !find.sibling ||
      list.some((e) =>
        e.isFile && find.sibling!.some((s) => matches(e.name, s))
      );
    for (const e of list) {
      if (!e.isDirectory || e.isSymlink) continue;
      if (find.names.some((n) => matches(e.name, n))) {
        if (siblingOk) found.push(join(dir, e.name));
      } else if (
        depth < find.maxDepth && !WALK_SKIP.includes(e.name.toLowerCase())
      ) {
        walk(join(dir, e.name), depth + 1);
      }
    }
  };
  walk(root, 1);
  return found;
};

const candidates = (rule: Rule, root: string): string[] => {
  const fromPaths = (rule.paths ?? [])
    .map((p) => expand(p, root))
    .filter((p): p is string => p !== null && lstat(p) !== null)
    .map((p) => resolve(p))
    .flatMap((p) =>
      rule.mode === "self" ? [p] : entries(p).map((e) => join(p, e.name))
    );
  return [...fromPaths, ...(rule.find ? findDirs(root, rule.find) : [])];
};

const runningProcesses = async (): Promise<Set<string>> => {
  const [cmd, args] = Deno.build.os === "windows"
    ? ["tasklist", ["/fo", "csv", "/nh"]]
    : ["ps", ["-eo", "comm="]];
  const out = await new Deno.Command(cmd, { args }).output();
  return new Set(
    new TextDecoder().decode(out.stdout).split("\n")
      .map((l) =>
        l.split(",")[0].replaceAll('"', "").replace(/\.exe$/i, "").trim()
          .toLowerCase()
      ),
  );
};

const loadCatalog = async (context: Context, root: string) => {
  const catalog = CatalogSchema.parse(JSON.parse(
    await Deno.readTextFile(
      resolve(context.repoDir, context.globalArgs.rulesFile),
    ),
  ));
  const never = catalog.never
    .map((n) => expand(n, root))
    .filter((n): n is string => n !== null);
  return { rules: catalog.rules, never };
};

const csv = (s: string) =>
  s.split(",").map((x) => x.trim().toLowerCase()).filter(Boolean);

/** Disk cleanup behavior: a read-only `scan` and a plan-bound `clean`. */
export const behavior = {
  type: "@nicolaegrigorescu/disk-cleanup",
  version: "2026.11.23.1",
  globalArguments: GlobalArgsSchema,
  resources: {
    "plan": {
      description: "Deletable paths found by one scan, named plan-<planId>",
      schema: PlanSchema,
      lifetime: "30d",
      garbageCollection: 10,
    },
    "result": {
      description: "Outcome of one clean, named result-<planId>",
      schema: ResultSchema,
      lifetime: "30d",
      garbageCollection: 10,
    },
  },
  methods: {
    scan: {
      description: "Find deletable paths under a root. Deletes nothing.",
      arguments: z.object({
        root: z.string().describe("Directory to scan, e.g. D:\\"),
        planId: z.string().describe("Identifier the clean must present"),
      }),
      execute: async (
        args: { root: string; planId: string },
        context: Context,
      ) => {
        const root = resolve(args.root);
        if (!lstat(root)?.isDirectory) {
          throw new Error(`Root is not a directory: ${root}`);
        }
        const { rules, never } = await loadCatalog(context, root);
        const running = rules.some((r) => r.blockedBy)
          ? await runningProcesses()
          : new Set<string>();
        const now = Date.now();
        const taken: string[] = [];
        const items: Plan["items"] = [];
        const summary: Plan["rules"] = [];

        for (const rule of rules) {
          const blocked = (rule.blockedBy ?? [])
            .some((p) => running.has(p.toLowerCase()));
          const found = blocked ? [] : candidates(rule, root)
            .filter((p) =>
              isUnder(p, root) && !isProtected(p, never) &&
              !lstat(p)?.isSymlink &&
              !taken.some((t) => norm(p) === t || norm(p).startsWith(t + sep))
            )
            .map((path) => ({ path, ...measure(path) }))
            .filter((m) =>
              m.files > 0 &&
              (rule.olderThanDays === undefined ||
                m.newest < now - rule.olderThanDays * 86_400_000)
            )
            .sort((a, b) => b.bytes - a.bytes);
          found.forEach((m, i) => {
            taken.push(norm(m.path));
            items.push({
              id: `${rule.id}-${i + 1}`,
              ruleId: rule.id,
              tier: rule.tier,
              path: m.path,
              bytes: m.bytes,
              files: m.files,
              newest: new Date(m.newest).toISOString(),
            });
          });
          const bytes = found.reduce((s, m) => s + m.bytes, 0);
          summary.push({
            id: rule.id,
            tier: rule.tier,
            description: rule.description,
            blocked,
            count: found.length,
            bytes,
          });
          context.logger.info("{rule} [{tier}]: {count} items, {mb} MB{note}", {
            rule: rule.id,
            tier: rule.tier,
            count: found.length,
            mb: Math.round(bytes / 1_048_576),
            note: blocked ? " (blocked by a running process)" : "",
          });
        }

        const handle = await context.writeResource(
          "plan",
          `plan-${args.planId}`,
          {
            id: args.planId,
            root,
            createdAt: new Date(now).toISOString(),
            totalBytes: items.reduce((s, i) => s + i.bytes, 0),
            rules: summary,
            items,
          },
        );
        return { dataHandles: [handle] };
      },
    },
    clean: {
      description: "Delete the items of the scanned plan in the chosen tiers.",
      arguments: z.object({
        planId: z.string().describe("Id of the scanned plan to delete"),
        tiers: z.string().default("safe")
          .describe("Comma-separated tiers to delete: safe, confirm"),
        exclude: z.string().default("")
          .describe("Comma-separated rule ids, item ids or paths to keep"),
        dryRun: z.boolean().default(false)
          .describe("Report what would be deleted without deleting"),
      }),
      execute: async (
        args: {
          planId: string;
          tiers: string;
          exclude: string;
          dryRun: boolean;
        },
        context: Context,
      ) => {
        const plan = await context.readResource!(`plan-${args.planId}`) as
          | Plan
          | null;
        if (!plan) throw new Error(`No plan ${args.planId}: run scan first`);
        const { never } = await loadCatalog(context, plan.root);
        const tiers = csv(args.tiers);
        const exclude = csv(args.exclude);
        const results: z.infer<typeof ResultSchema>["items"] = [];

        for (const item of plan.items) {
          if (!tiers.includes(item.tier)) continue;
          const record = (status: string, error?: string) =>
            results.push({ path: item.path, status, bytes: item.bytes, error });
          if (
            [item.ruleId, item.id, item.path]
              .some((k) => exclude.includes(k.toLowerCase()))
          ) {
            record("excluded");
          } else if (
            !isUnder(item.path, plan.root) || isProtected(item.path, never)
          ) {
            record("protected");
          } else if (!lstat(item.path) || lstat(item.path)!.isSymlink) {
            record("gone");
          } else if (
            measure(item.path).newest > new Date(item.newest).getTime()
          ) {
            record("changed");
          } else if (args.dryRun) {
            record("would-delete");
          } else {
            try {
              Deno.removeSync(item.path, { recursive: true });
              record("deleted");
            } catch (e) {
              record("failed", e instanceof Error ? e.message : String(e));
            }
          }
        }

        const count = (...s: string[]) =>
          results.filter((r) => s.includes(r.status)).length;
        const freedBytes = results
          .filter((r) => r.status === "deleted")
          .reduce((s, r) => s + r.bytes, 0);
        context.logger.info(
          "{deleted} deleted, {skipped} skipped, {failed} failed, {mb} MB freed",
          {
            deleted: count("deleted"),
            skipped: results.length - count("deleted", "failed"),
            failed: count("failed"),
            mb: Math.round(freedBytes / 1_048_576),
          },
        );
        const handle = await context.writeResource(
          "result",
          `result-${plan.id}`,
          {
            planId: plan.id,
            cleanedAt: new Date().toISOString(),
            dryRun: args.dryRun,
            freedBytes,
            deleted: count("deleted"),
            skipped: results.length - count("deleted", "failed"),
            failed: count("failed"),
            items: results,
          },
        );
        return { dataHandles: [handle] };
      },
    },
  },
};
