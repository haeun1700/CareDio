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

  // 예시: DeepLinkService 초기화 부분
  DeepLinkService.init(
    onCodeReceived: (code) async {
      print("앱이 코드를 받았습니다: $code");
      final verifier = getStoredCodeVerifier();

      if (verifier != null) {
        final tokens = await exchangeToken(code, verifier);

        if (tokens == null) {
          throw Exception('토큰 발급에 실패했습니다.');
        }

        final accessToken = tokens['access_token'] as String;
        final refreshToken = tokens['refresh_token'] as String;

        AuthToken.instance.setTokens(
          access: accessToken,
          refresh: refreshToken,
        );

        try {
          final response = await dio.get('/api/v1/auth/me');

          print('유저 정보: ${response.data}');
        } catch (e) {
          print('API 호출 실패: $e');
        }

        appRouter.go('/patient-root-tab');
      } else {
        print("저장된 codeVerifier가 없습니다.");
      }
    },
  );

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
