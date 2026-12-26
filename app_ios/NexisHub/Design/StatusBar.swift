import SwiftUI
import UIKit

/// La barre d'état (l'heure, le réseau, la batterie). Dans l'espace
/// entreprise, la barre du haut est marine jusqu'en haut de l'écran : le
/// texte de la barre d'état passe en blanc tant qu'une de ces barres est à
/// l'écran (plainte de Ben du 2026-12-24 : la barre paraissait coupée en
/// deux couleurs). Ailleurs, la barre d'état suit le thème du téléphone.
@MainActor
enum StatusBar {
    private static var navyBars: Set<UUID> = []
    private static var hiddenScreens: Set<UUID> = []

    static func navy(_ id: UUID, shown: Bool) {
        if shown { navyBars.insert(id) } else { navyBars.remove(id) }
        apply()
    }

    /// Écrans plein écran (caméra) : la barre d'état se cache.
    static func hide(_ id: UUID, _ hidden: Bool) {
        if hidden { hiddenScreens.insert(id) } else { hiddenScreens.remove(id) }
        apply()
    }

    private static func apply() {
        let app = UIApplication.shared
        app.setStatusBarStyle(navyBars.isEmpty ? .default : .lightContent, animated: true)
        app.setStatusBarHidden(!hiddenScreens.isEmpty, with: .fade)
    }
}

private struct NexisStatusBarHidden: ViewModifier {
    @State private var id = UUID()

    func body(content: Content) -> some View {
        content
            .statusBarHidden()
            .onAppear { StatusBar.hide(id, true) }
            .onDisappear { StatusBar.hide(id, false) }
    }
}

extension View {
    /// La barre d'état cachée sur cet écran (caméra, vidéo).
    func nexisStatusBarHidden() -> some View { modifier(NexisStatusBarHidden()) }
}
