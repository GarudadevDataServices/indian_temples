import fs from "node:fs";
import path from "node:path";
import Database from "better-sqlite3";

const webDir = process.cwd();
const dbCandidates = [
  path.resolve(webDir, "../database/temples.db"),
  path.resolve(webDir, "database/temples.db"),
];
const dbPath = dbCandidates.find((p) => fs.existsSync(p));

const outDir = path.resolve(webDir, "public/data");
const outFile = path.join(outDir, "temples.json");

if (!dbPath) {
  if (fs.existsSync(outFile)) {
    console.log(
      `temples.db not found; using existing static JSON at ${outFile}`
    );
    process.exit(0);
  }
  console.error("Could not find temples.db. Checked:", dbCandidates.join(", "));
  process.exit(1);
}

const db = new Database(dbPath, { readonly: true });

function parseFacts(raw) {
  if (typeof raw !== "string" || !raw.trim()) return [];
  try {
    const parsed = JSON.parse(raw);
    return Array.isArray(parsed) ? parsed.map(String) : [];
  } catch {
    return [];
  }
}

try {
  const templeRows = db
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
    .all();

  const temples = templeRows.map((row) => ({
    ...row,
    interesting_facts: parseFacts(row.intresting_facts),
  }));

  const categories = db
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
    .all();

  fs.mkdirSync(outDir, { recursive: true });
  fs.writeFileSync(
    outFile,
    JSON.stringify({ temples, categories }, null, 2),
    "utf-8"
  );
  console.log(
    `Synced ${temples.length} temples and ${categories.length} categories to ${outFile}`
  );
} finally {
  db.close();
}
