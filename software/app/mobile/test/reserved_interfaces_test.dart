import 'package:flutter_test/flutter_test.dart';
import 'package:zyd_halo_app/services/reserved_interfaces.dart';

void main() {
  test('all 6 reserved SW-01 Dart contracts return RESERVED_NOT_IMPLEMENTED', () async {
    const registry = Sw01ReservedContractsRegistry();
    final results = await Future.wait([
      registry.analyzeFrame(imageBytes: const [1, 2, 3], prompt: 'test'),
      registry.translateSegment(text: 'hello', sourceLang: 'en', targetLang: 'zh'),
      registry.summarizeSession(sessionId: 's1', explicitConsentGranted: false),
      registry.queryMemory(query: 'friday'),
      registry.nextPedestrianCue(routeId: 'r1'),
      registry.renderHudLines(lines: const ['line 1']),
    ]);

    expect(
      results.map((r) => r.capabilityId).toList(),
      ['vision', 'translation', 'meeting_minutes', 'memory', 'navigation', 'ar_display'],
    );
    for (final res in results) {
      expect(res.status, 'RESERVED_NOT_IMPLEMENTED');
      expect(res.errorCode, 'NOT_IMPLEMENTED_IN_SW01');
    }
  });
}
