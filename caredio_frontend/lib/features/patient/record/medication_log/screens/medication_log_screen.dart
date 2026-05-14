import 'package:caredio_frontend/features/patient/record/widgets/record_date_picker.dart';
import 'package:caredio_frontend/features/patient/record/widgets/record_time_picker.dart';
import 'package:flutter/material.dart';
import 'package:flutter/cupertino.dart';
import 'package:flutter/services.dart';

class MedicationLogScreen extends StatefulWidget {
  const MedicationLogScreen({super.key});

  @override
  State<MedicationLogScreen> createState() => _MedicationLogScreenState();
}

class _MedicationLogScreenState extends State<MedicationLogScreen> {
  DateTime selectedDate = DateTime.now();

  TimeOfDay selectedTime = TimeOfDay.now();

  final List<String> units = ['밀리그램', '밀리리터', '그램'];
  int selectedUnitIndex = 0;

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
  void initState() {
    super.initState();
  }

  @override
  void dispose() {
    super.dispose();
  }

  @override
  Widget build(BuildContext context) {
    return Scaffold(
      appBar: AppBar(title: Text('복용 일지 기록')),
      body: Column(
        children: [
          Expanded(
            child: SingleChildScrollView(
              padding: const EdgeInsets.all(24),
              child: Column(
                children: [
                  Text('복용 날짜와 시간을 선택 해주세요.'),
                  RecordDatePicker(
                    selectedDate: selectedDate,
                    onDateChanged: (date) {
                      setState(() {
                        selectedDate = date;
                      });
                    },
                  ),

                  RecordTimePicker(
                    title: '복용 시간',
                    selectedTime: selectedTime,
                    onPressed: pickTime,
                  ),

                  SizedBox(height: 40),

                  Text('복용 약물은 무엇인가요?'),
                  TextField(
                    maxLines: 1,
                    minLines: 1,
                    keyboardType: TextInputType.multiline,
                    decoration: InputDecoration(
                      hintText: "ex)레베티라세탐",
                      border: OutlineInputBorder(),
                    ),
                  ),

                  SizedBox(height: 40),

                  Text('복용 당 용량은 얼마인가요?'),

                  Row(
                    crossAxisAlignment: CrossAxisAlignment.center,
                    children: [
                      // 1. 숫자 입력 칸
                      Expanded(
                        flex: 2,
                        child: TextField(
                          keyboardType: TextInputType.number,
                          inputFormatters: [
                            FilteringTextInputFormatter.digitsOnly,
                          ],
                          decoration: InputDecoration(
                            hintText: "복용량",
                            border: OutlineInputBorder(),
                            contentPadding: EdgeInsets.symmetric(
                              horizontal: 10,
                            ),
                          ),
                        ),
                      ),
                      SizedBox(width: 10),

                      // 단위 선택 슬롯 (카지노 슬롯 느낌)
                      Expanded(
                        flex: 1,
                        child: SizedBox(
                          height: 50, // 슬롯의 높이 조절
                          child: CupertinoPicker(
                            itemExtent: 30, // 각 아이템의 높이
                            onSelectedItemChanged: (int index) {
                              setState(() {
                                selectedUnitIndex = index;
                              });
                            },
                            children: units
                                .map(
                                  (unit) => Center(
                                    child: Text(
                                      unit,
                                      style: TextStyle(fontSize: 18),
                                    ),
                                  ),
                                )
                                .toList(),
                          ),
                        ),
                      ),
                    ],
                  ),

                  SizedBox(height: 40),

                  Text('메모하실 사항이 있으시다면 작성해주세요.'),
                  TextField(
                    maxLines: null,
                    minLines: 3,
                    keyboardType: TextInputType.multiline,
                    decoration: InputDecoration(
                      hintText: "빈 칸으로 두셔도 됩니다.",
                      border: OutlineInputBorder(),
                    ),
                  ),
                ],
              ),
            ),
          ),

          Padding(
            padding: const EdgeInsets.all(24),
            child: SizedBox(
              width: double.infinity,
              child: FilledButton(onPressed: () {}, child: Text('추가')),
            ),
          ),
        ],
      ),
    );
  }
}
