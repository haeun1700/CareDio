import 'package:app_links/app_links.dart';
import 'package:caredio_frontend/shared/dio/dio_client.dart';
import 'package:flutter/material.dart';
import 'package:go_router/go_router.dart';
import 'package:url_launcher/url_launcher.dart';

class LoginDesktop extends StatelessWidget {
  const LoginDesktop({super.key});

  @override
  Widget build(BuildContext context) {
    return Scaffold(
      backgroundColor: Colors.grey[100],
      body: Center(
        child: Container(
          padding: const EdgeInsets.symmetric(horizontal: 40, vertical: 48),
          decoration: BoxDecoration(
            color: Colors.white,
            borderRadius: BorderRadius.circular(16),
            boxShadow: [
              BoxShadow(
                color: Colors.black.withOpacity(0.1),
                blurRadius: 20,
                offset: const Offset(0, 10),
              ),
            ],
          ),
          child: Column(
            mainAxisSize: MainAxisSize.min,
            children: [
              Image.asset('assets/images/logo.png'),
              Text(
                'Caredio',
                style: Theme.of(
                  context,
                ).textTheme.headlineLarge?.copyWith(color: Colors.black),
              ),
              const SizedBox(height: 32),

              SizedBox(
                width: 300,
                height: 48,
                child: ElevatedButton.icon(
                  onPressed: () async {
                    try {
                      // 1. 리스너는 한 번만 등록되도록 수정 (또는 여기서 한 번만 감시)
                      final appLinks = AppLinks();

                      // 2. 백엔드에 URL 요청
                      final response = await dio.get(
                        '/api/v1/auth/authorize-url',
                        queryParameters: {
                          'redirect_uri': 'com.oceansbio.app://callback',
                          'code_challenge':
                              'abc1234567890123456789012345678901234567890123',
                          'state': 'xyz789abcdefgh',
                        },
                      );

                      String authUrl = response.data['authorization_url'];

                      // 백엔드 .env의 Issuer_URL이 잘 들어있다면 이 replace 로직은 통과함
                      if (!authUrl.contains(':8080') &&
                          authUrl.contains('127.0.0.1')) {
                        authUrl = authUrl.replaceFirst(
                          '127.0.0.1',
                          '127.0.0.1:8080',
                        );
                      }

                      print('Launching URL: $authUrl');

                      // 3. 브라우저 열기 (한 번만 호출!)
                      if (await canLaunchUrl(Uri.parse(authUrl))) {
                        await launchUrl(
                          Uri.parse(authUrl),
                          mode: LaunchMode.externalApplication,
                        );
                      }

                      // 4. 리다이렉트 수신 대기 (리스너 실행)
                      appLinks.uriLinkStream.listen((uri) {
                        if (uri.toString().startsWith(
                          'com.oceansbio.app://callback',
                        )) {
                          final code = uri.queryParameters['code'];
                          if (code != null) {
                            print('인증 코드 획득: $code');
                            context.go('/patients');
                          }
                        }
                      });
                    } catch (e) {
                      print("Login Error: $e");
                    }
                  },
                  style: ElevatedButton.styleFrom(
                    backgroundColor: Color(0xFF0078D4),
                    shape: RoundedRectangleBorder(
                      borderRadius: BorderRadius.circular(8),
                    ),
                  ),
                  label: const Text(
                    '로그인',
                    style: TextStyle(
                      fontSize: 16,
                      fontWeight: FontWeight.w500,
                      color: Colors.white,
                    ),
                  ),
                  icon: const Icon(Icons.login, color: Colors.white),
                ),
              ),
            ],
          ),
        ),
      ),
    );
  }
}
