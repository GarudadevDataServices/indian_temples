import fs from "node:fs";
import path from "node:path";
import Database from "better-sqlite3";
import type { CategoryRecord, TempleRecord } from "@/types/temple";

function resolveDbPath(): string | null {
  const candidates = [
    path.resolve(process.cwd(), "../database/temples.db"),
    path.resolve(process.cwd(), "database/temples.db"),
  ];
  return candidates.find((p) => fs.existsSync(p)) || null;
}

function readFallbackJson(): {
  temples: TempleRecord[];
  categories: CategoryRecord[];
} {
  const jsonPath = path.resolve(process.cwd(), "public/data/temples.json");
  if (!fs.existsSync(jsonPath)) {
    throw new Error(
      `Could not find temples.db or fallback JSON at ${jsonPath}`
    );
  }
  return JSON.parse(fs.readFileSync(jsonPath, "utf-8"));
}

function parseFacts(raw: unknown): string[] {
  if (typeof raw !== "string" || !raw.trim()) return [];
  try {
    const parsed = JSON.parse(raw);
    return Array.isArray(parsed) ? parsed.map(String) : [];
  } catch {
    return [];
  }
}

export function getAllTemples(): TempleRecord[] {
  const dbPath = resolveDbPath();
  if (!dbPath) return readFallbackJson().temples;

  const db = new Database(dbPath, { readonly: true });
  try {
    const rows = db
      .prepare(
        `
        SELECT
          t.temple_id,
          t.temple_name,
          t.temple_name_in_local_lang,
          t.god_name,
          t.primary_deity,
          t.category_id,
          t.description,
          t.intresting_facts,
          t.district,
          t.state,
          t.pincode,
          t.latitude,
          t.longitude,
          t.importance_rating,
          t.wiki_link,
          t.created_at,
          c.category_name,
          c.color_code AS category_color,
          c.description AS category_description,
          c.believed_by AS category_believed_by,
          c.wiki_link AS category_wiki_link
        FROM temples t
        LEFT JOIN categories c ON t.category_id = c.category_id
        ORDER BY t.importance_rating DESC, t.temple_name ASC
        `
      )
      .all() as Array<Record<string, unknown>>;

    return rows.map((row) => ({
      temple_id: Number(row.temple_id),
      temple_name: String(row.temple_name),
      temple_name_in_local_lang: row.temple_name_in_local_lang
        ? String(row.temple_name_in_local_lang)
        : null,
      god_name: String(row.god_name),
      primary_deity: String(row.primary_deity),
      category_id: row.category_id !== null ? Number(row.category_id) : null,
      description: row.description ? String(row.description) : null,
      interesting_facts: parseFacts(row.intresting_facts),
      district: row.district ? String(row.district) : null,
      state: String(row.state),
      pincode: row.pincode ? String(row.pincode) : null,
      latitude: Number(row.latitude),
      longitude: Number(row.longitude),
      importance_rating:
        row.importance_rating !== null ? Number(row.importance_rating) : null,
      wiki_link: row.wiki_link ? String(row.wiki_link) : null,
      created_at: String(row.created_at),
      category_name: row.category_name ? String(row.category_name) : null,
      category_color: row.category_color ? String(row.category_color) : null,
      category_description: row.category_description
        ? String(row.category_description)
        : null,
      category_believed_by: row.category_believed_by
        ? String(row.category_believed_by)
        : null,
      category_wiki_link: row.category_wiki_link
        ? String(row.category_wiki_link)
        : null,
    }));
  } finally {
    db.close();
  }
}

export function getAllCategories(): CategoryRecord[] {
  const dbPath = resolveDbPath();
  if (!dbPath) return readFallbackJson().categories;

  const db = new Database(dbPath, { readonly: true });
  try {
    return db
      .prepare(
        `
        SELECT
          category_id,
          category_name,
          color_code,
          description,
          believed_by,
          temple_count,
          wiki_link
        FROM categories
        ORDER BY category_name ASC
        `
      )
      .all() as CategoryRecord[];
  } finally {
    db.close();
  }
}
