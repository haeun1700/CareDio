import 'package:caredio_frontend/features/doctor/layout/desktop_layout.dart';
import 'package:flutter/material.dart';
import 'package:go_router/go_router.dart';

class PatientDetailScreen extends StatelessWidget {
  final String patientId;

  const PatientDetailScreen({super.key, required this.patientId});

  @override
  Widget build(BuildContext context) {
    return DesktopLayout(
      child: DefaultTabController(
        length: 2,
        child: Column(
          children: [
            // ✅ 커스텀 상단 바 (뒤로가기 + 이름 + 탭)
            Padding(
              padding: const EdgeInsets.symmetric(horizontal: 16, vertical: 8),
              child: Row(
                children: [
                  // 1. 뒤로가기 버튼
                  IconButton(
                    icon: const Icon(Icons.arrow_back),
                    onPressed: () => context.pop(), // go_router 뒤로가기
                  ),

                  // 2. 환자 이름 (나머지 공간 차지)
                  Text(
                    '환자 이름 ($patientId)',
                    style: const TextStyle(
                      fontSize: 20,
                      fontWeight: FontWeight.bold,
                    ),
                  ),

                  const Spacer(), // 왼쪽과 오른쪽 사이 공간 밀어내기
                  // 3. 우측 탭 바
                  SizedBox(
                    width: 250, // 탭 바가 차지할 적당한 너비 설정
                    child: const TabBar(
                      labelColor: Colors.blue,
                      unselectedLabelColor: Colors.grey,
                      indicatorSize: TabBarIndicatorSize.label,
                      dividerColor: Colors.transparent, // 하단 구분선 제거
                      tabs: [
                        Tab(text: '현재 상태'),
                        Tab(text: '과거 이력'),
                      ],
                    ),
                  ),
                ],
              ),
            ),

            const Divider(height: 1), // 헤더와 내용 구분선
            // ✅ 탭 내용 영역
            Expanded(
              child: TabBarView(children: [_CurrentView(), _HistoryView()]),
            ),
          ],
        ),
      ),
    );
  }
}

class _CurrentView extends StatelessWidget {
  @override
  Widget build(BuildContext context) {
    // TODO: 실제 데이터 연결
    final bool hasData = false;
    final String lastMeasured = '2026-04-25 14:32';

    if (!hasData) {
      return EmptyState(message: '현재 측정 데이터가 없습니다\n마지막 측정: $lastMeasured');
    }

    return const Center(child: Text('실시간 그래프 영역'));
  }
}

class _HistoryView extends StatelessWidget {
  @override
  Widget build(BuildContext context) {
    // TODO: 실제 데이터 연결
    final bool hasData = false;

    return Column(
      children: [
        // ✅ 필터 바
        const FilterBar(),

        // ✅ 그래프 or empty
        Expanded(
          child: hasData
              ? const Center(child: Text('과거 그래프 영역'))
              : const EmptyState(message: '분석 이력이 없습니다'),
        ),
      ],
    );
  }
}

class FilterBar extends StatelessWidget {
  const FilterBar({super.key});

  @override
  Widget build(BuildContext context) {
    return Padding(
      padding: const EdgeInsets.all(16),
      child: Row(
        children: [
          // 날짜 선택
          ElevatedButton(
            onPressed: () {
              // TODO: DatePicker
            },
            child: const Text('날짜 선택'),
          ),

          const SizedBox(width: 16),

          // 시간 선택
          ElevatedButton(
            onPressed: () {
              // TODO: TimePicker
            },
            child: const Text('시간 선택'),
          ),
        ],
      ),
    );
  }
}

class EmptyState extends StatelessWidget {
  final String message;

  const EmptyState({super.key, required this.message});

  @override
  Widget build(BuildContext context) {
    return Center(
      child: Column(
        mainAxisSize: MainAxisSize.min,
        children: [
          const Icon(Icons.show_chart, size: 48, color: Colors.grey),
          const SizedBox(height: 8),
          Text(
            message,
            textAlign: TextAlign.center,
            style: const TextStyle(color: Colors.grey),
          ),
        ],
      ),
    );
  }
}
