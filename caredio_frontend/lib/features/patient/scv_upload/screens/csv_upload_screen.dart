import 'package:caredio_frontend/features/doctor/model/patient_detail_model.dart';
import 'package:caredio_frontend/features/doctor/patient_detail/widgets/graph.dart';
import 'package:flutter/material.dart';

class CsvUploadScreen extends StatefulWidget {
  const CsvUploadScreen({super.key});

  @override
  State<CsvUploadScreen> createState() => _CsvUploadScreenState();
}

class _CsvUploadScreenState extends State<CsvUploadScreen> {
  bool isStarted = false;

  List<HrvData> myChartData = [
    HrvData(interval: "10:00~10:05", values: [50.0, 60.0, 70.0]),
    HrvData(interval: "10:05~10:10", values: [55.0, 65.0, 75.0]),
    HrvData(interval: "10:10~10:15", values: [48.0, 58.0, 68.0]),
  ];

  @override
  Widget build(BuildContext context) {
    return Padding(
      padding: const EdgeInsets.all(16.0),
      child: Column(
        children: [
          ElevatedButton.icon(
            style: ElevatedButton.styleFrom(
              padding: const EdgeInsets.symmetric(horizontal: 16, vertical: 12),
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
                  label: 'HRV 데이터 분석',
                  valueSelector: (HrvData d) => d.values,
                ),
                OutlinedButton(
                  onPressed: () {
                    setState(() {
                      isStarted = false;
                    });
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
    );
  }
}
