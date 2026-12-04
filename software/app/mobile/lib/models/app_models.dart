/// Typed data models for ZYD HALO SW-02 companion app.
library;

class BatteryCellModel {
  const BatteryCellModel({
    required this.slot,
    required this.role,
    required this.observability,
    required this.hwProtFlags,
    required this.hwProtLabels,
    required this.note,
    this.present,
    this.voltageMv,
    this.currentMa,
    this.socPct,
    this.tempC,
    this.chemistryMaxMv,
    this.charging,
    this.measurementState = 'unknown',
    this.hwProtObservable,
    this.chargerState,
    this.faultCodes = const [],
  });

  final String slot;
  final String role;
  final bool? present;
  final String observability; // ABSENT_UNMEASURABLE | UNKNOWN_UNMEASURABLE | SIMULATOR_TELEMETRY | MEASURED_HW
  final int? voltageMv;
  final int? currentMa;
  final int? socPct;
  final double? tempC;
  final int? chemistryMaxMv;
  final bool? charging;
  final int hwProtFlags;
  final List<String> hwProtLabels;
  final String measurementState;
  final bool? hwProtObservable;
  final String? chargerState;
  final List<int> faultCodes;
  final String note;

  bool get isUnmeasurable =>
      observability == 'ABSENT_UNMEASURABLE' ||
      observability == 'UNKNOWN_UNMEASURABLE';

  String get displayLabel {
    switch (slot) {
      case 'right_base':
        return '右基础 (right_base)';
      case 'right_detachable':
        return '右快拆 (right_detachable)';
      case 'left_base':
        return '左基础 (left_base)';
      case 'left_detachable':
        return '左快拆 (left_detachable)';
      default:
        return slot;
    }
  }

  factory BatteryCellModel.fromJson(Map<String, dynamic> json) {
    final rawLabels = (json['hw_prot_labels'] as List<dynamic>?) ?? const [];
    final rawFaultCodes = (json['fault_codes'] as List<dynamic>?) ?? const [];
    return BatteryCellModel(
      slot: (json['slot'] as String?) ?? 'unknown',
      role: (json['role'] as String?) ?? 'unknown',
      present: json['present'] as bool?,
      observability: (json['observability'] as String?) ?? 'UNKNOWN_UNMEASURABLE',
      voltageMv: (json['voltage_mv'] as num?)?.toInt(),
      currentMa: (json['current_ma'] as num?)?.toInt(),
      socPct: (json['soc_pct'] as num?)?.toInt(),
      tempC: (json['temp_c'] as num?)?.toDouble(),
      chemistryMaxMv: (json['chemistry_max_mv'] as num?)?.toInt(),
      charging: json['charging'] as bool?,
      hwProtFlags: (json['hw_prot_flags'] as num?)?.toInt() ?? 0,
      hwProtLabels: rawLabels.map((e) => e.toString()).toList(growable: false),
      measurementState: (json['measurement_state'] as String?) ?? 'unknown',
      hwProtObservable: json['hw_prot_observable'] as bool?,
      chargerState: json['charger_state'] as String?,
      faultCodes: rawFaultCodes.map((e) => (e as num).toInt()).toList(growable: false),
      note: (json['note'] as String?) ?? '',
    );
  }
}

class FourBatterySystemModel {
  const FourBatterySystemModel({
    required this.cells,
    required this.unmeasurableNotes,
    this.hwProtectionPrimary,
    this.packProfile,
    this.telemetryCapability,
    this.unknownChannelMask = 0,
    this.socSource,
    this.aggregateSocPct,
    this.vsysMv,
    this.swCutoffMv,
    this.activeDischargePriority,
    this.hotswapInProgress,
    this.wetCutoffLeft,
    this.wetCutoffRight,
  });

  final bool? hwProtectionPrimary;
  final String? packProfile;
  final String? telemetryCapability;
  final int unknownChannelMask;
  final String? socSource;
  final int? aggregateSocPct;
  final int? vsysMv;
  final int? swCutoffMv;
  final String? activeDischargePriority;
  final bool? hotswapInProgress;
  final bool? wetCutoffLeft;
  final bool? wetCutoffRight;
  final List<BatteryCellModel> cells;
  final List<String> unmeasurableNotes;

  factory FourBatterySystemModel.fromJson(Map<String, dynamic> json) {
    final rawCells = (json['cells'] as List<dynamic>?) ?? const [];
    final rawNotes = (json['unmeasurable_notes'] as List<dynamic>?) ?? const [];
    return FourBatterySystemModel(
      hwProtectionPrimary: json['hw_protection_primary'] as bool?,
      packProfile: json['pack_profile'] as String?,
      telemetryCapability: json['telemetry_capability'] as String?,
      unknownChannelMask: (json['unknown_channel_mask'] as num?)?.toInt() ?? 0,
      socSource: json['soc_source'] as String?,
      aggregateSocPct: (json['aggregate_soc_pct'] as num?)?.toInt(),
      vsysMv: (json['vsys_mv'] as num?)?.toInt(),
      swCutoffMv: (json['sw_cutoff_mv'] as num?)?.toInt(),
      activeDischargePriority: json['active_discharge_priority'] as String?,
      hotswapInProgress: json['hotswap_in_progress'] as bool?,
      wetCutoffLeft: json['wet_cutoff_left'] as bool?,
      wetCutoffRight: json['wet_cutoff_right'] as bool?,
      cells: rawCells
          .map((e) => BatteryCellModel.fromJson(e as Map<String, dynamic>))
          .toList(growable: false),
      unmeasurableNotes: rawNotes.map((e) => e.toString()).toList(growable: false),
    );
  }
}

class DfuCapabilitiesModel {
  const DfuCapabilitiesModel({
    this.dfuProtocolVersion = '1.1.0',
    this.supportedTransports = const [],
    this.usbcPhysicalTransportVerified = false,
    this.activeSlot,
    this.standbySlot,
    this.hashAlgorithm = 'SHA-256',
    this.rollbackSupported = true,
    this.hardwareFrozen = false,
  });

  final String dfuProtocolVersion;
  final List<String> supportedTransports;
  final bool usbcPhysicalTransportVerified;
  final String? activeSlot;
  final String? standbySlot;
  final String hashAlgorithm;
  final bool rollbackSupported;
  final bool hardwareFrozen;

  factory DfuCapabilitiesModel.fromJson(Map<String, dynamic> json) {
    final rawT = (json['supported_transports'] as List<dynamic>?) ?? const [];
    return DfuCapabilitiesModel(
      dfuProtocolVersion: (json['dfu_protocol_version'] as String?) ?? '1.1.0',
      supportedTransports: rawT.map((e) => e.toString()).toList(growable: false),
      usbcPhysicalTransportVerified:
          (json['usbc_physical_transport_verified'] as bool?) ?? false,
      activeSlot: json['active_slot'] as String?,
      standbySlot: json['standby_slot'] as String?,
      hashAlgorithm: (json['hash_algorithm'] as String?) ?? 'SHA-256',
      rollbackSupported: (json['rollback_supported'] as bool?) ?? true,
      hardwareFrozen: (json['hardware_frozen'] as bool?) ?? false,
    );
  }
}

class DfuStatusModel {
  const DfuStatusModel({
    this.dfuState = 'IDLE',
    this.otaSessionId,
    this.usbcPhysicalTransportVerified = false,
    this.activeSlot,
    this.targetSlot,
    this.receivedBytes = 0,
    this.expectedBytes = 0,
    this.rollbackArmed = true,
    this.lastErrorCode = 0,
  });

  final String dfuState;
  final String? otaSessionId;
  final bool usbcPhysicalTransportVerified;
  final String? activeSlot;
  final String? targetSlot;
  final int receivedBytes;
  final int expectedBytes;
  final bool rollbackArmed;
  final int lastErrorCode;

  factory DfuStatusModel.fromJson(Map<String, dynamic> json) {
    return DfuStatusModel(
      dfuState: (json['dfu_state'] as String?) ?? 'IDLE',
      otaSessionId: json['ota_session_id'] as String?,
      usbcPhysicalTransportVerified:
          (json['usbc_physical_transport_verified'] as bool?) ?? false,
      activeSlot: json['active_slot'] as String?,
      targetSlot: json['target_slot'] as String?,
      receivedBytes: (json['received_bytes'] as num?)?.toInt() ?? 0,
      expectedBytes: (json['expected_bytes'] as num?)?.toInt() ?? 0,
      rollbackArmed: (json['rollback_armed'] as bool?) ?? true,
      lastErrorCode: (json['last_error_code'] as num?)?.toInt() ?? 0,
    );
  }
}

class ThermalTelemetryModel {
  const ThermalTelemetryModel({
    required this.governorState,
    required this.observability,
    this.skinLeftC,
    this.skinRightC,
    this.maxCellC,
    this.skinTargetMaxC,
  });

  final String governorState;
  final double? skinLeftC;
  final double? skinRightC;
  final double? maxCellC;
  final double? skinTargetMaxC;
  final String observability;

  factory ThermalTelemetryModel.fromJson(Map<String, dynamic> json) {
    return ThermalTelemetryModel(
      governorState: (json['governor_state'] as String?) ?? 'UNKNOWN',
      skinLeftC: (json['skin_left_c'] as num?)?.toDouble(),
      skinRightC: (json['skin_right_c'] as num?)?.toDouble(),
      maxCellC: (json['max_cell_c'] as num?)?.toDouble(),
      skinTargetMaxC: (json['skin_target_max_c'] as num?)?.toDouble(),
      observability: (json['observability'] as String?) ?? 'UNKNOWN_UNMEASURABLE',
    );
  }
}

class FlowControlMetricsModel {
  const FlowControlMetricsModel({
    this.maxInflightTurns = 1,
    this.currentInflightTurns = 0,
    this.deviceQueueDepth = 0,
    this.deviceQueueCapacity = 8,
    this.bleMaxEnvelopeBytes = 2048,
    this.bleMaxAudioKbps = 16,
    this.audioBackpressure = 'none',
    this.audioCreditsRemaining,
    this.audioRxBufferPct,
    this.backpressureEvents = 0,
    this.reconnectAttempts = 0,
    this.reconnectSuccesses = 0,
    this.staleEpochRecoveries = 0,
    this.consecutiveHeartbeatMisses = 0,
    this.heartbeatMissLimit = 3,
  });

  final int maxInflightTurns;
  final int currentInflightTurns;
  final int deviceQueueDepth;
  final int deviceQueueCapacity;
  final int bleMaxEnvelopeBytes;
  final int bleMaxAudioKbps;
  final String audioBackpressure;
  final int? audioCreditsRemaining;
  final int? audioRxBufferPct;
  final int backpressureEvents;
  final int reconnectAttempts;
  final int reconnectSuccesses;
  final int staleEpochRecoveries;
  final int consecutiveHeartbeatMisses;
  final int heartbeatMissLimit;

  factory FlowControlMetricsModel.fromJson(Map<String, dynamic> json) {
    return FlowControlMetricsModel(
      maxInflightTurns: (json['max_inflight_turns'] as num?)?.toInt() ?? 1,
      currentInflightTurns: (json['current_inflight_turns'] as num?)?.toInt() ?? 0,
      deviceQueueDepth: (json['device_queue_depth'] as num?)?.toInt() ?? 0,
      deviceQueueCapacity: (json['device_queue_capacity'] as num?)?.toInt() ?? 8,
      bleMaxEnvelopeBytes: (json['ble_max_envelope_bytes'] as num?)?.toInt() ?? 2048,
      bleMaxAudioKbps: (json['ble_max_audio_kbps'] as num?)?.toInt() ?? 16,
      audioBackpressure: (json['audio_backpressure'] as String?) ?? 'none',
      audioCreditsRemaining: (json['audio_credits_remaining'] as num?)?.toInt(),
      audioRxBufferPct: (json['audio_rx_buffer_pct'] as num?)?.toInt(),
      backpressureEvents: (json['backpressure_events'] as num?)?.toInt() ?? 0,
      reconnectAttempts: (json['reconnect_attempts'] as num?)?.toInt() ?? 0,
      reconnectSuccesses: (json['reconnect_successes'] as num?)?.toInt() ?? 0,
      staleEpochRecoveries: (json['stale_epoch_recoveries'] as num?)?.toInt() ?? 0,
      consecutiveHeartbeatMisses:
          (json['consecutive_heartbeat_misses'] as num?)?.toInt() ?? 0,
      heartbeatMissLimit: (json['heartbeat_miss_limit'] as num?)?.toInt() ?? 3,
    );
  }
}

class ProtocolDependencyModel {
  const ProtocolDependencyModel({
    required this.sourceBranch,
    required this.sourcePath,
    required this.bound,
    required this.status,
    required this.note,
    this.sourceCommit,
    this.protocolVersion,
    this.negotiatedVersion,
    this.protocolSha256,
  });

  final String sourceBranch;
  final String sourcePath;
  final String? sourceCommit;
  final String? protocolVersion;
  final String? negotiatedVersion;
  final String? protocolSha256;
  final bool bound;
  final String status;
  final String note;

  factory ProtocolDependencyModel.fromJson(Map<String, dynamic> json) {
    return ProtocolDependencyModel(
      sourceBranch: (json['source_branch'] as String?) ?? 'agent/fw-02',
      sourcePath:
          (json['source_path'] as String?) ??
          'interfaces/device_protocol/DEVICE_PROTOCOL.json',
      sourceCommit: json['source_commit'] as String?,
      protocolVersion: json['protocol_version'] as String?,
      negotiatedVersion: json['negotiated_version'] as String?,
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
    this.hardwareStage = 'UNKNOWN',
    this.hardwareFrozen = false,
    this.simulated = true,
    this.fsmState = 'UNKNOWN',
    this.powerMode = 'UNKNOWN',
    this.powerBudgetMw,
    this.privacyHwInterlockVerified,
    this.activeFaults = const [],
    this.activeFaultCodes = const [],
    this.batteryPct,
    this.batterySystem,
    this.thermal,
    this.dfuCapabilities,
    this.dfuStatus,
    this.unmeasurableFields = const [],
    this.flowControl = const FlowControlMetricsModel(),
    this.sessionEpoch = 0,
    this.lastHeartbeatUtc,
    this.lastError,
    this.lastErrorCode,
    this.lastErrorName,
    this.deviceEventsReceived = 0,
    this.responsesDelivered = 0,
  });

  final String connectionState;
  final String transportKind;
  final String? deviceId;
  final String? firmwareVersion;
  final String hardwareStage;
  final bool hardwareFrozen;
  final bool simulated;
  final String fsmState;
  final String powerMode;
  final int? powerBudgetMw;
  final bool? privacyHwInterlockVerified;
  final List<String> activeFaults;
  final List<int> activeFaultCodes;
  final int? batteryPct;
  final FourBatterySystemModel? batterySystem;
  final ThermalTelemetryModel? thermal;
  final DfuCapabilitiesModel? dfuCapabilities;
  final DfuStatusModel? dfuStatus;
  final List<String> unmeasurableFields;
  final FlowControlMetricsModel flowControl;
  final int sessionEpoch;
  final String? lastHeartbeatUtc;
  final String? lastError;
  final int? lastErrorCode;
  final String? lastErrorName;
  final ProtocolDependencyModel protocol;
  final int deviceEventsReceived;
  final int responsesDelivered;

  bool get isConnected => connectionState == 'CONNECTED';

  factory DeviceStatusModel.fromJson(Map<String, dynamic> json) {
    final rawBs = json['battery_system'] as Map<String, dynamic>?;
    final rawTh = json['thermal'] as Map<String, dynamic>?;
    final rawDfuCaps = json['dfu_capabilities'] as Map<String, dynamic>?;
    final rawDfuSt = json['dfu_status'] as Map<String, dynamic>?;
    final rawFc = json['flow_control'] as Map<String, dynamic>?;
    final rawFaults = (json['active_faults'] as List<dynamic>?) ?? const [];
    final rawFaultCodes =
        (json['active_fault_codes'] as List<dynamic>?) ?? const [];
    final rawUnmeas = (json['unmeasurable_fields'] as List<dynamic>?) ?? const [];
    return DeviceStatusModel(
      connectionState: (json['connection_state'] as String?) ?? 'DISCONNECTED',
      transportKind: (json['transport_kind'] as String?) ?? 'unbound',
      deviceId: json['device_id'] as String?,
      firmwareVersion: json['firmware_version'] as String?,
      hardwareStage: (json['hardware_stage'] as String?) ?? 'UNKNOWN',
      hardwareFrozen: (json['hardware_frozen'] as bool?) ?? false,
      simulated: (json['simulated'] as bool?) ?? true,
      fsmState: (json['fsm_state'] as String?) ?? 'UNKNOWN',
      powerMode: (json['power_mode'] as String?) ?? 'UNKNOWN',
      powerBudgetMw: (json['power_budget_mw'] as num?)?.toInt(),
      privacyHwInterlockVerified: json['privacy_hw_interlock_verified'] as bool?,
      activeFaults: rawFaults.map((e) => e.toString()).toList(growable: false),
      activeFaultCodes: rawFaultCodes
          .map((e) => (e as num).toInt())
          .toList(growable: false),
      batteryPct: (json['battery_pct'] as num?)?.toInt(),
      batterySystem: rawBs != null ? FourBatterySystemModel.fromJson(rawBs) : null,
      thermal: rawTh != null ? ThermalTelemetryModel.fromJson(rawTh) : null,
      dfuCapabilities: rawDfuCaps != null
          ? DfuCapabilitiesModel.fromJson(rawDfuCaps)
          : null,
      dfuStatus: rawDfuSt != null ? DfuStatusModel.fromJson(rawDfuSt) : null,
      unmeasurableFields: rawUnmeas.map((e) => e.toString()).toList(growable: false),
      flowControl: rawFc != null
          ? FlowControlMetricsModel.fromJson(rawFc)
          : const FlowControlMetricsModel(),
      sessionEpoch: (json['session_epoch'] as num?)?.toInt() ?? 0,
      lastHeartbeatUtc: json['last_heartbeat_utc'] as String?,
      lastError: json['last_error'] as String?,
      lastErrorCode: (json['last_error_code'] as num?)?.toInt(),
      lastErrorName: json['last_error_name'] as String?,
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
    this.protocolErrorCode,
    this.retryable = false,
    this.errorMessage,
    this.transcript,
    this.fullText,
    this.hudText,
    this.speechText,
    this.ttsDurationMs,
    this.ttsSha256,
    this.playbackUrl,
    this.deviceDeliveryAck,
  });

  final String requestId;
  final String source;
  final String provider;
  final String stage;
  final String status;
  final String errorCode;
  final int? protocolErrorCode;
  final bool retryable;
  final String? errorMessage;
  final String? transcript;
  final String? fullText;
  final String? hudText;
  final String? speechText;
  final int? ttsDurationMs;
  final String? ttsSha256;
  final String? playbackUrl;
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
      protocolErrorCode: (json['protocol_error_code'] as num?)?.toInt(),
      retryable: (json['retryable'] as bool?) ?? false,
      errorMessage: json['error_message'] as String?,
      transcript: json['transcript'] as String?,
      fullText: ai['full_text'] as String?,
      hudText: ai['hud_text'] as String?,
      speechText: ai['speech_text'] as String?,
      ttsDurationMs: (ttsMeta['duration_ms'] as num?)?.toInt(),
      ttsSha256: ttsMeta['sha256'] as String?,
      playbackUrl: tts['playback_url'] as String?,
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
      appVersion: (json['app_version'] as String?) ?? '0.2.0-sw02',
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
