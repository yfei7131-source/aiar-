import 'package:flutter/material.dart';
import 'package:flutter_test/flutter_test.dart';
import 'package:zyd_halo_app/main.dart';
import 'package:zyd_halo_app/state/app_controller.dart';

import 'app_controller_test.dart';

void main() {
  testWidgets('renders device loop, privacy controls, and 6 reserved extensions', (
    WidgetTester tester,
  ) async {
    final fake = FakeHaloRuntimeClient();
    final ctrl = HaloAppController(client: fake);
    addTearDown(ctrl.dispose);

    await ctrl.initialize();
    await tester.pumpWidget(ZydHaloApp(controller: ctrl));
    await tester.pumpAndSettle();

    expect(find.text('ZYD HALO · SW-01 手机伴侣'), findsOneWidget);
    expect(find.textContaining('DISCONNECTED'), findsOneWidget);

    await tester.tap(find.text('连接模拟眼镜'));
    await tester.pumpAndSettle();
    expect(find.textContaining('CONNECTED'), findsOneWidget);

    final runButton = find.text('模拟眼镜发起AI请求');
    await tester.drag(find.byType(ListView).first, const Offset(0, -350));
    await tester.pumpAndSettle();
    await tester.ensureVisible(runButton);
    await tester.pumpAndSettle();
    await tester.tap(runButton);
    await tester.pumpAndSettle();
    expect(find.textContaining('闭环完成'), findsOneWidget);

    // Switch to Privacy tab
    await tester.tap(find.text('隐私权限'));
    await tester.pumpAndSettle();
    expect(find.text('隐私与零默认落盘策略'), findsOneWidget);
    expect(find.text('立即删除全部会话与音频数据'), findsOneWidget);

    // Switch to Reserved Extensions tab
    await tester.tap(find.text('预留接口'));
    await tester.pumpAndSettle();
    expect(find.textContaining('视觉识别'), findsOneWidget);
    expect(find.textContaining('翻译'), findsOneWidget);
    expect(find.textContaining('会议纪要'), findsOneWidget);
    expect(find.textContaining('记忆'), findsOneWidget);
    await tester.drag(find.byType(ListView).last, const Offset(0, -300));
    await tester.pumpAndSettle();
    expect(find.textContaining('导航'), findsOneWidget);
    expect(find.textContaining('AR显示'), findsOneWidget);

    // Switch to Verification Scope tab
    await tester.tap(find.text('验证边界'));
    await tester.pumpAndSettle();
    expect(find.textContaining('严格验证边界声明'), findsOneWidget);
  });
}
