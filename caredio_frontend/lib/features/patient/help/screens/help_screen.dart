import 'dart:async';
import 'package:caredio_frontend/theme/app_colors.dart';
import 'package:flutter/material.dart';

class HelpScreen extends StatefulWidget {
  const HelpScreen({super.key});

  @override
  State<HelpScreen> createState() => _HelpScreenState();
}

class _HelpScreenState extends State<HelpScreen> {
  static const int maxSeconds = 30;
  int seconds = maxSeconds;
  Timer? timer;

  // 타이머 시작 함수
  void startTimer() {
    if (timer?.isActive ?? false) return; // 이미 실행 중이면 무시

    timer = Timer.periodic(const Duration(seconds: 1), (t) {
      setState(() {
        if (seconds > 0) {
          seconds--;
        } else {
          stopTimer();
        }
      });
    });
  }

  // 타이머 멈춤 함수
  void stopTimer() {
    timer?.cancel();
    setState(() {});
  }

  // 타이머 초기화 함수
  void resetTimer() {
    stopTimer();
    setState(() {
      seconds = maxSeconds;
    });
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
            const Spacer(flex: 1),
            // 경고 문구 영역
            Padding(
              padding: const EdgeInsets.symmetric(horizontal: 30, vertical: 20),
              child: Container(
                padding: const EdgeInsets.all(15),
                decoration: BoxDecoration(
                  color: Colors.amber.shade50, // 연한 노란색 배경으로 경고 느낌 강조
                  borderRadius: BorderRadius.circular(12),
                  border: Border.all(color: Colors.amber.shade200),
                ),
                child: Column(
                  children: [
                    Row(
                      children: [
                        Icon(
                          Icons.warning_amber_rounded,
                          color: Colors.amber.shade800,
                        ),
                        const SizedBox(width: 8),
                        const Text(
                          '설정에서 응급 연락처를 추가하십시오.',
                          style: TextStyle(
                            fontWeight: FontWeight.bold,
                            color: Colors.black87,
                          ),
                        ),
                      ],
                    ),
                    const SizedBox(height: 8),
                    const Text(
                      '안전을 위해 적어도 2개의 연락처를 추가해야 합니다.',
                      style: TextStyle(fontSize: 13, color: Colors.black54),
                      textAlign: TextAlign.center,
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
