// Hospital SDK companion for Apple Watch (W1). Synthetic or bench use only until a pilot is approved (H09).
// Sends ready readings to tools/device_bridge.py: POST /ingest/<token>/app with
// {"readings":[{"device":"watch-<id>","heartRate":72,"sos":0,"fall":0,"battery":80,"timestamp":<ms>}]}.
// Room presence is not measured here: wear a BLE tag or badge for that (watchOS cannot advertise to gateways).
import SwiftUI
import HealthKit
import CoreMotion
import WatchKit

@main
struct HospitalWatchApp: App {
    @StateObject private var session = ShiftSession()
    var body: some Scene { WindowGroup { ContentView().environmentObject(session) } }
}

struct ContentView: View {
    @EnvironmentObject var session: ShiftSession
    @AppStorage("bridgeURL") private var bridgeURL = "http://192.168.1.10:8787/ingest/TOKEN/app"
    @AppStorage("deviceId") private var deviceId = "watch-1"
    var body: some View {
        ScrollView {
            VStack(spacing: 8) {
                Text(session.running ? "On shift · \(session.heartRate.map { "\($0) bpm" } ?? "–")" : "Off shift").font(.headline)
                Button(session.running ? "End shift" : "Start shift") {
                    session.running ? session.stop() : session.start(url: bridgeURL, device: deviceId)
                }
                Button("SOS") { session.sos() }.tint(.red).disabled(!session.running)
                if let e = session.lastError { Text(e).font(.footnote).foregroundStyle(.orange) }
                TextField("Bridge URL", text: $bridgeURL).font(.footnote)
                TextField("Device ID", text: $deviceId).font(.footnote)
            }
        }
    }
}

@MainActor
final class ShiftSession: NSObject, ObservableObject, HKWorkoutSessionDelegate, HKLiveWorkoutBuilderDelegate {
    @Published var running = false
    @Published var heartRate: Int?
    @Published var lastError: String?
    private let store = HKHealthStore()
    private var workout: HKWorkoutSession?
    private var builder: HKLiveWorkoutBuilder?
    private var url: URL?
    private var device = "watch-1"
    private var timer: Timer?
    private let fall = CMFallDetectionManager()

    func start(url: String, device: String) {
        guard let u = URL(string: url) else { lastError = "Invalid bridge URL"; return }
        self.url = u; self.device = device
        let hr = HKQuantityType(.heartRate)
        store.requestAuthorization(toShare: [HKObjectType.workoutType()], read: [hr]) { ok, error in
            Task { @MainActor in
                guard ok else { self.lastError = error?.localizedDescription ?? "Health access refused"; return }
                self.beginWorkout()
            }
        }
        if CMFallDetectionManager.isAvailable { fall.delegate = self; fall.requestAuthorization { _ in } }
    }
    private func beginWorkout() {
        let config = HKWorkoutConfiguration()
        config.activityType = .other
        config.locationType = .indoor
        do {
            let w = try HKWorkoutSession(healthStore: store, configuration: config)
            let b = w.associatedWorkoutBuilder()
            b.dataSource = HKLiveWorkoutDataSource(healthStore: store, workoutConfiguration: config)
            w.delegate = self; b.delegate = self
            w.startActivity(with: Date()); b.beginCollection(withStart: Date()) { _, _ in }
            workout = w; builder = b; running = true
            timer = Timer.scheduledTimer(withTimeInterval: 15, repeats: true) { _ in Task { @MainActor in self.send(sos: 0, fall: 0) } }
        } catch { lastError = error.localizedDescription }
    }
    func stop() {
        timer?.invalidate(); timer = nil
        workout?.end(); builder?.endCollection(withEnd: Date()) { _, _ in }
        running = false
    }
    func sos() { WKInterfaceDevice.current().play(.notification); send(sos: 1, fall: 0) }

    private func send(sos: Int, fall: Int) {
        guard let url else { return }
        var reading: [String: Any] = ["device": device, "sos": sos, "fall": fall,
                                      "timestamp": Int64(Date().timeIntervalSince1970 * 1000)]
        if let heartRate { reading["heartRate"] = heartRate }
        let level = WKInterfaceDevice.current().batteryLevel
        if level >= 0 { reading["battery"] = Int(level * 100) }
        var request = URLRequest(url: url)
        request.httpMethod = "POST"
        request.setValue("application/json", forHTTPHeaderField: "Content-Type")
        request.httpBody = try? JSONSerialization.data(withJSONObject: ["readings": [reading]])
        URLSession.shared.dataTask(with: request) { _, response, error in
            let failed = error != nil || ((response as? HTTPURLResponse)?.statusCode ?? 500) >= 300
            Task { @MainActor in self.lastError = failed ? "Bridge unreachable" : nil }
        }.resume()
    }

    nonisolated func workoutSession(_ s: HKWorkoutSession, didChangeTo to: HKWorkoutSessionState, from: HKWorkoutSessionState, date: Date) {}
    nonisolated func workoutSession(_ s: HKWorkoutSession, didFailWithError error: Error) {
        Task { @MainActor in self.lastError = error.localizedDescription; self.running = false }
    }
    nonisolated func workoutBuilderDidCollectEvent(_ b: HKLiveWorkoutBuilder) {}
    nonisolated func workoutBuilder(_ b: HKLiveWorkoutBuilder, didCollectDataOf types: Set<HKSampleType>) {
        let hr = HKQuantityType(.heartRate)
        guard types.contains(hr), let q = b.statistics(for: hr)?.mostRecentQuantity() else { return }
        let bpm = Int(q.doubleValue(for: HKUnit.count().unitDivided(by: .minute())).rounded())
        Task { @MainActor in self.heartRate = bpm }
    }
}

extension ShiftSession: CMFallDetectionDelegate {
    nonisolated func fallDetectionManager(_ m: CMFallDetectionManager, didDetect event: CMFallDetectionEvent, completionHandler: @escaping () -> Void) {
        Task { @MainActor in self.send(sos: 0, fall: 1); completionHandler() }
    }
}
