import 'package:caredio_frontend/theme/app_colors.dart';
import 'package:flutter/material.dart';
import 'package:go_router/go_router.dart';

class RecordScreen extends StatefulWidget {
  const RecordScreen({super.key});

  @override
  State<RecordScreen> createState() => _RecordScreenState();
}

class _RecordScreenState extends State<RecordScreen> {
  bool isOpen = false;

  bool isrecord = true;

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
          padding: const EdgeInsets.symmetric(horizontal: 24, vertical: 10),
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
                  GestureDetector(
                    onTap: () {},
                    child: Text(
                      '<',
                      style: TextStyle(
                        fontSize: 22,
                        fontWeight: FontWeight.w600,
                      ),
                    ),
                  ),

                  const SizedBox(width: 14),

                  Text(
                    '${today.month}월',
                    style: const TextStyle(
                      fontSize: 24,
                      fontWeight: FontWeight.bold,
                    ),
                  ),
                ],
              ),

              const SizedBox(height: 24),

              Row(
                mainAxisAlignment: MainAxisAlignment.spaceBetween,
                children: days.map((day) {
                  final date = DateTime(today.year, today.month, day);
                  final weekDays = ['일', '월', '화', '수', '목', '금', '토'];
                  final dayName = weekDays[date.weekday % 7];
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
                      height: 60,

                      alignment: Alignment.center,
                      child: Column(
                        children: [
                          Text('$dayName', style: TextStyle(fontSize: 12)),
                          SizedBox(height: 10),
                          Container(
                            width: 30,
                            height: 30,
                            alignment: Alignment.center,
                            decoration: BoxDecoration(
                              shape: BoxShape.circle,
                              color: isSelected
                                  ? AppColors.buttonBackgroundColor
                                  : Colors.transparent,
                            ),
                            child: Text(
                              '$day',
                              style: TextStyle(
                                fontSize: 16,
                                fontWeight: FontWeight.bold,
                                color: isFuture
                                    ? Colors.grey.shade400
                                    : isSelected
                                    ? Colors.white
                                    : Colors.black,
                              ),
                            ),
                          ),
                        ],
                      ),
                    ),
                  );
                }).toList(),
              ),

              const SizedBox(height: 24),

              if (isrecord) ...[
                Column(
                  children: [
                    Container(
                      padding: const EdgeInsets.all(20.0),
                      decoration: BoxDecoration(
                        color: Colors.white,
                        borderRadius: BorderRadius.circular(12.0), // 테두리 둥글게
                      ),

                      child: Row(
                        children: [
                          Row(
                            children: [
                              Text('15:50'),
                              SizedBox(width: 10),
                              Text('발작'),
                            ],
                          ),

                          Spacer(),
                          Icon(Icons.bolt),
                        ],
                      ),
                    ),
                    SizedBox(height: 12),
                    Container(
                      padding: const EdgeInsets.all(20.0),
                      decoration: BoxDecoration(
                        color: Colors.white,
                        borderRadius: BorderRadius.circular(12.0), // 테두리 둥글게
                      ),

                      child: Row(
                        children: [
                          Row(
                            children: [
                              Text('16:00'),
                              SizedBox(width: 10),
                              Text('복약'),
                            ],
                          ),

                          Spacer(),
                          Icon(Icons.medication),
                        ],
                      ),
                    ),
                  ],
                ),
              ] else ...[
                Text('데이터 없음'),
              ],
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
              onPressed: () {
                context.push('/seizure-log/datetime');
              },
              icon: const Icon(Icons.bolt),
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
