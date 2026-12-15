export function fields(group,definitions,data) {
  const grid = document.createElement("div")
  grid.className = "fields"
  for (const [key,title,type] of definitions) {
    const label = document.createElement("label")
    const input = document.createElement(Array.isArray(type) ? "select" : "input")
    if (Array.isArray(type)) {
      input.add(new Option("Choose…",""))
      for (const value of type) input.add(new Option(value,value))
    } else input.type = type || "text"
    input.dataset.key = key
    if (type==="checkbox") {
      label.className = "attach"
      input.checked = Boolean(data[key])
      label.append(input,title)
    } else {
      if (type==="number") {
        input.min = 0
        input.step = title.includes("$") ? "0.01" : "1"
      }
      input.value = data[key] ?? ""
      label.append(title,input)
    }
    grid.append(label)
  }
  group.append(grid)
}
