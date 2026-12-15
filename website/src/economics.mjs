const labels = {
  customers:"Customers", receipts:"Gross receipts", refunds:"Refunds", fees:"Payment fees",
  hosting:"Extra hosting", support:"Support", data:"Data", messaging:"Messaging", fixed:"Fixed cost allocation"
}

export function estimate(values) {
  const cents = {}
  for (const key of Object.keys(labels)) {
    let raw = values[key]
    if (typeof raw !== "string" || !raw) throw new Error("Next total needed · " + labels[key])
    if (key !== "customers" && raw.startsWith(".")) raw = "0" + raw
    const pattern = key === "customers" ? /^\d{1,9}$/ : /^\d{1,9}(?:\.\d{1,2})?$/
    if (!pattern.test(raw))
      throw new Error(key === "customers" ? "Enter a whole customer count up to nine digits." :
        labels[key] + " needs up to nine whole digits and at most two decimal places.")
    const [whole, fraction=""] = raw.split(".")
    cents[key] = key === "customers" ? BigInt(whole) : BigInt(whole + fraction.padEnd(2,"0"))
  }
  const {customers,receipts,refunds,fees,hosting,support,data,messaging,fixed} = cents
  if (!customers && receipts) throw new Error("Receipts require at least one customer.")
  if (refunds > receipts) throw new Error("Use refunds for these receipts only.")
  const contribution = receipts - refunds - fees - hosting - support - data - messaging
  // Round the customer count up only after dividing by the exact average.
  const required = contribution > 0n ? (fixed * customers + contribution - 1n) / contribution : null
  return {contribution, net:contribution - fixed, required}
}

function dollars(amount) {
  const n = amount < 0n ? -amount : amount
  return (amount < 0n ? "-" : "") + "$" + (n / 100n).toLocaleString("en-US") + "." + String(n % 100n).padStart(2,"0")
}

function season(name) {
  const form = document.createElement("form")
  form.autocomplete = "off"
  form.setAttribute("aria-label",name)
  const heading = document.createElement("h2")
  heading.textContent = name
  const grid = document.createElement("div")
  grid.className = "fields"
  for (const [key, title] of Object.entries(labels)) {
    const label = document.createElement("label")
    const input = document.createElement("input")
    input.name = key
    input.inputMode = key === "customers" ? "numeric" : "decimal"
    input.required = true
    label.append(title,input)
    grid.append(label)
  }
  const result = document.createElement("output")
  const reset = document.createElement("button")
  reset.type = "reset"
  reset.textContent = "Clear " + name.toLowerCase()
  form.append(heading,grid,result,reset)
  form.onsubmit = event => event.preventDefault()
  result.defaultValue = "Enter totals to calculate."
  form.oninput = () => {
    try {
      const {contribution,net,required} = estimate(Object.fromEntries(new FormData(form)))
      result.value = "Contribution " + dollars(contribution) + " · After fixed costs " + dollars(net) +
        (required === null ? " · Defer until contribution is positive." :
          " · Break-even at " + required.toLocaleString("en-US") + (required === 1n ? " customer." : " customers."))
    } catch (error) {
      result.value = error.message
    }
  }
  form.reset()
  return form
}

if (typeof document !== "undefined")
  document.querySelector("#seasons").append(season("Peak"),season("Winter"))
