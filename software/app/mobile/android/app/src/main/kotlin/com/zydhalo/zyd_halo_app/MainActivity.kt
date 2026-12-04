package com.zydhalo.zyd_halo_app

import io.flutter.embedding.android.FlutterActivity
import io.flutter.embedding.engine.FlutterEngine
import io.flutter.plugin.common.MethodChannel

class MainActivity : FlutterActivity() {
    companion object {
        private const val CHANNEL_NAME = "com.zydhalo.zyd_halo_app/device_bridge"
    }

    override fun configureFlutterEngine(flutterEngine: FlutterEngine) {
        super.configureFlutterEngine(flutterEngine)
        MethodChannel(flutterEngine.dartExecutor.binaryMessenger, CHANNEL_NAME)
            .setMethodCallHandler { call, result ->
                when (call.method) {
                    "getPlatformCapabilities" -> result.success(
                        mapOf(
                            "platform" to "android",
                            "native_ble_implemented" to false,
                            "background_execution_supported" to false,
                            "hardware_frozen" to false,
                            "companion_runtime_mode" to true,
                        )
                    )
                    "getPermissionStatus" -> result.success(
                        mapOf(
                            "platform" to "android",
                            "microphone" to "foreground_runtime_gated",
                            "bluetooth" to "reserved_until_a0_hw_freeze",
                        )
                    )
                    "bleLinkStatus" -> result.success(
                        mapOf(
                            "status" to "BLOCKED_A0_HARDWARE_UNFROZEN",
                            "native_gatt_ready" to false,
                        )
                    )
                    "audioCaptureCapabilities" -> result.success(
                        mapOf(
                            "sample_rate_hz" to 16000,
                            "channels" to 1,
                            "pcm_bit_depth" to 16,
                            "native_mic_bridge_ready" to false,
                        )
                    )
                    else -> result.notImplemented()
                }
            }
    }
}
