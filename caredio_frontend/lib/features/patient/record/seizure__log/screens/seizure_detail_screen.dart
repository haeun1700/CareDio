import 'package:caredio_frontend/features/patient/record/seizure__log/layout/seizure_layout.dart';
import 'package:flutter/material.dart';
import 'package:go_router/go_router.dart';

class SeizureDetailScreen extends StatelessWidget {
  const SeizureDetailScreen({super.key});

  @override
  Widget build(BuildContext context) {
    return SeizureLayout(
      child: Container(),
      title: '발작 상세 기록',
      currentStep: 3,
      totalSteps: 5,
      onNext: () {
        context.push('/seizure-log/description');
      },
    );
  }
}
