import { DatabaseSync } from "node:sqlite"

export function list() {
  const db = new DatabaseSync(":memory:")
  try {
    db.exec("CREATE TABLE items(name TEXT); INSERT INTO items VALUES ('tea'), ('milk')")
    return db.prepare("SELECT name FROM items ORDER BY name").all().map(row => row.name)
  } finally {
    db.close()
  }
}

export function get(path: string) {
  if (path === "/items") return { items: list() }
  return { error: "unknown path" }
}
