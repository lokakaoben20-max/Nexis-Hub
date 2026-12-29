import CoreLocation

/// Une seule position du téléphone, demandée quand la personne appuie sur
/// « Utiliser ma position actuelle » (demande sur place) ou « Utiliser ma
/// position » (commune à l'inscription, qui reste sur le téléphone). Rien n'est suivi en continu, rien n'est
/// gardé ici : la position part seulement avec la demande, et le serveur ne
/// la montre au prestataire qu'après le paiement.
@MainActor
final class OneShotLocation: NSObject, CLLocationManagerDelegate {
    struct Unavailable: Error {}

    private let manager = CLLocationManager()
    private var waiting: CheckedContinuation<CLLocation, Error>?
    private var authorizing: CheckedContinuation<Void, Never>?
    /// Au-delà de 100 m, le prestataire chercherait au mauvais endroit ; pour
    /// la commune de l'inscription, une position approximative suffit.
    private var maxAccuracy: CLLocationAccuracy = 100

    override init() {
        super.init()
        manager.delegate = self
        manager.desiredAccuracy = kCLLocationAccuracyBest
    }

    /// Position actuelle, ou `Unavailable` (refus, localisation coupée,
    /// aucune position assez précise).
    func current(maxAccuracy: CLLocationAccuracy = 100) async throws -> CLLocation {
        self.maxAccuracy = maxAccuracy
        manager.desiredAccuracy = maxAccuracy > 100 ? kCLLocationAccuracyHundredMeters : kCLLocationAccuracyBest
        if manager.authorizationStatus == .notDetermined {
            await withCheckedContinuation { continuation in
                authorizing = continuation
                manager.requestWhenInUseAuthorization()
            }
        }
        switch manager.authorizationStatus {
        case .authorizedWhenInUse, .authorizedAlways: break
        default: throw Unavailable()
        }
        guard waiting == nil else { throw Unavailable() }
        return try await withCheckedThrowingContinuation { continuation in
            waiting = continuation
            manager.requestLocation()
        }
    }

    nonisolated func locationManagerDidChangeAuthorization(_ manager: CLLocationManager) {
        Task { @MainActor in
            guard manager.authorizationStatus != .notDetermined else { return }
            authorizing?.resume()
            authorizing = nil
        }
    }

    nonisolated func locationManager(_ manager: CLLocationManager, didUpdateLocations locations: [CLLocation]) {
        let found = locations.last
        Task { @MainActor in
            if let found, found.horizontalAccuracy >= 0, found.horizontalAccuracy <= maxAccuracy {
                waiting?.resume(returning: found)
            } else {
                waiting?.resume(throwing: Unavailable())
            }
            waiting = nil
        }
    }

    nonisolated func locationManager(_ manager: CLLocationManager, didFailWithError error: Error) {
        Task { @MainActor in
            waiting?.resume(throwing: Unavailable())
            waiting = nil
        }
    }
}
