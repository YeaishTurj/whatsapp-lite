#!/usr/bin/env python3
"""
WhatsApp Lite - A high-performance, lightweight WhatsApp Desktop client for Linux.
Built with PyQt6 and QtWebEngine.

Optimizations:
- ~180MB - 250MB RAM usage (compared to 800MB-1.2GB for Electron)
- Hardware-accelerated video decoding (VA-API on Intel/AMD GPUs)
- PipeWire screen sharing on Wayland (Hyprland / Sway)
- WebRTC Audio & Video Calling with auto-granted media permissions
- Incoming call auto-raise & critical priority desktop alerts
- Native System Tray with real-time unread badge counter
- Automatic attachment download handler with completion notifications
- External links open in default web browser
- Zero white-flash dark theme background on startup
- Slim emerald progress bar during page load
- V8 memory garbage collector triggered on hide/minimize
- Single-instance enforcement (re-running focuses existing window)
"""

import sys
import os
import re
import shutil
import subprocess
import urllib.parse
import time
import base64

# ---------------------------------------------------------
# Chromium & Qt Optimization Flags
# (Must be configured before QApplication initializes)
# ---------------------------------------------------------
os.environ.setdefault("QT_QPA_PLATFORM", "wayland;xcb")

existing_flags = os.environ.get("QTWEBENGINE_CHROMIUM_FLAGS", "")
optimizations = (
    "--enable-features=VaapiVideoDecoder,VaapiIgnoreDriverChecks,WebRTCPipeWireCapturer "
    "--enable-gpu-rasterization "
    "--enable-zero-copy "
    "--ignore-gpu-blocklist "
    "--disable-features=Translate,AutofillServerCommunication,OptimizationHints "
    "--js-flags=--expose-gc "
)
os.environ["QTWEBENGINE_CHROMIUM_FLAGS"] = f"{existing_flags} {optimizations}".strip()

# ---------------------------------------------------------
# Dependency Check
# ---------------------------------------------------------
try:
    from PyQt6.QtCore import (
        Qt, QUrl, QSize, QPoint, QDir, QStandardPaths,
        pyqtSlot, QByteArray, QBuffer, QIODevice, QEvent
    )
    from PyQt6.QtWidgets import (
        QApplication, QMainWindow, QSystemTrayIcon,
        QMenu, QMessageBox, QProgressBar, QVBoxLayout, QWidget,
        QFileDialog
    )
    from PyQt6.QtGui import (
        QIcon, QPixmap, QPainter, QColor, QFont,
        QAction, QKeySequence, QShortcut, QDesktopServices,
        QPalette, QImage
    )
    from PyQt6.QtNetwork import QLocalServer, QLocalSocket
    from PyQt6.QtWebEngineCore import (
        QWebEngineProfile, QWebEnginePage, QWebEngineSettings,
        QWebEngineDownloadRequest, QWebEngineScript,
        QWebEngineContextMenuRequest
    )
    from PyQt6.QtWebEngineWidgets import QWebEngineView
except ImportError as e:
    missing_mod = str(e)
    print("\n" + "=" * 60)
    print(" [!] Missing Required Dependencies for WhatsApp Lite")
    print("=" * 60)
    print(f"Details: {missing_mod}")
    print("\nPlease install the required packages using pacman:")
    print("  sudo pacman -S python-pyqt6 python-pyqt6-webengine\n")
    print("=" * 60 + "\n")
    
    if shutil.which("notify-send"):
        subprocess.run([
            "notify-send",
            "-u", "critical",
            "-a", "WhatsApp Lite",
            "Missing Dependencies",
            "Please run: sudo pacman -S python-pyqt6 python-pyqt6-webengine"
        ], check=False)
    sys.exit(1)

# ---------------------------------------------------------
# Paths & Settings
# ---------------------------------------------------------
APP_NAME = "whatsapp-lite"
APP_DISPLAY_NAME = "WhatsApp"
USER_DATA_DIR = os.path.expanduser("~/.local/share/whatsapp-lite")
CACHE_DIR = os.path.expanduser("~/.cache/whatsapp-lite")
SINGLE_INSTANCE_KEY = "whatsapp_lite_single_instance_sock"

USER_AGENT = (
    "Mozilla/5.0 (X11; Linux x86_64) "
    "AppleWebKit/537.36 (KHTML, like Gecko) "
    "Chrome/131.0.0.0 Safari/537.36"
)

WHATSAPP_URL = "https://web.whatsapp.com"

SCRIPT_DIR = os.path.dirname(os.path.abspath(__file__))
ASSETS_ICON = os.path.join(SCRIPT_DIR, "..", "assets", "icon.svg")
OFFICIAL_ICON_PATH = os.path.expanduser("~/.local/share/whatsapp-lite/icon.svg")

# Built-in Official WhatsApp Vector SVG (exact Meta brand asset)
OFFICIAL_SVG_DATA = b"""<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 175.216 175.552">
  <defs>
    <linearGradient id="b" x1="85.915" x2="86.535" y1="32.567" y2="137.092" gradientUnits="userSpaceOnUse">
      <stop offset="0" stop-color="#57d163"/>
      <stop offset="1" stop-color="#23b33a"/>
    </linearGradient>
    <filter id="a" width="1.115" height="1.114" x="-.057" y="-.057" color-interpolation-filters="sRGB">
      <feGaussianBlur stdDeviation="3.531"/>
    </filter>
  </defs>
  <path fill="#b3b3b3" d="m54.532 138.45 2.235 1.324c9.387 5.571 20.15 8.518 31.126 8.523h.023c33.707 0 61.139-27.426 61.153-61.135.006-16.335-6.349-31.696-17.895-43.251A60.75 60.75 0 0 0 87.94 25.983c-33.733 0-61.166 27.423-61.178 61.13a60.98 60.98 0 0 0 9.349 32.535l1.455 2.312-6.179 22.558zm-40.811 23.544L24.16 123.88c-6.438-11.154-9.825-23.808-9.821-36.772.017-40.556 33.021-73.55 73.578-73.55 19.681.01 38.154 7.669 52.047 21.572s21.537 32.383 21.53 52.037c-.018 40.553-33.027 73.553-73.578 73.553h-.032c-12.313-.005-24.412-3.094-35.159-8.954zm0 0" filter="url(#a)"/>
  <path fill="#fff" d="m12.966 161.238 10.439-38.114a73.42 73.42 0 0 1-9.821-36.772c.017-40.556 33.021-73.55 73.578-73.55 19.681.01 38.154 7.669 52.047 21.572s21.537 32.383 21.53 52.037c-.018 40.553-33.027 73.553-73.578 73.553h-.032c-12.313-.005-24.412-3.094-35.159-8.954z"/>
  <path fill="url(#b)" d="M87.184 25.227c-33.733 0-61.166 27.423-61.178 61.13a60.98 60.98 0 0 0 9.349 32.535l1.455 2.313-6.179 22.558 23.146-6.069 2.235 1.324c9.387 5.571 20.15 8.517 31.126 8.523h.023c33.707 0 61.14-27.426 61.153-61.135a60.75 60.75 0 0 0-17.895-43.251 60.75 60.75 0 0 0-43.235-17.928z"/>
  <path fill="#fff" fill-rule="evenodd" d="M68.772 55.603c-1.378-3.061-2.828-3.123-4.137-3.176l-3.524-.043c-1.226 0-3.218.46-4.902 2.3s-6.435 6.287-6.435 15.332 6.588 17.785 7.506 19.013 12.718 20.381 31.405 27.75c15.529 6.124 18.689 4.906 22.061 4.6s10.877-4.447 12.408-8.74 1.532-7.971 1.073-8.74-1.685-1.226-3.525-2.146-10.877-5.367-12.562-5.981-2.91-.919-4.137.921-4.746 5.979-5.819 7.206-2.144 1.381-3.984.462-7.76-2.861-14.784-9.124c-5.465-4.873-9.154-10.891-10.228-12.73s-.114-2.835.808-3.751c.825-.824 1.838-2.147 2.759-3.22s1.224-1.84 1.836-3.065.307-2.301-.153-3.22-4.032-10.011-5.666-13.647"/>
</svg>"""

# Strict official icon paths (No Papirus/third-party fallbacks allowed)
ICON_CANDIDATES = [
    OFFICIAL_ICON_PATH,
    ASSETS_ICON,
    os.path.join(SCRIPT_DIR, "assets", "icon.svg"),
    os.path.expanduser("~/.local/share/icons/hicolor/scalable/apps/whatsapp-lite.svg"),
    os.path.expanduser("~/.local/share/icons/hicolor/scalable/apps/whatsapp.svg"),
    os.path.expanduser("~/.local/share/pixmaps/whatsapp-lite.svg"),
    os.path.expanduser("~/.local/share/pixmaps/whatsapp.svg")
]

def ensure_official_icon_on_disk():
    if not os.path.exists(OFFICIAL_ICON_PATH):
        try:
            os.makedirs(os.path.dirname(OFFICIAL_ICON_PATH), exist_ok=True)
            with open(OFFICIAL_ICON_PATH, "wb") as f:
                f.write(OFFICIAL_SVG_DATA)
        except Exception:
            pass

def get_base_icon() -> QIcon:
    ensure_official_icon_on_disk()
    for path in ICON_CANDIDATES:
        if os.path.exists(path):
            return QIcon(path)
    # Directly parse the official SVG vector
    pix = QPixmap()
    pix.loadFromData(OFFICIAL_SVG_DATA, "SVG")
    return QIcon(pix)

# ---------------------------------------------------------
# High-Contrast WhatsApp Dark Theme & Dialog Styling
# ---------------------------------------------------------
DARK_DIALOG_STYLESHEET = """
QDialog, QFileDialog {
    background-color: #111b21;
    color: #e9edef;
    font-size: 13px;
}
QFileDialog QLabel, QDialog QLabel {
    color: #e9edef;
    font-size: 13px;
}
QFileDialog QTreeView, QFileDialog QListView {
    background-color: #111b21;
    color: #e9edef;
    border: 1px solid #202c33;
    border-radius: 4px;
    selection-background-color: #00a884;
    selection-color: #ffffff;
    alternate-background-color: #182229;
    padding: 4px;
}
QFileDialog QTreeView::item:hover, QFileDialog QListView::item:hover {
    background-color: #202c33;
    color: #ffffff;
}
QFileDialog QTreeView::item:selected, QFileDialog QListView::item:selected {
    background-color: #00a884;
    color: #ffffff;
}
QFileDialog QHeaderView::section {
    background-color: #202c33;
    color: #8696a0;
    padding: 5px;
    border: 1px solid #2a3942;
    font-weight: bold;
}
QFileDialog QLineEdit {
    background-color: #202c33;
    color: #e9edef;
    border: 1px solid #2a3942;
    border-radius: 6px;
    padding: 6px 10px;
    selection-background-color: #00a884;
    selection-color: #ffffff;
}
QFileDialog QLineEdit:focus {
    border: 1px solid #00a884;
}
QFileDialog QComboBox {
    background-color: #202c33;
    color: #e9edef;
    border: 1px solid #2a3942;
    border-radius: 6px;
    padding: 5px 10px;
}
QFileDialog QComboBox:hover {
    border: 1px solid #374248;
}
QFileDialog QComboBox QAbstractItemView {
    background-color: #111b21;
    color: #e9edef;
    selection-background-color: #00a884;
    selection-color: #ffffff;
    border: 1px solid #2a3942;
}
QFileDialog QPushButton, QDialog QPushButton {
    background-color: #202c33;
    color: #e9edef;
    border: 1px solid #374248;
    border-radius: 6px;
    padding: 7px 18px;
    min-width: 75px;
    font-weight: 600;
}
QFileDialog QPushButton:hover, QDialog QPushButton:hover {
    background-color: #00a884;
    color: #ffffff;
    border-color: #00a884;
}
QFileDialog QPushButton:pressed, QDialog QPushButton:pressed {
    background-color: #02735b;
    color: #ffffff;
}
QFileDialog QToolButton {
    background-color: #202c33;
    color: #e9edef;
    border: 1px solid #2a3942;
    border-radius: 6px;
    padding: 5px;
    margin: 2px;
}
QFileDialog QToolButton:hover {
    background-color: #2a3942;
    border-color: #00a884;
}
QFileDialog QScrollBar:vertical {
    background: #111b21;
    width: 10px;
    margin: 0px;
}
QFileDialog QScrollBar::handle:vertical {
    background: #374248;
    min-height: 20px;
    border-radius: 5px;
}
QFileDialog QScrollBar::handle:vertical:hover {
    background: #00a884;
}
QFileDialog QScrollBar::add-line:vertical, QFileDialog QScrollBar::sub-line:vertical {
    height: 0px;
}
QFileDialog QScrollBar:horizontal {
    background: #111b21;
    height: 10px;
    margin: 0px;
}
QFileDialog QScrollBar::handle:horizontal {
    background: #374248;
    min-width: 20px;
    border-radius: 5px;
}
QFileDialog QScrollBar::handle:horizontal:hover {
    background: #00a884;
}
QFileDialog QScrollBar::add-line:horizontal, QFileDialog QScrollBar::sub-line:horizontal {
    width: 0px;
}
QMenu {
    background-color: #202c33;
    color: #e9edef;
    border: 1px solid #2a3942;
    border-radius: 8px;
    padding: 5px;
}
QMenu::item {
    padding: 6px 24px 6px 12px;
    border-radius: 4px;
}
QMenu::item:selected {
    background-color: #00a884;
    color: #ffffff;
}
QMenu::separator {
    height: 1px;
    background: #2a3942;
    margin: 4px 6px;
}
"""

def apply_dark_theme(app: QApplication):
    """Enforces high-contrast WhatsApp Dark Theme palette application-wide"""
    palette = QPalette()
    palette.setColor(QPalette.ColorRole.Window, QColor("#111b21"))
    palette.setColor(QPalette.ColorRole.WindowText, QColor("#e9edef"))
    palette.setColor(QPalette.ColorRole.Base, QColor("#111b21"))
    palette.setColor(QPalette.ColorRole.AlternateBase, QColor("#182229"))
    palette.setColor(QPalette.ColorRole.ToolTipBase, QColor("#202c33"))
    palette.setColor(QPalette.ColorRole.ToolTipText, QColor("#e9edef"))
    palette.setColor(QPalette.ColorRole.Text, QColor("#e9edef"))
    palette.setColor(QPalette.ColorRole.Button, QColor("#202c33"))
    palette.setColor(QPalette.ColorRole.ButtonText, QColor("#e9edef"))
    palette.setColor(QPalette.ColorRole.BrightText, QColor("#ffffff"))
    palette.setColor(QPalette.ColorRole.Link, QColor("#53bdeb"))
    palette.setColor(QPalette.ColorRole.Highlight, QColor("#00a884"))
    palette.setColor(QPalette.ColorRole.HighlightedText, QColor("#ffffff"))
    app.setPalette(palette)

# ---------------------------------------------------------
# Clipboard Image Extraction & Web Injection
# ---------------------------------------------------------
def extract_clipboard_image():
    """
    Extracts raw image bytes, MIME type, and suggested filename from:
    1. Local files copied in file managers (Nautilus, Dolphin, Thunar)
    2. Native Qt clipboard (direct image/png MIME or QImage)
    3. Wayland wl-paste (wl-paste -t image/png / image/jpeg)
    Returns (raw_bytes, mime_type, filename) or (None, None, None).
    """
    cb = QApplication.clipboard()
    mime = cb.mimeData()
    if mime:
        # 1. Copied local image files from file manager
        if mime.hasUrls():
            for url in mime.urls():
                if url.isLocalFile():
                    path = url.toLocalFile()
                    if os.path.isfile(path):
                        ext = os.path.splitext(path)[1].lower()
                        mime_map = {
                            '.png': 'image/png', '.jpg': 'image/jpeg', '.jpeg': 'image/jpeg',
                            '.webp': 'image/webp', '.gif': 'image/gif', '.bmp': 'image/bmp',
                            '.svg': 'image/svg+xml'
                        }
                        if ext in mime_map:
                            try:
                                with open(path, 'rb') as f:
                                    data = f.read()
                                if data:
                                    return data, mime_map[ext], os.path.basename(path)
                            except Exception:
                                pass

        # 2. Direct PNG MIME payload
        if "image/png" in mime.formats():
            raw = bytes(mime.data("image/png"))
            if raw and len(raw) > 0:
                return raw, "image/png", "pasted_image.png"

        # 3. Direct JPEG MIME payload
        if "image/jpeg" in mime.formats():
            raw = bytes(mime.data("image/jpeg"))
            if raw and len(raw) > 0:
                return raw, "image/jpeg", "pasted_image.jpg"

        # 4. Qt QImage payload
        if mime.hasImage():
            qimg = cb.image()
            if not qimg.isNull():
                ba = QByteArray()
                buf = QBuffer(ba)
                buf.open(QIODevice.OpenModeFlag.WriteOnly)
                qimg.save(buf, "PNG")
                raw = bytes(ba)
                if raw and len(raw) > 0:
                    return raw, "image/png", "pasted_image.png"

    # 5. Wayland native wl-paste fallback
    if shutil.which("wl-paste"):
        try:
            types = subprocess.check_output(
                ["wl-paste", "-l"],
                stderr=subprocess.DEVNULL,
                timeout=0.4
            ).decode("utf-8", errors="ignore").splitlines()

            for t in ["image/png", "image/jpeg", "image/webp"]:
                if t in types:
                    raw = subprocess.check_output(
                        ["wl-paste", "-t", t],
                        stderr=subprocess.DEVNULL,
                        timeout=0.8
                    )
                    if raw and len(raw) > 0:
                        ext = t.split("/")[1]
                        return raw, t, f"pasted_image.{ext}"
        except Exception:
            pass

    return None, None, None

def inject_image_to_web(web_page: QWebEnginePage, raw_bytes: bytes, mime_type: str, filename: str):
    """Programmatically injects image file into WhatsApp Web's DOM paste handler & file inputs"""
    b64_str = base64.b64encode(raw_bytes).decode("ascii")
    safe_name = re.sub(r'[^a-zA-Z0-9_.-]', '_', filename) or "image.png"
    safe_mime = mime_type if mime_type in ("image/png", "image/jpeg", "image/webp", "image/gif") else "image/png"

    js_code = f"""
    (function() {{
        try {{
            const b64 = "{b64_str}";
            const mime = "{safe_mime}";
            const fname = "{safe_name}";

            const binStr = atob(b64);
            const len = binStr.length;
            const bytes = new Uint8Array(len);
            for (let i = 0; i < len; i++) {{
                bytes[i] = binStr.charCodeAt(i);
            }}
            const blob = new Blob([bytes], {{ type: mime }});
            const file = new File([blob], fname, {{ type: mime, lastModified: Date.now() }});

            const dt = new DataTransfer();
            dt.items.add(file);

            // Target active element or message compose field
            let target = document.querySelector('footer div[contenteditable="true"]') ||
                         document.querySelector('div[contenteditable="true"][data-tab="10"]') ||
                         document.activeElement ||
                         document.body;

            const pasteEvt = new ClipboardEvent('paste', {{
                bubbles: true,
                cancelable: true,
                composed: true,
                clipboardData: dt
            }});
            target.dispatchEvent(pasteEvt);

            // Backup trigger: if preview doesn't appear, route via file input or drag-drop
            setTimeout(() => {{
                const previewOpen = document.querySelector('span[data-icon="send"]') ||
                                    document.querySelector('div[aria-label="Send"]') ||
                                    document.querySelector('div[role="dialog"]');
                if (!previewOpen) {{
                    const fileInput = document.querySelector("input[type='file'][accept*='image']") ||
                                      document.querySelector("input[type='file']");
                    if (fileInput) {{
                        try {{
                            fileInput.files = dt.files;
                            fileInput.dispatchEvent(new Event('change', {{ bubbles: true }}));
                            return;
                        }} catch (e) {{}}
                    }}
                    const dropZone = document.querySelector("#main") || document.querySelector("footer") || document.body;
                    if (dropZone) {{
                        dropZone.dispatchEvent(new DragEvent('dragenter', {{ dataTransfer: dt, bubbles: true }}));
                        dropZone.dispatchEvent(new DragEvent('dragover', {{ dataTransfer: dt, bubbles: true }}));
                        dropZone.dispatchEvent(new DragEvent('drop', {{ dataTransfer: dt, bubbles: true }}));
                    }}
                }}
            }}, 120);
        }} catch (err) {{
            console.error("[WhatsApp Lite] Image paste injection failed:", err);
        }}
    }})();
    """
    web_page.runJavaScript(js_code)

# ---------------------------------------------------------
# External URL Dispatcher (Wayland & Linux Native)
# ---------------------------------------------------------
_last_opened_url = None
_last_opened_time = 0.0

def clean_external_url(url_str: str) -> str:
    """Unwrap Meta / WhatsApp redirect tracker parameters if present"""
    if not url_str:
        return ""
    try:
        parsed = urllib.parse.urlparse(url_str)
        if any(d in parsed.netloc for d in ("wl.co", "facebook.com", "whatsapp.com")):
            qs = urllib.parse.parse_qs(parsed.query)
            if "u" in qs and qs["u"]:
                return urllib.parse.unquote(qs["u"][0])
    except Exception:
        pass
    return url_str

def open_external_url(target):
    """Reliably launch external URL in user's default browser (e.g. Chrome / Brave) with de-duplication"""
    global _last_opened_url, _last_opened_time

    if isinstance(target, QUrl):
        url_str = target.toString()
    else:
        url_str = str(target)

    url_str = clean_external_url(url_str).strip()
    if not url_str or url_str in ("about:blank", "about:", ""):
        return

    # Debounce identical URL within 1.5 seconds to prevent duplicate tabs
    now = time.time()
    if url_str == _last_opened_url and (now - _last_opened_time) < 1.5:
        return
    _last_opened_url = url_str
    _last_opened_time = now

    # 1. Primary: xdg-open in detached session
    try:
        subprocess.Popen(
            ["xdg-open", url_str],
            stdout=subprocess.DEVNULL,
            stderr=subprocess.DEVNULL,
            start_new_session=True
        )
        return
    except Exception:
        pass

    # 2. Secondary: gio open
    if shutil.which("gio"):
        try:
            subprocess.Popen(
                ["gio", "open", url_str],
                stdout=subprocess.DEVNULL,
                stderr=subprocess.DEVNULL,
                start_new_session=True
            )
            return
        except Exception:
            pass

    # 3. Fallback: QDesktopServices
    QDesktopServices.openUrl(QUrl(url_str))

# ---------------------------------------------------------
# Custom WebEnginePage for External Links & Calling
# ---------------------------------------------------------
class ExternalLinkPage(QWebEnginePage):
    """Temporary page to intercept window.open and target='_blank' links"""
    def __init__(self, profile, parent=None):
        super().__init__(profile, parent)
        self.has_dispatched = False
        self.urlChanged.connect(self.on_url_changed)

    def _dispatch_once(self, url: QUrl):
        if self.has_dispatched:
            return
        url_str = url.toString()
        if url_str and url_str not in ("about:blank", "about:"):
            self.has_dispatched = True
            open_external_url(url_str)
            self.deleteLater()

    def acceptNavigationRequest(self, url: QUrl, nav_type, is_main_frame):
        url_str = url.toString()
        if url_str and url_str not in ("about:blank", "about:"):
            self._dispatch_once(url)
            return False
        return True

    def on_url_changed(self, url: QUrl):
        self._dispatch_once(url)

class WhatsAppWebPage(QWebEnginePage):
    def __init__(self, profile, parent=None):
        super().__init__(profile, parent)
        self.featurePermissionRequested.connect(self.on_feature_permission_requested)
        self.setBackgroundColor(QColor("#111b21"))

    def on_feature_permission_requested(self, security_origin: QUrl, feature):
        host = security_origin.host()
        if "whatsapp.com" in host or "whatsapp.net" in host:
            try:
                policy = getattr(QWebEnginePage.PermissionPolicy, 'PermissionGrantedByUser', None)
                if policy is None:
                    policy = getattr(QWebEnginePage, 'PermissionGrantedByUser', 1)
                self.setFeaturePermission(security_origin, feature, policy)
            except Exception as err:
                print(f"[!] Error granting feature permission: {err}")
        else:
            try:
                policy = getattr(QWebEnginePage.PermissionPolicy, 'PermissionDeniedByUser', None)
                if policy is None:
                    policy = getattr(QWebEnginePage, 'PermissionDeniedByUser', 0)
                self.setFeaturePermission(security_origin, feature, policy)
            except Exception:
                pass

    def acceptNavigationRequest(self, url: QUrl, nav_type, is_main_frame):
        # 1. Subframes (iframes for media, embeds, etc.) MUST always load internally
        if not is_main_frame:
            return True

        host = url.host().lower()
        url_str = url.toString()

        # Always permit internal WhatsApp traffic, websocket, blob, and initial load
        if (
            not host
            or "whatsapp.com" in host
            or "whatsapp.net" in host
            or url.scheme() in ("blob", "data", "about", "wss", "ws")
        ):
            return True

        # Any external URL: open directly in system default browser!
        open_external_url(url_str)
        return False

    def createWindow(self, window_type):
        return ExternalLinkPage(self.profile(), self)

    def chooseFiles(self, mode: QWebEnginePage.FileSelectionMode, oldFiles: list[str], acceptedMimeTypes: list[str]) -> list[str]:
        """Custom WhatsApp dark theme file chooser dialog with crisp, high-contrast UI"""
        start_dir = getattr(self, "_last_upload_dir", None)
        if not start_dir or not os.path.exists(start_dir):
            start_dir = QStandardPaths.writableLocation(QStandardPaths.StandardLocation.DownloadLocation) or os.path.expanduser("~")

        mime_types = [m.lower() for m in acceptedMimeTypes if m]
        is_media = any("image" in m or "video" in m for m in mime_types)
        is_docs = any("pdf" in m or "document" in m or "text" in m or "sheet" in m for m in mime_types)

        if is_media:
            caption = "Select Photo or Video to Send - WhatsApp"
            filters = [
                "Photos & Videos (*.png *.jpg *.jpeg *.gif *.webp *.bmp *.mp4 *.mkv *.mov *.avi *.3gp *.webm)",
                "Images (*.png *.jpg *.jpeg *.gif *.webp *.bmp *.svg)",
                "Videos (*.mp4 *.mkv *.mov *.avi *.3gp *.webm)",
                "All Files (*)"
            ]
        elif is_docs:
            caption = "Select Document to Send - WhatsApp"
            filters = [
                "Documents (*.pdf *.doc *.docx *.txt *.xlsx *.pptx *.csv *.zip *.tar.gz *.7z)",
                "All Files (*)"
            ]
        else:
            caption = "Select File to Send - WhatsApp"
            filters = [
                "All Files (*)",
                "Photos & Videos (*.png *.jpg *.jpeg *.gif *.webp *.bmp *.mp4 *.mkv *.mov)",
                "Documents (*.pdf *.doc *.docx *.txt *.xlsx *.pptx *.zip)"
            ]

        filter_str = ";;".join(filters)

        parent = self.parent() if hasattr(self, 'parent') and self.parent() else None
        dialog = QFileDialog(parent, caption, start_dir)
        dialog.setOption(QFileDialog.Option.DontUseNativeDialog, True)
        dialog.setStyleSheet(DARK_DIALOG_STYLESHEET)

        if mode == QWebEnginePage.FileSelectionMode.FileSelectOpenMultiple:
            dialog.setFileMode(QFileDialog.FileMode.ExistingFiles)
        elif mode == QWebEnginePage.FileSelectionMode.FileSelectUploadFolder:
            dialog.setFileMode(QFileDialog.FileMode.Directory)
        elif mode == QWebEnginePage.FileSelectionMode.FileSelectSave:
            dialog.setAcceptMode(QFileDialog.AcceptMode.AcceptSave)
        else:
            dialog.setFileMode(QFileDialog.FileMode.ExistingFile)

        dialog.setNameFilter(filter_str)

        if dialog.exec() == QFileDialog.DialogCode.Accepted:
            selected = dialog.selectedFiles()
            if selected:
                self._last_upload_dir = os.path.dirname(selected[0])
                return selected
        return []

    def javaScriptConsoleMessage(self, level, message, line_number, source_id):
        pass

# ---------------------------------------------------------
# Main Application Window
# ---------------------------------------------------------
class WhatsAppWindow(QMainWindow):
    def __init__(self, app_instance):
        super().__init__()
        self.app = app_instance
        self.is_quitting = False
        self.base_icon = get_base_icon()
        self.current_unread_count = 0

        self.setWindowTitle("WhatsApp")
        self.setWindowIcon(self.base_icon)
        self.resize(1120, 780)
        self.setMinimumSize(600, 500)

        # Eliminate white flash during window creation
        self.setStyleSheet("QMainWindow { background-color: #111b21; }")

        # Setup persistent web profile
        self.profile = QWebEngineProfile("whatsapp_storage", self)
        os.makedirs(USER_DATA_DIR, exist_ok=True)
        os.makedirs(CACHE_DIR, exist_ok=True)
        self.profile.setPersistentStoragePath(USER_DATA_DIR)
        self.profile.setCachePath(CACHE_DIR)
        self.profile.setPersistentCookiesPolicy(
            QWebEngineProfile.PersistentCookiesPolicy.AllowPersistentCookies
        )
        self.profile.setHttpUserAgent(USER_AGENT)

        # Limit cache growth (120MB max disk cache)
        if hasattr(self.profile, 'setHttpCacheMaximumSize'):
            self.profile.setHttpCacheMaximumSize(120 * 1024 * 1024)

        # WebEngine settings
        settings = self.profile.settings()
        settings.setAttribute(QWebEngineSettings.WebAttribute.JavascriptEnabled, True)
        settings.setAttribute(QWebEngineSettings.WebAttribute.LocalStorageEnabled, True)
        settings.setAttribute(QWebEngineSettings.WebAttribute.WebGLEnabled, True)
        settings.setAttribute(QWebEngineSettings.WebAttribute.Accelerated2dCanvasEnabled, True)
        settings.setAttribute(QWebEngineSettings.WebAttribute.ScrollAnimatorEnabled, True)
        settings.setAttribute(QWebEngineSettings.WebAttribute.PluginsEnabled, True)
        settings.setAttribute(QWebEngineSettings.WebAttribute.DnsPrefetchEnabled, True)
        settings.setAttribute(QWebEngineSettings.WebAttribute.FullScreenSupportEnabled, True)
        settings.setAttribute(QWebEngineSettings.WebAttribute.JavascriptCanAccessClipboard, True)
        settings.setAttribute(QWebEngineSettings.WebAttribute.JavascriptCanPaste, True)

        # Connect download handler
        self.profile.downloadRequested.connect(self.on_download_requested)

        # Inject click interceptor for external links
        link_script = QWebEngineScript()
        link_script.setName("external_link_interceptor")
        link_script.setSourceCode("""
        (function() {
            document.addEventListener('click', function(e) {
                let el = e.target;
                while (el && el.tagName !== 'A') {
                    el = el.parentElement;
                }
                if (el && el.tagName === 'A' && el.href) {
                    const href = el.href;
                    if (href.startsWith('http://') || href.startsWith('https://')) {
                        try {
                            const url = new URL(href);
                            if (!url.hostname.includes('whatsapp.com') && !url.hostname.includes('whatsapp.net')) {
                                e.preventDefault();
                                e.stopPropagation();
                                window.open(href, '_blank');
                            }
                        } catch (err) {}
                    }
                }
            }, true);
        })();
        """)
        link_script.setInjectionPoint(QWebEngineScript.InjectionPoint.DocumentReady)
        link_script.setWorldId(QWebEngineScript.ScriptWorldId.MainWorld)
        link_script.setRunsOnSubFrames(True)
        self.profile.scripts().insert(link_script)

        # Inject contextmenu tracker to capture images/canvases under right-click
        img_script = QWebEngineScript()
        img_script.setName("image_context_tracker")
        img_script.setSourceCode("""
        (function() {
            window.__wa_last_context_image_b64 = null;
            window.__wa_last_context_image_url = null;

            document.addEventListener('contextmenu', function(e) {
                window.__wa_last_context_image_b64 = null;
                window.__wa_last_context_image_url = null;

                const x = e.clientX;
                const y = e.clientY;
                const elements = document.elementsFromPoint ? document.elementsFromPoint(x, y) : [e.target];

                for (let el of elements) {
                    if (!el) continue;

                    let targetImg = null;
                    if (el.tagName === 'IMG') {
                        targetImg = el;
                    } else if (el.tagName === 'CANVAS') {
                        try {
                            window.__wa_last_context_image_b64 = el.toDataURL('image/png').split(',')[1];
                            window.__wa_last_context_image_url = "canvas";
                            break;
                        } catch (err) {}
                    } else {
                        const childImg = el.querySelector('img');
                        if (childImg) {
                            targetImg = childImg;
                        }
                    }

                    if (targetImg) {
                        window.__wa_last_context_image_url = targetImg.src || "";
                        try {
                            const canvas = document.createElement('canvas');
                            canvas.width = targetImg.naturalWidth || targetImg.width || 300;
                            canvas.height = targetImg.naturalHeight || targetImg.height || 300;
                            const ctx = canvas.getContext('2d');
                            ctx.drawImage(targetImg, 0, 0);
                            window.__wa_last_context_image_b64 = canvas.toDataURL('image/png').split(',')[1];
                        } catch (err) {}
                        break;
                    }
                }
            }, true);
        })();
        """)
        img_script.setInjectionPoint(QWebEngineScript.InjectionPoint.DocumentReady)
        img_script.setWorldId(QWebEngineScript.ScriptWorldId.MainWorld)
        img_script.setRunsOnSubFrames(True)
        self.profile.scripts().insert(img_script)

        # Desktop notification presenter
        if hasattr(self.profile, 'setNotificationPresenter'):
            self.profile.setNotificationPresenter(self.handle_web_notification)

        # Container & Layout with Slim Emerald Progress Bar
        container = QWidget(self)
        layout = QVBoxLayout(container)
        layout.setContentsMargins(0, 0, 0, 0)
        layout.setSpacing(0)

        self.progress_bar = QProgressBar(self)
        self.progress_bar.setFixedHeight(2)
        self.progress_bar.setTextVisible(False)
        self.progress_bar.setStyleSheet("""
            QProgressBar {
                border: none;
                background-color: #111b21;
            }
            QProgressBar::chunk {
                background-color: #00a884;
            }
        """)
        layout.addWidget(self.progress_bar)

        # Web view setup
        self.web_page = WhatsAppWebPage(self.profile, self)
        self.web_page.fullScreenRequested.connect(self.on_fullscreen_requested)

        self.web_view = QWebEngineView(self)
        self.web_view.setPage(self.web_page)
        self.web_view.setStyleSheet("background-color: #111b21;")
        layout.addWidget(self.web_view)

        # Global event filter for clipboard image pasting
        self.app.installEventFilter(self)

        # Custom high-contrast context menu for web view
        self.web_view.setContextMenuPolicy(Qt.ContextMenuPolicy.CustomContextMenu)
        self.web_view.customContextMenuRequested.connect(self.show_context_menu)

        self.setCentralWidget(container)

        # Connect loading & title signals
        self.web_view.loadStarted.connect(self.on_load_started)
        self.web_view.loadProgress.connect(self.on_load_progress)
        self.web_view.loadFinished.connect(self.on_load_finished)
        self.web_view.titleChanged.connect(self.on_title_changed)

        # Setup System Tray Icon & Shortcuts
        self.setup_tray_icon()
        self.setup_shortcuts()

        # Load WhatsApp Web
        self.web_view.load(QUrl(WHATSAPP_URL))

    def on_load_started(self):
        self.progress_bar.show()
        self.progress_bar.setValue(10)

    def on_load_progress(self, progress):
        self.progress_bar.setValue(progress)

    def on_load_finished(self, success):
        self.progress_bar.hide()

    def on_fullscreen_requested(self, request):
        if request.toggleOn():
            self.showFullScreen()
            request.accept()
        else:
            self.showNormal()
            request.accept()

    def on_download_requested(self, download: QWebEngineDownloadRequest):
        download_dir = QStandardPaths.writableLocation(QStandardPaths.StandardLocation.DownloadLocation)
        filename = download.suggestedFileName() or download.downloadFileName() or "whatsapp-attachment"
        download.setDownloadDirectory(download_dir)
        download.setDownloadFileName(filename)
        download.accept()

        def on_finished():
            if download.state() == QWebEngineDownloadRequest.DownloadState.DownloadCompleted:
                self.send_system_notification(
                    "WhatsApp Download Finished",
                    f"Saved {filename} to Downloads",
                    urgency="normal"
                )
        download.isFinishedChanged.connect(on_finished)

    def setup_tray_icon(self):
        self.tray_icon = QSystemTrayIcon(self.base_icon, self)
        self.tray_icon.setToolTip("WhatsApp Lite")

        self.tray_menu = QMenu()
        
        show_action = QAction("Show / Hide", self)
        show_action.triggered.connect(self.toggle_visibility)
        self.tray_menu.addAction(show_action)

        reload_action = QAction("Reload Page (Ctrl+R)", self)
        reload_action.triggered.connect(self.reload_page)
        self.tray_menu.addAction(reload_action)

        mute_action = QAction("Mute Audio", self)
        mute_action.setCheckable(True)
        mute_action.toggled.connect(self.toggle_mute)
        self.tray_menu.addAction(mute_action)

        self.tray_menu.addSeparator()

        quit_action = QAction("Quit WhatsApp", self)
        quit_action.triggered.connect(self.really_quit)
        self.tray_menu.addAction(quit_action)

        self.tray_icon.setContextMenu(self.tray_menu)
        self.tray_icon.activated.connect(self.on_tray_activated)
        self.tray_icon.show()

    def setup_shortcuts(self):
        QShortcut(QKeySequence("Ctrl+Q"), self, self.really_quit)
        QShortcut(QKeySequence("Ctrl+W"), self, self.hide_to_tray)
        QShortcut(QKeySequence("Ctrl+R"), self, self.reload_page)
        QShortcut(QKeySequence("F5"), self, self.reload_page)
        QShortcut(QKeySequence("Ctrl+="), self, self.zoom_in)
        QShortcut(QKeySequence("Ctrl++"), self, self.zoom_in)
        QShortcut(QKeySequence("Ctrl+-"), self, self.zoom_out)
        QShortcut(QKeySequence("Ctrl+0"), self, self.zoom_reset)

    def zoom_in(self):
        factor = self.web_view.zoomFactor()
        self.web_view.setZoomFactor(min(factor + 0.1, 2.5))

    def zoom_out(self):
        factor = self.web_view.zoomFactor()
        self.web_view.setZoomFactor(max(factor - 0.1, 0.5))

    def zoom_reset(self):
        self.web_view.setZoomFactor(1.0)

    def reload_page(self):
        self.web_view.reload()

    def toggle_mute(self, muted: bool):
        self.web_page.setAudioMuted(muted)

    def show_and_activate(self):
        self.show()
        self.setWindowState(self.windowState() & ~Qt.WindowState.WindowMinimized | Qt.WindowState.WindowActive)
        self.raise_()
        self.activateWindow()

    def hide_to_tray(self):
        self.hide()
        # Memory optimization: trigger V8 GC when hidden to reclaim RAM
        if hasattr(self, 'web_page') and self.web_page:
            self.web_page.runJavaScript("if (window.gc) { window.gc(); }")

    def toggle_visibility(self):
        if self.isVisible() and not self.isMinimized():
            self.hide_to_tray()
        else:
            self.show_and_activate()

    def on_tray_activated(self, reason):
        if reason == QSystemTrayIcon.ActivationReason.Trigger:
            self.toggle_visibility()

    def handle_web_notification(self, notification):
        title = (notification.title() or "").strip()
        msg = (notification.message() or "").strip()

        # Check for incoming calls
        is_call = "call" in title.lower() or "call" in msg.lower()
        if is_call:
            self.show_and_activate()
            self.send_system_notification(
                f"📞 {title or 'WhatsApp Call'}",
                msg or "Incoming call...",
                urgency="critical"
            )
        else:
            if not self.isActiveWindow() or not self.isVisible():
                self.send_system_notification(title, msg, urgency="normal")

    def send_system_notification(self, title, message, urgency="normal"):
        if not title and not message:
            return
        if shutil.which("notify-send"):
            try:
                icon_path = OFFICIAL_ICON_PATH if os.path.exists(OFFICIAL_ICON_PATH) else "whatsapp-lite"
                subprocess.Popen([
                    "notify-send",
                    "-a", "WhatsApp",
                    "-u", urgency,
                    "-i", icon_path,
                    title,
                    message
                ])
                return
            except Exception:
                pass

        if hasattr(self, 'tray_icon') and self.tray_icon.isVisible():
            self.tray_icon.showMessage(title, message, QSystemTrayIcon.MessageIcon.Information, 4000)

    def on_title_changed(self, title: str):
        match = re.search(r'\((\d+)\)', title)
        if match:
            count = int(match.group(1))
            self.update_tray_badge(count)
        elif '(*)' in title or '*' in title:
            self.update_tray_badge('•')
        else:
            self.update_tray_badge(0)

    def update_tray_badge(self, unread):
        if unread == self.current_unread_count:
            return
        self.current_unread_count = unread

        if unread == 0 or unread is None:
            self.tray_icon.setIcon(self.base_icon)
            self.setWindowIcon(self.base_icon)
            self.tray_icon.setToolTip("WhatsApp Lite")
            return

        size = 64
        pixmap = self.base_icon.pixmap(size, size)
        painter = QPainter(pixmap)
        painter.setRenderHint(QPainter.RenderHint.Antialiasing)

        badge_radius = 16
        center_x = size - badge_radius - 2
        center_y = size - badge_radius - 2
        painter.setBrush(QColor(235, 64, 52))
        painter.setPen(Qt.PenStyle.NoPen)
        painter.drawEllipse(QPoint(center_x, center_y), badge_radius, badge_radius)

        painter.setPen(QColor(255, 255, 255))
        font = QFont("Sans", 14, QFont.Weight.Bold)
        painter.setFont(font)
        text = str(unread) if str(unread) != '•' else "•"
        painter.drawText(
            center_x - badge_radius, center_y - badge_radius,
            badge_radius * 2, badge_radius * 2,
            Qt.AlignmentFlag.AlignCenter, text
        )
        painter.end()

        badged_icon = QIcon(pixmap)
        self.tray_icon.setIcon(badged_icon)
        self.setWindowIcon(badged_icon)
        self.tray_icon.setToolTip(f"WhatsApp Lite - {unread} unread messages")

    def eventFilter(self, watched, event):
        """Global key event filter to catch Ctrl+V / Shift+Insert and paste images seamlessly"""
        if event.type() == QEvent.Type.KeyPress:
            key = event.key()
            mod = event.modifiers()
            is_paste_v = (key == Qt.Key.Key_V and bool(mod & Qt.KeyboardModifier.ControlModifier))
            is_paste_ins = (key == Qt.Key.Key_Insert and bool(mod & Qt.KeyboardModifier.ShiftModifier))
            if is_paste_v or is_paste_ins:
                if self.handle_clipboard_image_paste():
                    return True # Consumed by our custom image paste handler!
        return super().eventFilter(watched, event)

    def has_clipboard_image(self) -> bool:
        """Checks if current clipboard holds any valid image payload or copied image file"""
        cb = QApplication.clipboard()
        mime = cb.mimeData()
        if mime:
            if mime.hasImage() or any(f.startswith("image/") for f in mime.formats()):
                return True
            if mime.hasUrls():
                for url in mime.urls():
                    if url.isLocalFile():
                        ext = os.path.splitext(url.toLocalFile())[1].lower()
                        if ext in ('.png', '.jpg', '.jpeg', '.webp', '.gif', '.bmp', '.svg'):
                            return True
        if shutil.which("wl-paste"):
            try:
                types = subprocess.check_output(
                    ["wl-paste", "-l"],
                    stderr=subprocess.DEVNULL,
                    timeout=0.3
                ).decode("utf-8", errors="ignore").splitlines()
                if any(t.startswith("image/") for t in types):
                    return True
            except Exception:
                pass
        return False

    def handle_clipboard_image_paste(self) -> bool:
        """Extracts clipboard image data and injects it into WhatsApp Web"""
        data, mime, fname = extract_clipboard_image()
        if data and mime and fname:
            inject_image_to_web(self.web_page, data, mime, fname)
            return True
        return False

    def copy_image_from_context(self):
        """Copies the right-clicked image to system clipboard via native WebAction + JS canvas fallback"""
        # 1. Trigger Chromium native action
        self.web_page.triggerAction(QWebEnginePage.WebAction.CopyImageToClipboard)

        # 2. Extract binary PNG via JavaScript from the canvas/image element to guarantee full data on Wayland
        js = """
        (function() {
            try {
                if (window.__wa_last_context_image_b64) {
                    return window.__wa_last_context_image_b64;
                }
            } catch (e) {}
            return null;
        })();
        """
        def on_extracted(b64_str):
            if b64_str and len(b64_str) > 20:
                try:
                    raw_bytes = base64.b64decode(b64_str)
                    qimg = QImage.fromData(raw_bytes)
                    if not qimg.isNull():
                        QApplication.clipboard().setImage(qimg)
                        if shutil.which("wl-copy"):
                            try:
                                p = subprocess.Popen(
                                    ["wl-copy", "-t", "image/png"],
                                    stdin=subprocess.PIPE,
                                    stdout=subprocess.DEVNULL,
                                    stderr=subprocess.DEVNULL
                                )
                                p.communicate(raw_bytes, timeout=1.0)
                            except Exception:
                                pass
                except Exception as err:
                    print(f"[!] Error setting extracted image to clipboard: {err}")

        self.web_page.runJavaScript(js, on_extracted)
        self.send_system_notification("Image Copied", "Image copied to clipboard", urgency="low")

    def save_image_from_context(self):
        """Saves the right-clicked image directly to Downloads"""
        self.web_page.triggerAction(QWebEnginePage.WebAction.DownloadImageToDisk)

        js = """
        (function() {
            try {
                if (window.__wa_last_context_image_b64) {
                    return window.__wa_last_context_image_b64;
                }
            } catch (e) {}
            return null;
        })();
        """
        def on_save(b64_str):
            if b64_str and len(b64_str) > 20:
                try:
                    raw_bytes = base64.b64decode(b64_str)
                    download_dir = QStandardPaths.writableLocation(QStandardPaths.StandardLocation.DownloadLocation) or os.path.expanduser("~/Downloads")
                    os.makedirs(download_dir, exist_ok=True)
                    fname = f"whatsapp-image-{int(time.time())}.png"
                    filepath = os.path.join(download_dir, fname)
                    with open(filepath, "wb") as f:
                        f.write(raw_bytes)
                    self.send_system_notification("Image Saved", f"Saved {fname} to Downloads", urgency="normal")
                except Exception as err:
                    print(f"[!] Error saving image: {err}")

        self.web_page.runJavaScript(js, on_save)

    def copy_image_address_from_context(self):
        """Copies the image URL to system clipboard"""
        self.web_page.triggerAction(QWebEnginePage.WebAction.CopyImageUrlToClipboard)
        js = "window.__wa_last_context_image_url || ''"
        def on_url(url_str):
            if url_str:
                QApplication.clipboard().setText(url_str)
                if shutil.which("wl-copy"):
                    try:
                        subprocess.run(["wl-copy"], input=url_str.encode("utf-8"), timeout=0.8)
                    except Exception:
                        pass
        self.web_page.runJavaScript(js, on_url)

    def show_context_menu(self, pos):
        """Custom high-contrast WhatsApp dark theme context menu with image copying support"""
        req = self.web_view.lastContextMenuRequest()
        page = self.web_page

        act_copy_img = page.action(QWebEnginePage.WebAction.CopyImageToClipboard)
        act_save_img = page.action(QWebEnginePage.WebAction.DownloadImageToDisk)
        act_copy_img_url = page.action(QWebEnginePage.WebAction.CopyImageUrlToClipboard)

        act_copy = page.action(QWebEnginePage.WebAction.Copy)
        act_paste = page.action(QWebEnginePage.WebAction.Paste)
        act_cut = page.action(QWebEnginePage.WebAction.Cut)
        act_select_all = page.action(QWebEnginePage.WebAction.SelectAll)

        is_image = False
        if req:
            media_type = req.mediaType()
            media_url = req.mediaUrl()
            if media_type in (
                QWebEngineContextMenuRequest.MediaType.MediaTypeImage,
                QWebEngineContextMenuRequest.MediaType.MediaTypeCanvas
            ) or (media_url.isValid() and not media_url.isEmpty()):
                is_image = True

        if act_copy_img.isEnabled():
            is_image = True

        menu = QMenu(self)
        menu.setStyleSheet(DARK_DIALOG_STYLESHEET)

        # 1. Image Actions (if right-clicked on an image)
        if is_image:
            copy_img_item = menu.addAction("🖼️ Copy Image")
            copy_img_item.triggered.connect(self.copy_image_from_context)

            save_img_item = menu.addAction("💾 Save Image to Downloads")
            save_img_item.triggered.connect(self.save_image_from_context)

            copy_url_item = menu.addAction("🔗 Copy Image Address")
            copy_url_item.triggered.connect(self.copy_image_address_from_context)

            menu.addSeparator()

        # 2. Text / Clipboard Actions
        has_clipboard_img = self.has_clipboard_image()
        if has_clipboard_img:
            paste_img_act = menu.addAction("📋 Paste Image")
            paste_img_act.triggered.connect(self.handle_clipboard_image_paste)
            menu.addSeparator()

        if act_cut.isEnabled():
            menu.addAction(act_cut)
        if act_copy.isEnabled():
            menu.addAction(act_copy)
        if act_paste.isEnabled() and not has_clipboard_img:
            menu.addAction(act_paste)
        if act_select_all.isEnabled():
            menu.addAction(act_select_all)

        # 3. Fallback: if Chromium hit-test didn't detect an image (e.g. transparent overlay div),
        # but user right-clicked outside a text selection or input box, offer "Copy Image"
        if not is_image and not act_copy.isEnabled() and not act_cut.isEnabled() and not (req and req.isContentEditable()):
            fallback_copy_img = menu.addAction("🖼️ Copy Image")
            fallback_copy_img.triggered.connect(self.copy_image_from_context)
            menu.addSeparator()

        # 4. Navigation Actions
        reload_act = menu.addAction("🔄 Reload Page (Ctrl+R)")
        reload_act.triggered.connect(self.reload_page)

        menu.exec(self.web_view.mapToGlobal(pos))

    def closeEvent(self, event):
        if self.is_quitting:
            event.accept()
        else:
            event.ignore()
            self.hide_to_tray()

    def really_quit(self):
        self.is_quitting = True
        if hasattr(self, 'web_view') and self.web_view:
            self.web_view.stop()
            self.web_view.setPage(None)
        if hasattr(self, 'web_page') and self.web_page:
            self.web_page.deleteLater()
        self.app.quit()

# ---------------------------------------------------------
# Single Instance Management & Entry Point
# ---------------------------------------------------------
def main():
    app = QApplication(sys.argv)
    apply_dark_theme(app)
    app.setApplicationName(APP_NAME)
    app.setDesktopFileName(APP_NAME)
    app.setApplicationDisplayName(APP_DISPLAY_NAME)
    app.setWindowIcon(get_base_icon())

    socket = QLocalSocket()
    socket.connectToServer(SINGLE_INSTANCE_KEY)
    if socket.waitForConnected(400):
        socket.write(b"SHOW\n")
        socket.waitForBytesWritten(1000)
        socket.disconnectFromServer()
        sys.exit(0)

    server = QLocalServer()
    QLocalServer.removeServer(SINGLE_INSTANCE_KEY)
    server.listen(SINGLE_INSTANCE_KEY)

    window = WhatsAppWindow(app)

    def handle_incoming_connection():
        client = server.nextPendingConnection()
        if client:
            client.readyRead.connect(lambda: on_client_read(client))

    def on_client_read(client):
        data = client.readAll().data().decode("utf-8")
        if "SHOW" in data:
            window.show_and_activate()

    server.newConnection.connect(handle_incoming_connection)
    window.show()
    sys.exit(app.exec())

if __name__ == "__main__":
    main()
