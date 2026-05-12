import 'package:caredio_frontend/features/patient/record/seizure__log/layout/seizure_layout.dart';
import 'package:flutter/material.dart';
import 'package:go_router/go_router.dart';

class SeizureDatetimeScreen extends StatelessWidget {
  const SeizureDatetimeScreen({super.key});

  @override
  Widget build(BuildContext context) {
    return SeizureLayout(
      child: Container(),
      title: '발작 일지 날짜 기록',
      currentStep: 1,
      totalSteps: 5,
      onNext: () {
        context.push('/seizure-log/type');
      },
    );
  }
}
