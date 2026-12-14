import AppKit
import Foundation
import ImageIO

let imageExts: Set<String> = ["png", "jpg", "jpeg", "gif", "webp", "bmp", "tiff", "tif", "heic", "heif"]
let maxImageBytes = 50 * 1024 * 1024
let maxImageDimension = 16384

func getPasteboard(named name: String?) -> NSPasteboard {
    if let name = name, !name.isEmpty {
        return NSPasteboard(name: NSPasteboard.Name(name))
    }
    return NSPasteboard.general
}

func validatedImageSourceType(_ src: CGImageSource) -> String? {
    guard CGImageSourceGetCount(src) > 0,
          let props = CGImageSourceCopyPropertiesAtIndex(src, 0, nil) as? [CFString: Any],
          let width = props[kCGImagePropertyPixelWidth] as? Int,
          let height = props[kCGImagePropertyPixelHeight] as? Int,
          width > 0, width <= maxImageDimension,
          height > 0, height <= maxImageDimension else {
        return nil
    }
    return CGImageSourceGetType(src) as String?
}

func writePrivateData(_ data: Data, to outURL: URL) throws {
    try data.write(to: outURL, options: .atomic)
    try FileManager.default.setAttributes([.posixPermissions: NSNumber(value: 0o600)], ofItemAtPath: outURL.path)
}

func writePng(from data: Data, to outURL: URL) -> Bool {
    guard let rep = NSBitmapImageRep(data: data),
          let png = rep.representation(using: .png, properties: [:]) else {
        return false
    }
    do {
        try writePrivateData(png, to: outURL)
        return true
    } catch {
        return false
    }
}

var args = Array(CommandLine.arguments.dropFirst())
var pbName: String? = nil
var expectedIfText: String? = nil
var positional: [String] = []
var idx = 0
while idx < args.count {
    if args[idx] == "--pasteboard", idx + 1 < args.count {
        pbName = args[idx + 1]
        idx += 2
    } else if args[idx] == "--if-text", idx + 1 < args.count {
        expectedIfText = args[idx + 1]
        idx += 2
    } else {
        positional.append(args[idx])
        idx += 1
    }
}

func shellEscape(_ s: String) -> String {
    if s.isEmpty { return "''" }
    let safe = CharacterSet(charactersIn: "abcdefghijklmnopqrstuvwxyzABCDEFGHIJKLMNOPQRSTUVWXYZ0123456789_./:@+-")
    if s.unicodeScalars.allSatisfy({ safe.contains($0) }) {
        return s
    }
    return "'" + s.replacingOccurrences(of: "'", with: "'\\''") + "'"
}

guard positional.count >= 1 else {
    fputs("Usage: itermkit-clip-png <read|write|read-text> [file.png] [--pasteboard <name>] [--if-text <str>]\n", stderr)
    exit(2)
}

let mode = positional[0]
let pb = getPasteboard(named: pbName)

if mode == "read-text" {
    // Check file URLs before .string: Finder copies put both public.file-url and a bare filename
    // in .string, whereas terminal paste needs the shell-escaped full POSIX path(s).
    if let urls = pb.readObjects(forClasses: [NSURL.self], options: [.urlReadingFileURLsOnly: true]) as? [URL],
       !urls.isEmpty {
        let joined = urls.map { shellEscape($0.path) }.joined(separator: " ")
        if !joined.isEmpty {
            FileHandle.standardOutput.write(Data(joined.utf8))
            exit(0)
        }
    }
    if let text = pb.string(forType: .string), !text.isEmpty {
        FileHandle.standardOutput.write(Data(text.utf8))
        exit(0)
    }
    exit(1)
}

guard positional.count >= 2 else {
    fputs("Usage: itermkit-clip-png <read|write> <file.png> [--pasteboard <name>] [--if-text <str>]\n", stderr)
    exit(2)
}

let fileURL = URL(fileURLWithPath: positional[1])

if mode == "write" {
    if let expected = expectedIfText {
        let current = pb.string(forType: .string) ?? ""
        if current != expected {
            // User copied something new while paste was in flight; do not clobber it.
            exit(0)
        }
    }
    guard let data = try? Data(contentsOf: fileURL) else {
        fputs("Failed to read input PNG\n", stderr)
        exit(1)
    }
    pb.clearContents()
    if pb.setData(data, forType: .png) {
        exit(0)
    }
    exit(1)
} else if mode == "read" {
    // If the user copied a file in Finder, NSPasteboard includes both fileURL and a file-icon TIFF.
    // Only treat fileURL copies as images when the copied file itself has an image extension.
    if let urls = pb.readObjects(forClasses: [NSURL.self], options: [.urlReadingFileURLsOnly: true]) as? [URL],
       let first = urls.first {
        let ext = first.pathExtension.lowercased()
        if !imageExts.contains(ext) {
            exit(1)
        }
        guard let rv = try? first.resourceValues(forKeys: [.isSymbolicLinkKey, .isRegularFileKey, .fileSizeKey]),
              rv.isSymbolicLink != true,
              rv.isRegularFile == true,
              let fileSize = rv.fileSize,
              fileSize > 0,
              fileSize <= maxImageBytes else {
            fputs("Invalid, symlinked, empty, or oversized image file\n", stderr)
            exit(2)
        }
        guard let src = CGImageSourceCreateWithURL(first as CFURL, nil),
              let srcType = validatedImageSourceType(src) else {
            fputs("Corrupt or unsupported image file\n", stderr)
            exit(2)
        }
        guard let raw = try? Data(contentsOf: first), !raw.isEmpty, raw.count <= maxImageBytes else {
            fputs("Failed to read image file bytes\n", stderr)
            exit(2)
        }
        if ext == "png", srcType == "public.png" {
            do {
                try writePrivateData(raw, to: fileURL)
                exit(0)
            } catch {
                fputs("Failed to write output PNG\n", stderr)
                exit(2)
            }
        }
        if writePng(from: raw, to: fileURL) {
            exit(0)
        }
        fputs("Failed to transcode image to PNG\n", stderr)
        exit(2)
    }

    var sawCorruptImage = false

    func tryWritePasteboardPng(_ pngData: Data) {
        guard !pngData.isEmpty else { return }
        guard pngData.count <= maxImageBytes,
              let src = CGImageSourceCreateWithData(pngData as CFData, nil),
              let srcType = validatedImageSourceType(src) else {
            sawCorruptImage = true
            return
        }
        if srcType == "public.png" {
            do {
                try writePrivateData(pngData, to: fileURL)
                exit(0)
            } catch {
                fputs("Failed to write output PNG\n", stderr)
                exit(2)
            }
        }
        if writePng(from: pngData, to: fileURL) {
            exit(0)
        }
        sawCorruptImage = true
    }

    if let pngData = pb.data(forType: .png) {
        tryWritePasteboardPng(pngData)
    }

    let applePng = NSPasteboard.PasteboardType("Apple PNG pasteboard type")
    if let pngData = pb.data(forType: applePng) {
        tryWritePasteboardPng(pngData)
    }

    if let tiffData = pb.data(forType: .tiff), !tiffData.isEmpty {
        if tiffData.count <= maxImageBytes,
           let src = CGImageSourceCreateWithData(tiffData as CFData, nil),
           validatedImageSourceType(src) != nil {
            if writePng(from: tiffData, to: fileURL) {
                exit(0)
            }
            fputs("Failed to write output PNG\n", stderr)
            exit(2)
        }
        sawCorruptImage = true
    }

    if sawCorruptImage {
        fputs("Corrupt or oversized clipboard image\n", stderr)
        exit(2)
    }
    exit(1)
} else {
    fputs("Unknown mode: \(mode)\n", stderr)
    exit(2)
}
