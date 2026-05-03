import 'package:caredio_frontend/features/doctor/model/patient_detail_model.dart';
import 'package:caredio_frontend/features/doctor/patient_detail/widgets/graph.dart';
import 'package:flutter/material.dart';
import 'dart:ui';
import 'package:dio/dio.dart';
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
  String? selectedFileName; // 선택된 파일명을 저장할 변수
  double uploadProgress = 0.0; // 진행률 상태 (0.0 ~ 1.0)

  List<HrvData> myChartData = [
    HrvData(interval: "0~5", values: [50.0]),
    HrvData(interval: "5~10", values: [55.0]),
    HrvData(interval: "10~15", values: [48.0]),
    HrvData(interval: "15~20", values: [60.0]),
    HrvData(interval: "20~25", values: [52.0]),
    HrvData(interval: "25~30", values: [58.0]),
  ];

  // 기존 파일 업로드 로직을 별도 함수로 분리 (가독성)
  Future<void> _handleFileUpload() async {
    final result = await FilePicker.pickFiles(
      type: FileType.custom,
      allowedExtensions: ['csv', 'txt'],
    );

    if (result == null) return;

    setState(() {
      selectedFileName = result.files.single.name;
    });

    try {
      final sessionRes = await dio.post(
        '/api/v1/session/start',
        data: {
          'patient_id': 3,
          'fs': 250,
          'upload_type': 'stream',
          'batch_duration': 300,
        },
      );

      final filePath = result.files.single.path;
      if (filePath == null) return;

      final lines = await File(filePath).readAsLines();
      const chunkSize = 250;
      const totalChunks = 10;
      final sessionId = sessionRes.data['session_id'];

      for (int seq = 0; seq < totalChunks; seq++) {
        // 진행률 업데이트 (UI 반영용)
        setState(() {
          uploadProgress = (seq + 1) / totalChunks;
        });

        final startIdx = seq * chunkSize;
        final endIdx = (startIdx + chunkSize).clamp(0, lines.length);
        final chunkCsv = lines.sublist(startIdx, endIdx).join('\n');
        final bytes = utf8.encode(chunkCsv);
        final hash = sha256.convert(bytes).toString();

        final formData = FormData.fromMap({
          'session_id': sessionId,
          'seq_no': seq,
          'start_at': DateTime.now().toUtc().toIso8601String(),
          'duration': 1,
          'file': MultipartFile.fromBytes(bytes, filename: 'chunk_$seq.csv'),
          'hash': hash,
        });

        await dio.post('/api/v1/session/send', data: formData);
        await Future.delayed(const Duration(seconds: 1));
      }

      await dio.post(
        '/api/v1/session/finish',
        data: {'session_id': sessionId, 'final_seq_no': 9},
      );
    } catch (e) {
      print('업로드 중 에러 발생: $e');
    }
  }

  @override
  Widget build(BuildContext context) {
    return Container(
      color: const Color(0xFFF7F9FF),
      child: Padding(
        padding: const EdgeInsets.symmetric(horizontal: 16.0),
        child: SingleChildScrollView(
          child: Column(
            crossAxisAlignment: CrossAxisAlignment.start,
            children: [
              const SizedBox(height: 20),
              const Text(
                "CSV 전송",
                style: TextStyle(fontSize: 24, fontWeight: FontWeight.bold),
              ),
              const SizedBox(height: 10),
              Text(
                "ECG 데이터를 분석하기 위해 CSV 파일을 선택하여 업로드하세요.",
                style: TextStyle(fontSize: 16, color: Colors.grey[600]),
              ),
              const SizedBox(height: 40),

              AspectRatio(
                aspectRatio: 1 / 1,
                child: InkWell(
                  onTap: _handleFileUpload,
                  child: Container(
                    width: double.infinity,

                    decoration: BoxDecoration(
                      color: Colors.white,
                      borderRadius: BorderRadius.circular(12),
                      border: Border.all(color: const Color(0xFFE5E7EB)),
                    ),
                    child: Column(
                      mainAxisAlignment: MainAxisAlignment.center,
                      children: [
                        Container(
                          padding: const EdgeInsets.all(12),
                          decoration: const BoxDecoration(
                            color: Color(0xFFE8DEFF),
                            shape: BoxShape.circle,
                          ),
                          child: const Icon(
                            Icons.upload_file,
                            size: 28,
                            color: Color(0xFF632CE5),
                          ),
                        ),
                        const SizedBox(height: 12),
                        const Text(
                          "CSV 파일 선택",
                          style: TextStyle(
                            fontSize: 16,
                            fontWeight: FontWeight.w600,
                          ),
                        ),
                        const SizedBox(height: 6),
                        Text(
                          selectedFileName ?? "선택된 파일 없음",
                          style: TextStyle(
                            fontSize: 13,
                            color: Colors.grey[600],
                          ),
                        ),
                      ],
                    ),
                  ),
                ),
              ),

              const SizedBox(height: 24),

              if (isStarted) ...[
                Center(
                  child: Stack(
                    alignment: Alignment.center,
                    children: [
                      SizedBox(
                        width: 100,
                        height: 100,
                        child: CircularProgressIndicator(
                          value: uploadProgress,
                          strokeWidth: 8.0,
                          backgroundColor: Colors.grey[200],
                          color: const Color(0xFF632CE5),
                        ),
                      ),
                      Text(
                        '${(uploadProgress * 100).toInt()}%',
                        style: const TextStyle(
                          fontSize: 20,
                          fontWeight: FontWeight.bold,
                        ),
                      ),
                    ],
                  ),
                ),
                const SizedBox(height: 20),
                Graph(
                  data: myChartData,
                  label: 'ecg 데이터 분석',
                  valueSelector: (HrvData d) => d.values,
                ),
              ] else ...[
                SizedBox(
                  width: double.infinity,
                  height: 52,
                  child: ElevatedButton.icon(
                    onPressed: () {
                      if (selectedFileName == null) {
                        ScaffoldMessenger.of(context).showSnackBar(
                          const SnackBar(content: Text("먼저 파일을 선택해주세요.")),
                        );
                        return;
                      }
                      setState(() => isStarted = true);
                    },
                    icon: const Icon(Icons.play_arrow),
                    label: const Text("Start ", style: TextStyle(fontSize: 16)),
                    style: ElevatedButton.styleFrom(
                      backgroundColor: const Color(0xFF632CE5),
                      foregroundColor: Colors.white,
                      shape: RoundedRectangleBorder(
                        borderRadius: BorderRadius.circular(12),
                      ),
                      elevation: 0,
                    ),
                  ),
                ),
              ],
              const SizedBox(height: 40),
            ],
          ),
        ),
      ),
    );
  }
}
