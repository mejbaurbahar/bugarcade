"""Comprehensive catalog of Mobile, Tablet, Laptop, and Desktop device profiles.

Shared by scripts/live_test.py, scripts/dashboard.py (/api/devices), and the dashboard UI.
"""

DEVICES = [
    # ---------- MOBILE: APPLE (iOS) ----------
    {"id": "iphone-18-pro-max", "brand": "Apple", "os": "iOS", "name": "iPhone 18 Pro Max", "form": "mobile", "w": 440, "h": 956, "emulate": "iPhone 15 Pro Max"},
    {"id": "iphone-18-pro", "brand": "Apple", "os": "iOS", "name": "iPhone 18 Pro", "form": "mobile", "w": 402, "h": 874, "emulate": "iPhone 15 Pro"},
    {"id": "iphone-duo", "brand": "Apple", "os": "iOS", "name": "iPhone Duo", "form": "mobile", "w": 430, "h": 932, "emulate": "iPhone 15 Pro Max"},
    {"id": "iphone-17-pro-max", "brand": "Apple", "os": "iOS", "name": "iPhone 17 Pro Max", "form": "mobile", "w": 440, "h": 956, "emulate": "iPhone 15 Pro Max"},
    {"id": "iphone-17-pro", "brand": "Apple", "os": "iOS", "name": "iPhone 17 Pro", "form": "mobile", "w": 402, "h": 874, "emulate": "iPhone 15 Pro"},
    {"id": "iphone-air", "brand": "Apple", "os": "iOS", "name": "iPhone Air", "form": "mobile", "w": 393, "h": 852, "emulate": "iPhone 15"},
    {"id": "iphone-17", "brand": "Apple", "os": "iOS", "name": "iPhone 17", "form": "mobile", "w": 393, "h": 852, "emulate": "iPhone 15"},
    {"id": "iphone-16-pro-max", "brand": "Apple", "os": "iOS", "name": "iPhone 16 Pro Max", "form": "mobile", "w": 440, "h": 956, "emulate": "iPhone 15 Pro Max"},
    {"id": "iphone-16-pro", "brand": "Apple", "os": "iOS", "name": "iPhone 16 Pro", "form": "mobile", "w": 402, "h": 874, "emulate": "iPhone 15 Pro"},
    {"id": "iphone-16-plus", "brand": "Apple", "os": "iOS", "name": "iPhone 16 Plus", "form": "mobile", "w": 430, "h": 932, "emulate": "iPhone 14 Plus"},
    {"id": "iphone-16", "brand": "Apple", "os": "iOS", "name": "iPhone 16", "form": "mobile", "w": 393, "h": 852, "emulate": "iPhone 15"},
    {"id": "iphone-15", "brand": "Apple", "name": "iPhone 15", "form": "mobile", "w": 390, "h": 844, "emulate": "iPhone 15"},
    {"id": "iphone-14-plus", "brand": "Apple", "name": "iPhone 14 Plus", "form": "mobile", "w": 428, "h": 926, "emulate": "iPhone 14 Plus"},
    {"id": "iphone-13-mini", "brand": "Apple", "name": "iPhone 13 mini", "form": "mobile", "w": 375, "h": 812, "emulate": "iPhone 13 mini"},
    {"id": "iphone-se", "brand": "Apple", "name": "iPhone SE (3rd gen)", "form": "mobile", "w": 375, "h": 667, "emulate": "iPhone SE"},
    {"id": "compact-320", "brand": "Mobile", "name": "Compact Phone (320px)", "form": "mobile", "w": 320, "h": 568, "emulate": "iPhone SE"},
    {"id": "wearable-280", "brand": "Watch", "name": "Smartwatch WebView (280px)", "form": "mobile", "w": 280, "h": 320, "emulate": "iPhone SE"},

    # ---------- MOBILE: SAMSUNG (Android) ----------
    {"id": "galaxy-s26-ultra", "brand": "Samsung", "os": "Android", "name": "Galaxy S26 Ultra", "form": "mobile", "w": 412, "h": 915, "emulate": "Galaxy S24"},
    {"id": "galaxy-s26-plus", "brand": "Samsung", "os": "Android", "name": "Galaxy S26 Plus", "form": "mobile", "w": 412, "h": 915, "emulate": "Galaxy S24"},
    {"id": "galaxy-s26", "brand": "Samsung", "os": "Android", "name": "Galaxy S26", "form": "mobile", "w": 360, "h": 780, "emulate": "Galaxy S24"},
    {"id": "galaxy-s25-ultra", "brand": "Samsung", "os": "Android", "name": "Galaxy S25 Ultra", "form": "mobile", "w": 412, "h": 915, "emulate": "Galaxy S24"},
    {"id": "galaxy-s25-plus", "brand": "Samsung", "os": "Android", "name": "Galaxy S25 Plus", "form": "mobile", "w": 412, "h": 915, "emulate": "Galaxy S24"},
    {"id": "galaxy-s25", "brand": "Samsung", "os": "Android", "name": "Galaxy S25", "form": "mobile", "w": 360, "h": 780, "emulate": "Galaxy S24"},
    {"id": "galaxy-s24-ultra", "brand": "Samsung", "os": "Android", "name": "Galaxy S24 Ultra", "form": "mobile", "w": 412, "h": 915, "emulate": "Galaxy S24"},
    {"id": "galaxy-s24", "brand": "Samsung", "os": "Android", "name": "Galaxy S24", "form": "mobile", "w": 360, "h": 780, "emulate": "Galaxy S24"},
    {"id": "galaxy-s23-ultra", "brand": "Samsung", "os": "Android", "name": "Galaxy S23 Ultra", "form": "mobile", "w": 412, "h": 915, "emulate": "Galaxy S24"},
    {"id": "galaxy-s22-ultra", "brand": "Samsung", "os": "Android", "name": "Galaxy S22 Ultra 5G", "form": "mobile", "w": 412, "h": 915, "emulate": "Galaxy S24"},
    {"id": "galaxy-a56", "brand": "Samsung", "os": "Android", "name": "Galaxy A56", "form": "mobile", "w": 412, "h": 915, "emulate": "Galaxy S9+"},
    {"id": "galaxy-a54", "brand": "Samsung", "os": "Android", "name": "Galaxy A54 5G", "form": "mobile", "w": 412, "h": 915, "emulate": "Galaxy S9+"},
    {"id": "galaxy-a53", "brand": "Samsung", "os": "Android", "name": "Galaxy A53 5G", "form": "mobile", "w": 412, "h": 915, "emulate": "Galaxy S9+"},
    {"id": "galaxy-a16", "brand": "Samsung", "os": "Android", "name": "Galaxy A16", "form": "mobile", "w": 412, "h": 915, "emulate": "Galaxy S9+"},
    {"id": "galaxy-a32", "brand": "Samsung", "os": "Android", "name": "Galaxy A32", "form": "mobile", "w": 412, "h": 915, "emulate": "Galaxy S9+"},
    {"id": "galaxy-z-fold5-cover", "brand": "Samsung", "name": "Galaxy Z Fold 5 (Cover)", "form": "mobile", "w": 344, "h": 882, "emulate": "Galaxy S24"},
    {"id": "galaxy-z-fold5-inner", "brand": "Samsung", "name": "Galaxy Z Fold 5 (Unfolded)", "form": "tablet", "w": 674, "h": 841, "emulate": "Galaxy Tab S4"},
    {"id": "pixel-fold-inner", "brand": "Google", "name": "Pixel Fold (Unfolded)", "form": "tablet", "w": 840, "h": 700, "emulate": "Galaxy Tab S4 landscape"},

    # ---------- MOBILE: GOOGLE PIXEL ----------
    {"id": "pixel-9-pro", "brand": "Google", "name": "Pixel 9 Pro", "form": "mobile", "w": 412, "h": 915, "emulate": "Pixel 7"},
    {"id": "pixel-8", "brand": "Google", "name": "Pixel 8", "form": "mobile", "w": 412, "h": 915, "emulate": "Pixel 7"},
    {"id": "pixel-7", "brand": "Google", "name": "Pixel 7", "form": "mobile", "w": 412, "h": 915, "emulate": "Pixel 7"},
    {"id": "pixel-6a", "brand": "Google", "name": "Pixel 6a", "form": "mobile", "w": 412, "h": 915, "emulate": "Pixel 5"},

    # ---------- MOBILE: ONEPLUS / XIAOMI / NOTHING / REALME / MOTOROLA / SONY / OPPO / VIVO / HUAWEI ----------
    {"id": "oneplus-13", "brand": "OnePlus", "name": "OnePlus 13", "form": "mobile", "w": 412, "h": 919, "emulate": "Pixel 7"},
    {"id": "oneplus-12", "brand": "OnePlus", "name": "OnePlus 12", "form": "mobile", "w": 412, "h": 919, "emulate": "Pixel 7"},
    {"id": "xiaomi-14", "brand": "Xiaomi", "name": "Xiaomi 14", "form": "mobile", "w": 412, "h": 915, "emulate": "Pixel 7"},
    {"id": "nothing-phone-2", "brand": "Nothing", "name": "Nothing Phone (2)", "form": "mobile", "w": 412, "h": 915, "emulate": "Pixel 7"},
    {"id": "realme-gt-6", "brand": "Realme", "name": "Realme GT 6", "form": "mobile", "w": 412, "h": 915, "emulate": "Pixel 7"},
    {"id": "motorola-edge-50", "brand": "Motorola", "name": "Motorola Edge 50", "form": "mobile", "w": 412, "h": 915, "emulate": "Pixel 7"},
    {"id": "sony-xperia-1-vi", "brand": "Sony", "name": "Sony Xperia 1 VI", "form": "mobile", "w": 384, "h": 854, "emulate": "Pixel 7"},
    {"id": "oppo-find-x7", "brand": "Oppo", "name": "Oppo Find X7", "form": "mobile", "w": 412, "h": 915, "emulate": "Pixel 7"},
    {"id": "vivo-x100", "brand": "Vivo", "name": "Vivo X100", "form": "mobile", "w": 412, "h": 915, "emulate": "Pixel 7"},
    {"id": "huawei-p60-pro", "brand": "Huawei", "os": "Android", "name": "Huawei P60 Pro", "form": "mobile", "w": 400, "h": 872, "emulate": "Pixel 7"},
    {"id": "infinix-note-40", "brand": "Infinix", "os": "Android", "name": "Infinix Note 40", "form": "mobile", "w": 412, "h": 915, "emulate": "Pixel 7"},

    # ---------- TABLET ----------
    {"id": "ipad-pro-13", "brand": "Apple", "name": "iPad Pro 13\" (M4)", "form": "tablet", "w": 1032, "h": 1376, "emulate": "iPad Pro 11"},
    {"id": "ipad-pro-11", "brand": "Apple", "name": "iPad Pro 11\"", "form": "tablet", "w": 834, "h": 1194, "emulate": "iPad Pro 11"},
    {"id": "ipad-air-11", "brand": "Apple", "name": "iPad Air 11\"", "form": "tablet", "w": 820, "h": 1180, "emulate": "iPad (gen 7)"},
    {"id": "ipad-mini", "brand": "Apple", "name": "iPad mini", "form": "tablet", "w": 744, "h": 1133, "emulate": "iPad Mini"},
    {"id": "galaxy-tab-s12-plus", "brand": "Samsung", "os": "Android", "name": "Galaxy Tab S12+", "form": "tablet", "w": 800, "h": 1280, "emulate": "Galaxy Tab S4"},
    {"id": "galaxy-tab-s11", "brand": "Samsung", "os": "Android", "name": "Galaxy Tab S11", "form": "tablet", "w": 800, "h": 1280, "emulate": "Galaxy Tab S4"},
    {"id": "galaxy-tab-s9", "brand": "Samsung", "name": "Galaxy Tab S9", "form": "tablet", "w": 800, "h": 1280, "emulate": "Galaxy Tab S4"},
    {"id": "surface-pro-9", "brand": "Microsoft", "name": "Surface Pro 9", "form": "tablet", "w": 912, "h": 1368, "emulate": "iPad Pro 11"},
    {"id": "pixel-tablet", "brand": "Google", "name": "Pixel Tablet (Landscape)", "form": "tablet", "w": 1280, "h": 800, "emulate": "Galaxy Tab S4 landscape"},

    # ---------- LAPTOP ----------
    {"id": "macbook-pro-16", "brand": "Apple", "name": "MacBook Pro 16\"", "form": "laptop", "w": 1728, "h": 1117, "emulate": "Desktop Safari"},
    {"id": "macbook-pro-14", "brand": "Apple", "name": "MacBook Pro 14\"", "form": "laptop", "w": 1512, "h": 982, "emulate": "Desktop Safari"},
    {"id": "macbook-air-13", "brand": "Apple", "name": "MacBook Air 13\"", "form": "laptop", "w": 1440, "h": 900, "emulate": "Desktop Chrome"},
    {"id": "thinkpad-14", "brand": "Lenovo", "name": "ThinkPad X1 14\"", "form": "laptop", "w": 1366, "h": 768, "emulate": "Desktop Chrome"},
    {"id": "dell-xps-15", "brand": "Dell", "name": "XPS 15 (15.6\")", "form": "laptop", "w": 1536, "h": 864, "emulate": "Desktop Edge"},
    {"id": "surface-laptop", "brand": "Microsoft", "name": "Surface Laptop 13.5\"", "form": "laptop", "w": 1504, "h": 1003, "emulate": "Desktop Edge"},
    {"id": "laptop-1280", "brand": "Generic", "name": "Laptop 13\" Standard", "form": "laptop", "w": 1280, "h": 800, "emulate": "Desktop Chrome"},
    {"id": "chromebook-1366", "brand": "Google", "os": "ChromeOS", "name": "ChromeOS Small Screen (14\")", "form": "laptop", "w": 1366, "h": 768, "emulate": "Desktop Chrome"},
    {"id": "chromeos-medium", "brand": "Google", "os": "ChromeOS", "name": "ChromeOS Medium Screen (15\")", "form": "laptop", "w": 3840, "h": 2160, "emulate": "Desktop Chrome"},
    {"id": "chromeos-large", "brand": "Google", "os": "ChromeOS", "name": "ChromeOS Large Screen (17\")", "form": "laptop", "w": 1920, "h": 1080, "emulate": "Desktop Chrome"},
    {"id": "macbook-retina-1600", "brand": "Apple", "os": "macOS", "name": "MacBook Retina (2560×1600)", "form": "laptop", "w": 2560, "h": 1600, "emulate": "Desktop Safari"},

    # ---------- DESKTOP & MONITORS (LambdaTest Full Resolution Matrix) ----------
    {"id": "desktop-1024x768", "brand": "Monitor", "name": "Desktop 1024×768 (XGA)", "form": "desktop", "w": 1024, "h": 768, "emulate": "Desktop Chrome"},
    {"id": "desktop-hd", "brand": "Monitor", "name": "Desktop 1280×720 (HD)", "form": "desktop", "w": 1280, "h": 720, "emulate": "Desktop Chrome"},
    {"id": "desktop-1280x960", "brand": "Monitor", "name": "Desktop 1280×960", "form": "desktop", "w": 1280, "h": 960, "emulate": "Desktop Chrome"},
    {"id": "desktop-1280x1024", "brand": "Monitor", "name": "Desktop 1280×1024 (SXGA)", "form": "desktop", "w": 1280, "h": 1024, "emulate": "Desktop Chrome"},
    {"id": "desktop-1600x1200", "brand": "Monitor", "name": "Desktop 1600×1200 (UXGA)", "form": "desktop", "w": 1600, "h": 1200, "emulate": "Desktop Chrome"},
    {"id": "desktop-1680x1050", "brand": "Monitor", "name": "Desktop 1680×1050 (WSXGA+)", "form": "desktop", "w": 1680, "h": 1050, "emulate": "Desktop Chrome"},
    {"id": "desktop-fhd", "brand": "Monitor", "name": "Desktop 1080p FHD (24\")", "form": "desktop", "w": 1920, "h": 1080, "emulate": "Desktop Chrome"},
    {"id": "desktop-1920x1200", "brand": "Monitor", "name": "Desktop 1920×1200 (WUXGA)", "form": "desktop", "w": 1920, "h": 1200, "emulate": "Desktop Chrome"},
    {"id": "desktop-2048x1536", "brand": "Monitor", "name": "Desktop 2048×1536 (QXGA)", "form": "desktop", "w": 2048, "h": 1536, "emulate": "Desktop Chrome"},
    {"id": "desktop-qhd", "brand": "Monitor", "name": "Desktop 1440p QHD (27\")", "form": "desktop", "w": 2560, "h": 1440, "emulate": "Desktop Chrome"},
    {"id": "imac-24", "brand": "Apple", "name": "iMac 24\" (4.5K)", "form": "desktop", "w": 2240, "h": 1260, "emulate": "Desktop Safari"},
    {"id": "desktop-3840x1600", "brand": "LG", "name": "Ultrawide 38\" (3840×1600)", "form": "desktop", "w": 3840, "h": 1600, "emulate": "Desktop Chrome"},
    {"id": "desktop-4k", "brand": "Monitor", "name": "Desktop 4K UHD (32\")", "form": "desktop", "w": 3840, "h": 2160, "emulate": "Desktop Chrome"},
    {"id": "ultrawide-34", "brand": "LG", "name": "Ultrawide 34\" (21:9)", "form": "desktop", "w": 3440, "h": 1440, "emulate": "Desktop Chrome"},
    {"id": "super-ultrawide-49", "brand": "Samsung", "name": "Super Ultrawide 49\" (32:9)", "form": "desktop", "w": 5120, "h": 1440, "emulate": "Desktop Chrome"},
    {"id": "kiosk-portrait", "brand": "Display", "name": "Kiosk / Vertical Monitor (1080×1920)", "form": "tablet", "w": 1080, "h": 1920, "emulate": "Desktop Chrome"},
    {"id": "smart-tv-1080p", "brand": "TV", "name": "Smart TV 1080p (16:9)", "form": "desktop", "w": 1920, "h": 1080, "emulate": "Desktop Chrome"},
]

BY_ID = {d["id"]: d for d in DEVICES}

OS_MATRIX = {
    "Windows": ["Windows 11", "Windows 10", "Windows 8.1", "Windows 8", "Windows 7"],
    "macOS": [
        "macOS Golden Gate", "macOS Tahoe", "macOS Sequoia", "macOS Sonoma",
        "macOS Ventura", "macOS Monterey", "macOS Big Sur", "macOS Catalina",
        "macOS Mojave", "macOS Sierra", "OS X El Capitan", "OS X Yosemite", "OS X Mavericks",
    ],
    "Android": ["Android 17.0", "Android 16.0", "Android 15.0", "Android 14.0"],
    "iOS": ["iOS 27.1", "iOS 27.0", "iOS 26.2", "iOS 26.0", "iOS 18.0"],
    "ChromeOS": ["ChromeOS Latest"],
}
