import 'package:flutter/material.dart';
import 'package:go_router/go_router.dart';

class LoginDesktop extends StatelessWidget {
  const LoginDesktop({super.key});

  @override
  Widget build(BuildContext context) {
    return Scaffold(
      backgroundColor: Colors.white,
      body: Center(
        child: Column(
          mainAxisSize: MainAxisSize.min,
          children: [
            Image.asset('assets/images/logo.png', width: 150),
            const SizedBox(height: 16),
            Text(
              'caredio',
              style: Theme.of(context).textTheme.headlineLarge?.copyWith(
                color: const Color(0xFFDC5D5D),
              ),
            ),
            const SizedBox(height: 32),

            // ✅ 로그인 버튼
            SizedBox(
              width: 200, // 데스크탑이라 버튼 넓이 고정 추천
              height: 48,
              child: ElevatedButton(
                onPressed: () {
                  // TODO: 로그인 로직 (Keycloak 연결)
                  context.go('/patients');
                },
                style: ElevatedButton.styleFrom(
                  shape: RoundedRectangleBorder(
                    borderRadius: BorderRadius.circular(8),
                  ),
                ),
                child: const Text(
                  '로그인',
                  style: TextStyle(fontSize: 16, fontWeight: FontWeight.w500),
                ),
              ),
            ),
          ],
        ),
      ),
    );
  }
}
