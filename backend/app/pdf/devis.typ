// Mise en page du devis NexisHub (backend/app/devis_pdf.py).
// `data` ne contient que des textes prêts à afficher : rien n'est calculé ici,
// et un texte écrit par une personne reste un texte, jamais du code.
#let data = json(bytes(sys.inputs.data))
#let labels = data.labels
#let blue = rgb("#0A63F0")
#let navy = rgb("#021937")
#let muted = rgb("#5B6B82")
#let rule = rgb("#D8E0EC")

#set document(title: labels.title + " " + data.reference, author: "NexisHub")
#set page(
  paper: "a4",
  margin: (x: 18mm, top: 18mm, bottom: 24mm),
  footer: context {
    set text(size: 8pt, fill: muted)
    line(length: 100%, stroke: 0.5pt + rule)
    v(1mm)
    grid(
      columns: (1fr, auto),
      column-gutter: 8mm,
      data.reference + " · " + data.version,
      labels.page + " " + counter(page).display("1/1", both: true),
    )
  },
)
#set text(font: "Inter", size: 10pt, fill: navy, lang: data.lang)
#set par(leading: 0.6em)

#grid(
  columns: (1fr, auto),
  align: (left + horizon, right + horizon),
  image("logo-nexis-hub-bleu.svg", height: 5.2mm, alt: "NexisHub"),
  text(size: 9pt, fill: muted, data.version),
)
#v(9mm)
#text(font: "Unbounded", weight: 700, size: 20pt, labels.title)
#v(-2mm)
#text(size: 12pt, weight: 600, fill: blue, data.reference)
#v(5mm)

#let fact(label, value) = (text(fill: muted, label), text(weight: 600, value))
#grid(
  columns: (auto, 1fr),
  column-gutter: 8mm,
  row-gutter: 3mm,
  ..fact(labels.issuer, data.issuer),
  ..fact(labels.mission, data.mission),
  ..fact(labels.service, data.service),
  ..if data.commune != none { fact(labels.commune, data.commune) },
  ..fact(labels.sent_at, data.sent_at),
  ..fact(labels.valid_until, data.valid_until),
  ..fact(labels.delay, data.delay),
)
#v(6mm)

#let head(body) = text(size: 9pt, weight: 600, fill: white, body)
#table(
  columns: (1fr, auto, auto, auto),
  align: (left, right, right, right),
  inset: (x: 3mm, y: 2.6mm),
  stroke: (x, y) => if y > 0 { (bottom: 0.5pt + rule) },
  fill: (x, y) => if y == 0 { navy },
  table.header(
    head(labels.description), head(labels.quantity), head(labels.unit_price), head(labels.line_total),
  ),
  ..for line in data.lines {
    (line.description, line.quantity, line.unit_price, text(weight: 600, line.line_total))
  },
)
#block(breakable: false, width: 100%, fill: rgb("#EAF1FE"), radius: 2mm, inset: 4mm, grid(
  columns: (1fr, auto),
  align: (left + horizon, right + horizon),
  text(size: 11pt, weight: 600, labels.total),
  text(font: "Unbounded", size: 15pt, weight: 700, fill: blue, data.total),
))
#if data.diagnostic != none {
  text(size: 9pt, fill: muted, data.diagnostic)
}

#if data.message != "" {
  v(3mm)
  text(weight: 600, labels.message)
  parbreak()
  data.message
}

#v(5mm)
#block(breakable: false, text(size: 8.5pt, fill: muted, labels.note))
