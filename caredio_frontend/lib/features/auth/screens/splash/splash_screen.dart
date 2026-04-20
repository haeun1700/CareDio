import 'dart:io';
import 'package:flutter/material.dart';

import 'splash_desktop.dart';

class SplashScreen extends StatelessWidget {
  const SplashScreen({super.key});

  @override
  Widget build(BuildContext context) {
    if (Platform.isWindows) {
      return const SplashDesktop();
    } else {
      return Scaffold(
        backgroundColor: Colors.white,
        body: Center(
          child: Column(
            mainAxisSize: MainAxisSize.min,
            children: [
              Image.asset('assets/images/logo.png', width: 150),
              const SizedBox(height: 16), // 간격
              Text(
                'caredio mobile',
                style: Theme.of(context).textTheme.headlineLarge,
              ),
            ],
          ),
        ),
      );
    }
  }
}
