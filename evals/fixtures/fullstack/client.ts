import { get } from "./api.ts"

export function catalog() {
  return get("/items").items!.join(", ")
}
