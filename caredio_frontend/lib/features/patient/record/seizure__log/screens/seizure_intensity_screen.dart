import 'package:flutter/material.dart';
import 'package:caredio_frontend/features/patient/record/seizure__log/layout/seizure_layout.dart';
import 'package:go_router/go_router.dart';

class SeizureIntensityScreen extends StatelessWidget {
  const SeizureIntensityScreen({super.key});

  @override
  Widget build(BuildContext context) {
    return SeizureLayout(
      child: Container(),
      title: '발작 설명 기록',
      currentStep: 4,
      totalSteps: 7,
      onNext: () {
        context.go('/seizure-log/complete');
      },
    );
  }
}
