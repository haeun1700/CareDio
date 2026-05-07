import 'dart:io';

import 'package:caredio_frontend/core/deeplink/deeplink_service.dart';
import 'package:caredio_frontend/features/auth/auth_service.dart';
import 'package:caredio_frontend/features/auth/auth_token.dart';
import 'package:caredio_frontend/shared/dio/dio_client.dart';
import 'package:flutter/material.dart';
import 'routes/app_router.dart';
import '/shared/theme/app_theme.dart';

void main() async {
  WidgetsFlutterBinding.ensureInitialized();

  // if (Platform.isWindows) {
  //   await windowManager.ensureInitialized();
  //   await windowManager.setFullScreen(true);
  // }

  if (Platform.isAndroid) {
    DeepLinkService.init(onCodeReceived: AuthController.handleLoginCode);
  }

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

class AuthController {
  static Future<void> handleLoginCode(String code) async {
    final verifier = getStoredCodeVerifier();
    if (verifier == null) return;

    final tokens = await exchangeToken(code, verifier);
    if (tokens == null) return;

    AuthToken.instance.setTokens(
      access: tokens['access_token'],
      refresh: tokens['refresh_token'],
    );

    // API 호출
    try {
      await dio.get('/api/v1/auth/me');
    } catch (e) {
      debugPrint('API 실패: $e');
    }

    // 라우팅 (여기서만)
    appRouter.go('/patient-root-tab');
  }
}
