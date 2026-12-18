import test from "node:test"
import assert from "node:assert/strict"
import { label } from "./index.js"

test("shop label", () => assert.equal(label(), "north"))
