import SwiftUI

// MARK: - Devis détaillé : pièces communes

/// Lit la quantité tapée pour une ligne : vide = une seule unité, sinon un
/// nombre positif avec au plus deux décimales (« 2,5 » mètres). Le serveur
/// revérifie.
enum QuantityInput {
    /// En centièmes (250 = 2,5). `.some(nil)` : champ vide, une unité.
    /// `nil` : rien de lisible.
    static func parse(_ text: String) -> Int?? {
        let clean = text.filter { !$0.isWhitespace }.replacingOccurrences(of: ",", with: ".")
        if clean.isEmpty { return .some(nil) }
        let parts = clean.split(separator: ".", omittingEmptySubsequences: false)
        guard (1...2).contains(parts.count), (1...6).contains(parts[0].count),
              parts[0].allSatisfy({ $0.isASCII && $0.isNumber }) else { return nil }
        var hundredths = Int(parts[0])! * 100
        if parts.count == 2 {
            let decimals = parts[1]
            guard (1...2).contains(decimals.count), decimals.allSatisfy({ $0.isASCII && $0.isNumber }) else { return nil }
            hundredths += Int(decimals.padding(toLength: 2, withPad: "0", startingAt: 0))!
        }
        return hundredths > 0 ? .some(hundredths) : nil
    }

    static func typed(_ text: String) -> String {
        String(text.filter { ($0.isASCII && $0.isNumber) || $0 == "." || $0 == "," }.prefix(9))
    }

    /// « 2,5 » en français et en lingala, « 2.5 » en anglais ; sans zéros
    /// inutiles.
    static func text(_ hundredths: Int, _ language: String) -> String {
        let whole = hundredths / 100, rest = hundredths % 100
        if rest == 0 { return String(whole) }
        var decimals = rest < 10 ? "0\(rest)" : String(rest)
        if decimals.hasSuffix("0") { decimals.removeLast() }
        return "\(whole)\(language == "en" ? "." : ",")\(decimals)"
    }

    /// Ce que le champ montre pour une quantité déjà envoyée.
    static func field(_ hundredths: Int?, _ language: String) -> String {
        hundredths.map { text($0, language) } ?? ""
    }
}

/// Les lignes d'un devis telles que le serveur les a calculées, puis le
/// total. Rien n'est additionné ici.
struct QuoteLinesList: View {
    @Environment(AppModel.self) private var app
    let lines: [QuoteLine]
    let total: Money
    var totalLabel: String? = nil
    /// Au-delà, « + 3 autres lignes » (la carte d'un devis reste courte).
    var limit: Int? = nil

    var body: some View {
        let shown = limit.map { Array(lines.prefix($0)) } ?? lines
        VStack(alignment: .leading, spacing: 10) {
            ForEach(Array(shown.enumerated()), id: \.offset) { _, line in
                HStack(alignment: .firstTextBaseline, spacing: 10) {
                    VStack(alignment: .leading, spacing: 2) {
                        Text(line.description)
                            .font(.body(14, relativeTo: .subheadline)).foregroundStyle(Nexis.ink)
                            .fixedSize(horizontal: false, vertical: true)
                        if let quantity = line.quantityHundredths {
                            Text("\(QuantityInput.text(quantity, app.language)) × \(app.money(line.unitPrice))")
                                .font(.body(12.5, relativeTo: .caption1)).foregroundStyle(Nexis.muted)
                                .monospacedDigit()
                        }
                    }
                    Spacer(minLength: 8)
                    Text(app.money(line.total))
                        .font(.body(14, .semibold, relativeTo: .subheadline)).foregroundStyle(Nexis.ink)
                        .monospacedDigit()
                }
                .accessibilityElement(children: .combine)
            }
            if shown.count < lines.count {
                Text(app.plural("quoteMoreLines", count: lines.count - shown.count))
                    .font(.body(12.5, relativeTo: .caption1)).foregroundStyle(Nexis.muted)
            }
            Divider().overlay(Nexis.line)
            HStack {
                Text(totalLabel ?? app.t("quoteTotal"))
                    .font(.body(14.5, .bold, relativeTo: .subheadline)).foregroundStyle(Nexis.ink)
                Spacer(minLength: 8)
                Text(app.money(total))
                    .font(.title(16, .semibold, relativeTo: .headline)).foregroundStyle(Nexis.accent)
                    .monospacedDigit()
            }
            .accessibilityElement(children: .combine)
        }
    }
}

/// Le détail d'un devis reçu : numéro, version, validité, toutes les lignes.
struct QuoteDetailView: View {
    @Environment(AppModel.self) private var app
    @Environment(\.dismiss) private var dismiss
    let quote: Quote
    let missionId: Int

    var body: some View {
        NavigationStack {
            ScrollView {
                VStack(alignment: .leading, spacing: 14) {
                    PersonHeader(initials: quote.initials, color: quote.avatarColor, name: quote.providerName,
                                 rating: quote.rating, reviews: quote.reviews) { EmptyView() }
                    VStack(alignment: .leading, spacing: 4) {
                        Text(quote.version > 1
                             ? app.t("quoteReferenceVersion", ["reference": quote.reference(missionId: missionId),
                                                              "version": String(quote.version)])
                             : app.t("quoteReference", ["reference": quote.reference(missionId: missionId)]))
                            .font(.body(13.5, .semibold, relativeTo: .footnote)).foregroundStyle(Nexis.ink)
                        Text(app.slot(quote.slot, capital: true))
                            .font(.body(13, relativeTo: .footnote)).foregroundStyle(Nexis.muted)
                        if let until = quote.validUntil {
                            Text(app.t("quoteValidUntil", ["when": app.slot(until)]))
                                .font(.body(13, relativeTo: .footnote)).foregroundStyle(Nexis.muted)
                        }
                    }
                    QuoteLinesList(lines: quote.lines, total: quote.price)
                        .nxCard()
                }
                .flowScreen()
            }
            .background(Nexis.bg)
            .navigationTitle(app.t("quoteDetailTitle"))
            .navigationBarTitleDisplayMode(.inline)
            .toolbar {
                ToolbarItem(placement: .cancellationAction) { Button(app.t("close")) { dismiss() } }
            }
        }
        .presentationDetents([.medium, .large])
    }
}
