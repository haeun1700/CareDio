import 'package:flutter/material.dart';

class SplashDesktop extends StatelessWidget {
  const SplashDesktop({super.key});

  @override
  Widget build(BuildContext context) {
    return Scaffold(
      backgroundColor: Colors.white,
      body: Center(
        child: Column(
          mainAxisSize: MainAxisSize.min,
          children: [
            Image.asset('assets/images/logo.png', width: 150),
            Text(
              'caredio',
              style: Theme.of(
                context,
              ).textTheme.headlineLarge?.copyWith(color: Color(0xFFDC5D5D)),
            ),
          ],
        ),
      ),
    );
  }
}
