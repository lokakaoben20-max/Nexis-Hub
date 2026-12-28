import AVFoundation

/// Le son de l'argent sécurisé (« Clochette », choisi par Ben le 2026-12-26) :
/// deux notes de cloche, do puis sol, un peu plus d'une demi-seconde. Il ne
/// joue que quand le serveur a confirmé que l'argent est sécurisé ou versé,
/// jamais pour une erreur. Catégorie « ambiante » : muet quand le téléphone
/// est en silencieux, et la musique d'une autre app continue par-dessous.
@MainActor
final class NexisSound {
    static let shared = NexisSound()

    private var player: AVAudioPlayer?
    private var validation: AVAudioPlayer?

    private init() {}

    func moneySecured() {
        // Les captures et les tests ne jouent aucun son.
        guard ProcessInfo.processInfo.environment["XCTestConfigurationFilePath"] == nil else { return }
        if player == nil {
            guard let url = Bundle.main.url(forResource: "son_securise", withExtension: "wav") else { return }
            player = try? AVAudioPlayer(contentsOf: url)
            player?.volume = 0.8
            player?.prepareToPlay()
        }
        try? AVAudioSession.sharedInstance().setCategory(.ambient, options: [.mixWithOthers])
        try? AVAudioSession.sharedInstance().setActive(true, options: [])
        player?.currentTime = 0
        player?.play()
    }

    /// Le numéro est vérifié : le son de validation du N (choix de Ben du
    /// 2026-12-28), muet aussi en silencieux. Il ne dépend pas du réglage du
    /// son de l'argent.
    func validated() {
        guard ProcessInfo.processInfo.environment["XCTestConfigurationFilePath"] == nil else { return }
        if validation == nil {
            guard let url = Bundle.main.url(forResource: "son_validation", withExtension: "wav") else { return }
            validation = try? AVAudioPlayer(contentsOf: url)
            validation?.volume = 0.8
            validation?.prepareToPlay()
        }
        try? AVAudioSession.sharedInstance().setCategory(.ambient, options: [.mixWithOthers])
        try? AVAudioSession.sharedInstance().setActive(true, options: [])
        validation?.currentTime = 0
        validation?.play()
    }
}
