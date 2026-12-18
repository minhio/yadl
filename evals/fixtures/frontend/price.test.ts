import assert from "node:assert/strict"
import test from "node:test"
import { price } from "./price.ts"

test("currency", () => assert.equal(price(200), "$2.00"))
