/// Symmetric Android/iOS native platform channel contract (SW-02).
///
/// Channel name and method names are verified statically for symmetry across:
/// - Dart: `lib/services/native_platform_channel.dart`
/// - Android: `android/app/src/main/kotlin/com/zydhalo/zyd_halo_app/MainActivity.kt`
/// - iOS: `ios/Runner/AppDelegate.swift`
///
/// Honest capability boundary: native BLE GATT and background execution remain
/// explicitly unimplemented until A0 hardware freezes and real device testing runs.
library;

import 'package:flutter/services.dart';

class NativePlatformBridge {
  static const String channelName = 'com.zydhalo.zyd_halo_app/device_bridge';

  static const String methodGetPlatformCapabilities = 'getPlatformCapabilities';
  static const String methodGetPermissionStatus = 'getPermissionStatus';
  static const String methodBleLinkStatus = 'bleLinkStatus';
  static const String methodAudioCaptureCapabilities = 'audioCaptureCapabilities';

  static const List<String> symmetricMethods = <String>[
    methodGetPlatformCapabilities,
    methodGetPermissionStatus,
    methodBleLinkStatus,
    methodAudioCaptureCapabilities,
  ];

  const NativePlatformBridge({
    this.channel = const MethodChannel(channelName),
  });

  final MethodChannel channel;

  Future<Map<String, dynamic>> getPlatformCapabilities() =>
      _invokeMap(methodGetPlatformCapabilities);

  Future<Map<String, dynamic>> getPermissionStatus() =>
      _invokeMap(methodGetPermissionStatus);

  Future<Map<String, dynamic>> bleLinkStatus() =>
      _invokeMap(methodBleLinkStatus);

  Future<Map<String, dynamic>> audioCaptureCapabilities() =>
      _invokeMap(methodAudioCaptureCapabilities);

  Future<Map<String, dynamic>> _invokeMap(String method) async {
    try {
      final raw = await channel.invokeMethod<dynamic>(method);
      if (raw is Map) {
        return raw.map((k, v) => MapEntry(k.toString(), v));
      }
      return <String, dynamic>{'status': 'UNSUPPORTED_HOST'};
    } on MissingPluginException {
      return <String, dynamic>{
        'status': 'HOST_OR_WEB_NO_NATIVE_CHANNEL',
        'native_ble_implemented': false,
        'background_execution_supported': false,
      };
    }
  }
}
