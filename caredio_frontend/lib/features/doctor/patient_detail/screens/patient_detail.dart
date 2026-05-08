import 'dart:io';

import 'package:caredio_frontend/features/doctor/layout/desktop_layout.dart';
import 'package:caredio_frontend/features/doctor/model/patient_detail_model.dart';
import 'package:caredio_frontend/features/doctor/patient_detail/widgets/graph.dart';
import 'package:caredio_frontend/shared/dio/dio_client.dart';
import 'package:file_picker/file_picker.dart';
import 'package:flutter/material.dart';
import 'package:go_router/go_router.dart';
import 'package:web_socket_channel/web_socket_channel.dart';

Future<({List<HrvData> data, List<String> headers})>
pickAndParseHrvCsv() async {
  final result = await FilePicker.pickFiles(
    type: FileType.custom,
    allowedExtensions: ['csv', 'txt'],
  );
  if (result == null) return (data: <HrvData>[], headers: <String>[]);

  final file = File(result.files.single.path!);
  final lines = await file.readAsLines();

  final headers = lines.first.split(',').sublist(4).cast<String>();

  final data = lines
      .skip(1)
      .where((line) => line.trim().isNotEmpty)
      .map((line) => HrvData.fromRow(line.split(',')))
      .toList()
      .cast<HrvData>();

  return (data: data, headers: headers);
}

Future<dynamic> fetchPatientResults() async {
  try {
    // 실제 API 구조에 맞게 patientId를 쿼리 파라미터로 전달
    final response = await dio.get('/api/v1/results?patient_id=2');
    return response.data;
  } catch (e) {
    print('Error fetching data: $e');
    return null;
  }
}

Future<int?> fetchLatestSessionId(String patientId) async {
  try {
    final response = await dio.get('/api/v1/results?patient_id=$patientId');
    final recordings = response.data?['data']?['recordings'] as List?;
    if (recordings == null || recordings.isEmpty) return null;
    return recordings.first['session_id'] as int?;
  } catch (e) {
    print('세션 ID 조회 실패: $e');
    return null;
  }
}

class PatientDetailScreen extends StatefulWidget {
  final String patientId;

  const PatientDetailScreen({super.key, required this.patientId});

  @override
  State<PatientDetailScreen> createState() => _PatientDetailScreenState();
}

class _PatientDetailScreenState extends State<PatientDetailScreen> {
  WebSocketChannel? channel;

  @override
  void initState() {
    super.initState();
    // 3. 화면에 진입하자마자 딱 한 번 실행됩니다.
    _loadData();

    connectWebSocket();
  }

  void _loadData() async {
    print('데이터 로딩 시작...');
    final result = await fetchPatientResults();

    print('디버그 결과 확인: $result');
  }

  void connectWebSocket() async {
    final url =
        'wss://api.ssafywte.site/api/v1/results/ws/patients/${widget.patientId}';

    print('웹소켓 연결 시도');

    channel = WebSocketChannel.connect(Uri.parse(url));

    channel!.stream.listen(
      (message) {
        print(
          '==================================================================',
        );
        print('수신 메시지: $message');
        print(
          '=================================================================',
        );
      },
      onDone: () {
        print('웹소켓 연결 종료');
      },
      onError: (error) {
        print('웹소켓 에러: $error');
      },
    );

    print('웹소켓 연결 완료');
  }

  @override
  void dispose() {
    channel?.sink.close();
    super.dispose();
  }

  @override
  Widget build(BuildContext context) {
    return DesktopLayout(
      child: Container(
        color: Color(0xFFF9F9F9),
        child: DefaultTabController(
          length: 2,
          child: Column(
            children: [
              Padding(
                padding: const EdgeInsets.symmetric(
                  horizontal: 16,
                  vertical: 40,
                ),
                child: Row(
                  children: [
                    IconButton(
                      icon: const Icon(
                        Icons.arrow_back,
                        color: Color(0xFF005FAA),
                      ),
                      onPressed: () => context.pop(),
                    ),
                    Text(
                      'Back to patients',
                      style: const TextStyle(
                        fontSize: 16,
                        fontWeight: FontWeight.bold,
                        color: Color(0xFF005FAA),
                      ),
                    ),
                    const SizedBox(width: 32),
                    Text(
                      '환자 이름 (${widget.patientId})',
                      style: const TextStyle(
                        fontSize: 20,
                        fontWeight: FontWeight.bold,
                      ),
                    ),

                    const Spacer(),
                    Container(
                      width: 200,
                      height: 40,
                      padding: const EdgeInsets.all(4),
                      decoration: BoxDecoration(
                        color: Color(0xFFE8E8E8),
                        borderRadius: BorderRadius.circular(8),
                      ),
                      child: TabBar(
                        indicator: BoxDecoration(
                          color: Colors.white,
                          borderRadius: BorderRadius.circular(8),
                        ),
                        labelColor: Color(0xFF005FAA),
                        unselectedLabelColor: Colors.grey,
                        indicatorSize: TabBarIndicatorSize.tab,
                        dividerColor: Colors.transparent,
                        tabs: [
                          Tab(text: 'Live'),
                          Tab(text: 'Past'),
                        ],
                      ),
                    ),
                  ],
                ),
              ),

              Expanded(
                child: TabBarView(children: [_CurrentView(), _HistoryView()]),
              ),
            ],
          ),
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

class _HistoryView extends StatefulWidget {
  @override
  State<_HistoryView> createState() => _HistoryViewState();
}

class _HistoryViewState extends State<_HistoryView> {
  List<HrvData> _data = [];
  List<String> _headers = [];
  List<dynamic> _recordings = [];

  @override
  void initState() {
    super.initState();
    _loadInitialData();
  }

  Future<void> _loadInitialData() async {
    // 3. 진입 시 데이터 호출 (patientId가 2라고 가정)
    final res = await dio.get('/api/v1/results?patient_id=2');
    if (res.data['status'] == 'success') {
      setState(() {
        _recordings = res.data['data']['recordings'];
      });
    }
  }

  String getUnit(String label) {
    switch (label) {
      case 'MeanNN':
      case 'SDNN':
      case 'RMSSD':
      case 'SD1':
      case 'SD2':
        return '$label (단위 : ms)';

      case 'pNN50':
      case 'pNN20':
        return '$label (단위 : %)';

      case 'LF':
      case 'HF':
        return '$label (단위 : ms²)';

      default:
        return label; // 무단위
    }
  }

  Future<void> _loadCsv() async {
    final result = await pickAndParseHrvCsv();
    setState(() {
      _data = result.data;
      _headers = result.headers;
    });
  }

  @override
  Widget build(BuildContext context) {
    return Column(
      children: [
        FilterBar(onLoadCsv: _loadCsv, recordings: _recordings),
        Expanded(
          child: _data.isEmpty
              ? const EmptyState(message: '분석 이력이 없습니다')
              : ListView(
                  padding: const EdgeInsets.all(16),
                  children: [
                    for (int i = 0; i < _headers.length; i++) ...[
                      Graph(
                        data: _data,
                        label: getUnit(_headers[i]),
                        valueSelector: (d) => [d.values[i]],
                      ),
                      const SizedBox(height: 24),
                    ],
                  ],
                ),
        ),
      ],
    );
  }
}

class FilterBar extends StatefulWidget {
  final VoidCallback onLoadCsv;
  final List<dynamic> recordings;

  const FilterBar({
    super.key,
    required this.onLoadCsv,
    required this.recordings,
  });

  @override
  State<FilterBar> createState() => _FilterBarState();
}

class _FilterBarState extends State<FilterBar> {
  OverlayEntry? _overlayEntry;
  String? selectedText;
  bool isOpen = false;

  void _showDropdown(Offset position) {
    setState(() => isOpen = true);

    // 1. status가 COMPLETED인 데이터만 필터링
    final completedRecordings = widget.recordings
        .where((r) => r['status'] == 'COMPLETED')
        .toList();

    _overlayEntry = OverlayEntry(
      builder: (context) => Stack(
        children: [
          Positioned.fill(
            child: GestureDetector(
              onTap: _hideDropdown,
              child: Container(color: Colors.transparent),
            ),
          ),
          Positioned(
            left: 32,
            top: position.dy + 40,
            child: Material(
              elevation: 6,
              borderRadius: BorderRadius.circular(8),
              child: Container(
                width: 300, // 너비를 조금 넓힘
                constraints: const BoxConstraints(maxHeight: 250), // 최대 높이 지정
                decoration: BoxDecoration(
                  color: Colors.white,
                  borderRadius: BorderRadius.circular(8),
                ),
                child: completedRecordings.isEmpty
                    ? const Padding(
                        padding: EdgeInsets.all(16.0),
                        child: Text("기록이 없습니다."),
                      )
                    : ListView(
                        padding: EdgeInsets.zero,
                        shrinkWrap: true,
                        children: completedRecordings.map((rec) {
                          // 1. 종료 시간(end_at)만 파싱
                          final DateTime end = DateTime.parse(
                            rec['end_at'],
                          ).toLocal();

                          // 2. 날짜 포맷 (예: 2026-05-07)
                          final String dateStr =
                              "${end.year}-${end.month.toString().padLeft(2, '0')}-${end.day.toString().padLeft(2, '0')}";

                          // 3. 종료 시각 포맷 (예: 02:00)
                          final String endTimeStr =
                              "${end.hour.toString().padLeft(2, '0')}:${end.minute.toString().padLeft(2, '0')} 측정 종료";

                          return _DateItem(
                            date: dateStr,
                            timeRange: endTimeStr, // timeRange 자리에 종료 시간 표시
                            onTap: () async {
                              setState(() {
                                // 선택된 텍스트도 종료 시간 기준으로 표시
                                selectedText = '$dateStr $endTimeStr';
                              });
                              _hideDropdown();

                              // 실제 데이터 조회 시에는 rec['session_id'] 등을 활용하세요.
                              print(
                                "Selected Session ID: ${rec['session_id']}",
                              );
                            },
                          );
                        }).toList(),
                      ),
              ),
            ),
          ),
        ],
      ),
    );

    Overlay.of(context).insert(_overlayEntry!);
  }

  void _hideDropdown() {
    _overlayEntry?.remove();
    _overlayEntry = null;
    setState(() => isOpen = false);
  }

  @override
  Widget build(BuildContext context) {
    return Container(
      margin: const EdgeInsets.symmetric(horizontal: 16),
      decoration: BoxDecoration(
        borderRadius: BorderRadius.circular(8),
        color: Colors.white,
      ),
      padding: const EdgeInsets.all(16),
      child: Row(
        mainAxisAlignment: MainAxisAlignment.spaceBetween,
        children: [
          GestureDetector(
            onTapDown: (details) {
              if (_overlayEntry == null) {
                _showDropdown(details.globalPosition);
              } else {
                _hideDropdown();
              }
            },
            child: Container(
              padding: const EdgeInsets.symmetric(horizontal: 16, vertical: 10),
              decoration: BoxDecoration(
                border: Border(bottom: BorderSide(color: Colors.black)),
              ),
              child: Row(
                children: [
                  Text(selectedText ?? '날짜 선택'),
                  const SizedBox(width: 8),
                  Icon(
                    isOpen ? Icons.arrow_drop_up : Icons.arrow_drop_down,
                    color: Colors.black,
                  ),
                ],
              ),
            ),
          ),

          const SizedBox(width: 16),

          ElevatedButton.icon(
            onPressed: widget.onLoadCsv,
            icon: const Icon(Icons.refresh),
            label: const Text('CSV 파일 불러오기(임시)'),
            style: ElevatedButton.styleFrom(
              minimumSize: const Size(180, 50),
              backgroundColor: const Color(0xFF005FAA),
              foregroundColor: Colors.white,
              padding: const EdgeInsets.symmetric(horizontal: 16, vertical: 12),
              shape: RoundedRectangleBorder(
                borderRadius: BorderRadius.circular(8),
              ),
            ),
          ),
        ],
      ),
    );
  }
}

class _DateItem extends StatelessWidget {
  final String date;
  final String timeRange;
  final VoidCallback onTap;

  const _DateItem({
    required this.date,
    required this.timeRange,
    required this.onTap,
  });

  @override
  Widget build(BuildContext context) {
    return InkWell(
      onTap: onTap,
      child: Container(
        padding: const EdgeInsets.symmetric(horizontal: 12, vertical: 10),
        child: Row(
          children: [
            Text(date, style: const TextStyle(fontWeight: FontWeight.w500)),

            const SizedBox(width: 8),
            Text(timeRange, style: const TextStyle(color: Colors.grey)),
          ],
        ),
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
