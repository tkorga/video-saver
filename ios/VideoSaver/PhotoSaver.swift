import Photos

enum PhotoSaver {
    enum SaveError: LocalizedError {
        case noPermission
        var errorDescription: String? {
            "Video Saver can't add to Photos. Turn it on in Settings > Privacy & Security > Photos > Video Saver."
        }
    }

    /// Adds the video file to the Photos library (asks for "add only" permission the first time).
    static func saveVideo(at url: URL) async throws {
        let status = await PHPhotoLibrary.requestAuthorization(for: .addOnly)
        guard status == .authorized || status == .limited else { throw SaveError.noPermission }
        try await PHPhotoLibrary.shared().performChanges {
            PHAssetChangeRequest.creationRequestForAssetFromVideo(atFileURL: url)
        }
    }
}
