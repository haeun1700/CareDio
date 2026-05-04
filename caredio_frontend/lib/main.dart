import 'package:flutter/material.dart';
import 'routes/app_router.dart';
import '/shared/theme/app_theme.dart';
import 'package:window_manager/window_manager.dart';

void main() async {
  WidgetsFlutterBinding.ensureInitialized();
  await windowManager.ensureInitialized();

  // await windowManager.setSize(const Size(1280, 720));

  // await windowManager.setResizable(false);

  await windowManager.setFullScreen(true);
  runApp(const MyApp());
}

class MyApp extends StatelessWidget {
  const MyApp({super.key});

  @override
  Widget build(BuildContext context) {
    return MaterialApp.router(
      theme: AppTheme.lightTheme,
      routerConfig: appRouter,
    );
  }
}
