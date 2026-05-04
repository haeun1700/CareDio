import 'package:caredio_frontend/features/doctor/model/patient_detail_model.dart';
import 'package:caredio_frontend/features/doctor/patient_detail/widgets/graph.dart';
import 'package:caredio_frontend/theme/app_colors.dart';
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
  String? selectedFileName;
  String? _selectedFilePath; // 선택된 파일의 경로를 저장
  double uploadProgress = 0.0;
  bool _isPickingFile = false;
  String remainingTimeText = "계산 중..."; // 남은 시간 텍스트
  DateTime? startTime; // 시작 시간 기록용

  List<HrvData> myChartData = [
    HrvData(interval: "0~5", values: [50.0]),
    HrvData(interval: "5~10", values: [55.0]),
    HrvData(interval: "10~15", values: [48.0]),
    HrvData(interval: "15~20", values: [60.0]),
    HrvData(interval: "20~25", values: [52.0]),
    HrvData(interval: "25~30", values: [58.0]),
  ];

  // 1. 파일 선택 로직 (업로드 하지 않음)
  Future<void> _pickFile() async {
    if (_isPickingFile) return;

    setState(() => _isPickingFile = true);

    try {
      final result = await FilePicker.pickFiles(
        type: FileType.custom,
        allowedExtensions: ['csv', 'txt'],
      );

      if (result != null && result.files.single.path != null) {
        setState(() {
          selectedFileName = result.files.single.name;
          _selectedFilePath = result.files.single.path;
        });
      }
    } catch (e) {
      print('파일 선택 중 에러: $e');
    } finally {
      if (mounted) setState(() => _isPickingFile = false);
    }
  }

  // 2. 실제 업로드 및 스트리밍 로직 (START 버튼 클릭 시 호출)
  Future<void> _startDataStreaming() async {
    if (_selectedFilePath == null) return;

    setState(() {
      isStarted = true;
      uploadProgress = 0.0;
      myChartData.clear();
      startTime = DateTime.now();
    });

    try {
      // (1) 세션 시작
      // final sessionRes = await dio.post(
      //   '/api/v1/session/start',
      //   data: {
      //     'patient_id': 3,
      //     'fs': 250,
      //     'upload_type': 'stream',
      //     'batch_duration': 300,
      //   },
      // );

      // final sessionId = sessionRes.data['session_id'];
      final file = File(_selectedFilePath!);
      final lines = await file.readAsLines();

      const chunkSize = 250;
      // const totalChunks = 10; // 테스트용으로 10개로 고정하신 듯 하네요.
      final totalChunks = (lines.length / chunkSize).ceil(); // 전체 덩어리 수 계산

      // (2) 데이터 전송 루프
      for (int seq = 0; seq < totalChunks; seq++) {
        if (!isStarted) break; // STOP 버튼 누르면 중단

        if (seq > 0) {
          final elapsed = DateTime.now().difference(startTime!); // 경과 시간
          final timePerChunk =
              elapsed.inMilliseconds / seq; // 청크 하나당 걸리는 시간(ms)
          final remainingChunks = totalChunks - seq; // 남은 청크 수
          final remainingMs = (timePerChunk * remainingChunks)
              .toInt(); // 남은 밀리초

          final duration = Duration(milliseconds: remainingMs);
          setState(() {
            if (duration.inMinutes > 0) {
              remainingTimeText =
                  "약 ${duration.inMinutes}분 ${duration.inSeconds % 60}초 남음";
            } else {
              remainingTimeText = "약 ${duration.inSeconds}초 남음";
            }
          });
        }

        setState(() {
          uploadProgress = (seq + 1) / totalChunks;
        });

        final startIdx = seq * chunkSize;
        final endIdx = (startIdx + chunkSize).clamp(0, lines.length);
        if (startIdx >= lines.length) break;

        final currentChunk = lines.sublist(startIdx, endIdx);

        // (3) 그래프 실시간 업데이트 (데이터 시뮬레이션)
        // 250개 데이터를 모두 그리면 너무 촘촘하므로,
        // 여기서는 해당 청크의 평균값이나 대표값 몇 개를 추출하여 그래프에 넣습니다.
        double sum = 0;
        int count = 0;
        for (var line in currentChunk) {
          double? val = double.tryParse(line.trim());
          if (val != null) {
            sum += val;
            count++;
          }
        }
        double avgValue = count > 0 ? sum / count : 0.0;

        setState(() {
          // 그래프에 새로운 데이터 포인트 추가
          myChartData.add(
            HrvData(
              interval: "${seq * 1}", // x축 라벨 (초 단위 등으로 활용)
              values: [avgValue],
            ),
          );

          // 그래프가 너무 길어지지 않게 최근 20개 정도만 유지 (슬라이딩 윈도우)
          if (myChartData.length > 20) {
            myChartData.removeAt(0);
          }
        });

        // final chunkCsv = lines.sublist(startIdx, endIdx).join('\n');
        // final bytes = utf8.encode(chunkCsv);
        // final hash = sha256.convert(bytes).toString();

        // final formData = FormData.fromMap({
        //   'session_id': sessionId,
        //   'seq_no': seq,
        //   'start_at': DateTime.now().toUtc().toIso8601String(),
        //   'duration': 1,
        //   'file': MultipartFile.fromBytes(bytes, filename: 'chunk_$seq.csv'),
        //   'hash': hash,
        // });

        // await dio.post('/api/v1/session/send', data: formData);

        // 그래프 데이터 변화를 시뮬레이션 하려면 여기에 myChartData 업데이트 로직을 넣을 수 있습니다.

        // await Future.delayed(const Duration(seconds: 1));

        // 전송 속도 시뮬레이션 (0.5초 대기)
        await Future.delayed(const Duration(milliseconds: 500));
      }

      // (3) 세션 종료
      if (isStarted) {
        setState(() {
          uploadProgress = 1.0;
          remainingTimeText = "완료";
        });
        print("시뮬레이션 완료");
        // await dio.post(
        //   '/api/v1/session/finish',
        //   data: {'session_id': sessionId, 'final_seq_no': totalChunks - 1},
        // );
      }
    } catch (e) {
      print('업로드 중 에러 발생: $e');
      setState(() => isStarted = false);
    }
  }

  @override
  Widget build(BuildContext context) {
    return Container(
      color: AppColors.primaryBackgroundColor,

      child: SingleChildScrollView(
        padding: const EdgeInsets.symmetric(horizontal: 16.0),
        child: Column(
          crossAxisAlignment: CrossAxisAlignment.start,
          children: [
            const SizedBox(height: 20),
            // 헤더 섹션 (isStarted 상태에 따라 가변)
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
              // --- 진행 중 UI ---
              const SizedBox(height: 20),
              Center(
                child: Container(
                  width: double.infinity,
                  padding: const EdgeInsets.symmetric(vertical: 20),
                  decoration: BoxDecoration(
                    color: Colors.white,
                    borderRadius: BorderRadius.circular(12),
                    border: Border.all(color: const Color(0xFFE5E7EB)),
                  ),
                  child: Column(
                    children: [
                      Text(selectedFileName ?? "알 수 없는 파일"), // 실제 파일명 표시
                      const SizedBox(height: 20),
                      Stack(
                        alignment: Alignment.center,
                        children: [
                          SizedBox(
                            width: 140,
                            height: 140,
                            child: CircularProgressIndicator(
                              value: uploadProgress, // 진행률 연동
                              strokeWidth: 10.0,
                              backgroundColor: Colors.grey[200],
                              color: AppColors.buttonBackgroundColor,
                            ),
                          ),
                          Column(
                            mainAxisSize: MainAxisSize.min,
                            children: [
                              const Icon(
                                Icons.favorite,
                                color: AppColors.buttonBackgroundColor,
                                size: 28,
                              ),
                              const SizedBox(height: 4),
                              Text(
                                '${(uploadProgress * 100).toInt()}%', // % 텍스트 연동
                                style: const TextStyle(
                                  fontSize: 24,
                                  fontWeight: FontWeight.w400,
                                ),
                              ),
                            ],
                          ),
                        ],
                      ),
                      const SizedBox(height: 20),
                      const Text(
                        "파일 서버 전송 중",
                        style: TextStyle(
                          fontSize: 14,
                          color: Color(0xFF6B7280),
                        ),
                      ),
                      const SizedBox(height: 4), // 약간의 간격
                      Text(
                        '남은 시간 : $remainingTimeText', // 실시간으로 계산된 시간 표시
                        style: const TextStyle(
                          fontSize: 13,
                          color: AppColors.buttonBackgroundColor, // 강조색 사용
                          fontWeight: FontWeight.w500,
                        ),
                      ),
                    ],
                  ),
                ),
              ),

              // STOP 버튼 클릭 시 setState(() => isStarted = false) 처리 포함됨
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
              // --- 대기 중 UI ---
              AspectRatio(
                aspectRatio: 1 / 1,
                child: InkWell(
                  onTap: _pickFile, // 클릭 시 파일만 선택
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
                            color: AppColors.buttonBackgroundColor,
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
                    _startDataStreaming(); // 여기서 API 실행 시작
                  },
                  icon: const Icon(Icons.play_arrow),
                  label: const Text("START", style: TextStyle(fontSize: 16)),
                  style: ElevatedButton.styleFrom(
                    backgroundColor: AppColors.buttonBackgroundColor,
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
    );
  }
}
