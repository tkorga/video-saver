import Foundation

/// What the server sends back for /api/info.
struct VideoInfo: Decodable, Equatable {
    let site: String
    let title: String
    let uploader: String
    let duration: Double?
    let thumbnail: URL?
    let url: String
}

enum APIError: LocalizedError {
    case notConfigured
    case server(String)
    case badResponse

    var errorDescription: String? {
        switch self {
        case .notConfigured: return "Add your server address and API key in Settings first."
        case .server(let message): return message
        case .badResponse: return "The server sent something unexpected."
        }
    }
}

/// Talks to the Video Saver server running on your Mac.
struct APIClient {
    let baseURL: URL
    let apiKey: String

    init(serverAddress: String, apiKey: String) throws {
        let trimmed = serverAddress.trimmingCharacters(in: .whitespacesAndNewlines)
        guard !trimmed.isEmpty, !apiKey.isEmpty,
              let url = URL(string: trimmed.hasPrefix("http") ? trimmed : "http://\(trimmed)")
        else { throw APIError.notConfigured }
        baseURL = url
        self.apiKey = apiKey.trimmingCharacters(in: .whitespacesAndNewlines)
    }

    private func request(_ path: String, link: String, timeout: TimeInterval) throws -> URLRequest {
        var req = URLRequest(url: baseURL.appendingPathComponent(path), timeoutInterval: timeout)
        req.httpMethod = "POST"
        req.setValue("application/json", forHTTPHeaderField: "Content-Type")
        req.setValue(apiKey, forHTTPHeaderField: "X-API-Key")
        req.httpBody = try JSONEncoder().encode(["url": link])
        return req
    }

    /// Looks up the video's title and thumbnail without downloading it.
    func info(for link: String) async throws -> VideoInfo {
        let (data, response) = try await URLSession.shared.data(for: request("api/info", link: link, timeout: 60))
        try Self.check(response, data: data)
        return try JSONDecoder().decode(VideoInfo.self, from: data)
    }

    /// Downloads the video to a temporary file, reporting progress from 0 to 1.
    func download(_ link: String, progress: @escaping (Double) -> Void) async throws -> URL {
        let req = try request("api/download", link: link, timeout: 300)
        let delegate = DownloadProgress(onProgress: progress)
        let (tempURL, response) = try await URLSession.shared.download(for: req, delegate: delegate)
        if let http = response as? HTTPURLResponse, http.statusCode != 200 {
            let data = (try? Data(contentsOf: tempURL)) ?? Data()
            try Self.check(response, data: data)
        }
        // Give the file an .mp4 name so Photos recognises it.
        let dest = FileManager.default.temporaryDirectory
            .appendingPathComponent(UUID().uuidString)
            .appendingPathExtension("mp4")
        try FileManager.default.moveItem(at: tempURL, to: dest)
        return dest
    }

    private static func check(_ response: URLResponse, data: Data) throws {
        guard let http = response as? HTTPURLResponse else { throw APIError.badResponse }
        guard http.statusCode == 200 else {
            struct Detail: Decodable { let detail: String }
            let message = (try? JSONDecoder().decode(Detail.self, from: data))?.detail
            throw APIError.server(message ?? "Server error (\(http.statusCode)).")
        }
    }
}

/// Reports download progress to the screen.
private final class DownloadProgress: NSObject, URLSessionTaskDelegate, URLSessionDownloadDelegate {
    let onProgress: (Double) -> Void
    init(onProgress: @escaping (Double) -> Void) { self.onProgress = onProgress }

    func urlSession(_ session: URLSession, downloadTask: URLSessionDownloadTask, didWriteData bytesWritten: Int64,
                    totalBytesWritten: Int64, totalBytesExpectedToWrite: Int64) {
        guard totalBytesExpectedToWrite > 0 else { return }
        let fraction = Double(totalBytesWritten) / Double(totalBytesExpectedToWrite)
        DispatchQueue.main.async { self.onProgress(fraction) }
    }

    func urlSession(_ session: URLSession, downloadTask: URLSessionDownloadTask, didFinishDownloadingTo location: URL) {}
}
