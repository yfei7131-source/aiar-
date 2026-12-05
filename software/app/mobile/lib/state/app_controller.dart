/// Application state controller for ZYD HALO SW-02 Flutter mobile/web app.
library;

import 'package:flutter/foundation.dart';

import '../models/app_models.dart';
import '../services/protocol_binding.dart';
import '../services/runtime_client.dart';

class HaloAppController extends ChangeNotifier {
  HaloAppController({
    required this.client,
    ProtocolBindingValidator? protocolValidator,
  }) : _validator = protocolValidator ?? const ProtocolBindingValidator();

  final HaloRuntimeClient client;
  final ProtocolBindingValidator _validator;

  bool isLoading = false;
  bool isRunningInteraction = false;
  String? bannerError;
  String? bannerNotice;

  SystemSnapshotModel? snapshot;
  List<AudioSampleModel> audioSamples = const [];
  String? selectedSampleId;
  String selectedProvider = 'mock_deterministic';
  InteractionTraceModel? lastTrace;
  Map<String, dynamic>? lastHeartbeat;
  Map<String, dynamic>? lastLiveCheck;
  Map<String, dynamic>? lastDfuStage;
  Map<String, dynamic>? lastExtensionStubReply;
  DeletionReceiptModel? lastDeletionReceipt;

  int _opSeq = 0;

  String get runtimeBaseUrl => client.baseUrl;

  ProtocolCompatibilityCheck? get protocolCheck {
    final snap = snapshot;
    if (snap == null) return null;
    return _validator.evaluate(snap.device.protocol);
  }

  Future<void> initialize() async {
    final seq = ++_opSeq;
    isLoading = true;
    bannerError = null;
    notifyListeners();
    try {
      final results = await Future.wait<Object>([
        client.fetchSnapshot(),
        client.fetchAudioSamples(),
      ]);
      if (seq != _opSeq) return;
      snapshot = results[0] as SystemSnapshotModel;
      audioSamples = results[1] as List<AudioSampleModel>;
      selectedProvider = snapshot!.activeProvider;
      if (selectedSampleId == null && audioSamples.isNotEmpty) {
        selectedSampleId = audioSamples.first.sampleId;
      }
      if (snapshot!.privacy.lastDeletionReceipt != null) {
        lastDeletionReceipt = snapshot!.privacy.lastDeletionReceipt;
      }
    } on RuntimeClientException catch (exc) {
      if (seq != _opSeq) return;
      bannerError = '[${exc.code}] ${exc.message}';
    } finally {
      if (seq == _opSeq) {
        isLoading = false;
        notifyListeners();
      }
    }
  }

  Future<void> refreshSnapshot({bool clearBannerError = false}) async {
    try {
      snapshot = await client.fetchSnapshot();
      selectedProvider = snapshot!.activeProvider;
      if (snapshot!.privacy.lastDeletionReceipt != null) {
        lastDeletionReceipt = snapshot!.privacy.lastDeletionReceipt;
      }
      if (clearBannerError) {
        bannerError = null;
      }
    } on RuntimeClientException catch (exc) {
      bannerError = '[${exc.code}] ${exc.message}';
    }
    notifyListeners();
  }

  Future<void> connectDevice({String? endpoint}) async {
    bannerError = null;
    bannerNotice = null;
    notifyListeners();
    try {
      await client.connectDevice(endpoint: endpoint);
      bannerNotice = '已连接模拟眼镜设备（已读取四电池与温控遥测）';
      await refreshSnapshot();
    } on RuntimeClientException catch (exc) {
      bannerError = _formatClientError(exc);
      await refreshSnapshot();
    }
  }

  Future<void> reconnectDevice({String? endpoint}) async {
    bannerError = null;
    bannerNotice = null;
    notifyListeners();
    try {
      final dev = await client.reconnectDevice(endpoint: endpoint);
      bannerNotice = '退避重连成功 (epoch=${dev.sessionEpoch})';
      await refreshSnapshot();
    } on RuntimeClientException catch (exc) {
      bannerError = _formatClientError(exc);
      await refreshSnapshot();
    }
  }

  Future<void> heartbeatDevice() async {
    bannerError = null;
    bannerNotice = null;
    try {
      final res = await client.heartbeatDevice();
      lastHeartbeat = res;
      if (res['ok'] == true) {
        bannerNotice =
            '心跳正常 · FSM=${res['fsm_state']} · epoch=${res['session_epoch']}';
      } else {
        bannerError =
            '[HEARTBEAT/${res['error_code'] ?? 'FAIL'}] misses=${res['consecutive_misses'] ?? '?'}';
      }
      await refreshSnapshot();
    } on RuntimeClientException catch (exc) {
      bannerError = _formatClientError(exc);
      notifyListeners();
    }
  }

  Future<void> refreshTelemetry() async {
    bannerError = null;
    try {
      await client.refreshDeviceTelemetry();
      bannerNotice = '已刷新四电池与温控状态';
      await refreshSnapshot();
    } on RuntimeClientException catch (exc) {
      bannerError = _formatClientError(exc);
      notifyListeners();
    }
  }

  Future<void> runSimulatedDfuCheck({String transport = 'wifi_media'}) async {
    bannerError = null;
    bannerNotice = null;
    notifyListeners();
    try {
      final res = await client.runSimulatedDfuStage(transport: transport);
      lastDfuStage = res;
      final verifiedUsbc = res['usbc_physical_transport_verified'] == true;
      bannerNotice =
          'DFU 模拟闭环: ${res['status']} · transport=$transport · '
          'USB-C物理=${verifiedUsbc ? '已验证' : '未验证'}';
      await refreshSnapshot();
    } on RuntimeClientException catch (exc) {
      bannerError = _formatClientError(exc);
      notifyListeners();
    }
  }

  Future<void> disconnectDevice() async {
    bannerError = null;
    bannerNotice = null;
    notifyListeners();
    try {
      await client.disconnectDevice();
      bannerNotice = '已断开眼镜设备连接';
      await refreshSnapshot();
    } on RuntimeClientException catch (exc) {
      bannerError = _formatClientError(exc);
      notifyListeners();
    }
  }

  Future<void> setPermission(String scope, bool granted) async {
    bannerError = null;
    bannerNotice = null;
    try {
      await client.updatePermissions({scope: granted});
      await refreshSnapshot();
    } on RuntimeClientException catch (exc) {
      bannerError = _formatClientError(exc);
      notifyListeners();
    }
  }

  Future<void> selectProvider(String provider) async {
    bannerError = null;
    try {
      await client.selectProvider(provider);
      selectedProvider = provider;
      await refreshSnapshot();
    } on RuntimeClientException catch (exc) {
      bannerError = _formatClientError(exc);
      notifyListeners();
    }
  }

  void selectSample(String? sampleId) {
    selectedSampleId = sampleId;
    notifyListeners();
  }

  Future<void> runLoopInteraction({
    required String source,
    String? customPrompt,
    bool useSelectedAudioSample = true,
    double? timeoutSec,
    String? injectFault,
  }) async {
    final seq = ++_opSeq;
    isRunningInteraction = true;
    bannerError = null;
    bannerNotice = null;
    notifyListeners();
    try {
      final trace = await client.runInteraction(
        source: source,
        promptText: useSelectedAudioSample ? null : customPrompt,
        sampleId: useSelectedAudioSample ? selectedSampleId : null,
        provider: selectedProvider,
        timeoutSec: timeoutSec,
        injectFault: injectFault,
      );
      if (seq != _opSeq) return;
      lastTrace = trace;
      if (trace.status == 'OK') {
        bannerNotice = '闭环完成 (${trace.totalLatencyMs}ms) · 音频缓存已自动清除';
      } else {
        final protoSuffix = trace.protocolErrorCode != null
            ? ' (#${trace.protocolErrorCode})'
            : '';
        bannerError =
            '[${trace.status}/${trace.errorCode}$protoSuffix] ${trace.errorMessage ?? ''}';
      }
      await refreshSnapshot();
    } on RuntimeClientException catch (exc) {
      if (seq != _opSeq) return;
      bannerError = _formatClientError(exc);
    } finally {
      if (seq == _opSeq) {
        isRunningInteraction = false;
        notifyListeners();
      }
    }
  }

  Future<void> runLiveModelCheck(String provider) async {
    bannerError = null;
    bannerNotice = null;
    notifyListeners();
    try {
      final result = await client.checkLiveModel(provider: provider);
      lastLiveCheck = result;
      final status = (result['status'] as String?) ?? 'UNKNOWN';
      final err = result['error_message'] as String?;
      if (status == 'OK') {
        bannerNotice = '真实模型 ($provider) 调用成功';
      } else {
        bannerError = '[$status] ${err ?? 'Live model call did not succeed.'}';
      }
    } on RuntimeClientException catch (exc) {
      bannerError = _formatClientError(exc);
    }
    notifyListeners();
  }

  Future<void> purgeAllUserData() async {
    bannerError = null;
    bannerNotice = null;
    try {
      final receipt = await client.purgePrivacyData();
      lastDeletionReceipt = receipt;
      lastTrace = null;
      bannerNotice =
          '已彻底删除 ${receipt.recordsCleared} 条会话记录与 ${receipt.audioBuffersCleared} 个临时音频缓存 (回执 ${receipt.receiptId})';
      await refreshSnapshot();
    } on RuntimeClientException catch (exc) {
      bannerError = _formatClientError(exc);
      notifyListeners();
    }
  }

  Future<void> verifyReservedExtension(String capabilityId) async {
    bannerError = null;
    try {
      final res = await client.invokeReservedExtension(capabilityId, const {
        'probe': true,
      });
      lastExtensionStubReply = res;
      bannerNotice =
          '接口 $capabilityId 契约确认: ${res['status']} (${res['error_code']})';
    } on RuntimeClientException catch (exc) {
      bannerError = _formatClientError(exc);
    }
    notifyListeners();
  }

  String _formatClientError(RuntimeClientException exc) {
    final codeTag = exc.protocolCode != null
        ? '${exc.code}/#${exc.protocolCode}'
        : exc.code;
    return '[$codeTag] ${exc.message}';
  }

  @override
  void dispose() {
    client.dispose();
    super.dispose();
  }
}
