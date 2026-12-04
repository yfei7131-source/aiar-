/// Primary UI for ZYD HALO SW-01 dual-platform (iOS/Android/Web) companion app.
library;

import 'package:flutter/material.dart';

import '../state/app_controller.dart';

class HaloHomeScreen extends StatefulWidget {
  const HaloHomeScreen({super.key, required this.controller});

  final HaloAppController controller;

  @override
  State<HaloHomeScreen> createState() => _HaloHomeScreenState();
}

class _HaloHomeScreenState extends State<HaloHomeScreen> {
  int _tabIndex = 0;
  bool _useAudioSample = true;
  final TextEditingController _promptController = TextEditingController(
    text: '当前眼镜连接状态和电量如何？',
  );

  @override
  void initState() {
    super.initState();
    widget.controller.addListener(_onChanged);
  }

  @override
  void dispose() {
    widget.controller.removeListener(_onChanged);
    _promptController.dispose();
    super.dispose();
  }

  void _onChanged() {
    if (mounted) setState(() {});
  }

  @override
  Widget build(BuildContext context) {
    final ctrl = widget.controller;
    return Scaffold(
      appBar: AppBar(
        title: const Text('ZYD HALO · SW-01 手机伴侣'),
        actions: [
          IconButton(
            tooltip: '刷新状态',
            onPressed: ctrl.isLoading ? null : ctrl.initialize,
            icon: const Icon(Icons.refresh),
          ),
        ],
      ),
      body: SafeArea(
        child: Column(
          children: [
            if (ctrl.bannerError != null)
              _BannerStrip(
                color: Colors.red.shade900,
                icon: Icons.error_outline,
                text: ctrl.bannerError!,
              ),
            if (ctrl.bannerNotice != null)
              _BannerStrip(
                color: Colors.teal.shade900,
                icon: Icons.check_circle_outline,
                text: ctrl.bannerNotice!,
              ),
            Expanded(
              child: ctrl.isLoading && ctrl.snapshot == null
                  ? const Center(child: CircularProgressIndicator())
                  : IndexedStack(
                      index: _tabIndex,
                      children: [
                        _DeviceAndLoopTab(
                          controller: ctrl,
                          useAudioSample: _useAudioSample,
                          onToggleInputMode: (v) =>
                              setState(() => _useAudioSample = v),
                          promptController: _promptController,
                        ),
                        _PrivacyTab(controller: ctrl),
                        _ReservedExtensionsTab(controller: ctrl),
                        _VerificationScopeTab(controller: ctrl),
                      ],
                    ),
            ),
          ],
        ),
      ),
      bottomNavigationBar: NavigationBar(
        selectedIndex: _tabIndex,
        onDestinationSelected: (i) => setState(() => _tabIndex = i),
        destinations: const [
          NavigationDestination(
            icon: Icon(Icons.smart_toy_outlined),
            selectedIcon: Icon(Icons.smart_toy),
            label: '设备与AI',
          ),
          NavigationDestination(
            icon: Icon(Icons.privacy_tip_outlined),
            selectedIcon: Icon(Icons.privacy_tip),
            label: '隐私权限',
          ),
          NavigationDestination(
            icon: Icon(Icons.extension_outlined),
            selectedIcon: Icon(Icons.extension),
            label: '预留接口',
          ),
          NavigationDestination(
            icon: Icon(Icons.verified_outlined),
            selectedIcon: Icon(Icons.verified),
            label: '验证边界',
          ),
        ],
      ),
    );
  }
}

class _BannerStrip extends StatelessWidget {
  const _BannerStrip({
    required this.color,
    required this.icon,
    required this.text,
  });

  final Color color;
  final IconData icon;
  final String text;

  @override
  Widget build(BuildContext context) {
    return Container(
      width: double.infinity,
      color: color,
      padding: const EdgeInsets.symmetric(horizontal: 14, vertical: 10),
      child: Row(
        children: [
          Icon(icon, size: 18, color: Colors.white),
          const SizedBox(width: 8),
          Expanded(
            child: Text(
              text,
              style: const TextStyle(color: Colors.white, fontSize: 13),
            ),
          ),
        ],
      ),
    );
  }
}

class _DeviceAndLoopTab extends StatelessWidget {
  const _DeviceAndLoopTab({
    required this.controller,
    required this.useAudioSample,
    required this.onToggleInputMode,
    required this.promptController,
  });

  final HaloAppController controller;
  final bool useAudioSample;
  final ValueChanged<bool> onToggleInputMode;
  final TextEditingController promptController;

  @override
  Widget build(BuildContext context) {
    final snap = controller.snapshot;
    if (snap == null) {
      return Center(
        child: Padding(
          padding: const EdgeInsets.all(24),
          child: Column(
            mainAxisSize: MainAxisSize.min,
            children: [
              const Icon(Icons.cloud_off, size: 48),
              const SizedBox(height: 12),
              Text(
                '尚未连接到本地 Companion Runtime (${controller.runtimeBaseUrl})',
                textAlign: TextAlign.center,
              ),
              const SizedBox(height: 12),
              FilledButton(
                onPressed: controller.initialize,
                child: const Text('重试连接 Runtime'),
              ),
            ],
          ),
        ),
      );
    }

    final device = snap.device;
    final proto = device.protocol;
    final trace = controller.lastTrace;

    return ListView(
      padding: const EdgeInsets.all(16),
      children: [
        Card(
          child: Padding(
            padding: const EdgeInsets.all(16),
            child: Column(
              crossAxisAlignment: CrossAxisAlignment.start,
              children: [
                Row(
                  children: [
                    Icon(
                      device.isConnected
                          ? Icons.bluetooth_connected
                          : Icons.bluetooth_disabled,
                      color: device.isConnected
                          ? Colors.tealAccent
                          : Colors.orangeAccent,
                    ),
                    const SizedBox(width: 8),
                    Expanded(
                      child: Text(
                        '眼镜设备状态: ${device.connectionState}',
                        style: Theme.of(context).textTheme.titleMedium,
                      ),
                    ),
                    Chip(
                      label: Text(
                        proto.bound
                            ? '协议 ${proto.protocolVersion ?? 'bound'}'
                            : '协议待绑定',
                      ),
                    ),
                  ],
                ),
                const SizedBox(height: 8),
                Text(
                  '设备ID: ${device.deviceId ?? '--'} · 固件: ${device.firmwareVersion ?? '--'} · '
                  '电量: ${device.batteryPct != null ? '${device.batteryPct}%' : '--'}',
                ),
                const SizedBox(height: 4),
                Text(
                  '协议源: ${proto.sourceBranch} (${proto.sourceCommit ?? 'pending'})',
                  style: Theme.of(context).textTheme.bodySmall,
                ),
                const SizedBox(height: 4),
                Text(
                  '已收请求: ${device.deviceEventsReceived} · 已回传响应: ${device.responsesDelivered}',
                  style: Theme.of(context).textTheme.bodySmall,
                ),
                const SizedBox(height: 12),
                Wrap(
                  spacing: 10,
                  runSpacing: 8,
                  children: [
                    FilledButton.icon(
                      onPressed: device.isConnected
                          ? null
                          : () => controller.connectDevice(),
                      icon: const Icon(Icons.link),
                      label: const Text('连接模拟眼镜'),
                    ),
                    OutlinedButton.icon(
                      onPressed: device.isConnected
                          ? () => controller.disconnectDevice()
                          : null,
                      icon: const Icon(Icons.link_off),
                      label: const Text('断开连接'),
                    ),
                  ],
                ),
              ],
            ),
          ),
        ),
        const SizedBox(height: 12),
        Card(
          color: const Color(0xFF0A1D24),
          child: Padding(
            padding: const EdgeInsets.all(16),
            child: Column(
              crossAxisAlignment: CrossAxisAlignment.start,
              children: [
                Text(
                  '模拟眼镜返回内容预览 (非光学硬件)',
                  style: Theme.of(
                    context,
                  ).textTheme.labelLarge?.copyWith(color: Colors.cyanAccent),
                ),
                const SizedBox(height: 8),
                Text(
                  trace?.hudText ?? '待机 · 等待模拟眼镜触发 AI 请求',
                  style: const TextStyle(
                    fontSize: 16,
                    fontWeight: FontWeight.w600,
                    color: Colors.white,
                  ),
                ),
                if (trace?.deviceDeliveryAck != null) ...[
                  const SizedBox(height: 6),
                  Text(
                    '设备回执: ${trace!.deviceDeliveryAck}',
                    style: const TextStyle(fontSize: 12, color: Colors.white70),
                  ),
                ],
              ],
            ),
          ),
        ),
        const SizedBox(height: 12),
        Card(
          child: Padding(
            padding: const EdgeInsets.all(16),
            child: Column(
              crossAxisAlignment: CrossAxisAlignment.start,
              children: [
                Text(
                  'AI 模型与音频交互闭环',
                  style: Theme.of(context).textTheme.titleMedium,
                ),
                const SizedBox(height: 10),
                DropdownButtonFormField<String>(
                  initialValue: controller.selectedProvider,
                  decoration: const InputDecoration(
                    labelText: 'AI 模型适配器 (可替换)',
                    border: OutlineInputBorder(),
                  ),
                  items: snap.models
                      .map(
                        (m) => DropdownMenuItem<String>(
                          value: m.provider,
                          child: Text(
                            '${m.provider} (${m.model}) [${m.status}]',
                            overflow: TextOverflow.ellipsis,
                          ),
                        ),
                      )
                      .toList(),
                  onChanged: (v) {
                    if (v != null) controller.selectProvider(v);
                  },
                ),
                const SizedBox(height: 12),
                SegmentedButton<bool>(
                  segments: const [
                    ButtonSegment<bool>(
                      value: true,
                      label: Text('可复现WAV音频样本'),
                      icon: Icon(Icons.graphic_eq),
                    ),
                    ButtonSegment<bool>(
                      value: false,
                      label: Text('文本模拟触发'),
                      icon: Icon(Icons.text_fields),
                    ),
                  ],
                  selected: {useAudioSample},
                  onSelectionChanged: (set) => onToggleInputMode(set.first),
                ),
                const SizedBox(height: 12),
                if (useAudioSample && controller.audioSamples.isNotEmpty)
                  DropdownButtonFormField<String>(
                    initialValue: controller.selectedSampleId,
                    decoration: const InputDecoration(
                      labelText: '16kHz PCM WAV 样本 (ASR输入)',
                      border: OutlineInputBorder(),
                    ),
                    items: controller.audioSamples
                        .map(
                          (s) => DropdownMenuItem<String>(
                            value: s.sampleId,
                            child: Text(
                              '${s.title} (${s.durationMs}ms)',
                              overflow: TextOverflow.ellipsis,
                            ),
                          ),
                        )
                        .toList(),
                    onChanged: controller.selectSample,
                  )
                else
                  TextField(
                    controller: promptController,
                    decoration: const InputDecoration(
                      labelText: '模拟请求内容',
                      border: OutlineInputBorder(),
                    ),
                  ),
                const SizedBox(height: 14),
                Wrap(
                  spacing: 10,
                  runSpacing: 8,
                  children: [
                    FilledButton.icon(
                      onPressed: controller.isRunningInteraction
                          ? null
                          : () => controller.runLoopInteraction(
                              source: 'simulated_device',
                              customPrompt: promptController.text,
                              useSelectedAudioSample: useAudioSample,
                            ),
                      icon: const Icon(Icons.play_arrow),
                      label: Text(
                        controller.isRunningInteraction
                            ? '执行中...'
                            : '模拟眼镜发起AI请求',
                      ),
                    ),
                    OutlinedButton.icon(
                      onPressed: controller.isRunningInteraction
                          ? null
                          : () => controller.runLiveModelCheck('gemini'),
                      icon: const Icon(Icons.cloud_done_outlined),
                      label: const Text('真实模型检查 (Gemini)'),
                    ),
                  ],
                ),
                if (trace != null) ...[
                  const Divider(height: 24),
                  Text(
                    '最近一次闭环结果: ${trace.status} (${trace.errorCode}) · ${trace.totalLatencyMs}ms',
                    style: Theme.of(context).textTheme.titleSmall,
                  ),
                  const SizedBox(height: 6),
                  Text('ASR/请求文本: ${trace.transcript ?? '--'}'),
                  const SizedBox(height: 4),
                  Text('AI 响应: ${trace.fullText ?? trace.errorMessage ?? '--'}'),
                  const SizedBox(height: 4),
                  Text(
                    'TTS 语音输出: ${trace.ttsDurationMs != null ? '${trace.ttsDurationMs}ms WAV (sha256=${trace.ttsSha256?.substring(0, 12)})' : '--'}',
                  ),
                  const SizedBox(height: 4),
                  Text(
                    '状态链路: ${trace.stagesVisited.join(' -> ')}',
                    style: Theme.of(context).textTheme.bodySmall,
                  ),
                ],
                if (controller.lastLiveCheck != null) ...[
                  const Divider(height: 24),
                  Text(
                    '独立真实模型检测: ${controller.lastLiveCheck!['status']} '
                    '(${controller.lastLiveCheck!['error_code']})',
                    style: Theme.of(context).textTheme.titleSmall,
                  ),
                  if (controller.lastLiveCheck!['error_message'] != null)
                    Text('${controller.lastLiveCheck!['error_message']}'),
                ],
              ],
            ),
          ),
        ),
      ],
    );
  }
}

class _PrivacyTab extends StatelessWidget {
  const _PrivacyTab({required this.controller});

  final HaloAppController controller;

  @override
  Widget build(BuildContext context) {
    final privacy = controller.snapshot?.privacy;
    if (privacy == null) {
      return const Center(child: Text('请先连接 Companion Runtime'));
    }

    const labels = <String, String>{
      'device_link': '眼镜设备通信授权 (Device Link)',
      'microphone': '语音/音频样本处理授权 (Microphone)',
      'audio_upload': '云端语音识别上传授权 (Audio Upload)',
      'cloud_ai': '云端真实AI模型调用授权 (Cloud AI)',
      'camera_reserved': '相机授权 (SW-01预留禁用)',
      'location_reserved': '定位授权 (SW-01预留禁用)',
    };

    return ListView(
      padding: const EdgeInsets.all(16),
      children: [
        Card(
          child: Padding(
            padding: const EdgeInsets.all(16),
            child: Column(
              crossAxisAlignment: CrossAxisAlignment.start,
              children: [
                Text(
                  '隐私与零默认落盘策略',
                  style: Theme.of(context).textTheme.titleMedium,
                ),
                const SizedBox(height: 8),
                Text(privacy.ephemeralOnlyPolicy),
                const SizedBox(height: 6),
                Text(
                  '磁盘持久化: ${privacy.diskPersistenceEnabled ? 'ENABLED' : 'DISABLED (默认关闭)'} · '
                  '当前内存临时记录: ${privacy.activeEphemeralRecords} 条',
                ),
                const SizedBox(height: 12),
                FilledButton.icon(
                  style: FilledButton.styleFrom(
                    backgroundColor: Colors.red.shade700,
                  ),
                  onPressed: controller.purgeAllUserData,
                  icon: const Icon(Icons.delete_forever),
                  label: const Text('立即删除全部会话与音频数据'),
                ),
                if (controller.lastDeletionReceipt != null) ...[
                  const SizedBox(height: 8),
                  Text(
                    '最近删除回执: ${controller.lastDeletionReceipt!.receiptId} '
                    '(清除 ${controller.lastDeletionReceipt!.recordsCleared} 条记录)',
                    style: Theme.of(context).textTheme.bodySmall,
                  ),
                ],
              ],
            ),
          ),
        ),
        const SizedBox(height: 12),
        Card(
          child: Column(
            children: privacy.permissions.entries.map((entry) {
              final isReserved = entry.key.endsWith('_reserved');
              return SwitchListTile(
                title: Text(labels[entry.key] ?? entry.key),
                subtitle: Text(
                  isReserved ? '预留能力，SW-01 禁止启用' : '显式授权后生效，随时可撤回',
                ),
                value: entry.value,
                onChanged: isReserved
                    ? null
                    : (v) => controller.setPermission(entry.key, v),
              );
            }).toList(),
          ),
        ),
      ],
    );
  }
}

class _ReservedExtensionsTab extends StatelessWidget {
  const _ReservedExtensionsTab({required this.controller});

  final HaloAppController controller;

  @override
  Widget build(BuildContext context) {
    final exts = controller.snapshot?.extensions ?? const [];
    return ListView(
      padding: const EdgeInsets.all(16),
      children: [
        const Padding(
          padding: EdgeInsets.only(bottom: 12),
          child: Text(
            '以下 6 项扩展能力在 SW-01 仅保留类型化接口契约，不提前实现 G01-G12 全量功能。',
          ),
        ),
        for (final ext in exts)
          Card(
            margin: const EdgeInsets.only(bottom: 10),
            child: ListTile(
              title: Text(ext.displayName),
              subtitle: Text('${ext.plannedMilestone} · ${ext.contractSummary}'),
              trailing: OutlinedButton(
                onPressed: () =>
                    controller.verifyReservedExtension(ext.capabilityId),
                child: const Text('验证存根'),
              ),
            ),
          ),
      ],
    );
  }
}

class _VerificationScopeTab extends StatelessWidget {
  const _VerificationScopeTab({required this.controller});

  final HaloAppController controller;

  @override
  Widget build(BuildContext context) {
    final scope = controller.snapshot?.platformVerificationScope ?? const {};
    return ListView(
      padding: const EdgeInsets.all(16),
      children: [
        const Card(
          child: Padding(
            padding: EdgeInsets.all(16),
            child: Text(
              '严格验证边界声明：Windows 主机测试、Flutter Web 渲染与 Android APK 构建均不等同于 '
              'Android 模拟器实跑、iOS 真机运行或 A0 实体眼镜 BLE 联调通过。本应用不虚构 iOS 后台保活、'
              '系统级远程控制或真机 BLE 吞吐量。',
            ),
          ),
        ),
        const SizedBox(height: 12),
        for (final entry in scope.entries)
          Card(
            child: ListTile(
              title: Text(entry.key),
              trailing: Chip(label: Text(entry.value)),
            ),
          ),
      ],
    );
  }
}
