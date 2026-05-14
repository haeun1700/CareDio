import 'package:caredio_frontend/features/patient/record/models/diary_model.dart';
import 'package:caredio_frontend/shared/dio/dio_client.dart';
import 'package:caredio_frontend/theme/app_colors.dart';
import 'package:dio/dio.dart';
import 'package:flutter/material.dart';
import 'package:go_router/go_router.dart';

class RecordScreen extends StatefulWidget {
  const RecordScreen({super.key});

  @override
  State<RecordScreen> createState() => _RecordScreenState();
}

class _RecordScreenState extends State<RecordScreen> {
  bool isOpen = false;
  // 실제 데이터가 있는지 여부를 관리할 변수
  bool isrecord = false;
  List<DiaryEntry> diaryEntries = []; // 파싱된 데이터를 담을 리스트

  final DateTime today = DateTime.now();
  late int selectedDay;

  Future<void> fetchDiaryEntries() async {
    final String year = today.year.toString();
    final String month = today.month.toString().padLeft(2, '0');
    final String day = selectedDay.toString().padLeft(2, '0');
    final String formattedDate = "$year-$month-$day";

    try {
      final response = await dio.get(
        '/api/v1/diary/search',
        queryParameters: {'date': formattedDate},
      );

      if (response.statusCode == 200) {
        final data = response.data['data'];
        final List<DiaryEntry> fetchedList = [];

        // 1. 발작(seizureDiaries) 데이터 파싱
        for (var item in data['seizureDiaries']) {
          DateTime startAt = DateTime.parse(item['start_at']);

          fetchedList.add(
            DiaryEntry(
              id: item['seizureDiary_id'],

              diaryType: 'seizure',

              time:
                  "${startAt.hour.toString().padLeft(2, '0')}:${startAt.minute.toString().padLeft(2, '0')}",

              type: '발작',

              icon: Icons.bolt,
            ),
          );
        }

        for (var item in data['medicines']) {
          DateTime takenAt = DateTime.parse(item['taken_at']);

          fetchedList.add(
            DiaryEntry(
              id: item['medicineDiary_id'],

              diaryType: 'medicine',

              time:
                  "${takenAt.hour.toString().padLeft(2, '0')}:${takenAt.minute.toString().padLeft(2, '0')}",

              type: '약물',

              icon: Icons.medication,
            ),
          );
        }

        setState(() {
          diaryEntries = fetchedList;
          isrecord = diaryEntries.isNotEmpty;
        });
      }
    } on DioError catch (e) {
      // DioError는 최신버전에서 DioException으로 변경됨
      debugPrint('Dio Error: ${e.message}');
    } catch (e) {
      debugPrint('Unexpected Error: $e');
    }
  }

  @override
  void initState() {
    super.initState();
    selectedDay = today.day;

    fetchDiaryEntries();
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
                              fetchDiaryEntries();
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
                  children: diaryEntries.map((entry) {
                    return GestureDetector(
                      onTap: () async {
                        if (entry.diaryType == 'seizure') {
                          final deletedSeizure = await context.push(
                            '/diary/seizure/${entry.id}',
                          );

                          if (deletedSeizure == true) {
                            fetchDiaryEntries();
                          }
                        }

                        if (entry.diaryType == 'medicine') {
                          final deletedMedicine = await context.push(
                            '/diary/medicine/${entry.id}',
                          );
                          if (deletedMedicine == true) {
                            fetchDiaryEntries();
                          }
                        }
                      },
                      child: Padding(
                        padding: const EdgeInsets.only(bottom: 12.0),
                        child: Container(
                          padding: const EdgeInsets.all(20.0),
                          decoration: BoxDecoration(
                            color: Colors.white,
                            borderRadius: BorderRadius.circular(12.0),
                          ),
                          child: Row(
                            children: [
                              Text(
                                entry.time,
                                style: const TextStyle(
                                  fontWeight: FontWeight.w500,
                                ),
                              ),
                              const SizedBox(width: 10),
                              Text(
                                entry.type,
                                style: const TextStyle(
                                  fontWeight: FontWeight.bold,
                                ),
                              ),
                              const Spacer(),
                              Icon(
                                entry.icon,
                                color: AppColors.buttonBackgroundColor,
                              ),
                            ],
                          ),
                        ),
                      ),
                    );
                  }).toList(),
                ),
              ] else ...[
                const Center(
                  child: Padding(
                    padding: EdgeInsets.only(top: 40),
                    child: Text(
                      '기록된 데이터가 없습니다.',
                      style: TextStyle(color: Colors.grey),
                    ),
                  ),
                ),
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
              onPressed: () {
                context.push('/medication-log');
              },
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
