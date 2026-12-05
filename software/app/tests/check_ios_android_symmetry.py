"""Single incremental iOS static verification & Android/iOS platform channel symmetry checker.

Scope (Windows host without macOS/Xcode):
  1. Verifies `ios/Runner/Info.plist` declares required foreground permission descriptions
     (`NSMicrophoneUsageDescription`, `NSBluetoothAlwaysUsageDescription`) and contains NO
     fabricated `UIBackgroundModes`.
  2. Verifies 100% channel name and method name symmetry across:
     - Dart (`mobile/lib/services/native_platform_channel.dart`)
     - Android (`mobile/android/app/src/main/kotlin/com/zydhalo/zyd_halo_app/MainActivity.kt`)
     - iOS (`mobile/ios/Runner/AppDelegate.swift`)
  3. Explicitly marks native iOS Xcode build & code signing as BLOCKED (no macOS/Xcode).
"""

from __future__ import annotations

import json
import plistlib
import re
import sys
from datetime import datetime, timezone
from pathlib import Path
from typing import Dict, List

APP_ROOT = Path(__file__).resolve().parent.parent
MOBILE_ROOT = APP_ROOT / "mobile"

EXPECTED_CHANNEL = "com.zydhalo.zyd_halo_app/device_bridge"
EXPECTED_METHODS = [
    "getPlatformCapabilities",
    "getPermissionStatus",
    "bleLinkStatus",
    "audioCaptureCapabilities",
]


def run_static_check() -> Dict[str, object]:
    plist_path = MOBILE_ROOT / "ios" / "Runner" / "Info.plist"
    dart_path = MOBILE_ROOT / "lib" / "services" / "native_platform_channel.dart"
    kt_path = (
        MOBILE_ROOT
        / "android"
        / "app"
        / "src"
        / "main"
        / "kotlin"
        / "com"
        / "zydhalo"
        / "zyd_halo_app"
        / "MainActivity.kt"
    )
    swift_path = MOBILE_ROOT / "ios" / "Runner" / "AppDelegate.swift"

    # 1. Info.plist permission & anti-fabrication checks
    plist_data = plistlib.loads(plist_path.read_bytes())
    required_plist_keys = [
        "NSMicrophoneUsageDescription",
        "NSBluetoothAlwaysUsageDescription",
    ]
    missing_plist_keys = [
        k for k in required_plist_keys if not str(plist_data.get(k) or "").strip()
    ]
    has_background_modes = "UIBackgroundModes" in plist_data

    # 2. Platform channel symmetry across Dart, Android Kotlin, and iOS Swift
    dart_text = dart_path.read_text(encoding="utf-8")
    kt_text = kt_path.read_text(encoding="utf-8")
    swift_text = swift_path.read_text(encoding="utf-8")

    channel_checks = {
        "dart_has_channel": EXPECTED_CHANNEL in dart_text,
        "android_has_channel": EXPECTED_CHANNEL in kt_text,
        "ios_has_channel": EXPECTED_CHANNEL in swift_text,
    }

    method_matrix: Dict[str, Dict[str, bool]] = {}
    all_symmetric = all(channel_checks.values())
    for method in EXPECTED_METHODS:
        in_dart = bool(re.search(rf"['\"]{re.escape(method)}['\"]", dart_text))
        in_android = bool(re.search(rf'"{re.escape(method)}"\s*->', kt_text))
        in_ios = bool(re.search(rf'case\s+"{re.escape(method)}"\s*:', swift_text))
        method_matrix[method] = {"dart": in_dart, "android": in_android, "ios": in_ios}
        if not (in_dart and in_android and in_ios):
            all_symmetric = False

    # Confirm honest capability boundaries (no fake native BLE or background execution)
    honest_boundaries = {
        "android_native_ble_false": '"native_ble_implemented" to false' in kt_text,
        "ios_native_ble_false": '"native_ble_implemented": false' in swift_text,
        "android_bg_false": '"background_execution_supported" to false' in kt_text,
        "ios_bg_false": '"background_execution_supported": false' in swift_text,
    }

    static_pass = (
        not missing_plist_keys
        and not has_background_modes
        and all_symmetric
        and all(honest_boundaries.values())
    )

    return {
        "generated_at_utc": datetime.now(timezone.utc).isoformat(),
        "static_check_status": "PASS" if static_pass else "FAIL",
        "native_ios_xcode_build_status": "BLOCKED",
        "native_ios_xcode_build_reason": "No macOS/Xcode signing environment on Windows host; static check does NOT equate to native iOS build pass.",
        "info_plist_check": {
            "path": str(plist_path.relative_to(APP_ROOT).as_posix()),
            "required_keys_present": not missing_plist_keys,
            "missing_keys": missing_plist_keys,
            "fabricated_ui_background_modes_present": has_background_modes,
            "microphone_usage_description": plist_data.get("NSMicrophoneUsageDescription"),
            "bluetooth_usage_description": plist_data.get("NSBluetoothAlwaysUsageDescription"),
        },
        "platform_channel_symmetry": {
            "channel_name": EXPECTED_CHANNEL,
            "channel_checks": channel_checks,
            "methods": method_matrix,
            "all_methods_symmetric": all_symmetric,
            "honest_capability_boundaries": honest_boundaries,
        },
    }


def main() -> int:
    report = run_static_check()
    out_path = APP_ROOT / "evidence" / "ios_static_symmetry_check.json"
    out_path.parent.mkdir(parents=True, exist_ok=True)
    out_path.write_text(json.dumps(report, ensure_ascii=False, indent=2), encoding="utf-8")
    print(json.dumps(report, ensure_ascii=False, indent=2))
    return 0 if report["static_check_status"] == "PASS" else 1


if __name__ == "__main__":
    raise SystemExit(main())
