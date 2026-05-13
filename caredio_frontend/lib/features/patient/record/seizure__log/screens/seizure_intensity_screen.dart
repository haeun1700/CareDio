import 'package:caredio_frontend/features/patient/record/seizure__log/layout/seizure_layout.dart';
import 'package:flutter/material.dart';
import 'package:go_router/go_router.dart';

class SeizureIntensityScreen extends StatefulWidget {
  const SeizureIntensityScreen({super.key});

  @override
  State<SeizureIntensityScreen> createState() => _SeizureIntensityScreenState();
}

class _SeizureIntensityScreenState extends State<SeizureIntensityScreen> {
  String? selectedIntensity;

  final List<String> intensities = ['가벼움', '중간', '심함', '확실하지 않음'];

  @override
  Widget build(BuildContext context) {
    return SeizureLayout(
      title: '발작 강도 기록',
      currentStep: 4,
      totalSteps: 7,

      onNext: () {
        if (selectedIntensity == null) return;

        context.push('/seizure-log/trigger');
      },

      child: Column(
        crossAxisAlignment: CrossAxisAlignment.start,
        children: [
          const Center(
            child: Text(
              '얼마나 강렬했나요?',
              style: TextStyle(fontSize: 22, fontWeight: FontWeight.bold),
            ),
          ),

          const SizedBox(height: 32),

          ...intensities.map((intensity) {
            final isSelected = selectedIntensity == intensity;

            return Padding(
              padding: const EdgeInsets.only(bottom: 14),

              child: InkWell(
                borderRadius: BorderRadius.circular(16),

                onTap: () {
                  setState(() {
                    selectedIntensity = intensity;
                  });
                },

                child: AnimatedContainer(
                  duration: const Duration(milliseconds: 200),

                  width: double.infinity,

                  padding: const EdgeInsets.symmetric(
                    horizontal: 20,
                    vertical: 18,
                  ),

                  decoration: BoxDecoration(
                    color: isSelected
                        ? Theme.of(context).colorScheme.primaryContainer
                        : Colors.white,

                    borderRadius: BorderRadius.circular(16),

                    border: Border.all(
                      color: isSelected
                          ? Theme.of(context).colorScheme.primary
                          : Colors.grey.shade300,

                      width: 2,
                    ),
                  ),

                  child: Row(
                    children: [
                      Expanded(
                        child: Text(
                          intensity,
                          style: TextStyle(
                            fontSize: 17,
                            fontWeight: FontWeight.w600,

                            color: isSelected
                                ? Theme.of(context).colorScheme.primary
                                : Colors.black,
                          ),
                        ),
                      ),

                      if (isSelected)
                        Icon(
                          Icons.check_circle,
                          color: Theme.of(context).colorScheme.primary,
                        ),
                    ],
                  ),
                ),
              ),
            );
          }),
        ],
      ),
    );
  }
}
