import SwiftUI
import UIKit

struct ContentView: View {
    @AppStorage("serverAddress") private var serverAddress = ""
    @AppStorage("apiKey") private var apiKey = ""

    @State private var link = ""
    @State private var info: VideoInfo?
    @State private var phase: Phase = .idle
    @State private var showSettings = false

    enum Phase: Equatable {
        case idle
        case lookingUp
        case downloading(Double)
        case saving
        case saved
        case failed(String)
    }

    private var busy: Bool {
        switch phase {
        case .lookingUp, .downloading, .saving: return true
        default: return false
        }
    }

    var body: some View {
        NavigationStack {
            Form {
                Section {
                    TextField("Paste a TikTok or Instagram link", text: $link, axis: .vertical)
                        .keyboardType(.URL)
                        .textInputAutocapitalization(.never)
                        .autocorrectionDisabled()
                        .lineLimit(1...3)
                    HStack {
                        Button("Paste") { pasteFromClipboard() }
                        Spacer()
                        Button("Look up") { Task { await lookUp() } }
                            .disabled(link.isEmpty || busy)
                    }
                } footer: {
                    Text("Tip: in TikTok or Instagram, tap Share, then Copy link.")
                }

                if let info {
                    Section("Video") { preview(info) }
                    Section {
                        Button {
                            Task { await downloadAndSave() }
                        } label: {
                            Label("Save to Photos", systemImage: "square.and.arrow.down")
                                .frame(maxWidth: .infinity)
                        }
                        .disabled(busy)
                    }
                }

                status
            }
            .navigationTitle("Video Saver")
            .toolbar {
                Button { showSettings = true } label: { Image(systemName: "gearshape") }
                    .accessibilityLabel("Settings")
            }
            .sheet(isPresented: $showSettings) {
                SettingsView(serverAddress: $serverAddress, apiKey: $apiKey)
            }
            .onAppear {
                if serverAddress.isEmpty || apiKey.isEmpty { showSettings = true }
            }
            .onChange(of: link) { _, _ in
                if !busy { info = nil; phase = .idle }
            }
        }
    }

    // MARK: - Pieces of the screen

    private func preview(_ info: VideoInfo) -> some View {
        HStack(alignment: .top, spacing: 12) {
            AsyncImage(url: info.thumbnail) { image in
                image.resizable().scaledToFill()
            } placeholder: {
                Color.secondary.opacity(0.15)
            }
            .frame(width: 72, height: 96)
            .clipShape(RoundedRectangle(cornerRadius: 8))

            VStack(alignment: .leading, spacing: 4) {
                Text(info.title).font(.subheadline).lineLimit(3)
                if !info.uploader.isEmpty {
                    Text(info.uploader).font(.caption).foregroundStyle(.secondary)
                }
                Text([info.site, info.duration.map(Self.formatDuration)].compactMap { $0 }.joined(separator: " · "))
                    .font(.caption).foregroundStyle(.secondary)
            }
        }
    }

    @ViewBuilder private var status: some View {
        switch phase {
        case .idle:
            EmptyView()
        case .lookingUp:
            Section { HStack { ProgressView(); Text("Looking up the video…") } }
        case .downloading(let fraction):
            Section {
                VStack(alignment: .leading) {
                    Text(fraction > 0 ? "Downloading… \(Int(fraction * 100))%" : "Getting the video…")
                    ProgressView(value: fraction)
                }
            }
        case .saving:
            Section { HStack { ProgressView(); Text("Saving to Photos…") } }
        case .saved:
            Section { Label("Saved to Photos", systemImage: "checkmark.circle.fill").foregroundStyle(.green) }
        case .failed(let message):
            Section { Label(message, systemImage: "exclamationmark.triangle.fill").foregroundStyle(.red) }
        }
    }

    // MARK: - Actions

    private func pasteFromClipboard() {
        if let text = UIPasteboard.general.string {
            link = text.trimmingCharacters(in: .whitespacesAndNewlines)
            Task { await lookUp() }
        }
    }

    private func client() throws -> APIClient {
        try APIClient(serverAddress: serverAddress, apiKey: apiKey)
    }

    private func lookUp() async {
        phase = .lookingUp
        info = nil
        do {
            info = try await client().info(for: link)
            phase = .idle
        } catch {
            phase = .failed(Self.message(for: error))
        }
    }

    private func downloadAndSave() async {
        phase = .downloading(0)
        do {
            let file = try await client().download(link) { fraction in
                phase = .downloading(fraction)
            }
            phase = .saving
            try await PhotoSaver.saveVideo(at: file)
            try? FileManager.default.removeItem(at: file)
            phase = .saved
        } catch {
            phase = .failed(Self.message(for: error))
        }
    }

    // MARK: - Helpers

    private static func message(for error: Error) -> String {
        if let urlError = error as? URLError {
            switch urlError.code {
            case .cannotConnectToHost, .cannotFindHost, .timedOut, .networkConnectionLost, .notConnectedToInternet:
                return "Can't reach the server. Is it running on your Mac, and is your phone on the same Wi-Fi?"
            default:
                break
            }
        }
        return error.localizedDescription
    }

    private static func formatDuration(_ seconds: Double) -> String {
        let s = Int(seconds.rounded())
        return String(format: "%d:%02d", s / 60, s % 60)
    }
}

struct SettingsView: View {
    @Binding var serverAddress: String
    @Binding var apiKey: String
    @Environment(\.dismiss) private var dismiss

    var body: some View {
        NavigationStack {
            Form {
                Section {
                    TextField("http://192.168.1.10:8000", text: $serverAddress)
                        .keyboardType(.URL)
                        .textInputAutocapitalization(.never)
                        .autocorrectionDisabled()
                    SecureField("API key", text: $apiKey)
                        .textInputAutocapitalization(.never)
                        .autocorrectionDisabled()
                } header: {
                    Text("Server")
                } footer: {
                    Text("Start the server on your Mac. It prints the address and API key to enter here.")
                }
            }
            .navigationTitle("Settings")
            .toolbar {
                Button("Done") { dismiss() }
            }
        }
    }
}

#Preview {
    ContentView()
}
