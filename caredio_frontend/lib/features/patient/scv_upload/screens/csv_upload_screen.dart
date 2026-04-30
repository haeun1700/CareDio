import 'package:caredio_frontend/features/doctor/model/patient_detail_model.dart';
import 'package:caredio_frontend/features/doctor/patient_detail/widgets/graph.dart';
import 'package:flutter/material.dart';
import 'dart:ui';

class CsvUploadScreen extends StatefulWidget {
  const CsvUploadScreen({super.key});

  @override
  State<CsvUploadScreen> createState() => _CsvUploadScreenState();
}

class _CsvUploadScreenState extends State<CsvUploadScreen> {
  bool isStarted = false;

  List<HrvData> myChartData = [
    HrvData(interval: "0~5", values: [50.0]),
    HrvData(interval: "5~10", values: [55.0]),
    HrvData(interval: "10~15", values: [48.0]),
    HrvData(interval: "15~20", values: [60.0]),
    HrvData(interval: "20~25", values: [52.0]),
    HrvData(interval: "25~30", values: [58.0]),
  ];

  @override
  Widget build(BuildContext context) {
    return Padding(
      padding: const EdgeInsets.symmetric(horizontal: 16.0),
      child: ScrollConfiguration(
        behavior: ScrollConfiguration.of(context).copyWith(scrollbars: false),
        child: SingleChildScrollView(
          child: Column(
            children: [
              ElevatedButton.icon(
                style: ElevatedButton.styleFrom(
                  padding: const EdgeInsets.symmetric(horizontal: 16),
                ),
                onPressed: () {
                  // TODO: Handle CSV upload logic here
                },
                icon: const Icon(Icons.upload_file),
                label: const Text("Choose File"),
              ),
              const SizedBox(height: 20),
              Text(
                "ECG-2026-04-29.csv",
                style: TextStyle(fontSize: 16, color: Colors.grey[600]),
              ),
              const SizedBox(height: 20),
              if (isStarted)
                Column(
                  children: [
                    Stack(
                      alignment: Alignment.center, // 자식 위젯들을 가운데로 정렬
                      children: [
                        SizedBox(
                          width: 100,
                          height: 100,
                          child: CircularProgressIndicator(
                            value: 0.7, // 0.0 ~ 1.0 사이의 값 (70%)
                            strokeWidth: 8.0, // 선 두께
                            backgroundColor: Colors.grey[200],
                            color: Colors.blue,
                          ),
                        ),
                        const Text(
                          '70%',
                          style: TextStyle(
                            fontSize: 20,
                            fontWeight: FontWeight.bold,
                          ),
                        ),
                      ],
                    ),
                    const SizedBox(height: 20),
                    Graph(
                      data: myChartData,
                      label: 'ecg 데이터 분석',
                      valueSelector: (HrvData d) => d.values,
                    ),
                    OutlinedButton(
                      onPressed: () {
                        _showUploadStopDialog(context);
                      },
                      style: OutlinedButton.styleFrom(
                        padding: const EdgeInsets.symmetric(
                          horizontal: 16,
                          vertical: 12,
                        ),
                        foregroundColor: Colors.red,
                      ),
                      child: const Text("stop"),
                    ),
                  ],
                )
              else
                OutlinedButton(
                  onPressed: () {
                    setState(() {
                      isStarted = true;
                    });
                  },
                  style: OutlinedButton.styleFrom(
                    padding: const EdgeInsets.symmetric(
                      horizontal: 16,
                      vertical: 12,
                    ),
                  ),
                  child: const Text("start"),
                ),
            ],
          ),
        ),
      ),
    );
  }

  void _showUploadStopDialog(BuildContext context) {
    showDialog(
      context: context,
      barrierDismissible: true,
      builder: (BuildContext context) {
        return BackdropFilter(
          filter: ImageFilter.blur(sigmaX: 5, sigmaY: 5),
          child: AlertDialog(
            contentPadding: const EdgeInsets.fromLTRB(24, 20, 24, 0),
            title: const Row(
              children: [
                Icon(Icons.warning_amber_rounded, color: Colors.redAccent),
                SizedBox(width: 10),
                Text('전송 중단'),
              ],
            ),
            content: const Text('데이터 전송을 중단하시겠습니까?'),
            actions: [
              TextButton(
                onPressed: () => Navigator.of(context).pop(), // 창 닫기
                child: const Text('취소', style: TextStyle(color: Colors.grey)),
              ),
              ElevatedButton(
                onPressed: () {
                  // TODO: 데이터 분석 중단 로직
                  Navigator.of(context).pop();
                  setState(() {
                    isStarted = false;
                  });
                },
                style: ElevatedButton.styleFrom(
                  backgroundColor: Colors.redAccent,
                  foregroundColor: Colors.white,
                ),
                child: const Text('확인'),
              ),
            ],
          ),
        );
      },
    );
  }
}
