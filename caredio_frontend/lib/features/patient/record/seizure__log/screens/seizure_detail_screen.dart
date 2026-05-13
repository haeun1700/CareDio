import 'package:caredio_frontend/features/patient/record/seizure__log/layout/seizure_layout.dart';
import 'package:caredio_frontend/features/patient/record/seizure__log/providers/seizure_log_provider.dart';
import 'package:flutter/material.dart';
import 'package:flutter_riverpod/flutter_riverpod.dart';
import 'package:go_router/go_router.dart';

class SeizureDetailScreen extends ConsumerStatefulWidget {
  const SeizureDetailScreen({super.key});

  @override
  ConsumerState<SeizureDetailScreen> createState() =>
      _SeizureDetailScreenState();
}

class _SeizureDetailScreenState extends ConsumerState<SeizureDetailScreen> {
  String? selectedDetail;

  final List<String> seizureDetails = [
    '부분 발작',
    '강직-간대 발작',
    '부분 → 강직-간대 진행',
    '결신 발작',
    '근간대 발작',
    '간대 발작',
    '강직 발작',
    '무긴장 발작',
    '확실하지 않음',
    '기타',
  ];

  @override
  Widget build(BuildContext context) {
    return SeizureLayout(
      title: '발작 상세 기록',
      currentStep: 3,
      totalSteps: 5,

      onNext: () {
        if (selectedDetail == null) return;

        ref.read(seizureLogProvider.notifier).setDetail(selectedDetail!);

        context.push('/seizure-log/description');
      },

      child: Column(
        crossAxisAlignment: CrossAxisAlignment.start,
        children: [
          const Center(
            child: Text(
              '어떤 증상이 나타났나요?',
              style: TextStyle(fontSize: 22, fontWeight: FontWeight.bold),
            ),
          ),

          const SizedBox(height: 32),

          Wrap(
            spacing: 12,
            runSpacing: 12,

            children: seizureDetails.map((detail) {
              final isSelected = selectedDetail == detail;

              return GestureDetector(
                onTap: () {
                  setState(() {
                    selectedDetail = detail;
                  });
                },

                child: AnimatedContainer(
                  duration: const Duration(milliseconds: 200),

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
                        detail,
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
