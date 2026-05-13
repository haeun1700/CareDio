import 'package:caredio_frontend/features/patient/record/seizure__log/layout/seizure_layout.dart';
import 'package:flutter/material.dart';
import 'package:go_router/go_router.dart';

class SeizureDescriptionScreen extends StatefulWidget {
  const SeizureDescriptionScreen({super.key});

  @override
  State<SeizureDescriptionScreen> createState() =>
      _SeizureDescriptionScreenState();
}

class _SeizureDescriptionScreenState extends State<SeizureDescriptionScreen> {
  final TextEditingController descriptionController = TextEditingController();

  @override
  void dispose() {
    descriptionController.dispose();
    super.dispose();
  }

  @override
  Widget build(BuildContext context) {
    return SeizureLayout(
      title: '발작 설명 기록',
      currentStep: 6,
      totalSteps: 7,

      onNext: () {
        context.go('/seizure-log/complete');
      },

      child: Column(
        crossAxisAlignment: CrossAxisAlignment.start,
        children: [
          const Center(
            child: Text(
              '발작에 대해 설명해주세요.',
              style: TextStyle(fontSize: 22, fontWeight: FontWeight.bold),
            ),
          ),

          const SizedBox(height: 12),

          const Center(
            child: Text(
              '기억나는 상황이나 증상을 자유롭게 작성해주세요',
              textAlign: TextAlign.center,
              style: TextStyle(fontSize: 14, color: Colors.grey),
            ),
          ),

          const SizedBox(height: 32),

          TextField(
            controller: descriptionController,
            maxLines: 10,
            minLines: 8,
            textInputAction: TextInputAction.newline,

            decoration: InputDecoration(
              hintText:
                  '예:\n'
                  '갑자기 멍해졌고 약 1분 정도 반응이 없었습니다.\n'
                  '이후 팔과 다리에 경련이 나타났습니다.',

              alignLabelWithHint: true,

              border: OutlineInputBorder(
                borderRadius: BorderRadius.circular(20),
              ),

              contentPadding: const EdgeInsets.all(20),
            ),
          ),
        ],
      ),
    );
  }
}
