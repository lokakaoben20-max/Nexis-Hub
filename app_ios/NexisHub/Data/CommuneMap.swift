import Foundation

/// Les contours des 24 communes de Kinshasa (OpenStreetMap, ODbL), rangés
/// dans l'app par outils/communes_kinshasa.py. La commune se cherche ici, sur
/// le téléphone : la position n'est envoyée à personne.
enum CommuneMap {
    private final class Token {}
    private struct File: Decodable {
        struct Commune: Decodable {
            let nom: String
            let anneaux: [[Double]]
        }
        let communes: [Commune]
    }

    private static let communes: [File.Commune] = {
        guard let url = Bundle(for: Token.self).url(forResource: "communes_kinshasa", withExtension: "json"),
              let data = try? Data(contentsOf: url),
              let file = try? JSONDecoder().decode(File.self, from: data) else { return [] }
        return file.communes
    }()

    /// Nombre de communes dans la carte (24 attendues).
    static var count: Int { communes.count }

    /// La commune qui contient ce point, ou `nil` hors de Kinshasa (ou entre
    /// deux contours, à la limite).
    static func commune(latitude: Double, longitude: Double) -> String? {
        communes.first { inside(x: longitude, y: latitude, rings: $0.anneaux) }?.nom
    }

    /// Pair-impair sur tous les anneaux : les trous comptent d'eux-mêmes.
    private static func inside(x: Double, y: Double, rings: [[Double]]) -> Bool {
        var inside = false
        for ring in rings {
            let n = ring.count / 2
            var j = n - 1
            for i in 0..<n {
                let xi = ring[2 * i], yi = ring[2 * i + 1], xj = ring[2 * j], yj = ring[2 * j + 1]
                if (yi > y) != (yj > y), x < (xj - xi) * (y - yi) / (yj - yi) + xi { inside.toggle() }
                j = i
            }
        }
        return inside
    }
}
