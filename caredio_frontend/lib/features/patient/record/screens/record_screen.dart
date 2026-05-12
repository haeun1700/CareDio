import 'package:caredio_frontend/theme/app_colors.dart';
import 'package:flutter/material.dart';

class RecordScreen extends StatefulWidget {
  const RecordScreen({super.key});

  @override
  State<RecordScreen> createState() => _RecordScreenState();
}

class _RecordScreenState extends State<RecordScreen> {
  bool isOpen = false;

  final DateTime today = DateTime.now();
  late int selectedDay;

  @override
  void initState() {
    super.initState();
    selectedDay = today.day;
  }

  @override
  Widget build(BuildContext context) {
    final days = List.generate(7, (index) => today.day - 5 + index);

    return Scaffold(
      backgroundColor: AppColors.primaryBackgroundColor,

      body: SafeArea(
        child: Padding(
          padding: const EdgeInsets.symmetric(horizontal: 24, vertical: 20),
          child: Column(
            crossAxisAlignment: CrossAxisAlignment.start,
            children: [
              const Text(
                '일지',
                style: TextStyle(fontSize: 32, fontWeight: FontWeight.bold),
              ),

              const SizedBox(height: 28),

              Row(
                children: [
                  const Text(
                    '<',
                    style: TextStyle(fontSize: 22, fontWeight: FontWeight.w600),
                  ),

                  const SizedBox(width: 14),

                  Text(
                    '${today.month}',
                    style: const TextStyle(
                      fontSize: 24,
                      fontWeight: FontWeight.bold,
                    ),
                  ),

                  const SizedBox(width: 14),

                  const Text(
                    '>',
                    style: TextStyle(fontSize: 22, fontWeight: FontWeight.w600),
                  ),
                ],
              ),

              const SizedBox(height: 24),

              Row(
                mainAxisAlignment: MainAxisAlignment.spaceBetween,
                children: days.map((day) {
                  final isFuture = day > today.day;
                  final isSelected = day == selectedDay;

                  return GestureDetector(
                    onTap: isFuture
                        ? null
                        : () {
                            setState(() {
                              selectedDay = day;
                            });
                          },
                    child: Container(
                      width: 42,
                      height: 42,
                      decoration: BoxDecoration(
                        shape: BoxShape.circle,
                        color: isSelected
                            ? AppColors.buttonBackgroundColor
                            : Colors.transparent,
                      ),
                      alignment: Alignment.center,
                      child: Text(
                        '$day',
                        style: TextStyle(
                          fontSize: 18,
                          fontWeight: FontWeight.bold,
                          color: isFuture
                              ? Colors.grey.shade400
                              : isSelected
                              ? Colors.white
                              : Colors.black,
                        ),
                      ),
                    ),
                  );
                }).toList(),
              ),
            ],
          ),
        ),
      ),

      floatingActionButton: Column(
        mainAxisSize: MainAxisSize.min,
        crossAxisAlignment: CrossAxisAlignment.end,
        children: [
          if (isOpen) ...[
            FloatingActionButton.extended(
              heroTag: 'seizure',
              backgroundColor: AppColors.primaryBackgroundColor,
              onPressed: () {},
              icon: const Icon(Icons.warning),
              label: const Text('발작'),
            ),

            const SizedBox(height: 12),

            FloatingActionButton.extended(
              heroTag: 'medicine',
              backgroundColor: AppColors.primaryBackgroundColor,
              onPressed: () {},
              icon: const Icon(Icons.medication),
              label: const Text('약물'),
            ),

            const SizedBox(height: 16),
          ],

          SizedBox(
            width: 80,
            height: 80,
            child: FloatingActionButton(
              backgroundColor: AppColors.buttonBackgroundColor,
              elevation: 2,
              shape: const CircleBorder(),
              onPressed: () {
                setState(() {
                  isOpen = !isOpen;
                });
              },
              child: Icon(
                isOpen ? Icons.close : Icons.add,
                size: 40,
                color: Colors.white,
              ),
            ),
          ),
        ],
      ),
    );
  }
}
