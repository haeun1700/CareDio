import 'package:caredio_frontend/features/doctor/model/patient_detail_model.dart';
import 'package:caredio_frontend/features/doctor/patient_detail/widgets/graph.dart';
import 'package:flutter/material.dart';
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
  bool _isPickingFile = false;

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
    if (_isPickingFile) return;

    setState(() {
      _isPickingFile = true;
    });

    try {
      final result = await FilePicker.pickFiles(
        type: FileType.custom,
        allowedExtensions: ['csv', 'txt'],
      );

      if (result == null) return;

      setState(() {
        selectedFileName = result.files.single.name;
      });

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
    } finally {
      if (mounted) {
        setState(() {
          _isPickingFile = false;
        });
      }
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
              if (!isStarted) ...[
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
              ],

              if (isStarted) ...[
                const SizedBox(height: 20), // 상단 여백
                Center(
                  child: Container(
                    width: double.infinity, // 파일 선택창과 동일한 너비
                    padding: const EdgeInsets.symmetric(vertical: 20),
                    decoration: BoxDecoration(
                      color: Colors.white,
                      borderRadius: BorderRadius.circular(12),
                      border: Border.all(color: const Color(0xFFE5E7EB)),
                    ),
                    child: Column(
                      children: [
                        Text("Data_Log_20231024.csv"),
                        const SizedBox(height: 20),
                        Stack(
                          alignment: Alignment.center,
                          children: [
                            SizedBox(
                              width: 140,
                              height: 140,
                              child: CircularProgressIndicator(
                                value: 0.7,
                                strokeWidth: 10.0,
                                backgroundColor: Colors.grey[200],
                                color: const Color(0xFF632CE5),
                              ),
                            ),
                            Column(
                              mainAxisSize: MainAxisSize.min,
                              children: [
                                // 보라색 하트 아이콘
                                const Icon(
                                  Icons.favorite,
                                  color: Color(0xFF632CE5),
                                  size: 28,
                                ),
                                const SizedBox(height: 4),
                                // 진행률 텍스트
                                const Text(
                                  '70%',
                                  style: TextStyle(
                                    fontSize: 24,
                                    fontWeight: FontWeight.w400,
                                    color: Color(0xFF111827),
                                  ),
                                ),
                              ],
                            ),
                          ],
                        ),
                        const SizedBox(height: 20),
                        const Text(
                          "파일 서버 전송 중...",
                          style: TextStyle(
                            fontSize: 14,
                            color: Color(0xFF6B7280),
                            fontWeight: FontWeight.w500,
                          ),
                        ),
                      ],
                    ),
                  ),
                ),
                const SizedBox(height: 20),
                Container(
                  width: double.infinity,
                  padding: const EdgeInsets.all(16),
                  decoration: BoxDecoration(
                    color: Colors.white,
                    borderRadius: BorderRadius.circular(12),
                    border: Border.all(color: const Color(0xFFE5E7EB)),
                  ),
                  child: Column(
                    crossAxisAlignment: CrossAxisAlignment.start,
                    children: [
                      const Text(
                        "실시간 ECG 데이터", // 문구 수정
                        style: TextStyle(
                          fontSize: 16,
                          fontWeight: FontWeight.bold,
                          color: Color(0xFF111827),
                        ),
                      ),
                      const SizedBox(height: 16),
                      Graph(
                        data: myChartData,
                        label: '', // 내부 라벨도 통일감 있게 수정 가능
                        valueSelector: (HrvData d) => d.values,
                      ),
                    ],
                  ),
                ),
                const SizedBox(height: 24),
                SizedBox(
                  width: double.infinity,
                  height: 52,
                  child: OutlinedButton.icon(
                    onPressed: () {
                      showDialog(
                        context: context,
                        builder: (BuildContext context) {
                          return AlertDialog(
                            title: const Text("중단 확인"),
                            content: const Text(
                              "아직 전송 중인 데이터가 있습니다.\n전송되지 않은 일부 데이터 손실될 수 있습니다.\n지금 중단하시겠습니까?",
                            ),
                            actions: [
                              TextButton(
                                onPressed: () =>
                                    Navigator.pop(context), // 취소: 알림창만 닫기
                                child: const Text(
                                  "취소",
                                  style: TextStyle(color: Color(0xFF2563EB)),
                                ),
                              ),
                              TextButton(
                                onPressed: () {
                                  setState(() {
                                    isStarted = false;
                                    uploadProgress = 0.0;
                                  });
                                  Navigator.pop(context);
                                },
                                child: const Text(
                                  "중단하기",
                                  style: TextStyle(color: Color(0xFFEF4444)),
                                ),
                              ),
                            ],
                          );
                        },
                      );
                    },
                    icon: const Icon(Icons.stop),
                    label: const Text("STOP", style: TextStyle(fontSize: 16)),
                    style: OutlinedButton.styleFrom(
                      foregroundColor: Colors.redAccent,
                      side: const BorderSide(color: Colors.redAccent),
                      shape: RoundedRectangleBorder(
                        borderRadius: BorderRadius.circular(12),
                      ),
                    ),
                  ),
                ),
              ] else ...[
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
                      // 실제 업로드 로직 호출 필요 시 여기에 추가 가능
                    },
                    icon: const Icon(Icons.play_arrow),
                    label: const Text("START", style: TextStyle(fontSize: 16)),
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
