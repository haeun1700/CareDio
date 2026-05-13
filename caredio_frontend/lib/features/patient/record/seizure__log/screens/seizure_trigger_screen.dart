import 'package:flutter/material.dart';
import 'package:go_router/go_router.dart';
import 'package:caredio_frontend/features/patient/record/seizure__log/layout/seizure_layout.dart';

class SeizureTriggerScreen extends StatelessWidget {
  const SeizureTriggerScreen({super.key});

  @override
  Widget build(BuildContext context) {
    return SeizureLayout(
      child: Container(),
      title: '발작 트리거 기록',
      currentStep: 5,
      totalSteps: 7,
      onNext: () {
        context.go('/seizure-log/description');
      },
    );
  }
}
