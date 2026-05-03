import 'package:caredio_frontend/features/doctor/model/patient_detail_model.dart';
import 'package:caredio_frontend/features/doctor/patient_detail/widgets/graph.dart';
import 'package:flutter/material.dart';
import 'dart:ui';
import 'package:dio/dio.dart';
import 'package:path/path.dart';
import 'dart:io';
import 'dart:convert';
import 'package:crypto/crypto.dart';
import 'package:caredio_frontend/shared/dio/dio_client.dart';
import 'package:file_picker/file_picker.dart';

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
                onPressed: () async {
                  // TODO: Handle CSV upload logic here

                  final result = await FilePicker.pickFiles(
                    type: FileType.custom,
                    allowedExtensions: ['csv', 'txt'],
                  );
                  if (result == null) {
                    // 사용자가 파일 선택 취소
                    print('파일 선택 취소됨');
                    return;
                  }

                  // 1. 세션 시작

                  print('세션 시작');
                  final sessionRes = await dio.post(
                    '/api/v1/session/start',
                    data: {
                      'patient_id': 3,
                      'fs': 250,
                      'upload_type': 'stream',
                      'batch_duration': 300,
                    },
                  );

                  print('세션 시작 응답: ${sessionRes.data}');

                  final filePath = result.files.single.path;

                  if (filePath == null) {
                    print('경로 없음 (웹/특정 환경)');
                    return;
                  }

                  // 2. 1초마다 10번 신호 전송
                  final lines = await File(filePath).readAsLines();
                  const chunkSize = 250; // fs=250이면 1초치 데이터
                  const totalChunks =
                      10; // 테스트용, 나중엔 (dataLines.length / chunkSize).ceil()
                  final sessionId = sessionRes.data['session_id'];
                  final start = DateTime.now();

                  for (int seq = 0; seq < totalChunks; seq++) {
                    final startIdx = seq * chunkSize;
                    final endIdx = (startIdx + chunkSize).clamp(
                      0,
                      lines.length,
                    );

                    final chunkCsv = lines.sublist(startIdx, endIdx).join('\n');
                    final bytes = utf8.encode(chunkCsv);
                    final hash = sha256.convert(bytes).toString();

                    final formData = FormData.fromMap({
                      'session_id': sessionId,
                      'seq_no': seq,
                      'start_at': DateTime.now().toUtc().toIso8601String(),
                      'duration': 1,
                      'file': MultipartFile.fromBytes(
                        bytes,
                        filename: 'chunk_$seq.csv',
                      ),
                      'hash': hash,
                    });

                    try {
                      final res = await dio.post(
                        '/api/v1/session/send',
                        data: formData,
                      );
                      print('seq $seq 성공 (${bytes.length} bytes): ${res.data}');
                      print(DateTime.now().difference(start));
                    } on DioError catch (e) {
                      print(
                        'seq $seq 실패: ${e.response?.statusCode} / ${e.response?.data}',
                      );
                      break;
                    }
                    await Future.delayed(const Duration(seconds: 1));
                  }

                  final endRes = await dio.post(
                    '/api/v1/session/finish',
                    data: {
                      'session_id': sessionRes.data['session_id'],
                      'final_seq_no': 9,
                    },
                  );
                  print('전송 완료 응답: ${endRes.data}');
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
