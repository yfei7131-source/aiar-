import 'package:flutter_test/flutter_test.dart';
import 'package:zyd_halo_app/models/app_models.dart';
import 'package:zyd_halo_app/services/native_platform_channel.dart';
import 'package:zyd_halo_app/services/protocol_binding.dart';
import 'package:zyd_halo_app/services/runtime_client.dart';
import 'package:zyd_halo_app/state/app_controller.dart';

class FakeHaloRuntimeClient implements HaloRuntimeClient {
  bool connected = false;
  bool protocolBound = true;
  int sessionEpoch = 1;
  final Map<String, bool> permissions = {
    'device_link': true,
    'microphone': true,
    'audio_upload': false,
    'cloud_ai': false,
    'camera_reserved': false,
    'location_reserved': false,
  };
  int recordsCount = 0;
  String activeProvider = 'mock_deterministic';
  String? nextInteractionStatus;

  @override
  String get baseUrl => 'http://127.0.0.1:8780';

  @override
  Future<SystemSnapshotModel> fetchSnapshot() async {
    return SystemSnapshotModel(
      appVersion: '0.2.1-sw02-ic01',
      stage: 'IDLE',
      device: DeviceStatusModel(
        connectionState: connected ? 'CONNECTED' : 'DISCONNECTED',
        transportKind: 'fw02_v110_ble_ndjson',
        deviceId: connected ? 'zyd-halo-a0-sim-001' : null,
        firmwareVersion: connected ? '0.2.0-a0-fw02-sim' : null,
        hardwareStage: 'A0_UNFROZEN_CANDIDATE',
        hardwareFrozen: false,
        simulated: true,
        fsmState: connected ? 'STANDBY' : 'UNKNOWN',
        powerMode: connected ? 'M0_A0_IDLE' : 'UNKNOWN',
        privacyHwInterlockVerified: false,
        activeFaultCodes: connected ? const [2012] : const [],
        sessionEpoch: sessionEpoch,
        batteryPct: connected ? 80 : null,
        batterySystem: connected
            ? const FourBatterySystemModel(
                hwProtectionPrimary: true,
                packProfile: 'PACK-142',
                telemetryCapability: 'degraded_partial',
                unknownChannelMask: 0x08,
                socSource: 'estimated',
                aggregateSocPct: 80,
                vsysMv: 3920,
                swCutoffMv: 3200,
                activeDischargePriority: 'BASE_ONLY_DERATED',
                hotswapInProgress: true,
                wetCutoffLeft: false,
                wetCutoffRight: false,
                cells: [
                  BatteryCellModel(
                    slot: 'right_base',
                    role: 'base',
                    present: true,
                    observability: 'SIMULATOR_TELEMETRY',
                    voltageMv: 3920,
                    currentMa: -15,
                    socPct: 80,
                    tempC: 32.0,
                    hwProtFlags: 0,
                    hwProtLabels: [],
                    measurementState: 'measured',
                    hwProtObservable: true,
                    chargerState: 'not_charging',
                    note: '仿真器遥测值',
                  ),
                  BatteryCellModel(
                    slot: 'right_detachable',
                    role: 'detachable',
                    present: false,
                    observability: 'ABSENT_UNMEASURABLE',
                    hwProtFlags: 0,
                    hwProtLabels: [],
                    measurementState: 'unavailable',
                    hwProtObservable: false,
                    chargerState: 'unknown',
                    note: '电池未装入 / 不可测',
                  ),
                  BatteryCellModel(
                    slot: 'left_base',
                    role: 'base',
                    present: true,
                    observability: 'SIMULATOR_TELEMETRY',
                    voltageMv: 3910,
                    currentMa: -15,
                    socPct: 79,
                    tempC: 31.8,
                    hwProtFlags: 0,
                    hwProtLabels: [],
                    measurementState: 'measured',
                    hwProtObservable: true,
                    chargerState: 'not_charging',
                    note: '仿真器遥测值',
                  ),
                  BatteryCellModel(
                    slot: 'left_detachable',
                    role: 'detachable',
                    present: null,
                    observability: 'UNKNOWN_UNMEASURABLE',
                    hwProtFlags: 0,
                    hwProtLabels: [],
                    measurementState: 'unavailable',
                    hwProtObservable: false,
                    chargerState: 'unknown',
                    faultCodes: [2012],
                    note: '未知/不可测',
                  ),
                ],
                unmeasurableNotes: ['HW-DEP-03 pending SNAP-1 HARDWARE_INTERFACE'],
              )
            : null,
        thermal: connected
            ? const ThermalTelemetryModel(
                governorState: 'NORMAL',
                observability: 'SIMULATOR_TELEMETRY',
                skinLeftC: 35.5,
                skinRightC: 35.8,
                maxCellC: 32.5,
                skinTargetMaxC: 41.0,
              )
            : null,
        dfuCapabilities: connected
            ? const DfuCapabilitiesModel(
                dfuProtocolVersion: '1.1.0',
                supportedTransports: ['wifi_media', 'usbc_maintenance'],
                usbcPhysicalTransportVerified: false,
                activeSlot: 'ota_0',
                standbySlot: 'ota_1',
                hashAlgorithm: 'SHA-256',
                rollbackSupported: true,
                hardwareFrozen: false,
              )
            : null,
        dfuStatus: connected
            ? const DfuStatusModel(
                dfuState: 'IDLE',
                activeSlot: 'ota_0',
                rollbackArmed: true,
                usbcPhysicalTransportVerified: false,
              )
            : null,
        unmeasurableFields: const ['hardware_frozen=false (simulator)'],
        flowControl: FlowControlMetricsModel(
          deviceQueueDepth: recordsCount,
          audioBackpressure: 'none',
          audioCreditsRemaining: 15,
          reconnectAttempts: sessionEpoch > 1 ? 1 : 0,
          reconnectSuccesses: sessionEpoch > 1 ? 1 : 0,
        ),
        protocol: ProtocolDependencyModel(
          sourceBranch: 'agent/fw-02',
          sourcePath: 'interfaces/device_protocol/DEVICE_PROTOCOL.json',
          sourceCommit: protocolBound
              ? '9220772352e0f7f7c3b9caadd58e714fa74ac4a1'
              : null,
          protocolVersion: protocolBound ? '1.1.0' : null,
          negotiatedVersion: protocolBound ? '1.1.0' : null,
          bound: protocolBound,
          status: protocolBound ? 'BOUND' : 'PENDING_AGENT2_PROTOCOL',
          note: protocolBound ? 'Bound to 02_FW v1.1.0 protocol' : 'Pending',
        ),
        deviceEventsReceived: recordsCount,
        responsesDelivered: recordsCount,
      ),
      models: [
        AiProviderModel(
          provider: 'mock_deterministic',
          model: 'halo-mock-v1',
          isLive: false,
          status: 'READY',
          credentialsPresent: true,
          active: activeProvider == 'mock_deterministic',
          note: 'Deterministic mock',
        ),
        AiProviderModel(
          provider: 'gemini',
          model: 'gemini-2.5-flash',
          isLive: true,
          status: 'BLOCKED',
          credentialsPresent: false,
          active: activeProvider == 'gemini',
          note: 'BLOCKED missing key',
        ),
      ],
      activeProvider: activeProvider,
      privacy: PrivacyStatusModel(
        diskPersistenceEnabled: false,
        ephemeralOnlyPolicy: 'No disk persistence by default.',
        activeEphemeralRecords: recordsCount,
        permissions: Map<String, bool>.from(permissions),
      ),
      extensions: const [
        ReservedExtensionModel(
          capabilityId: 'vision',
          displayName: '视觉识别 (Vision Recognition)',
          status: 'RESERVED_NOT_IMPLEMENTED',
          plannedMilestone: 'SW-02',
          contractSummary: 'Reserved vision contract',
        ),
        ReservedExtensionModel(
          capabilityId: 'translation',
          displayName: '翻译 (Translation)',
          status: 'RESERVED_NOT_IMPLEMENTED',
          plannedMilestone: 'SW-02',
          contractSummary: 'Reserved translation contract',
        ),
        ReservedExtensionModel(
          capabilityId: 'meeting_minutes',
          displayName: '会议纪要 (Meeting Minutes)',
          status: 'RESERVED_NOT_IMPLEMENTED',
          plannedMilestone: 'SW-03',
          contractSummary: 'Reserved meeting minutes contract',
        ),
        ReservedExtensionModel(
          capabilityId: 'memory',
          displayName: '记忆 (Memory)',
          status: 'RESERVED_NOT_IMPLEMENTED',
          plannedMilestone: 'SW-03',
          contractSummary: 'Reserved memory contract',
        ),
        ReservedExtensionModel(
          capabilityId: 'navigation',
          displayName: '导航 (Navigation)',
          status: 'RESERVED_NOT_IMPLEMENTED',
          plannedMilestone: 'SW-03',
          contractSummary: 'Reserved navigation contract',
        ),
        ReservedExtensionModel(
          capabilityId: 'ar_display',
          displayName: 'AR显示 (AR Display)',
          status: 'RESERVED_NOT_IMPLEMENTED',
          plannedMilestone: 'SW-02',
          contractSummary: 'Reserved AR display contract',
        ),
      ],
      platformVerificationScope: const {
        'windows_host_runtime_and_e2e': 'SUPPORTED_LOCALLY',
        'android_physical_device_and_emulator': 'BLOCKED_NO_DEVICE_OR_EMULATOR',
        'ios_static_analyze_plist_symmetry': 'SUPPORTED_LOCALLY_STATIC_ONLY',
        'ios_native_xcode_build_and_device': 'BLOCKED_NO_MACOS_XCODE_SIGNING',
        'physical_a0_glasses_ble': 'BLOCKED_A0_HARDWARE_UNFROZEN',
      },
    );
  }

  @override
  Future<List<AudioSampleModel>> fetchAudioSamples() async {
    return const [
      AudioSampleModel(
        sampleId: 'status_query_zh',
        title: '设备状态与电量语音查询',
        language: 'zh-CN',
        expectedTranscript: '当前眼镜连接状态和电量如何？',
        description: 'Fixture WAV',
        durationMs: 700,
        sha256: 'deadbeef0000111122223333',
      ),
    ];
  }

  @override
  Future<DeviceStatusModel> connectDevice({String? endpoint}) async {
    if (permissions['device_link'] != true) {
      throw const RuntimeClientException(
        'PERMISSION_DENIED',
        'device_link permission required',
      );
    }
    connected = true;
    return (await fetchSnapshot()).device;
  }

  @override
  Future<DeviceStatusModel> reconnectDevice({String? endpoint}) async {
    sessionEpoch += 1;
    connected = true;
    return (await fetchSnapshot()).device;
  }

  @override
  Future<Map<String, dynamic>> heartbeatDevice() async {
    return {
      'ok': connected,
      'fsm_state': connected ? 'STANDBY' : 'UNKNOWN',
      'session_epoch': sessionEpoch,
    };
  }

  @override
  Future<DeviceStatusModel> refreshDeviceTelemetry() async {
    return (await fetchSnapshot()).device;
  }

  @override
  Future<DfuStatusModel> fetchDfuStatus() async {
    return const DfuStatusModel(
      dfuState: 'IDLE',
      activeSlot: 'ota_0',
      rollbackArmed: true,
      usbcPhysicalTransportVerified: false,
    );
  }

  @override
  Future<Map<String, dynamic>> runSimulatedDfuStage({
    String transport = 'wifi_media',
  }) async {
    return {
      'status': 'OK',
      'transport': transport,
      'usbc_physical_transport_verified': false,
      'dfu_status': {'dfu_state': 'IDLE', 'rollback_armed': true},
    };
  }

  @override
  Future<DeviceStatusModel> disconnectDevice() async {
    connected = false;
    return (await fetchSnapshot()).device;
  }

  @override
  Future<PrivacyStatusModel> updatePermissions(
    Map<String, bool> updates,
  ) async {
    permissions.addAll(updates);
    return (await fetchSnapshot()).privacy;
  }

  @override
  Future<DeletionReceiptModel> purgePrivacyData() async {
    final cleared = recordsCount;
    recordsCount = 0;
    return DeletionReceiptModel(
      receiptId: 'del-sw02-001',
      deletedAtUtc: '2026-12-04T13:00:00Z',
      recordsCleared: cleared,
      audioBuffersCleared: 0,
    );
  }

  @override
  Future<void> selectProvider(String provider) async {
    activeProvider = provider;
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
    if (nextInteractionStatus == 'TIMEOUT') {
      return const InteractionTraceModel(
        requestId: 'req-timeout',
        source: 'simulated_device',
        provider: 'mock_deterministic',
        stage: 'TIMEOUT',
        status: 'TIMEOUT',
        errorCode: 'TIMEOUT',
        protocolErrorCode: 1205,
        retryable: true,
        errorMessage: 'AI model timed out.',
        stagesVisited: ['FLOW_CONTROL_CHECK', 'AI_INFERENCE', 'TIMEOUT'],
        totalLatencyMs: 205,
        ephemeralAudioWiped: true,
      );
    }
    recordsCount += 1;
    return const InteractionTraceModel(
      requestId: 'req-ok-1',
      source: 'simulated_device',
      provider: 'mock_deterministic',
      stage: 'COMPLETED',
      status: 'OK',
      errorCode: 'OK',
      protocolErrorCode: 0,
      transcript: '当前眼镜连接状态和电量如何？',
      fullText: '设备 zyd-halo-a0-sim-001 已连接，当前电量 80%，语音与AI链路正常。',
      hudText: '设备 zyd-halo-a0-sim-001 已连接，当前电量 80%。',
      speechText: '设备 zyd-halo-a0-sim-001 已连接，当前电量 80%。',
      ttsDurationMs: 520,
      ttsSha256: '0123456789abcdef01234567',
      playbackUrl: '/api/audio/playback/req-ok-1',
      deviceDeliveryAck: {'delivered': true, 'ack': 'OK'},
      stagesVisited: [
        'FLOW_CONTROL_CHECK',
        'PERMISSION_CHECK',
        'DEVICE_REQUEST_RECEIVED',
        'ASR_PROCESSING',
        'AI_INFERENCE',
        'TTS_SYNTHESIS',
        'DELIVERING_TO_DEVICE',
        'COMPLETED',
      ],
      totalLatencyMs: 18,
      ephemeralAudioWiped: true,
    );
  }

  @override
  Future<Map<String, dynamic>> checkLiveModel({
    required String provider,
    double timeoutSec = 15.0,
  }) async {
    return {
      'status': 'BLOCKED',
      'error_code': 'BLOCKED_MISSING_CREDENTIALS',
      'error_message': 'BLOCKED: GEMINI_API_KEY not configured.',
    };
  }

  @override
  Future<Map<String, dynamic>> invokeReservedExtension(
    String capabilityId,
    Map<String, dynamic> payload,
  ) async {
    return {
      'capability_id': capabilityId,
      'status': 'RESERVED_NOT_IMPLEMENTED',
      'error_code': 'NOT_IMPLEMENTED_IN_SW01',
    };
  }

  @override
  void dispose() {}
}

void main() {
  test(
    'controller connects, checks 4-battery unmeasurable cells, heartbeats, reconnects, and purges',
    () async {
      final fake = FakeHaloRuntimeClient();
      final ctrl = HaloAppController(client: fake);
      addTearDown(ctrl.dispose);

      await ctrl.initialize();
      expect(ctrl.snapshot, isNotNull);
      expect(ctrl.protocolCheck?.compatible, isTrue);

      await ctrl.connectDevice();
      expect(ctrl.snapshot!.device.isConnected, isTrue);
      expect(ctrl.snapshot!.device.batterySystem?.cells.length, 4);
      expect(
        ctrl.snapshot!.device.batterySystem!.cells[1].isUnmeasurable,
        isTrue,
      );
      expect(
        ctrl.snapshot!.device.batterySystem!.cells[1].voltageMv,
        isNull,
      );

      await ctrl.heartbeatDevice();
      expect(ctrl.lastHeartbeat?['ok'], isTrue);

      await ctrl.reconnectDevice();
      expect(ctrl.snapshot!.device.sessionEpoch, 2);
      expect(ctrl.snapshot!.device.protocol.negotiatedVersion, '1.1.0');
      expect(ctrl.snapshot!.device.activeFaultCodes, contains(2012));
      expect(
        ctrl.snapshot!.device.dfuCapabilities?.usbcPhysicalTransportVerified,
        isFalse,
      );

      await ctrl.runSimulatedDfuCheck();
      expect(ctrl.lastDfuStage?['status'], 'OK');
      expect(ctrl.lastDfuStage?['usbc_physical_transport_verified'], isFalse);

      await ctrl.runLoopInteraction(source: 'simulated_device');
      expect(ctrl.lastTrace?.status, 'OK');
      expect(ctrl.lastTrace?.playbackUrl, '/api/audio/playback/req-ok-1');
      expect(ctrl.snapshot!.privacy.activeEphemeralRecords, 1);

      fake.nextInteractionStatus = 'TIMEOUT';
      await ctrl.runLoopInteraction(source: 'simulated_device');
      expect(ctrl.lastTrace?.status, 'TIMEOUT');
      expect(ctrl.bannerError, contains('#1205'));

      await ctrl.runLiveModelCheck('gemini');
      expect(ctrl.lastLiveCheck?['status'], 'BLOCKED');

      await ctrl.purgeAllUserData();
      expect(ctrl.lastDeletionReceipt?.recordsCleared, 1);
      expect(ctrl.lastTrace, isNull);

      await ctrl.disconnectDevice();
      expect(ctrl.snapshot!.device.isConnected, isFalse);
    },
  );

  test('protocol binding validator rejects unbound and major-mismatch protocols', () {
    const validator = ProtocolBindingValidator();
    final unbound = validator.evaluate(
      const ProtocolDependencyModel(
        sourceBranch: 'agent/fw-01',
        sourcePath: 'interfaces/device_protocol/DEVICE_PROTOCOL.json',
        bound: false,
        status: 'PENDING_AGENT2_PROTOCOL',
        note: 'pending',
      ),
    );
    expect(unbound.compatible, isFalse);

    final v2Mismatch = validator.evaluate(
      const ProtocolDependencyModel(
        sourceBranch: 'agent/fw-01',
        sourcePath: 'interfaces/device_protocol/DEVICE_PROTOCOL.json',
        sourceCommit: 'd1ba1449fa435f36ee101dd908352f36471622d5',
        protocolVersion: '2.0.0',
        bound: true,
        status: 'BOUND',
        note: 'v2',
      ),
    );
    expect(v2Mismatch.compatible, isFalse);
    expect(v2Mismatch.status, 'INCOMPATIBLE_PROTOCOL_MAJOR');
  });

  test('native platform bridge declares exact symmetric channel contract', () {
    expect(
      NativePlatformBridge.channelName,
      'com.zydhalo.zyd_halo_app/device_bridge',
    );
    expect(NativePlatformBridge.symmetricMethods, [
      'getPlatformCapabilities',
      'getPermissionStatus',
      'bleLinkStatus',
      'audioCaptureCapabilities',
    ]);
  });
}
