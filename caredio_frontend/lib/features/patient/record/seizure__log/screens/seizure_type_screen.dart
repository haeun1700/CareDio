import 'package:caredio_frontend/features/patient/record/seizure__log/layout/seizure_layout.dart';
import 'package:caredio_frontend/features/patient/record/seizure__log/providers/seizure_log_provider.dart';
import 'package:flutter/material.dart';
import 'package:flutter_riverpod/flutter_riverpod.dart';
import 'package:go_router/go_router.dart';

class SeizureTypeScreen extends ConsumerStatefulWidget {
  const SeizureTypeScreen({super.key});

  @override
  ConsumerState<SeizureTypeScreen> createState() => _SeizureTypeScreenState();
}

class _SeizureTypeScreenState extends ConsumerState<SeizureTypeScreen> {
  String? selectedType;

  final List<String> seizureTypes = ['경련성', '비경련성', '잘 모르겠음'];

  @override
  Widget build(BuildContext context) {
    return SeizureLayout(
      title: '발작 유형 기록',
      currentStep: 2,
      totalSteps: 5,

      onNext: () {
        if (selectedType == null) return;

        ref.read(seizureLogProvider.notifier).setSeizureType(selectedType!);

        context.push('/seizure-log/detail');
      },

      child: Column(
        crossAxisAlignment: CrossAxisAlignment.start,
        children: [
          const Center(
            child: Text(
              '어떤 형태의 발작이었나요?',
              style: TextStyle(fontSize: 22, fontWeight: FontWeight.bold),
            ),
          ),

          const SizedBox(height: 40),

          ...seizureTypes.map((type) {
            final isSelected = selectedType == type;

            return Padding(
              padding: const EdgeInsets.only(bottom: 16),

              child: InkWell(
                borderRadius: BorderRadius.circular(20),

                onTap: () {
                  setState(() {
                    selectedType = type;
                  });
                },

                child: AnimatedContainer(
                  duration: const Duration(milliseconds: 200),

                  width: double.infinity,

                  padding: const EdgeInsets.all(20),

                  decoration: BoxDecoration(
                    color: isSelected
                        ? Theme.of(context).colorScheme.primaryContainer
                        : Colors.white,

                    borderRadius: BorderRadius.circular(20),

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
                          type,
                          style: TextStyle(
                            fontSize: 18,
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
