import 'package:flutter/material.dart';
import 'package:flutter_test/flutter_test.dart';
import 'package:zyd_halo_app/main.dart';
import 'package:zyd_halo_app/state/app_controller.dart';

import 'app_controller_test.dart';

void main() {
  testWidgets(
    'renders SW-02 device loop, 4-battery unmeasurable states, privacy, and 6 reserved extensions',
    (WidgetTester tester) async {
      final fake = FakeHaloRuntimeClient();
      final ctrl = HaloAppController(client: fake);
      addTearDown(ctrl.dispose);

      await ctrl.initialize();
      await tester.pumpWidget(ZydHaloApp(controller: ctrl));
      await tester.pumpAndSettle();

      expect(find.text('ZYD HALO · SW-02 手机伴侣'), findsOneWidget);
      expect(find.textContaining('DISCONNECTED'), findsOneWidget);

      await tester.tap(find.text('连接模拟眼镜'));
      await tester.pumpAndSettle();
      expect(find.textContaining('CONNECTED'), findsOneWidget);
      expect(find.textContaining('DFU(v1.1.0)'), findsOneWidget);
      expect(find.textContaining('未验证(NOT_FROZEN)'), findsOneWidget);
      expect(find.textContaining('2012'), findsOneWidget);

      // Run simulated DFU check button
      await tester.tap(find.text('DFU 模拟自检'));
      await tester.pumpAndSettle();
      expect(find.textContaining('DFU 模拟闭环: OK'), findsOneWidget);

      // Run AI interaction loop
      final runButton = find.text('模拟眼镜发起AI请求');
      await tester.drag(find.byType(ListView).first, const Offset(0, -400));
      await tester.pumpAndSettle();
      await tester.ensureVisible(runButton);
      await tester.pumpAndSettle();
      await tester.tap(runButton);
      await tester.pumpAndSettle();
      expect(find.textContaining('闭环完成'), findsOneWidget);

      // Switch to 4-Battery / Thermal Telemetry tab
      await tester.tap(find.text('四电池/温控'));
      await tester.pumpAndSettle();
      expect(find.text('四电池系统与硬件安全状态'), findsOneWidget);
      expect(find.textContaining('right_base'), findsOneWidget);
      expect(find.textContaining('right_detachable'), findsOneWidget);
      expect(find.text('未装入'), findsOneWidget);
      expect(find.textContaining('未知/不可测'), findsWidgets);

      // Switch to Privacy tab
      await tester.tap(find.text('隐私权限'));
      await tester.pumpAndSettle();
      expect(find.text('隐私、凭据安全与零默认落盘策略'), findsOneWidget);
      expect(find.text('立即删除全部会话与音频数据'), findsOneWidget);

      // Switch to Reserved Extensions tab
      await tester.tap(find.text('预留接口'));
      await tester.pumpAndSettle();
      expect(find.text('视觉识别 (Vision Recognition)'), findsOneWidget);
      expect(find.text('翻译 (Translation)'), findsOneWidget);
      expect(find.text('会议纪要 (Meeting Minutes)'), findsOneWidget);
      expect(find.text('记忆 (Memory)'), findsOneWidget);
      await tester.drag(find.byType(ListView).first, const Offset(0, -300));
      await tester.pumpAndSettle();
      expect(find.text('导航 (Navigation)'), findsOneWidget);
      expect(find.text('AR显示 (AR Display)'), findsOneWidget);

      // Switch to Verification Scope tab
      await tester.tap(find.text('验证边界'));
      await tester.pumpAndSettle();
      expect(find.textContaining('严格验证边界声明'), findsOneWidget);
    },
  );
}
