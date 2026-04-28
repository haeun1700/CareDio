import 'package:caredio_frontend/features/patient/patient_root_tab.dart';
import 'package:flutter/material.dart';

class LoginMobile extends StatelessWidget {
  const LoginMobile({super.key});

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

            SizedBox(
              width: 200,
              height: 48,
              child: ElevatedButton(
                onPressed: () {
                  // TODO: 로그인 로직 (Keycloak 연결)
                  Navigator.of(context).pushReplacement(
                    MaterialPageRoute(
                      builder: (context) => const PatientRootTab(),
                    ),
                  );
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
