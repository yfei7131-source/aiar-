/// Typed data models for ZYD HALO SW-01 companion app.
library;

class ProtocolDependencyModel {
  const ProtocolDependencyModel({
    required this.sourceBranch,
    required this.sourcePath,
    required this.bound,
    required this.status,
    required this.note,
    this.sourceCommit,
    this.protocolVersion,
    this.protocolSha256,
  });

  final String sourceBranch;
  final String sourcePath;
  final String? sourceCommit;
  final String? protocolVersion;
  final String? protocolSha256;
  final bool bound;
  final String status;
  final String note;

  factory ProtocolDependencyModel.fromJson(Map<String, dynamic> json) {
    return ProtocolDependencyModel(
      sourceBranch: (json['source_branch'] as String?) ?? 'agent/fw-01',
      sourcePath:
          (json['source_path'] as String?) ??
          'interfaces/device_protocol/DEVICE_PROTOCOL.json',
      sourceCommit: json['source_commit'] as String?,
      protocolVersion: json['protocol_version'] as String?,
      protocolSha256: json['protocol_sha256'] as String?,
      bound: (json['bound'] as bool?) ?? false,
      status: (json['status'] as String?) ?? 'PENDING_AGENT2_PROTOCOL',
      note: (json['note'] as String?) ?? '',
    );
  }
}

class DeviceStatusModel {
  const DeviceStatusModel({
    required this.connectionState,
    required this.transportKind,
    required this.protocol,
    this.deviceId,
    this.firmwareVersion,
    this.batteryPct,
    this.lastHeartbeatUtc,
    this.lastError,
    this.deviceEventsReceived = 0,
    this.responsesDelivered = 0,
  });

  final String connectionState;
  final String transportKind;
  final String? deviceId;
  final String? firmwareVersion;
  final int? batteryPct;
  final String? lastHeartbeatUtc;
  final String? lastError;
  final ProtocolDependencyModel protocol;
  final int deviceEventsReceived;
  final int responsesDelivered;

  bool get isConnected => connectionState == 'CONNECTED';

  factory DeviceStatusModel.fromJson(Map<String, dynamic> json) {
    return DeviceStatusModel(
      connectionState: (json['connection_state'] as String?) ?? 'DISCONNECTED',
      transportKind: (json['transport_kind'] as String?) ?? 'unbound',
      deviceId: json['device_id'] as String?,
      firmwareVersion: json['firmware_version'] as String?,
      batteryPct: (json['battery_pct'] as num?)?.toInt(),
      lastHeartbeatUtc: json['last_heartbeat_utc'] as String?,
      lastError: json['last_error'] as String?,
      protocol: ProtocolDependencyModel.fromJson(
        (json['protocol'] as Map<String, dynamic>?) ?? const {},
      ),
      deviceEventsReceived: (json['device_events_received'] as num?)?.toInt() ?? 0,
      responsesDelivered: (json['responses_delivered'] as num?)?.toInt() ?? 0,
    );
  }
}

class AiProviderModel {
  const AiProviderModel({
    required this.provider,
    required this.model,
    required this.isLive,
    required this.status,
    required this.credentialsPresent,
    required this.active,
    required this.note,
  });

  final String provider;
  final String model;
  final bool isLive;
  final String status;
  final bool credentialsPresent;
  final bool active;
  final String note;

  factory AiProviderModel.fromJson(Map<String, dynamic> json) {
    return AiProviderModel(
      provider: (json['provider'] as String?) ?? 'unknown',
      model: (json['model'] as String?) ?? 'unknown',
      isLive: (json['is_live'] as bool?) ?? false,
      status: (json['status'] as String?) ?? 'UNKNOWN',
      credentialsPresent: (json['credentials_present'] as bool?) ?? false,
      active: (json['active'] as bool?) ?? false,
      note: (json['note'] as String?) ?? '',
    );
  }
}

class AudioSampleModel {
  const AudioSampleModel({
    required this.sampleId,
    required this.title,
    required this.language,
    required this.expectedTranscript,
    required this.description,
    required this.durationMs,
    required this.sha256,
  });

  final String sampleId;
  final String title;
  final String language;
  final String expectedTranscript;
  final String description;
  final int durationMs;
  final String sha256;

  factory AudioSampleModel.fromJson(Map<String, dynamic> json) {
    final meta = (json['wav_metadata'] as Map<String, dynamic>?) ?? const {};
    return AudioSampleModel(
      sampleId: (json['sample_id'] as String?) ?? '',
      title: (json['title'] as String?) ?? '',
      language: (json['language'] as String?) ?? 'zh-CN',
      expectedTranscript: (json['expected_transcript'] as String?) ?? '',
      description: (json['description'] as String?) ?? '',
      durationMs: (meta['duration_ms'] as num?)?.toInt() ?? 0,
      sha256: (meta['sha256'] as String?) ?? '',
    );
  }
}

class DeletionReceiptModel {
  const DeletionReceiptModel({
    required this.receiptId,
    required this.deletedAtUtc,
    required this.recordsCleared,
    required this.audioBuffersCleared,
  });

  final String receiptId;
  final String deletedAtUtc;
  final int recordsCleared;
  final int audioBuffersCleared;

  factory DeletionReceiptModel.fromJson(Map<String, dynamic> json) {
    return DeletionReceiptModel(
      receiptId: (json['receipt_id'] as String?) ?? '',
      deletedAtUtc: (json['deleted_at_utc'] as String?) ?? '',
      recordsCleared: (json['records_cleared'] as num?)?.toInt() ?? 0,
      audioBuffersCleared: (json['audio_buffers_cleared'] as num?)?.toInt() ?? 0,
    );
  }
}

class PrivacyStatusModel {
  const PrivacyStatusModel({
    required this.diskPersistenceEnabled,
    required this.ephemeralOnlyPolicy,
    required this.activeEphemeralRecords,
    required this.permissions,
    this.lastDeletionReceipt,
  });

  final bool diskPersistenceEnabled;
  final String ephemeralOnlyPolicy;
  final int activeEphemeralRecords;
  final Map<String, bool> permissions;
  final DeletionReceiptModel? lastDeletionReceipt;

  factory PrivacyStatusModel.fromJson(Map<String, dynamic> json) {
    final rawPerms = (json['permissions'] as Map<String, dynamic>?) ?? const {};
    final perms = <String, bool>{
      for (final entry in rawPerms.entries) entry.key: entry.value == true,
    };
    final rawReceipt = json['last_deletion_receipt'] as Map<String, dynamic>?;
    return PrivacyStatusModel(
      diskPersistenceEnabled: (json['disk_persistence_enabled'] as bool?) ?? false,
      ephemeralOnlyPolicy: (json['ephemeral_only_policy'] as String?) ?? '',
      activeEphemeralRecords:
          (json['active_ephemeral_records'] as num?)?.toInt() ?? 0,
      permissions: perms,
      lastDeletionReceipt:
          rawReceipt != null ? DeletionReceiptModel.fromJson(rawReceipt) : null,
    );
  }
}

class ReservedExtensionModel {
  const ReservedExtensionModel({
    required this.capabilityId,
    required this.displayName,
    required this.status,
    required this.plannedMilestone,
    required this.contractSummary,
  });

  final String capabilityId;
  final String displayName;
  final String status;
  final String plannedMilestone;
  final String contractSummary;

  factory ReservedExtensionModel.fromJson(Map<String, dynamic> json) {
    return ReservedExtensionModel(
      capabilityId: (json['capability_id'] as String?) ?? '',
      displayName: (json['display_name'] as String?) ?? '',
      status: (json['status'] as String?) ?? 'RESERVED_NOT_IMPLEMENTED',
      plannedMilestone: (json['planned_milestone'] as String?) ?? '',
      contractSummary: (json['contract_summary'] as String?) ?? '',
    );
  }
}

class InteractionTraceModel {
  const InteractionTraceModel({
    required this.requestId,
    required this.source,
    required this.provider,
    required this.stage,
    required this.status,
    required this.errorCode,
    required this.stagesVisited,
    required this.totalLatencyMs,
    required this.ephemeralAudioWiped,
    this.errorMessage,
    this.transcript,
    this.fullText,
    this.hudText,
    this.speechText,
    this.ttsDurationMs,
    this.ttsSha256,
    this.deviceDeliveryAck,
  });

  final String requestId;
  final String source;
  final String provider;
  final String stage;
  final String status;
  final String errorCode;
  final String? errorMessage;
  final String? transcript;
  final String? fullText;
  final String? hudText;
  final String? speechText;
  final int? ttsDurationMs;
  final String? ttsSha256;
  final Map<String, dynamic>? deviceDeliveryAck;
  final List<String> stagesVisited;
  final int totalLatencyMs;
  final bool ephemeralAudioWiped;

  factory InteractionTraceModel.fromJson(Map<String, dynamic> json) {
    final ai = (json['ai_response'] as Map<String, dynamic>?) ?? const {};
    final tts = (json['tts_result'] as Map<String, dynamic>?) ?? const {};
    final ttsMeta = (tts['wav_metadata'] as Map<String, dynamic>?) ?? const {};
    final rawStages = (json['stages_visited'] as List<dynamic>?) ?? const [];
    return InteractionTraceModel(
      requestId: (json['request_id'] as String?) ?? '',
      source: (json['source'] as String?) ?? '',
      provider: (json['provider'] as String?) ?? '',
      stage: (json['stage'] as String?) ?? 'IDLE',
      status: (json['status'] as String?) ?? 'ERROR',
      errorCode: (json['error_code'] as String?) ?? 'UNKNOWN',
      errorMessage: json['error_message'] as String?,
      transcript: json['transcript'] as String?,
      fullText: ai['full_text'] as String?,
      hudText: ai['hud_text'] as String?,
      speechText: ai['speech_text'] as String?,
      ttsDurationMs: (ttsMeta['duration_ms'] as num?)?.toInt(),
      ttsSha256: ttsMeta['sha256'] as String?,
      deviceDeliveryAck: json['device_delivery_ack'] as Map<String, dynamic>?,
      stagesVisited: rawStages.map((e) => e.toString()).toList(growable: false),
      totalLatencyMs: (json['total_latency_ms'] as num?)?.toInt() ?? 0,
      ephemeralAudioWiped: (json['ephemeral_audio_wiped'] as bool?) ?? true,
    );
  }
}

class SystemSnapshotModel {
  const SystemSnapshotModel({
    required this.appVersion,
    required this.stage,
    required this.device,
    required this.models,
    required this.activeProvider,
    required this.privacy,
    required this.extensions,
    required this.platformVerificationScope,
  });

  final String appVersion;
  final String stage;
  final DeviceStatusModel device;
  final List<AiProviderModel> models;
  final String activeProvider;
  final PrivacyStatusModel privacy;
  final List<ReservedExtensionModel> extensions;
  final Map<String, String> platformVerificationScope;

  factory SystemSnapshotModel.fromJson(Map<String, dynamic> json) {
    final rawModels = (json['models'] as List<dynamic>?) ?? const [];
    final rawExts = (json['extensions'] as List<dynamic>?) ?? const [];
    final rawScope =
        (json['platform_verification_scope'] as Map<String, dynamic>?) ?? const {};
    return SystemSnapshotModel(
      appVersion: (json['app_version'] as String?) ?? '0.1.0-sw01',
      stage: (json['stage'] as String?) ?? 'IDLE',
      device: DeviceStatusModel.fromJson(
        (json['device'] as Map<String, dynamic>?) ?? const {},
      ),
      models: rawModels
          .map((e) => AiProviderModel.fromJson(e as Map<String, dynamic>))
          .toList(growable: false),
      activeProvider: (json['active_provider'] as String?) ?? 'mock_deterministic',
      privacy: PrivacyStatusModel.fromJson(
        (json['privacy'] as Map<String, dynamic>?) ?? const {},
      ),
      extensions: rawExts
          .map((e) => ReservedExtensionModel.fromJson(e as Map<String, dynamic>))
          .toList(growable: false),
      platformVerificationScope: {
        for (final entry in rawScope.entries) entry.key: entry.value.toString(),
      },
    );
  }
}
