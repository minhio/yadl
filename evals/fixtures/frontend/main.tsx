import React from "react"
import { createRoot } from "react-dom/client"
import { price } from "./price.ts"
import "./store.css"

createRoot(document.getElementById("root")!).render(
  <main><h1>Store</h1><button>Buy tea for {price(200)}</button></main>
)
