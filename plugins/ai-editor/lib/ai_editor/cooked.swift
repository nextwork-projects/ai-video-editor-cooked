// cooked.app: the editor in a window of its own, with its own Dock icon. launcher.install_app compiles this
// (swiftc, macOS only) into ~/Applications/cooked.app/Contents/MacOS/cooked. It asks Resources/cooked.sh for the
// page's address (that starts the page server when none runs) and shows it in a WKWebView. A second double-click or
// a Dock click brings the window back instead of opening another. Pages of cooked. (127.0.0.1) open as tabs of the
// app (File > New Tab ⌘T, New Window ⌘N; drag a tab out for a window of its own, Window > Merge All Windows to join
// them); every other link opens in the default browser. A cooked. page Claude opens (`open -a cooked.app <url>`,
// askhook.open_page) comes in as a tab of the open window, or brings forward the tab already on it. Every window can go
// full screen (the green button, View > Enter Full Screen ⌃⌘F). Self-check: `cooked --check` exits 0.
import Cocoa
import WebKit

let LOCAL = ["127.0.0.1", "localhost"]

func isLocal(_ u: URL?) -> Bool { LOCAL.contains(u?.host ?? "") || u?.scheme == "about" || u?.scheme == "data" || u?.scheme == "blob" }

func pageURL() -> URL? {
    guard let sh = Bundle.main.path(forResource: "cooked", ofType: "sh") else { return nil }
    let p = Process(), out = Pipe()
    p.executableURL = URL(fileURLWithPath: "/bin/sh")
    p.arguments = [sh, "--url"]
    p.standardOutput = out
    p.standardError = FileHandle.nullDevice
    do { try p.run() } catch { return nil }
    let data = out.fileHandleForReading.readDataToEndOfFile()
    p.waitUntilExit()
    let line = String(decoding: data, as: UTF8.self).split(separator: "\n").last.map(String.init) ?? ""
    return line.hasPrefix("http") ? URL(string: line) : nil
}

final class Page: NSObject, WKUIDelegate, WKNavigationDelegate, WKDownloadDelegate, NSWindowDelegate {
    let window: NSWindow
    let web: WKWebView
    var titleWatch: NSKeyValueObservation?
    weak var app: AppDelegate?

    init(config: WKWebViewConfiguration, app: AppDelegate, frame: NSRect = NSRect(x: 0, y: 0, width: 1440, height: 900)) {
        web = WKWebView(frame: frame, configuration: config)
        window = NSWindow(contentRect: frame, styleMask: [.titled, .closable, .miniaturizable, .resizable],
                          backing: .buffered, defer: false)
        self.app = app
        super.init()
        window.title = "cooked."
        window.tabbingIdentifier = "cooked"   // every window of the app can be a tab of another
        window.tabbingMode = .automatic
        window.collectionBehavior.insert(.fullScreenPrimary)   // the green button and ⌃⌘F, tabs and all
        window.isReleasedWhenClosed = false
        window.contentView = web
        window.delegate = self
        web.uiDelegate = self
        web.navigationDelegate = self
        web.allowsBackForwardNavigationGestures = true
        titleWatch = web.observe(\.title) { [weak self] w, _ in self?.window.title = (w.title ?? "").isEmpty ? "cooked." : w.title! }
    }

    func show() {
        if window.isMiniaturized { window.deminiaturize(nil) }
        window.makeKeyAndOrderFront(nil)
        NSApp.activate(ignoringOtherApps: true)
    }

    // the window's ⌘T and the tab bar's +: cooked.'s home page in a new tab beside this one
    @objc func newWindowForTab(_ sender: Any?) { app?.open(nil, tabOf: window) }

    // target=_blank and window.open: cooked.'s own pages in a new tab of this window, others in the browser
    func webView(_ webView: WKWebView, createWebViewWith configuration: WKWebViewConfiguration,
                 for action: WKNavigationAction, windowFeatures: WKWindowFeatures) -> WKWebView? {
        if let u = action.request.url, !u.absoluteString.isEmpty, !isLocal(u) { NSWorkspace.shared.open(u); return nil }
        return app?.page(configuration, tabOf: window).web   // no address yet (window.open() then a write): a tab too
    }

    func webView(_ webView: WKWebView, decidePolicyFor action: WKNavigationAction,
                 decisionHandler: @escaping (WKNavigationActionPolicy) -> Void) {
        if action.shouldPerformDownload { return decisionHandler(.download) }
        if let u = action.request.url, action.targetFrame?.isMainFrame != false, !isLocal(u),
           ["http", "https", "mailto"].contains(u.scheme ?? "") {
            NSWorkspace.shared.open(u)
            return decisionHandler(.cancel)
        }
        decisionHandler(.allow)
    }

    func webView(_ webView: WKWebView, decidePolicyFor response: WKNavigationResponse,
                 decisionHandler: @escaping (WKNavigationResponsePolicy) -> Void) {
        // an export or a file sent as an attachment is saved, never played in the tab
        let disp = (response.response as? HTTPURLResponse)?.value(forHTTPHeaderField: "Content-Disposition") ?? ""
        decisionHandler(response.canShowMIMEType && !disp.lowercased().hasPrefix("attachment") ? .allow : .download)
    }

    func webView(_ webView: WKWebView, navigationAction: WKNavigationAction, didBecome download: WKDownload) { download.delegate = self }
    func webView(_ webView: WKWebView, navigationResponse: WKNavigationResponse, didBecome download: WKDownload) { download.delegate = self }

    func download(_ download: WKDownload, decideDestinationUsing response: URLResponse, suggestedFilename: String,
                  completionHandler: @escaping (URL?) -> Void) {
        let dir = FileManager.default.urls(for: .downloadsDirectory, in: .userDomainMask)[0]
        var dest = dir.appendingPathComponent(suggestedFilename), n = 1
        let base = dest.deletingPathExtension().lastPathComponent, ext = dest.pathExtension
        while FileManager.default.fileExists(atPath: dest.path) {
            n += 1
            dest = dir.appendingPathComponent(ext.isEmpty ? "\(base) \(n)" : "\(base) \(n).\(ext)")
        }
        saved[ObjectIdentifier(download)] = dest
        completionHandler(dest)
    }

    var saved: [ObjectIdentifier: URL] = [:]

    func downloadDidFinish(_ download: WKDownload) {   // show it in Finder, so the download is never invisible
        if let u = saved.removeValue(forKey: ObjectIdentifier(download)) { NSWorkspace.shared.activateFileViewerSelecting([u]) }
    }

    func download(_ download: WKDownload, didFailWithError error: Error, resumeData: Data?) {
        saved.removeValue(forKey: ObjectIdentifier(download))
        modal("The download did not finish: \(error.localizedDescription)", buttons: ["OK"])
    }

    /// An app-modal alert: it always answers (a sheet on a tab closed meanwhile would never call WebKit back) and it
    /// shows even when its tab is in the background. The button index pressed.
    @discardableResult func modal(_ text: String, buttons: [String], field: NSTextField? = nil) -> Int {
        show()
        let a = NSAlert()
        a.messageText = text
        a.accessoryView = field
        buttons.forEach { a.addButton(withTitle: $0) }
        return a.runModal().rawValue - NSApplication.ModalResponse.alertFirstButtonReturn.rawValue
    }

    // <input type=file>
    func webView(_ webView: WKWebView, runOpenPanelWith parameters: WKOpenPanelParameters, initiatedByFrame frame: WKFrameInfo,
                 completionHandler: @escaping ([URL]?) -> Void) {
        let panel = NSOpenPanel()
        panel.allowsMultipleSelection = parameters.allowsMultipleSelection
        panel.canChooseDirectories = parameters.allowsDirectories
        panel.canChooseFiles = true
        show()
        completionHandler(panel.runModal() == .OK ? panel.urls : nil)
    }

    func webView(_ webView: WKWebView, runJavaScriptAlertPanelWithMessage message: String, initiatedByFrame frame: WKFrameInfo,
                 completionHandler: @escaping () -> Void) {
        modal(message, buttons: ["OK"])
        completionHandler()
    }

    func webView(_ webView: WKWebView, runJavaScriptConfirmPanelWithMessage message: String, initiatedByFrame frame: WKFrameInfo,
                 completionHandler: @escaping (Bool) -> Void) {
        completionHandler(modal(message, buttons: ["OK", "Cancel"]) == 0)
    }

    func webView(_ webView: WKWebView, runJavaScriptTextInputPanelWithPrompt prompt: String, defaultText: String?,
                 initiatedByFrame frame: WKFrameInfo, completionHandler: @escaping (String?) -> Void) {
        let f = NSTextField(frame: NSRect(x: 0, y: 0, width: 280, height: 24))
        f.stringValue = defaultText ?? ""
        completionHandler(modal(prompt, buttons: ["OK", "Cancel"], field: f) == 0 ? f.stringValue : nil)
    }

    func webViewDidClose(_ webView: WKWebView) { window.close() }

    func windowWillClose(_ notification: Notification) {
        app?.pages.removeAll { $0 === self }
        if app?.main === self { app?.main = nil }
    }
}

final class AppDelegate: NSObject, NSApplicationDelegate {
    var main: Page?
    var pages: [Page] = []
    var home: URL?   // the home page's address, for New Tab and New Window
    var launched = false, waiting: [URL] = []   // pages asked for before the first window was up
    let config: WKWebViewConfiguration = {
        let c = WKWebViewConfiguration()
        c.preferences.javaScriptCanOpenWindowsAutomatically = true
        c.mediaTypesRequiringUserActionForPlayback = []
        c.preferences.isElementFullscreenEnabled = true   // the editor's Full screen button
        return c
    }()

    /// A new tab of `tabOf` (or a window of its own), its page made by WebKit's configuration (a link's new tab).
    func page(_ c: WKWebViewConfiguration, tabOf: NSWindow?) -> Page {
        let p = Page(config: c, app: self, frame: tabOf?.frame ?? NSRect(x: 0, y: 0, width: 1440, height: 900))
        pages.append(p)
        if let w = tabOf {
            w.addTabbedWindow(p.window, ordered: .above)
        } else {
            p.window.cascadeTopLeft(from: NSPoint(x: (NSApp.keyWindow?.frame.minX ?? 80) + 28, y: (NSApp.keyWindow?.frame.maxY ?? 900) - 28))
        }
        if main == nil { main = p }
        p.show()
        return p
    }

    /// cooked.'s home page (or url) in a new tab of `tabOf`, or a new window when nil.
    func open(_ url: URL?, tabOf: NSWindow?) {
        let p = page(config, tabOf: tabOf)
        if let u = url { p.web.load(URLRequest(url: u)); return }
        load(p)
    }

    /// The home page in p, its address asked again each time: the server may have restarted on another port.
    func load(_ p: Page) {
        p.web.loadHTMLString("<body style='background:#121211;color:#888;font:15px -apple-system;display:grid;place-items:center;height:90vh'>Opening cooked.…</body>", baseURL: nil)
        DispatchQueue.global().async {
            let u = pageURL()
            DispatchQueue.main.async {
                if let u = u { self.home = u; p.web.load(URLRequest(url: u)) } else {
                    p.web.loadHTMLString("<body style='background:#121211;color:#ddd;font:15px -apple-system;padding:40px'>cooked. could not start. In Claude Code, say: set up the editor.</body>", baseURL: nil)
                }
            }
        }
    }

    @objc func newTab(_ s: Any?) { open(nil, tabOf: NSApp.keyWindow ?? main?.window) }
    @objc func newWindow(_ s: Any?) { open(nil, tabOf: nil) }
    @objc func goBack(_ s: Any?) { (NSApp.keyWindow?.contentView as? WKWebView)?.goBack() }
    @objc func goForward(_ s: Any?) { (NSApp.keyWindow?.contentView as? WKWebView)?.goForward() }

    func applicationDidFinishLaunching(_ n: Notification) {
        buildMenu()
        let p = Page(config: config, app: self)
        main = p
        pages.append(p)
        p.window.setFrameAutosaveName("cooked.main")
        if p.window.frame.origin == .zero { p.window.center() }
        p.show()
        load(p)
        launched = true
        let w = waiting
        waiting = []
        w.forEach(show)
    }

    /// `open -a cooked.app <url>` (askhook.open_page: Claude opening the home page or a video's editor): cooked.'s pages
    /// as tabs of the window in front, never a window of their own. Other addresses go to the browser.
    func application(_ application: NSApplication, open urls: [URL]) {
        if !launched { waiting += urls; return }
        urls.forEach(show)
    }

    /// The tab already on that page (same server: host and port) comes forward, else a new tab.
    func show(_ u: URL) {
        guard isLocal(u), ["http", "https"].contains(u.scheme ?? "") else { NSWorkspace.shared.open(u); return }
        if let p = pages.first(where: { $0.web.url?.host == u.host && $0.web.url?.port == u.port }) {
            if p.web.url != u { p.web.load(URLRequest(url: u)) }
            p.show()
            return
        }
        let front = pages.first(where: { $0.window === NSApp.keyWindow }) ?? main ?? pages.first
        open(u, tabOf: front?.window)
    }

    func applicationShouldHandleReopen(_ sender: NSApplication, hasVisibleWindows: Bool) -> Bool {
        if !hasVisibleWindows { if let m = main ?? pages.first { m.show() } else { newWindow(nil) } }
        return true
    }

    func applicationShouldTerminateAfterLastWindowClosed(_ sender: NSApplication) -> Bool { false }

    @objc func reload(_ s: Any?) { (NSApp.keyWindow?.contentView as? WKWebView)?.reload() }
    @objc func showMain(_ s: Any?) { if let m = main ?? pages.first { m.show() } else { newWindow(nil) } }

    func buildMenu() {
        let bar = NSMenu()
        func menu(_ title: String, _ items: [(String, Selector?, String)]) {
            let top = NSMenuItem(), m = NSMenu(title: title)
            for (t, sel, key) in items {
                if t == "-" { m.addItem(.separator()); continue }
                m.addItem(withTitle: t, action: sel, keyEquivalent: key)
            }
            top.submenu = m
            bar.addItem(top)
        }
        menu("cooked.", [("About cooked.", #selector(NSApplication.orderFrontStandardAboutPanel(_:)), ""), ("-", nil, ""),
                         ("Hide cooked.", #selector(NSApplication.hide(_:)), "h"), ("-", nil, ""),
                         ("Quit cooked.", #selector(NSApplication.terminate(_:)), "q")])
        menu("File", [("New Tab", #selector(newTab(_:)), "t"), ("New Window", #selector(newWindow(_:)), "n"), ("-", nil, ""),
                      ("Close", #selector(NSWindow.performClose(_:)), "w")])
        menu("Edit", [("Undo", Selector(("undo:")), "z"), ("Redo", Selector(("redo:")), "Z"), ("-", nil, ""),
                      ("Cut", #selector(NSText.cut(_:)), "x"), ("Copy", #selector(NSText.copy(_:)), "c"),
                      ("Paste", #selector(NSText.paste(_:)), "v"), ("Select All", #selector(NSText.selectAll(_:)), "a")])
        menu("View", [("Reload", #selector(reload(_:)), "r"), ("Back", #selector(goBack(_:)), "["),
                      ("Forward", #selector(goForward(_:)), "]"), ("-", nil, ""),
                      ("Show Tab Bar", #selector(NSWindow.toggleTabBar(_:)), ""),
                      ("Show All Tabs", #selector(NSWindow.toggleTabOverview(_:)), "\\"), ("-", nil, ""),
                      ("Enter Full Screen", #selector(NSWindow.toggleFullScreen(_:)), "f")])
        bar.items.last?.submenu?.items.last?.keyEquivalentModifierMask = [.control, .command]   // ⌃⌘F, as in every Mac app
        menu("Window", [("Minimize", #selector(NSWindow.miniaturize(_:)), "m"), ("-", nil, ""),
                        ("Show Previous Tab", #selector(NSWindow.selectPreviousTab(_:)), "{"),
                        ("Show Next Tab", #selector(NSWindow.selectNextTab(_:)), "}"),
                        ("Move Tab to New Window", #selector(NSWindow.moveTabToNewWindow(_:)), ""),
                        ("Merge All Windows", #selector(NSWindow.mergeAllWindows(_:)), ""), ("-", nil, ""),
                        ("cooked.", #selector(showMain(_:)), "1")])
        NSApp.mainMenu = bar
        NSApp.windowsMenu = bar.items.last?.submenu   // macOS lists the open windows here
    }
}

if CommandLine.arguments.contains("--check") {   // the self-check: it built and links WebKit
    _ = WKWebViewConfiguration()
    print("cooked app ok")
    exit(0)
}
let app = NSApplication.shared
let delegate = AppDelegate()
app.delegate = delegate
app.setActivationPolicy(.regular)
app.run()
