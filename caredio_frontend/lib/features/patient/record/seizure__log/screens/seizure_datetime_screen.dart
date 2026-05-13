import 'package:caredio_frontend/features/patient/record/seizure__log/layout/seizure_layout.dart';
import 'package:caredio_frontend/features/patient/record/seizure__log/providers/seizure_log_provider.dart';
import 'package:flutter/material.dart';
import 'package:flutter_riverpod/flutter_riverpod.dart';
import 'package:go_router/go_router.dart';

class SeizureDatetimeScreen extends ConsumerStatefulWidget {
  const SeizureDatetimeScreen({super.key});

  @override
  ConsumerState<SeizureDatetimeScreen> createState() =>
      _SeizureDatetimeScreenState();
}

class _SeizureDatetimeScreenState extends ConsumerState<SeizureDatetimeScreen> {
  DateTime selectedDate = DateTime.now();

  TimeOfDay selectedTime = TimeOfDay.now();

  final TextEditingController durationController = TextEditingController();

  @override
  void dispose() {
    durationController.dispose();
    super.dispose();
  }

  Future<void> pickDate() async {
    final picked = await showDatePicker(
      context: context,
      initialDate: selectedDate,
      firstDate: DateTime(2020),
      lastDate: DateTime.now(),
    );

    if (picked != null) {
      setState(() {
        selectedDate = picked;
      });
    }
  }

  Future<void> pickTime() async {
    final picked = await showTimePicker(
      context: context,
      initialTime: selectedTime,
    );

    if (picked != null) {
      setState(() {
        selectedTime = picked;
      });
    }
  }

  @override
  Widget build(BuildContext context) {
    return SeizureLayout(
      title: '발작 일지 날짜 기록',
      currentStep: 1,
      totalSteps: 7,

      onNext: () {
        final dateTime = DateTime(
          selectedDate.year,
          selectedDate.month,
          selectedDate.day,
          selectedTime.hour,
          selectedTime.minute,
        );

        final duration = int.tryParse(durationController.text) ?? 0;

        final notifier = ref.read(seizureLogProvider.notifier);

        notifier.setDateTime(dateTime);
        notifier.setDuration(duration);

        context.push('/seizure-log/type');
      },

      child: Column(
        crossAxisAlignment: CrossAxisAlignment.start,
        children: [
          Center(
            child: const Text(
              '언제 일어났나요?',
              style: TextStyle(fontSize: 18, fontWeight: FontWeight.bold),
            ),
          ),

          const SizedBox(height: 12),

          CalendarDatePicker(
            initialDate: selectedDate,
            firstDate: DateTime(2020),
            lastDate: DateTime.now(),

            onDateChanged: (date) {
              setState(() {
                selectedDate = date;
              });
            },
          ),

          const SizedBox(height: 32),

          Row(
            children: [
              const Text(
                '시작 시간',
                style: TextStyle(fontSize: 18, fontWeight: FontWeight.bold),
              ),
              Spacer(),
              SizedBox(
                child: OutlinedButton(
                  onPressed: pickTime,
                  child: Text(
                    '${selectedTime.hour.toString().padLeft(2, '0')}:${selectedTime.minute.toString().padLeft(2, '0')}',
                  ),
                ),
              ),
            ],
          ),

          const SizedBox(height: 32),
          Row(
            children: [
              const Text(
                '지속 시간(초)',
                style: TextStyle(fontSize: 18, fontWeight: FontWeight.bold),
              ),
              Spacer(),
              SizedBox(
                width: 120,
                child: TextField(
                  controller: durationController,
                  keyboardType: TextInputType.number,
                  decoration: const InputDecoration(
                    border: OutlineInputBorder(),
                    hintText: '예: 120',
                  ),
                ),
              ),
            ],
          ),
        ],
      ),
    );
  }
}
