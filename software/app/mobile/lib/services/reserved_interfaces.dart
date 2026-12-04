/// Reserved typed Dart contracts for future ZYD HALO milestones (G01-G12 subset).
///
/// SW-01 reserves interfaces ONLY for:
/// 1. Vision recognition (视觉识别)
/// 2. Translation (翻译)
/// 3. Meeting minutes (会议纪要)
/// 4. Memory (记忆)
/// 5. Navigation (导航)
/// 6. AR display (AR显示)
library;

class ReservedStubResult {
  const ReservedStubResult({
    required this.capabilityId,
    required this.message,
    this.status = 'RESERVED_NOT_IMPLEMENTED',
    this.errorCode = 'NOT_IMPLEMENTED_IN_SW01',
  });

  final String capabilityId;
  final String status;
  final String errorCode;
  final String message;
}

abstract class VisionRecognitionContract {
  Future<ReservedStubResult> analyzeFrame({
    required List<int> imageBytes,
    required String prompt,
  });
}

abstract class TranslationContract {
  Future<ReservedStubResult> translateSegment({
    required String text,
    required String sourceLang,
    required String targetLang,
  });
}

abstract class MeetingMinutesContract {
  Future<ReservedStubResult> summarizeSession({
    required String sessionId,
    required bool explicitConsentGranted,
  });
}

abstract class MemoryContract {
  Future<ReservedStubResult> queryMemory({required String query});
}

abstract class NavigationContract {
  Future<ReservedStubResult> nextPedestrianCue({required String routeId});
}

abstract class ArDisplayContract {
  Future<ReservedStubResult> renderHudLines({required List<String> lines});
}

class Sw01ReservedContractsRegistry
    implements
        VisionRecognitionContract,
        TranslationContract,
        MeetingMinutesContract,
        MemoryContract,
        NavigationContract,
        ArDisplayContract {
  const Sw01ReservedContractsRegistry();

  @override
  Future<ReservedStubResult> analyzeFrame({
    required List<int> imageBytes,
    required String prompt,
  }) async => const ReservedStubResult(
    capabilityId: 'vision',
    message: 'Vision recognition is reserved in SW-01 and not implemented yet.',
  );

  @override
  Future<ReservedStubResult> translateSegment({
    required String text,
    required String sourceLang,
    required String targetLang,
  }) async => const ReservedStubResult(
    capabilityId: 'translation',
    message: 'Translation is reserved in SW-01 and not implemented yet.',
  );

  @override
  Future<ReservedStubResult> summarizeSession({
    required String sessionId,
    required bool explicitConsentGranted,
  }) async => const ReservedStubResult(
    capabilityId: 'meeting_minutes',
    message: 'Meeting minutes is reserved in SW-01; no persistent recording.',
  );

  @override
  Future<ReservedStubResult> queryMemory({required String query}) async =>
      const ReservedStubResult(
        capabilityId: 'memory',
        message: 'Memory store is reserved in SW-01; default ephemeral policy.',
      );

  @override
  Future<ReservedStubResult> nextPedestrianCue({
    required String routeId,
  }) async => const ReservedStubResult(
    capabilityId: 'navigation',
    message: 'Pedestrian navigation is reserved in SW-01.',
  );

  @override
  Future<ReservedStubResult> renderHudLines({
    required List<String> lines,
  }) async => const ReservedStubResult(
    capabilityId: 'ar_display',
    message:
        'Optical AR display rendering is reserved in SW-01; no optical hardware attached.',
  );
}
