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

/// Bandeau des écrans d'argent pendant la maintenance : du texte seul, sans
/// illustration, et l'écran reste lisible dessous.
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
        .padding(.vertical, 12)
        .background(Nexis.soft)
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
    /// pendant la maintenance, il reste à sa place avec un bandeau, jamais
    /// sous l'écran illustré « Maintenance en cours ».
    func moneyScreen() -> some View { modifier(MoneyScreen()) }
}
