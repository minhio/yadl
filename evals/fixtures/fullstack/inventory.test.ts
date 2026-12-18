import assert from "node:assert/strict"
import test from "node:test"
import { get } from "./api.ts"

test("inventory", () => {
  assert.deepEqual(get("/items"), { items: ["milk", "tea"] })
})
