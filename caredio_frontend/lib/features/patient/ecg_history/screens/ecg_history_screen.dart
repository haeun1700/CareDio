import 'package:flutter/material.dart';

class EcgHistoryScreen extends StatelessWidget {
  const EcgHistoryScreen({super.key});

  @override
  Widget build(BuildContext context) {
    return Container(
      color: Color(0xFFF7F9FF),
      child: Column(
        crossAxisAlignment: CrossAxisAlignment.start,
        children: [
          SizedBox(height: 16),
          Padding(
            padding: const EdgeInsets.symmetric(horizontal: 16),
            child: Column(
              crossAxisAlignment: CrossAxisAlignment.start,
              children: [
                const SizedBox(height: 16),
                Text(
                  "전송 이력",
                  style: Theme.of(context).textTheme.headlineMedium,
                ),
                const SizedBox(height: 8),
                Text(
                  "심전도 데이터 업로드 기록을 확인하세요",
                  style: Theme.of(context).textTheme.bodyMedium,
                ),
                const SizedBox(height: 16),
              ],
            ),
          ),
          Expanded(
            child: ListView(
              padding: const EdgeInsets.all(16),
              children: List.generate(10, (index) {
                final isSuccess = index % 2 == 0;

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
                          color: isSuccess
                              ? const Color(0xFFE8DEFF)
                              : Color(0xFFFFDAD7),
                          borderRadius: BorderRadius.circular(24),
                        ),
                        child: Icon(
                          isSuccess ? Icons.description : Icons.error_outline,
                          color: isSuccess
                              ? const Color(0xFF632CE5)
                              : const Color(0xFFB11623),
                        ),
                      ),

                      const SizedBox(width: 12),

                      Expanded(
                        child: Column(
                          crossAxisAlignment: CrossAxisAlignment.start,
                          children: [
                            Text(
                              "ECG Record ${index + 1}",
                              style: const TextStyle(
                                fontWeight: FontWeight.w500,
                              ),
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
                          color: isSuccess
                              ? const Color(0xFFDDE1FF)
                              : const Color(0xFFFFDAD7),
                          borderRadius: BorderRadius.circular(116),
                        ),
                        child: Text(
                          isSuccess ? "성공" : "실패",
                          style: TextStyle(
                            color: isSuccess
                                ? const Color(0xFF0035BE)
                                : const Color(0xFF930015),
                            fontWeight: FontWeight.w500,
                          ),
                        ),
                      ),
                    ],
                  ),
                );
              }),
            ),
          ),
        ],
      ),
    );
  }
}
