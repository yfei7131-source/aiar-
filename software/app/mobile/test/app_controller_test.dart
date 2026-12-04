import 'package:flutter_test/flutter_test.dart';
import 'package:zyd_halo_app/models/app_models.dart';
import 'package:zyd_halo_app/services/protocol_binding.dart';
import 'package:zyd_halo_app/services/runtime_client.dart';
import 'package:zyd_halo_app/state/app_controller.dart';

class FakeHaloRuntimeClient implements HaloRuntimeClient {
  bool connected = false;
  bool protocolBound = true;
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
      appVersion: '0.1.0-sw01',
      stage: 'IDLE',
      device: DeviceStatusModel(
        connectionState: connected ? 'CONNECTED' : 'DISCONNECTED',
        transportKind: 'agent2_fw01_sim',
        deviceId: connected ? 'sim-halo-a0-01' : null,
        firmwareVersion: connected ? 'fw-0.1.0' : null,
        batteryPct: connected ? 88 : null,
        protocol: ProtocolDependencyModel(
          sourceBranch: 'agent/fw-01',
          sourcePath: 'interfaces/device_protocol/DEVICE_PROTOCOL.json',
          sourceCommit: protocolBound ? 'abc1234567890' : null,
          protocolVersion: protocolBound ? '1.0.0' : null,
          bound: protocolBound,
          status: protocolBound ? 'BOUND' : 'PENDING_AGENT2_PROTOCOL',
          note: protocolBound ? 'Bound to Agent 2 protocol' : 'Pending',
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
        'android_emulator_runtime': 'BLOCKED_NO_EMULATOR_INSTALLED',
        'ios_real_device_and_xcode_build':
            'BLOCKED_WINDOWS_HOST_CANNOT_BUILD_IOS',
        'physical_a0_glasses_ble': 'BLOCKED_A0_HARDWARE_UNAVAILABLE',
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
      receiptId: 'del-test001',
      deletedAtUtc: '2026-12-04T08:00:00Z',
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
        errorMessage: 'AI model timed out.',
        stagesVisited: ['PERMISSION_CHECK', 'AI_INFERENCE', 'TIMEOUT'],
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
      transcript: '当前眼镜连接状态和电量如何？',
      fullText: '设备 sim-halo-a0-01 已连接，当前电量 88%，语音与AI链路正常。',
      hudText: '设备 sim-halo-a0-01 已连接，当前电量 88%。',
      speechText: '设备 sim-halo-a0-01 已连接，当前电量 88%。',
      ttsDurationMs: 520,
      ttsSha256: '0123456789abcdef01234567',
      deviceDeliveryAck: {'delivered': true, 'ack': 'OK'},
      stagesVisited: [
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
  test('controller connects, runs loop, handles timeout and purges data', () async {
    final fake = FakeHaloRuntimeClient();
    final ctrl = HaloAppController(client: fake);
    addTearDown(ctrl.dispose);

    await ctrl.initialize();
    expect(ctrl.snapshot, isNotNull);
    expect(ctrl.protocolCheck?.compatible, isTrue);

    await ctrl.connectDevice();
    expect(ctrl.snapshot!.device.isConnected, isTrue);

    await ctrl.runLoopInteraction(source: 'simulated_device');
    expect(ctrl.lastTrace?.status, 'OK');
    expect(ctrl.lastTrace?.ephemeralAudioWiped, isTrue);
    expect(ctrl.snapshot!.privacy.activeEphemeralRecords, 1);

    fake.nextInteractionStatus = 'TIMEOUT';
    await ctrl.runLoopInteraction(source: 'simulated_device');
    expect(ctrl.lastTrace?.status, 'TIMEOUT');
    expect(ctrl.bannerError, contains('TIMEOUT'));

    await ctrl.runLiveModelCheck('gemini');
    expect(ctrl.lastLiveCheck?['status'], 'BLOCKED');
    expect(ctrl.bannerError, contains('BLOCKED'));

    await ctrl.purgeAllUserData();
    expect(ctrl.lastDeletionReceipt?.recordsCleared, 1);
    expect(ctrl.lastTrace, isNull);
    expect(ctrl.snapshot!.privacy.activeEphemeralRecords, 0);

    await ctrl.disconnectDevice();
    expect(ctrl.snapshot!.device.isConnected, isFalse);
  });

  test('protocol binding validator rejects unbound protocol honestly', () {
    const validator = ProtocolBindingValidator();
    final check = validator.evaluate(
      const ProtocolDependencyModel(
        sourceBranch: 'agent/fw-01',
        sourcePath: 'interfaces/device_protocol/DEVICE_PROTOCOL.json',
        bound: false,
        status: 'PENDING_AGENT2_PROTOCOL',
        note: 'pending',
      ),
    );
    expect(check.compatible, isFalse);
    expect(check.status, 'PENDING_AGENT2_PROTOCOL');
  });
}
