import 'package:caredio_frontend/features/patient/record/seizure__log/providers/seizure_log_provider.dart';
import 'package:flutter/material.dart';
import 'package:go_router/go_router.dart';
import 'package:caredio_frontend/features/patient/record/seizure__log/layout/seizure_layout.dart';
import 'package:flutter_riverpod/flutter_riverpod.dart';

class SeizureTriggerScreen extends ConsumerStatefulWidget {
  const SeizureTriggerScreen({super.key});

  @override
  ConsumerState<SeizureTriggerScreen> createState() =>
      _SeizureTriggerScreenState();
}

class _SeizureTriggerScreenState extends ConsumerState<SeizureTriggerScreen> {
  final Set<String> selectedTriggers = {};

  final List<String> triggers = [
    '알코올',
    '에너지 음료',
    '약물',
    '복용 누락',
    '깜박이는 조명',
    '스트레스',
    '수면 부족',
    '불안',
    '질병',
    '고열',
    '더위',
    '추위',
    '월경',
    '큰 소음',
    '두려움',
    '놀람',
    '과로',
    '굶주림',
    '확실하지 않음',
  ];

  void toggleTrigger(String trigger) {
    setState(() {
      if (selectedTriggers.contains(trigger)) {
        selectedTriggers.remove(trigger);
      } else {
        selectedTriggers.add(trigger);
      }
    });
  }

  @override
  Widget build(BuildContext context) {
    return SeizureLayout(
      title: '발작 트리거 기록',
      header: '잠재적인 트리거가 있었나요?',
      currentStep: 5,
      totalSteps: 7,

      onNext: () {
        ref.read(seizureLogProvider.notifier).setTrigger(selectedTriggers!);
        context.push('/seizure-log/description');
      },

      child: Column(
        crossAxisAlignment: CrossAxisAlignment.start,
        children: [
          const SizedBox(height: 12),

          const Center(
            child: Text(
              '여러 개를 선택할 수 있어요',
              style: TextStyle(fontSize: 14, color: Colors.grey),
            ),
          ),

          const SizedBox(height: 32),

          Wrap(
            spacing: 12,
            runSpacing: 12,

            children: triggers.map((trigger) {
              final isSelected = selectedTriggers.contains(trigger);

              return GestureDetector(
                onTap: () => toggleTrigger(trigger),

                child: AnimatedContainer(
                  duration: const Duration(milliseconds: 180),

                  padding: const EdgeInsets.symmetric(
                    horizontal: 18,
                    vertical: 14,
                  ),

                  decoration: BoxDecoration(
                    color: isSelected
                        ? Theme.of(context).colorScheme.primaryContainer
                        : Colors.white,

                    borderRadius: BorderRadius.circular(999),

                    border: Border.all(
                      color: isSelected
                          ? Theme.of(context).colorScheme.primary
                          : Colors.grey.shade300,

                      width: 2,
                    ),
                  ),

                  child: Row(
                    mainAxisSize: MainAxisSize.min,
                    children: [
                      Text(
                        trigger,
                        style: TextStyle(
                          fontSize: 16,
                          fontWeight: FontWeight.w600,

                          color: isSelected
                              ? Theme.of(context).colorScheme.primary
                              : Colors.black,
                        ),
                      ),

                      if (isSelected) ...[
                        const SizedBox(width: 8),

                        Icon(
                          Icons.check_circle,
                          size: 18,
                          color: Theme.of(context).colorScheme.primary,
                        ),
                      ],
                    ],
                  ),
                ),
              );
            }).toList(),
          ),
        ],
      ),
    );
  }
}
