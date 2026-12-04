import 'package:flutter/foundation.dart';
import 'package:flutter/material.dart';

import 'services/runtime_client.dart';
import 'state/app_controller.dart';
import 'ui/home_screen.dart';

String resolveDefaultApiBaseUrl() {
  const configured = String.fromEnvironment('HALO_API_BASE_URL');
  if (configured.isNotEmpty) {
    return configured;
  }
  if (kIsWeb) {
    final origin = Uri.base.origin;
    if (origin.startsWith('http://') || origin.startsWith('https://')) {
      return origin;
    }
  }
  return 'http://127.0.0.1:8780';
}

void main() {
  final controller = HaloAppController(
    client: HttpHaloRuntimeClient(baseUrl: resolveDefaultApiBaseUrl()),
  );
  controller.initialize();
  runApp(ZydHaloApp(controller: controller));
}

class ZydHaloApp extends StatelessWidget {
  const ZydHaloApp({super.key, required this.controller});

  final HaloAppController controller;

  @override
  Widget build(BuildContext context) {
    return MaterialApp(
      title: 'ZYD HALO SW-01',
      debugShowCheckedModeBanner: false,
      theme: ThemeData(
        colorScheme: ColorScheme.fromSeed(
          seedColor: Colors.cyan,
          brightness: Brightness.dark,
        ),
        useMaterial3: true,
      ),
      home: HaloHomeScreen(controller: controller),
    );
  }
}
