import Flutter
import UIKit

@main
@objc class AppDelegate: FlutterAppDelegate, FlutterImplicitEngineDelegate {
  private let deviceBridgeChannelName = "com.zydhalo.zyd_halo_app/device_bridge"

  override func application(
    _ application: UIApplication,
    didFinishLaunchingWithOptions launchOptions: [UIApplication.LaunchOptionsKey: Any]?
  ) -> Bool {
    return super.application(application, didFinishLaunchingWithOptions: launchOptions)
  }

  func didInitializeImplicitFlutterEngine(_ engineBridge: FlutterImplicitEngineBridge) {
    GeneratedPluginRegistrant.register(with: engineBridge.pluginRegistry)

    let channel = FlutterMethodChannel(
      name: deviceBridgeChannelName,
      binaryMessenger: engineBridge.applicationRegistrar.messenger()
    )
    channel.setMethodCallHandler { call, result in
      switch call.method {
      case "getPlatformCapabilities":
        result([
          "platform": "ios",
          "native_ble_implemented": false,
          "background_execution_supported": false,
          "hardware_frozen": false,
          "companion_runtime_mode": true,
        ])
      case "getPermissionStatus":
        result([
          "platform": "ios",
          "microphone": "foreground_runtime_gated",
          "bluetooth": "reserved_until_a0_hw_freeze",
        ])
      case "bleLinkStatus":
        result([
          "status": "BLOCKED_A0_HARDWARE_UNFROZEN",
          "native_gatt_ready": false,
        ])
      case "audioCaptureCapabilities":
        result([
          "sample_rate_hz": 16000,
          "channels": 1,
          "pcm_bit_depth": 16,
          "native_mic_bridge_ready": false,
        ])
      default:
        result(FlutterMethodNotImplemented)
      }
    }
  }
}
