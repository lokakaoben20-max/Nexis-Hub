import SwiftUI

/// « Maintenance en cours » : NexisHub est en maintenance (interrupteur
/// « service » de l'équipe). Couvre l'app tant que le serveur le dit ;
/// « Réessayer » relit l'état du service.
struct MaintenanceView: View {
    @Environment(AppModel.self) private var app
    @State private var checking = false

    var body: some View {
        VStack(spacing: 8) {
            Spacer(minLength: 24)
            VStack(spacing: 8) {
                Illustration.maintenance.image(height: 220)
                Text(app.t("maintenanceTitle")).font(.title(22)).foregroundStyle(Nexis.ink)
                    .accessibilityAddTraits(.isHeader)
                Text(app.t("maintenanceText")).font(.body(15)).foregroundStyle(Nexis.muted)
                    .lineSpacing(3)
            }
            .multilineTextAlignment(.center)
            .accessibilityElement(children: .combine)
            Spacer(minLength: 24)
            Button {
                Task {
                    checking = true
                    await app.checkService()
                    checking = false
                }
            } label: {
                Group {
                    if checking { ProgressView().tint(.white) } else { Text(app.t("retry")) }
                }
                .font(.body(16, .semibold))
                .frame(maxWidth: .infinity)
            }
            .nxProminentButton()
            .disabled(checking)
        }
        .padding(24)
        .frame(maxWidth: .infinity, maxHeight: .infinity)
        .background(Nexis.bg.ignoresSafeArea())
    }
}

/// Carte des écrans d'argent pendant la maintenance, sous le titre : du texte
/// seul, sans illustration, aux coins arrondis des autres cartes.
struct MaintenanceBanner: View {
    @Environment(AppModel.self) private var app

    var body: some View {
        HStack(alignment: .firstTextBaseline, spacing: 10) {
            Image(systemName: "wrench.and.screwdriver").foregroundStyle(Nexis.softInk)
                .accessibilityHidden(true)
            Text(app.t("maintenanceBanner")).font(.body(14)).foregroundStyle(Nexis.ink)
                .frame(maxWidth: .infinity, alignment: .leading)
        }
        .padding(.horizontal, 16)
        .padding(.vertical, 14)
        .background(Nexis.soft, in: RoundedRectangle(cornerRadius: 18, style: .continuous))
        .padding(.horizontal, 16)
        .padding(.top, 4)
        .padding(.bottom, 8)
        .accessibilityElement(children: .combine)
    }
}

private struct MoneyScreen: ViewModifier {
    @Environment(AppModel.self) private var app

    func body(content: Content) -> some View {
        content
            .safeAreaInset(edge: .top, spacing: 0) {
                if app.maintenance { MaintenanceBanner() }
            }
            .onAppear { app.moneyScreenAppeared() }
            .onDisappear { app.moneyScreenGone() }
    }
}

extension View {
    /// Écran d'argent (portefeuille, devis, paiement, litige, retrait) :
    /// pendant la maintenance, il reste à sa place avec une carte sous son
    /// titre, jamais sous l'écran illustré « Maintenance en cours ». À poser
    /// à l'intérieur de la pile de navigation, pour que la carte vienne sous
    /// le titre.
    func moneyScreen() -> some View { modifier(MoneyScreen()) }
}
