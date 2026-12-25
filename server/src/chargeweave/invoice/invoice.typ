// The layout of an invoice. All texts come finished from invoice_pdf.py.
#let page-data = json(bytes(sys.inputs.page))
#let quiet = rgb("#4a5268")
#let line-colour = rgb("#d5dbe8")
#let brand = rgb(page-data.at("colour", default: "#2350f0"))
#let logo = page-data.at("logo", default: none)

#set document(title: page-data.title + " " + page-data.facts.at(0).at(1), author: page-data.seller)
#set page(
  paper: "a4",
  margin: (x: 22mm, top: 20mm, bottom: 24mm),
  footer: context if counter(page).final().first() > 1 {
    align(right, text(size: 8.5pt, fill: quiet, counter(page).display("1 / 1", both: true)))
  },
)
#set text(font: ("Geist", "Libertinus Serif"), size: 10pt, lang: page-data.lang, fill: rgb("#0b1020"), number-width: "tabular")
#set par(leading: 0.6em)
#show heading: set text(size: 24pt, weight: 600, tracking: -0.02em)

#if logo == none {
  rect(width: 14mm, height: 1.6mm, fill: brand, radius: 0.8mm)
} else {
  let picture = image(bytes(logo.image), alt: page-data.seller, width: logo.width * 1mm)
  if logo.on_dark { box(fill: rgb("#0b1020"), radius: 1.5mm, inset: 3mm, picture) } else { picture }
}
#v(6mm)
#grid(
  columns: (1fr, auto),
  column-gutter: 12mm,
  [
    #heading(level: 1, page-data.title)
    #if page-data.cancels != "" { v(1mm); text(fill: quiet, page-data.cancels) }
  ],
  block(width: 70mm)[
    #set align(right)
    #text(weight: 600, page-data.seller) \
    #text(fill: quiet)[#page-data.seller_address \ #page-data.seller_tax]
  ],
)
#v(9mm)
#if page-data.bill_to != "" { block(width: 85mm, page-data.bill_to); v(9mm) }

#for (name, value) in page-data.facts {
  block(spacing: 2.6mm, grid(columns: (36mm, 1fr), text(fill: quiet, name), value))
}
#v(8mm)

#table(
  columns: (1fr, auto, auto, auto),
  align: (left, right, right, right),
  inset: (x, _) => (left: if x == 0 { 0pt } else { 5mm }, right: 0pt, y: 3mm),
  stroke: (_, y) => (bottom: if y == 0 { 0.8pt + rgb("#0b1020") } else { 0.5pt + line-colour }),
  table.header(..page-data.head.map(it => text(size: 9pt, weight: 600, it))),
  ..page-data.rows.flatten(),
)
#v(2mm)
#align(right, block(width: 75mm)[
  #for (name, value) in page-data.sums {
    block(spacing: 2.6mm, grid(columns: (1fr, auto), align: (left, right), text(fill: quiet, name), value))
  }
  #v(1mm)
  #block(grid(
    columns: (1fr, auto),
    align: (left + bottom, right + bottom),
    text(size: 12pt, weight: 600, page-data.total.at(0)),
    text(size: 17pt, weight: 600, page-data.total.at(1)),
  ))
])
#v(10mm)
#text(fill: quiet, page-data.notes.join(" "))
