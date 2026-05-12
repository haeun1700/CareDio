import 'package:caredio_frontend/features/patient/record/seizure__log/layout/seizure_layout.dart';
import 'package:flutter/material.dart';
import 'package:go_router/go_router.dart';

class SeizureTypeScreen extends StatelessWidget {
  const SeizureTypeScreen({super.key});

  @override
  Widget build(BuildContext context) {
    return SeizureLayout(
      child: Container(),
      title: '발작 유형 기록',
      currentStep: 2,
      totalSteps: 5,
      onNext: () {
        context.push('/seizure-log/detail');
      },
    );
  }
}
