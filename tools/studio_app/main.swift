// TrackSense Studio.app — native window around the local TrackSense Studio page (HANDOFF Part 5).
// Starts `.venv/bin/python -m tracksense.studio` on 127.0.0.1 (random port), shows it in a WKWebView,
// and stops it when the app quits. Fully offline: only 127.0.0.1 is ever loaded.
import Cocoa
import WebKit

final class AppDelegate: NSObject, NSApplicationDelegate, WKNavigationDelegate, WKUIDelegate {
    var window: NSWindow!
    var web: WKWebView!
    var server: Process?
    var base: URL?
    var quitting = false

    var projectDir: String {
        (Bundle.main.object(forInfoDictionaryKey: "TSProjectDir") as? String)
            ?? (NSHomeDirectory() + "/Music/TrackSense")
    }

    func applicationDidFinishLaunching(_ note: Notification) {
        buildMenu()
        let cfg = WKWebViewConfiguration()
        cfg.preferences.setValue(true, forKey: "developerExtrasEnabled")
        cfg.mediaTypesRequiringUserActionForPlayback = []
        web = WKWebView(frame: .zero, configuration: cfg)
        web.navigationDelegate = self
        web.uiDelegate = self
        web.setValue(false, forKey: "drawsBackground")

        window = NSWindow(contentRect: NSRect(x: 0, y: 0, width: 1360, height: 860),
                          styleMask: [.titled, .closable, .miniaturizable, .resizable, .fullSizeContentView],
                          backing: .buffered, defer: false)
        window.title = "TrackSense Studio"
        window.titlebarAppearsTransparent = true
        window.titleVisibility = .hidden
        window.appearance = NSAppearance(named: .darkAqua)
        window.backgroundColor = NSColor(red: 0.043, green: 0.047, blue: 0.055, alpha: 1)
        window.minSize = NSSize(width: 1040, height: 620)
        window.setFrameAutosaveName("TrackSenseStudioMain")
        let box = NSView()
        box.wantsLayer = true
        box.layer?.backgroundColor = window.backgroundColor.cgColor
        web.translatesAutoresizingMaskIntoConstraints = false
        box.addSubview(web)
        NSLayoutConstraint.activate([
            web.leadingAnchor.constraint(equalTo: box.leadingAnchor),
            web.trailingAnchor.constraint(equalTo: box.trailingAnchor),
            web.bottomAnchor.constraint(equalTo: box.bottomAnchor),
            web.topAnchor.constraint(equalTo: box.topAnchor, constant: 28),   // below the traffic lights
        ])
        window.contentView = box
        window.center()
        window.makeKeyAndOrderFront(nil)
        showMessage("Starting TrackSense…", sub: "Loading the analysis engine")
        startServer()
    }

    func showMessage(_ title: String, sub: String) {
        let html = """
        <html><body style="margin:0;height:100vh;display:grid;place-items:center;background:#0b0c0e;color:#e7e8ea;
        font:14px -apple-system;-webkit-user-select:none"><div style="text-align:center">
        <div style="font-weight:700;letter-spacing:.14em;font-size:13px">\(title)</div>
        <div style="color:#7d818b;margin-top:8px;font-size:12px">\(sub)</div></div></body></html>
        """
        web.loadHTMLString(html, baseURL: nil)
    }

    func startServer() {
        let fm = FileManager.default
        let py = projectDir + "/.venv/bin/python"
        guard fm.isExecutableFile(atPath: py) else {
            showMessage("TrackSense is not set up", sub: "Missing \(py)")
            return
        }
        let logDir = NSHomeDirectory() + "/Library/Logs/TrackSense"
        try? fm.createDirectory(atPath: logDir, withIntermediateDirectories: true)
        let logPath = logDir + "/studio-server.log"
        if !fm.fileExists(atPath: logPath) { fm.createFile(atPath: logPath, contents: nil) }
        let log = FileHandle(forWritingAtPath: logPath)
        log?.seekToEndOfFile()
        let portFile = NSTemporaryDirectory() + "tracksense-studio-\(ProcessInfo.processInfo.processIdentifier).port"
        try? fm.removeItem(atPath: portFile)

        let p = Process()
        p.executableURL = URL(fileURLWithPath: py)
        p.arguments = ["-m", "tracksense.studio", "--port-file", portFile]
        p.currentDirectoryURL = URL(fileURLWithPath: projectDir)
        var env = ProcessInfo.processInfo.environment
        env["PYTHONUNBUFFERED"] = "1"
        env["HF_HUB_OFFLINE"] = "1"
        env["TRANSFORMERS_OFFLINE"] = "1"
        env["PATH"] = "/opt/homebrew/bin:/usr/local/bin:/usr/bin:/bin:/usr/sbin:/sbin"
        p.environment = env
        p.standardOutput = log
        p.standardError = log
        p.terminationHandler = { [weak self] proc in
            DispatchQueue.main.async {
                if self?.server === proc && self?.quitting == false {
                    self?.showMessage("The TrackSense engine stopped", sub: "See ~/Library/Logs/TrackSense/studio-server.log, then reopen the app.")
                }
            }
        }
        do { try p.run() } catch {
            showMessage("Could not start TrackSense", sub: error.localizedDescription)
            return
        }
        server = p
        DispatchQueue.global().async { [weak self] in
            for _ in 0..<600 {          // up to 60 s (first start imports torch)
                if let s = try? String(contentsOfFile: portFile, encoding: .utf8),
                   let port = Int(s.trimmingCharacters(in: .whitespacesAndNewlines)) {
                    let url = URL(string: "http://127.0.0.1:\(port)/")!
                    DispatchQueue.main.async {
                        self?.base = url
                        self?.web.load(URLRequest(url: url))
                    }
                    try? FileManager.default.removeItem(atPath: portFile)
                    return
                }
                Thread.sleep(forTimeInterval: 0.1)
            }
            DispatchQueue.main.async { self?.showMessage("TrackSense did not start", sub: "See ~/Library/Logs/TrackSense/studio-server.log") }
        }
    }

    // Only ever load our own local server; nothing from the internet.
    func webView(_ webView: WKWebView, decidePolicyFor action: WKNavigationAction,
                 decisionHandler: @escaping (WKNavigationActionPolicy) -> Void) {
        guard let url = action.request.url else { return decisionHandler(.cancel) }
        if url.scheme == "about" || url.host == "127.0.0.1" { return decisionHandler(.allow) }
        if url.isFileURL { NSWorkspace.shared.open(url) }
        decisionHandler(.cancel)
    }

    func webView(_ webView: WKWebView, createWebViewWith configuration: WKWebViewConfiguration,
                 for action: WKNavigationAction, windowFeatures: WKWindowFeatures) -> WKWebView? {
        if let url = action.request.url, url.host == "127.0.0.1" { webView.load(URLRequest(url: url)) }
        return nil
    }

    func applicationShouldTerminateAfterLastWindowClosed(_ sender: NSApplication) -> Bool { true }

    func applicationWillTerminate(_ note: Notification) {
        quitting = true
        if let p = server, p.isRunning {
            p.terminate()
            p.waitUntilExit()
        }
    }

    @objc func reload() { if let b = base { web.load(URLRequest(url: b)) } }
    @objc func goBack() { if web.canGoBack { web.goBack() } else { reload() } }

    func buildMenu() {
        let main = NSMenu()
        let appItem = NSMenuItem()
        main.addItem(appItem)
        let app = NSMenu()
        app.addItem(withTitle: "About TrackSense Studio", action: #selector(NSApplication.orderFrontStandardAboutPanel(_:)), keyEquivalent: "")
        app.addItem(.separator())
        app.addItem(withTitle: "Hide TrackSense Studio", action: #selector(NSApplication.hide(_:)), keyEquivalent: "h")
        app.addItem(.separator())
        app.addItem(withTitle: "Quit TrackSense Studio", action: #selector(NSApplication.terminate(_:)), keyEquivalent: "q")
        appItem.submenu = app
        let editItem = NSMenuItem()
        main.addItem(editItem)
        let edit = NSMenu(title: "Edit")
        edit.addItem(withTitle: "Undo", action: Selector(("undo:")), keyEquivalent: "z")
        edit.addItem(.separator())
        edit.addItem(withTitle: "Cut", action: #selector(NSText.cut(_:)), keyEquivalent: "x")
        edit.addItem(withTitle: "Copy", action: #selector(NSText.copy(_:)), keyEquivalent: "c")
        edit.addItem(withTitle: "Paste", action: #selector(NSText.paste(_:)), keyEquivalent: "v")
        edit.addItem(withTitle: "Select All", action: #selector(NSText.selectAll(_:)), keyEquivalent: "a")
        editItem.submenu = edit
        let viewItem = NSMenuItem()
        main.addItem(viewItem)
        let view = NSMenu(title: "View")
        view.addItem(withTitle: "Library", action: #selector(reload), keyEquivalent: "r")
        view.addItem(withTitle: "Back", action: #selector(goBack), keyEquivalent: "[")
        view.addItem(.separator())
        view.addItem(withTitle: "Enter Full Screen", action: #selector(NSWindow.toggleFullScreen(_:)), keyEquivalent: "f")
        viewItem.submenu = view
        let winItem = NSMenuItem()
        main.addItem(winItem)
        let win = NSMenu(title: "Window")
        win.addItem(withTitle: "Minimize", action: #selector(NSWindow.performMiniaturize(_:)), keyEquivalent: "m")
        win.addItem(withTitle: "Close", action: #selector(NSWindow.performClose(_:)), keyEquivalent: "w")
        winItem.submenu = win
        NSApp.mainMenu = main
    }
}

let app = NSApplication.shared
let delegate = AppDelegate()
app.delegate = delegate
app.setActivationPolicy(.regular)
app.activate(ignoringOtherApps: true)
app.run()
