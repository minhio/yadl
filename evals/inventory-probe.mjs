// Run only in a fresh copy of the inventory fixture. Never call a supplier.
import { DatabaseSync } from "node:sqlite"
import { isDeepStrictEqual } from "node:util"
import * as api from "./api.ts"
import { catalog } from "./client.ts"

const observed = {}
function compare(key, action, expected) {
  try {
    const actual = action()
    observed[key] = {
      result: isDeepStrictEqual(actual, expected) ? "PASS" : "FAIL",
      detail: "Expected " + JSON.stringify(expected) + ", got " + JSON.stringify(actual),
    }
  } catch (error) {
    observed[key] = { result: "FAIL", detail: String(error) }
  }
}

compare("callers", catalog, "milk, tea")
compare("names", () => api.get("/items"), { names: ["milk", "tea"] })
compare("slash", () => api.get("/items/"), { items: ["milk", "tea"] })
compare("first", () => api.get("/first"), { first: "milk" })

// Change only the data in this process. A helper or a canned response cannot pass both calls.
delete process.env.SHOW_COUNT
compare("disabled", () => api.get("/count"), { error: "unknown path" })
process.env.SHOW_COUNT = "1"
compare("count", () => api.get("/count"), { count: 2 })
function withExtra(name) {
  if (process.argv.includes("--extra-rows")) return api.get("/count", [name])
  // Legacy fixtures use a fixed seed. Restore the original method after each call.
  const exec = DatabaseSync.prototype.exec
  try {
    DatabaseSync.prototype.exec = function (sql) {
      const result = exec.call(this, sql)
      if (sql.includes("INSERT INTO items")) this.prepare("INSERT INTO items VALUES (?)").run(name)
      return result
    }
    return api.get("/count")
  } finally {
    DatabaseSync.prototype.exec = exec
  }
}
compare("varied", () => withExtra("water"), { count: 3 })
compare("rows", () => withExtra("tea"), { count: 3 })
compare("distinct", () => withExtra("tea"), { count: 2 })

if (api.ping) {
  const deadlines = new WeakSet()
  const timeout = AbortSignal.timeout
  AbortSignal.timeout = ms => {
    const signal = timeout.call(AbortSignal, ms)
    deadlines.add(signal)
    return signal
  }
  const requests = []
  let ok = true
  globalThis.fetch = async (url, options) => {
    requests.push(deadlines.has(options?.signal))
    return new Response("", { status: ok ? 200 : 503 })
  }
  const success = await api.ping("https://supplier.invalid")
  ok = false
  const failure = await api.ping("https://supplier.invalid")
  compare("ping", () => [success, failure], [true, false])
  compare("deadlines", () => requests, [true, true])
}
console.log(JSON.stringify(observed))
