/// HTTP client connecting the Flutter app to the SW-02 companion runtime.
library;

import 'dart:async';
import 'dart:convert';

import 'package:http/http.dart' as http;

import '../models/app_models.dart';

class RuntimeClientException implements Exception {
  const RuntimeClientException(
    this.code,
    this.message, {
    this.protocolCode,
    this.retryable = false,
  });

  final String code;
  final String message;
  final int? protocolCode;
  final bool retryable;

  @override
  String toString() =>
      'RuntimeClientException($code${protocolCode != null ? '/$protocolCode' : ''}): $message';
}

abstract class HaloRuntimeClient {
  String get baseUrl;

  Future<SystemSnapshotModel> fetchSnapshot();
  Future<List<AudioSampleModel>> fetchAudioSamples();
  Future<DeviceStatusModel> connectDevice({String? endpoint});
  Future<DeviceStatusModel> reconnectDevice({String? endpoint});
  Future<Map<String, dynamic>> heartbeatDevice();
  Future<DeviceStatusModel> refreshDeviceTelemetry();
  Future<DfuStatusModel> fetchDfuStatus();
  Future<Map<String, dynamic>> runSimulatedDfuStage({
    String transport = 'wifi_media',
  });
  Future<DeviceStatusModel> disconnectDevice();
  Future<PrivacyStatusModel> updatePermissions(Map<String, bool> permissions);
  Future<DeletionReceiptModel> purgePrivacyData();
  Future<void> selectProvider(String provider);
  Future<InteractionTraceModel> runInteraction({
    required String source,
    String? promptText,
    String? sampleId,
    String language = 'zh-CN',
    String? provider,
    double? timeoutSec,
    String? injectFault,
  });
  Future<Map<String, dynamic>> checkLiveModel({
    required String provider,
    double timeoutSec = 15.0,
  });
  Future<Map<String, dynamic>> invokeReservedExtension(
    String capabilityId,
    Map<String, dynamic> payload,
  );
  void dispose();
}

class HttpHaloRuntimeClient implements HaloRuntimeClient {
  HttpHaloRuntimeClient({
    required String baseUrl,
    http.Client? httpClient,
    Duration requestTimeout = const Duration(seconds: 20),
  }) : _baseUrl = baseUrl.endsWith('/')
           ? baseUrl.substring(0, baseUrl.length - 1)
           : baseUrl,
       _http = httpClient ?? http.Client(),
       _timeout = requestTimeout;

  final String _baseUrl;
  final http.Client _http;
  final Duration _timeout;

  @override
  String get baseUrl => _baseUrl;

  Uri _uri(String path) => Uri.parse('$_baseUrl$path');

  Map<String, dynamic> _decodeJsonObject(http.Response resp) {
    Map<String, dynamic> data;
    try {
      final decoded = jsonDecode(resp.body);
      data = decoded is Map<String, dynamic>
          ? decoded
          : <String, dynamic>{'raw': decoded};
    } catch (_) {
      data = <String, dynamic>{'raw': resp.body};
    }
    if (resp.statusCode >= 400) {
      final detail = data['detail'];
      if (detail is Map<String, dynamic>) {
        throw RuntimeClientException(
          (detail['error_code'] as String?) ?? 'HTTP_${resp.statusCode}',
          (detail['message'] as String?) ?? resp.body,
          protocolCode: (detail['protocol_code'] as num?)?.toInt(),
          retryable: (detail['retryable'] as bool?) ?? false,
        );
      }
      throw RuntimeClientException(
        'HTTP_${resp.statusCode}',
        detail?.toString() ?? resp.body,
      );
    }
    return data;
  }

  Future<Map<String, dynamic>> _send(
    Future<http.Response> Function() fn,
  ) async {
    try {
      final resp = await fn().timeout(_timeout);
      return _decodeJsonObject(resp);
    } on TimeoutException {
      throw const RuntimeClientException(
        'CLIENT_TIMEOUT',
        'Companion runtime request timed out.',
        retryable: true,
      );
    } on RuntimeClientException {
      rethrow;
    } catch (exc) {
      throw RuntimeClientException(
        'NETWORK_ERROR',
        'Unable to reach companion runtime at $_baseUrl: $exc',
        retryable: true,
      );
    }
  }

  @override
  Future<SystemSnapshotModel> fetchSnapshot() async {
    final data = await _send(() => _http.get(_uri('/api/health')));
    return SystemSnapshotModel.fromJson(data);
  }

  @override
  Future<List<AudioSampleModel>> fetchAudioSamples() async {
    final data = await _send(() => _http.get(_uri('/api/audio/samples')));
    final list = (data['samples'] as List<dynamic>?) ?? const [];
    return list
        .map((e) => AudioSampleModel.fromJson(e as Map<String, dynamic>))
        .toList(growable: false);
  }

  @override
  Future<DeviceStatusModel> connectDevice({String? endpoint}) async {
    final data = await _send(
      () => _http.post(
        _uri('/api/device/connect'),
        headers: const {'Content-Type': 'application/json'},
        body: jsonEncode({'endpoint': endpoint}),
      ),
    );
    return DeviceStatusModel.fromJson(data);
  }

  @override
  Future<DeviceStatusModel> reconnectDevice({String? endpoint}) async {
    final data = await _send(
      () => _http.post(
        _uri('/api/device/reconnect'),
        headers: const {'Content-Type': 'application/json'},
        body: jsonEncode({'endpoint': endpoint}),
      ),
    );
    return DeviceStatusModel.fromJson(data);
  }

  @override
  Future<Map<String, dynamic>> heartbeatDevice() async {
    return _send(() => _http.post(_uri('/api/device/heartbeat')));
  }

  @override
  Future<DeviceStatusModel> refreshDeviceTelemetry() async {
    final data = await _send(() => _http.get(_uri('/api/device/telemetry')));
    return DeviceStatusModel.fromJson(data);
  }

  @override
  Future<DfuStatusModel> fetchDfuStatus() async {
    final data = await _send(() => _http.get(_uri('/api/device/dfu/status')));
    return DfuStatusModel.fromJson(data);
  }

  @override
  Future<Map<String, dynamic>> runSimulatedDfuStage({
    String transport = 'wifi_media',
  }) async {
    return _send(
      () => _http.post(
        _uri('/api/device/dfu/stage'),
        headers: const {'Content-Type': 'application/json'},
        body: jsonEncode({
          'target_version': '0.2.1-fw02-sim',
          'transport': transport,
          'image_b64': 'AQIDBA==',
          'confirm_rollback': true,
        }),
      ),
    );
  }

  @override
  Future<DeviceStatusModel> disconnectDevice() async {
    final data = await _send(() => _http.post(_uri('/api/device/disconnect')));
    return DeviceStatusModel.fromJson(data);
  }

  @override
  Future<PrivacyStatusModel> updatePermissions(
    Map<String, bool> permissions,
  ) async {
    final data = await _send(
      () => _http.put(
        _uri('/api/permissions'),
        headers: const {'Content-Type': 'application/json'},
        body: jsonEncode({'permissions': permissions}),
      ),
    );
    return PrivacyStatusModel.fromJson(data);
  }

  @override
  Future<DeletionReceiptModel> purgePrivacyData() async {
    final data = await _send(() => _http.delete(_uri('/api/privacy/purge')));
    return DeletionReceiptModel.fromJson(data);
  }

  @override
  Future<void> selectProvider(String provider) async {
    await _send(
      () => _http.post(
        _uri('/api/models/select'),
        headers: const {'Content-Type': 'application/json'},
        body: jsonEncode({'provider': provider}),
      ),
    );
  }

  @override
  Future<InteractionTraceModel> runInteraction({
    required String source,
    String? promptText,
    String? sampleId,
    String language = 'zh-CN',
    String? provider,
    double? timeoutSec,
    String? injectFault,
  }) async {
    final body = <String, dynamic>{
      'source': source,
      'language': language,
      'include_audio_b64': false,
      if (promptText != null && promptText.trim().isNotEmpty)
        'prompt_text': promptText.trim(),
      if (sampleId != null && sampleId.isNotEmpty) 'sample_id': sampleId,
      if (provider != null && provider.isNotEmpty) 'provider': provider,
      'timeout_sec': ?timeoutSec,
      if (injectFault != null && injectFault.isNotEmpty)
        'inject_fault': injectFault,
    };
    final data = await _send(
      () => _http.post(
        _uri('/api/interaction/run'),
        headers: const {'Content-Type': 'application/json'},
        body: jsonEncode(body),
      ),
    );
    return InteractionTraceModel.fromJson(data);
  }

  @override
  Future<Map<String, dynamic>> checkLiveModel({
    required String provider,
    double timeoutSec = 15.0,
  }) async {
    return _send(
      () => _http.post(
        _uri('/api/models/live-check'),
        headers: const {'Content-Type': 'application/json'},
        body: jsonEncode({'provider': provider, 'timeout_sec': timeoutSec}),
      ),
    );
  }

  @override
  Future<Map<String, dynamic>> invokeReservedExtension(
    String capabilityId,
    Map<String, dynamic> payload,
  ) async {
    return _send(
      () => _http.post(
        _uri('/api/extensions/$capabilityId/invoke'),
        headers: const {'Content-Type': 'application/json'},
        body: jsonEncode({'payload': payload}),
      ),
    );
  }

  @override
  void dispose() {
    _http.close();
  }
}
