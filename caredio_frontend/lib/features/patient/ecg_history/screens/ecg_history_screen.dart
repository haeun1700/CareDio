import 'package:caredio_frontend/theme/app_colors.dart';
import 'package:flutter/material.dart';
import 'package:flutter/services.dart';

class EcgHistoryScreen extends StatelessWidget {
  const EcgHistoryScreen({super.key});

  @override
  Widget build(BuildContext context) {
    return Scaffold(
      appBar: AppBar(
        title: Text('전송이력'),
        systemOverlayStyle: const SystemUiOverlayStyle(
          statusBarColor: AppColors.primaryBackgroundColor, // 상태바 배경색
          statusBarIconBrightness: Brightness.dark, // 안드로이드 아이콘: 검정
        ),
        backgroundColor: AppColors.primaryBackgroundColor,
        elevation: 0, // 경계선 제거 (선택사항)
      ),

      body: Container(
        color: AppColors.primaryBackgroundColor,
        child: ListView(
          padding: const EdgeInsets.only(left: 16, right: 16, bottom: 16),
          children: [
            Padding(
              padding: const EdgeInsets.only(top: 16, bottom: 16),
              child: Column(
                crossAxisAlignment: CrossAxisAlignment.start,
                children: [
                  Text(
                    "심전도 데이터 업로드 기록을 확인하세요",
                    style: Theme.of(context).textTheme.bodyMedium,
                  ),
                ],
              ),
            ),
            ...List.generate(10, (index) {
              // 상태 구분: 0 = 진행중, 1 = 성공, 나머지 = 실패 (예시 로직)
              final int status = index % 3;

              String statusText;
              Color iconBgColor;
              Color iconColor;
              IconData iconData;
              Color labelBgColor;
              Color labelTextColor;

              if (status == 0) {
                // 진행 중 (초록색)
                statusText = "진행 중";
                iconBgColor = const Color(0xFFE2F5EC); // 연한 초록 배경
                iconColor = const Color(0xFF2D6A4F); // 진한 초록 아이콘
                iconData = Icons.sync; // 동기화/진행 아이콘
                labelBgColor = const Color(0xFFD8F3DC);
                labelTextColor = const Color(0xFF1B4332);
              } else if (status == 1) {
                // 성공 (파란색 유지 혹은 기존 스타일)
                statusText = "성공";
                iconBgColor = const Color(0xFFE8DEFF);
                iconColor = AppColors.buttonBackgroundColor;
                iconData = Icons.description;
                labelBgColor = const Color(0xFFDDE1FF);
                labelTextColor = const Color(0xFF0035BE);
              } else {
                // 실패 (빨간색)
                statusText = "실패";
                iconBgColor = const Color(0xFFFFDAD7);
                iconColor = const Color(0xFFB11623);
                iconData = Icons.error_outline;
                labelBgColor = const Color(0xFFFFDAD7);
                labelTextColor = const Color(0xFF930015);
              }

              return Container(
                margin: const EdgeInsets.symmetric(vertical: 8),
                padding: const EdgeInsets.symmetric(
                  horizontal: 12,
                  vertical: 12,
                ),
                decoration: BoxDecoration(
                  color: Colors.white,
                  borderRadius: BorderRadius.circular(12),
                ),
                child: Row(
                  children: [
                    Container(
                      width: 48,
                      height: 48,
                      decoration: BoxDecoration(
                        color: iconBgColor,
                        borderRadius: BorderRadius.circular(24),
                      ),
                      child: status == 0
                          ? RotationTransition(
                              // 진행 중일 때 회전 애니메이션 효과 (선택사항)
                              turns: const AlwaysStoppedAnimation(0),
                              child: Icon(iconData, color: iconColor),
                            )
                          : Icon(iconData, color: iconColor),
                    ),
                    const SizedBox(width: 12),
                    Expanded(
                      child: Column(
                        crossAxisAlignment: CrossAxisAlignment.start,
                        children: [
                          Text(
                            "ECG Record ${index + 1}",
                            style: const TextStyle(fontWeight: FontWeight.w500),
                          ),
                          Text(
                            "Date: 2024-06-${index + 1}",
                            style: const TextStyle(
                              fontSize: 12,
                              color: Colors.grey,
                            ),
                          ),
                        ],
                      ),
                    ),
                    Container(
                      padding: const EdgeInsets.symmetric(
                        horizontal: 12,
                        vertical: 4,
                      ),
                      decoration: BoxDecoration(
                        color: labelBgColor,
                        borderRadius: BorderRadius.circular(116),
                      ),
                      child: Text(
                        statusText,
                        style: TextStyle(
                          color: labelTextColor,
                          fontWeight: FontWeight.w500,
                        ),
                      ),
                    ),
                  ],
                ),
              );
            }),
          ],
        ),
      ),
    );
  }
}
