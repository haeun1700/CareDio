import 'package:caredio_frontend/features/auth/screens/login_screen.dart';
import 'package:caredio_frontend/features/doctor/patient_detail/screens/patient_detail.dart';
import 'package:caredio_frontend/features/doctor/patient_list/screens/patient_list_screen.dart';
import 'package:flutter/material.dart';
import 'package:go_router/go_router.dart';

final GoRouter appRouter = GoRouter(
  initialLocation: '/',
  routes: [
    GoRoute(path: '/', builder: (context, state) => const LoginScreen()),
    // ✅ /patients 경로 안에 자식으로 :id를 넣습니다.
    GoRoute(
      path: '/patients',
      builder: (context, state) => const PatientListScreen(),
      routes: [
        GoRoute(
          name: 'detail',
          path: ':id', // 주의: 여기서는 '/patients/:id'가 아니라 ':id'만 씁니다.
          builder: (context, state) {
            final id = state.pathParameters['id']!;
            return PatientDetailScreen(patientId: id);
          },
        ),
      ],
    ),
  ],
  errorBuilder: (context, state) {
    return Scaffold(
      appBar: AppBar(title: const Text("Page Not Found")),
      body: Center(
        child: Column(
          mainAxisAlignment: MainAxisAlignment.center,
          children: [
            Text("찾으려는 경로: ${state.uri}"), // 실제 어떤 URL로 요청했는지 출력
            Text("에러 내용: ${state.error}"),
            ElevatedButton(
              onPressed: () => context.go('/'),
              child: const Text("홈으로 돌아가기"),
            ),
          ],
        ),
      ),
    );
  },
);
