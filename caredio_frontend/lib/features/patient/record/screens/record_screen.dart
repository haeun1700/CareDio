import 'package:caredio_frontend/features/patient/record/models/diary_model.dart';
import 'package:caredio_frontend/features/patient/record/widgets/record_date_picker.dart';
import 'package:caredio_frontend/shared/dio/dio_client.dart';
import 'package:caredio_frontend/theme/app_colors.dart';
import 'package:dio/dio.dart';
import 'package:flutter/material.dart';
import 'package:go_router/go_router.dart';
import 'package:intl/intl.dart';
import 'package:pdf/pdf.dart';
import 'package:pdf/widgets.dart' as pw;
import 'package:printing/printing.dart';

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

  DateTime selectedDate = DateTime.now();

  Future<void> fetchDiaryEntries() async {
    final String year = selectedDate.year.toString();
    final String month = selectedDate.month.toString().padLeft(2, '0');
    final String day = selectedDate.day.toString().padLeft(2, '0');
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

  Future<void> _generateAndPrintPdf() async {
    final pdf = pw.Document();

    // 한글 폰트 적용 (중요: PDF는 기본적으로 한글을 지원하지 않으므로 폰트 데이터가 필요합니다)
    final font = await PdfGoogleFonts.nanumGothicRegular();

    pdf.addPage(
      pw.Page(
        build: (pw.Context context) {
          return pw.Center(
            child: pw.Text(
              '보고서 내용',
              style: pw.TextStyle(font: font, fontSize: 40),
            ),
          );
        },
      ),
    );

    // 1. 바로 프린트하거나 PDF 미리보기 창 띄우기
    await Printing.layoutPdf(
      onLayout: (PdfPageFormat format) async => pdf.save(),
    );
  }

  @override
  void initState() {
    super.initState();
    selectedDate = today;

    fetchDiaryEntries();
  }

  @override
  Widget build(BuildContext context) {
    final days = List.generate(7, (index) {
      final base = selectedDate.subtract(const Duration(days: 5));
      return base.add(Duration(days: index));
    });

    return Scaffold(
      backgroundColor: AppColors.primaryBackgroundColor,

      body: SafeArea(
        child: Padding(
          padding: const EdgeInsets.symmetric(horizontal: 24),
          child: Column(
            crossAxisAlignment: CrossAxisAlignment.start,
            children: [
              Text('일지', style: Theme.of(context).textTheme.headlineMedium),

              const SizedBox(height: 28),

              Row(
                children: [
                  GestureDetector(
                    onTap: () async {
                      final picked = await showDialog<DateTime>(
                        context: context,
                        builder: (context) {
                          return Dialog(
                            child: RecordDatePicker(
                              selectedDate: selectedDate,
                              onDateChanged: (date) {
                                Navigator.pop(context, date);
                              },
                            ),
                          );
                        },
                      );

                      if (picked != null) {
                        setState(() {
                          selectedDate = picked;
                        });
                        fetchDiaryEntries();
                      }
                    },
                    child: Text(
                      '< ${selectedDate.year}년 ${selectedDate.month}월',
                      style: TextStyle(
                        fontSize: 22,
                        fontWeight: FontWeight.w600,
                      ),
                    ),
                  ),

                  Spacer(),

                  GestureDetector(
                    onTap: () {
                      _generateAndPrintPdf();
                    },
                    child: Row(
                      children: [Icon(Icons.assessment, size: 28), Text('보고서')],
                    ),
                  ),
                ],
              ),

              const SizedBox(height: 24),

              Row(
                mainAxisAlignment: MainAxisAlignment.spaceBetween,
                children: days.map((date) {
                  final dayName = DateFormat.E('ko_KR').format(date);

                  final isFuture = date.isAfter(DateTime.now());
                  final isSelected =
                      date.year == selectedDate.year &&
                      date.month == selectedDate.month &&
                      date.day == selectedDate.day;

                  return GestureDetector(
                    onTap: isFuture
                        ? null
                        : () {
                            setState(() {
                              selectedDate = date;
                            });
                            fetchDiaryEntries();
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
                              '${date.day}',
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
