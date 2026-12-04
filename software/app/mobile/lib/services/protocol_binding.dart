/// Client-side mirror of the Window 02_FW protocol binding boundary (v1.1.0 / v1.0.0 compat).
///
/// SW-02 does NOT freeze an independent wire protocol. Window 02_FW solely
/// maintains `interfaces/device_protocol/DEVICE_PROTOCOL.json` (`agent/fw-02` v1.1.0,
/// backward-compatible with `agent/fw-01` v1.0.0).
library;

import '../models/app_models.dart';

class ProtocolCompatibilityCheck {
  const ProtocolCompatibilityCheck({
    required this.compatible,
    required this.status,
    required this.reason,
  });

  final bool compatible;
  final String status;
  final String reason;
}

class ProtocolBindingValidator {
  const ProtocolBindingValidator({
    this.expectedBranch = 'agent/fw-02',
    this.expectedPath = 'interfaces/device_protocol/DEVICE_PROTOCOL.json',
    this.expectedProtocolVersion = '1.1.0',
    this.pinnedSourceCommit = '9220772352e0f7f7c3b9caadd58e714fa74ac4a1',
  });

  final String expectedBranch;
  final String expectedPath;
  final String expectedProtocolVersion;
  final String pinnedSourceCommit;

  ProtocolCompatibilityCheck evaluate(ProtocolDependencyModel info) {
    if (!info.bound) {
      return ProtocolCompatibilityCheck(
        compatible: false,
        status: 'PENDING_AGENT2_PROTOCOL',
        reason:
            'Waiting for Agent 2 protocol ($expectedBranch:$expectedPath); '
            'SW-01 intentionally avoids freezing an independent protocol.',
      );
    }
    if (info.protocolVersion == null || info.protocolVersion!.isEmpty) {
      return const ProtocolCompatibilityCheck(
        compatible: false,
        status: 'INVALID_PROTOCOL_METADATA',
        reason: 'Bound protocol is missing a version string.',
      );
    }
    final major = info.protocolVersion!.split('.').first;
    final expectedMajor = expectedProtocolVersion.split('.').first;
    if (major != expectedMajor) {
      return ProtocolCompatibilityCheck(
        compatible: false,
        status: 'INCOMPATIBLE_PROTOCOL_MAJOR',
        reason:
            'Expected major v$expectedMajor.x (pinned $expectedProtocolVersion), '
            'got ${info.protocolVersion}.',
      );
    }
    if (info.sourceCommit == null || info.sourceCommit!.isEmpty) {
      return const ProtocolCompatibilityCheck(
        compatible: false,
        status: 'MISSING_PROTOCOL_COMMIT',
        reason: 'Bound protocol must record the exact Agent 2 commit SHA.',
      );
    }
    return ProtocolCompatibilityCheck(
      compatible: true,
      status: 'BOUND',
      reason:
          'Bound to ${info.protocolVersion} @ ${info.sourceCommit!.substring(0, info.sourceCommit!.length > 10 ? 10 : info.sourceCommit!.length)}',
    );
  }
}
