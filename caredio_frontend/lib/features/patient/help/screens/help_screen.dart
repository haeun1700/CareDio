import 'dart:async';
import 'package:caredio_frontend/shared/dio/dio_client.dart';
import 'package:caredio_frontend/theme/app_colors.dart';
import 'package:flutter/material.dart';
import 'package:audioplayers/audioplayers.dart';

class HelpScreen extends StatefulWidget {
  const HelpScreen({super.key});

  @override
  State<HelpScreen> createState() => _HelpScreenState();
}

class _HelpScreenState extends State<HelpScreen> {
  static const int maxSeconds = 30;
  int seconds = maxSeconds;
  Timer? timer;

  int emergencyContactCount = 0;
  bool isLoadingContacts = true;

  // 소리 재생 함수
  final AudioPlayer player = AudioPlayer();

  // 타이머 시작 함수

  void startTimer() {
    if (timer?.isActive ?? false) return;

    setState(() {
      if (seconds > 0) seconds--;
    });

    timer = Timer.periodic(const Duration(seconds: 1), (t) async {
      if (seconds > 0) {
        setState(() {
          seconds--;
        });
      } else {
        // 0초 도달 시 타이머 먼저 멈춤
        stopTimer();
        // 소리 재생 함수 호출

        await player.play(AssetSource('alarm.mp3'));
      }
    });
  }

  // 타이머 멈춤 함수
  void stopTimer() {
    timer?.cancel();
    player.stop();
    setState(() {});
  }

  // 타이머 초기화 함수
  void resetTimer() {
    stopTimer();
    setState(() {
      seconds = maxSeconds;
    });
  }

  Future<void> fetchEmergencyContacts() async {
    try {
      final response = await dio.get('/api/v1/emergency-contacts');

      final items = response.data['data']['items'] ?? [];

      if (!mounted) return;

      setState(() {
        emergencyContactCount = items.length;
        isLoadingContacts = false;
      });
    } catch (e) {
      debugPrint('비상 연락처 조회 실패: $e');

      if (!mounted) return;

      setState(() {
        isLoadingContacts = false;
      });
    }
  }

  @override
  void initState() {
    super.initState();
    fetchEmergencyContacts();
  }

  @override
  void dispose() {
    timer?.cancel();
    super.dispose();
  }

  @override
  Widget build(BuildContext context) {
    return Container(
      color: AppColors.primaryBackgroundColor,
      child: Center(
        child: Column(
          mainAxisAlignment: MainAxisAlignment.center,
          children: [
            const Spacer(flex: 2),
            // 메인 원형 버튼 및 프로그레스 바
            Stack(
              alignment: Alignment.center,
              children: [
                // 테두리 프로그레스 바
                SizedBox(
                  width: 180,
                  height: 180,
                  child: CircularProgressIndicator(
                    value: seconds / maxSeconds, // 시간에 따라 줄어듦
                    strokeWidth: 8,
                    backgroundColor: Colors.grey[200],
                    valueColor: const AlwaysStoppedAnimation<Color>(
                      AppColors.buttonBackgroundColor,
                    ),
                  ),
                ),
                // 중앙 보라색 버튼
                GestureDetector(
                  onTap: startTimer,
                  child: Container(
                    width: 150,
                    height: 150,
                    decoration: const BoxDecoration(
                      color: AppColors.buttonBackgroundColor,
                      shape: BoxShape.circle,
                      boxShadow: [
                        BoxShadow(
                          color: Colors.black26,
                          blurRadius: 10,
                          offset: Offset(0, 4),
                        ),
                      ],
                    ),
                    child: Column(
                      mainAxisAlignment: MainAxisAlignment.center,
                      children: [
                        const Text(
                          '경고',
                          style: TextStyle(
                            color: Colors.white,
                            fontSize: 24,
                            fontWeight: FontWeight.bold,
                          ),
                        ),
                        const SizedBox(height: 5),
                        Text(
                          '$seconds초',
                          style: const TextStyle(
                            color: Colors.white,
                            fontSize: 20,
                          ),
                        ),
                      ],
                    ),
                  ),
                ),
              ],
            ),
            if (seconds < maxSeconds) ...[
              const SizedBox(height: 50),
              if (seconds != 0) ...[
                // 멈춤 버튼
                SizedBox(
                  width: 150,
                  child: ElevatedButton(
                    onPressed: stopTimer,
                    style: ElevatedButton.styleFrom(
                      backgroundColor: AppColors.buttonBackgroundColor,
                      foregroundColor: Colors.white,
                    ),
                    child: const Text('멈춤'),
                  ),
                ),
                const SizedBox(height: 10),
              ],

              // 리셋 버튼
              SizedBox(
                width: 150,
                child: OutlinedButton(
                  onPressed: resetTimer,
                  style: OutlinedButton.styleFrom(
                    foregroundColor: AppColors.buttonBackgroundColor,
                  ),
                  child: const Text('Reset'),
                ),
              ),
            ],
            if (!isLoadingContacts && emergencyContactCount < 2)
              const Spacer(flex: 1)
            else
              const Spacer(flex: 2),
            // 경고 문구 영역
            if (!isLoadingContacts && emergencyContactCount < 2)
              Padding(
                padding: const EdgeInsets.symmetric(
                  horizontal: 20,
                  vertical: 10,
                ),
                child: Container(
                  // 높이를 고정(height: 100 등)하지 마세요!
                  width: double.infinity,
                  padding: const EdgeInsets.all(15),
                  decoration: BoxDecoration(
                    color: Colors.amber.shade50,
                    borderRadius: BorderRadius.circular(12),
                    border: Border.all(color: Colors.amber.shade200),
                  ),
                  child: Column(
                    mainAxisSize: MainAxisSize.min, // 내용물만큼만 늘어나게
                    crossAxisAlignment: CrossAxisAlignment.start,
                    children: [
                      Row(
                        children: [
                          Icon(
                            Icons.warning_amber_rounded,
                            color: Colors.amber.shade800,
                          ),
                          const SizedBox(width: 8),
                          // 글자가 길어지면 다음 줄로 넘어가도록 Flexible/Expanded 사용
                          const Expanded(
                            child: Text(
                              '설정에서 응급 연락처를 추가하십시오.',
                              style: TextStyle(
                                fontWeight: FontWeight.bold,
                                fontSize: 15,
                              ),
                              softWrap: true, // 줄바꿈 허용
                            ),
                          ),
                        ],
                      ),
                      const SizedBox(height: 10),
                      const Text(
                        '안전을 위해 적어도 2개의 연락처를 추가해야 합니다.',
                        style: TextStyle(fontSize: 13, color: Colors.black54),
                        softWrap: true,
                      ),
                    ],
                  ),
                ),
              ),
          ],
        ),
      ),
    );
  }
}
