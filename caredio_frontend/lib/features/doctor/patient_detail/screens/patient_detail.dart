import 'dart:async';
import 'dart:convert';
import 'package:caredio_frontend/features/doctor/layout/desktop_layout.dart';
import 'package:caredio_frontend/features/doctor/model/patient_detail_model.dart';
import 'package:caredio_frontend/features/doctor/patient_detail/widgets/graph.dart';
import 'package:caredio_frontend/shared/dio/dio_client.dart';
import 'package:flutter/material.dart';
import 'package:go_router/go_router.dart';
import 'package:web_socket_channel/web_socket_channel.dart';

Timer? _pollingTimer;
final Set<String> _receivedTimes = {};

Future<List<dynamic>> fetchPatientRecordings(String patientId) async {
  try {
    final response = await dio.get('/api/v1/results?patient_id=$patientId');
    if (response.data['status'] == 'success') {
      return response.data['data']['recordings'] ?? [];
    }
    return [];
  } catch (e) {
    print('Error fetching recordings: $e');
    return [];
  }
}

Future<Map<String, dynamic>?> fetchPatientLiveSession(String patientId) async {
  try {
    final response = await dio.get(
      '/api/v1/session/active?patient_id=$patientId',
    );

    if (response.data['status'] == 'success') {
      return response.data['data'];
    }

    return null;
  } catch (e) {
    print('Error fetching session: $e');
    return null;
  }
}

Future<Map<String, dynamic>?> fetchPatientLiveSessionResult(
  int sessionId, {
  int? afterFeatureId,
  int? afterPredictId,
}) async {
  try {
    String url = '/api/v1/results/$sessionId/updates';

    // 커서가 있으면 쿼리파라미터 추가
    if (afterFeatureId != null && afterPredictId != null) {
      url +=
          '?after_feature_id=$afterFeatureId&after_predict_id=$afterPredictId';
    }

    final response = await dio.get(url);
    if (response.data['status'] == 'success') {
      return response.data['data']; // features + predicts + next_cursor 통째로 반환
    }
    return null;
  } catch (e) {
    print('Error fetching session result: $e');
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
  WebSocketChannel? patientChannel;
  WebSocketChannel? resultChannel;

  final StreamController<LiveEvent> _liveController =
      StreamController<LiveEvent>.broadcast();

  int? _currentSessionId;
  int? _afterFeatureId;
  int? _afterPredictId;

  final List<String> _liveHeaders = [
    'MeanNN',
    'SDNN',
    'RMSSD',
    'pNN20',
    'pNN50',
    'LF',
    'HF',
    'LFHF',
    'SD1',
    'SD2',
    'SD1SD2',
    'ApEn',
    'SampEn',
    'DFA1',
    'DFA2',
    'CorrDim',
    'MSE',
  ];

  @override
  void initState() {
    super.initState();
    loadSessionData();

    _pollingTimer = Timer.periodic(
      const Duration(seconds: 5),
      (_) => loadSessionData(),
    );
  }

  void loadSessionData() async {
    try {
      // ✅ 세션 ID가 없을 때만 세션 조회
      if (_currentSessionId == null) {
        final res = await fetchPatientLiveSession(widget.patientId);
        print('Session Info: $res');
        if (res == null) return;

        _currentSessionId = res['session_id'];
      }

      // ✅ 커서 포함해서 호출
      final data = await fetchPatientLiveSessionResult(
        _currentSessionId!,
        afterFeatureId: _afterFeatureId,
        afterPredictId: _afterPredictId,
      );

      if (data == null) return;

      print('Recordings: $data');

      // ✅ next_cursor 저장
      final nextCursor = data['next_cursor'];
      if (nextCursor != null) {
        _afterFeatureId = nextCursor['after_feature_id'];
        _afterPredictId = nextCursor['after_predict_id'];
        print(
          '[Polling] 다음 커서: feature=$_afterFeatureId, predict=$_afterPredictId',
        );
      }

      // ✅ features → HrvData 변환 후 스트림에 추가
      final features = data['features'] as List<dynamic>? ?? [];
      if (features.isNotEmpty) {
        final points = features.map<HrvData>((item) {
          return HrvData(
            measuredAt: DateTime.parse(item['measured_at']),
            features: {
              'MeanNN': item['MeanNN'],
              'SDNN': item['SDNN'],
              'RMSSD': item['RMSSD'],
              'pNN20': item['pNN20'],
              'pNN50': item['pNN50'],
              'LF': item['LF'],
              'HF': item['HF'],
              'LFHF': item['LFHF'],
              'SD1': item['SD1'],
              'SD2': item['SD2'],
              'SD1SD2': item['SD1SD2'],
              'ApEn': item['ApEn'],
              'SampEn': item['SampEn'],
              'DFA1': item['DFA1'],
              'DFA2': item['DFA2'],
              'CorrDim': item['CorrDim'],
              'MSE': item['MSE'],
            },
          );
        }).toList();

        // 첫 호출이면 snapshot, 이후는 일반 업데이트
        final isSnapshot = _afterFeatureId == null || features.length > 10;
        _liveController.add(LiveEvent(points: points, isSnapshot: isSnapshot));
      }

      setState(() {});
    } catch (e) {
      print('Error in sequence: $e');
    }
  }

  @override
  void dispose() {
    _pollingTimer?.cancel();
    _liveController.close();
    patientChannel?.sink.close();
    resultChannel?.sink.close();
    super.dispose();
  }

  // void connectWebSocket() {
  //   final url =
  //       'wss://api.ssafywte.site/api/v1/results/ws/patients/${widget.patientId}';

  //   print('[WS] 환자 소켓 연결 시도: $url');
  //   patientChannel = WebSocketChannel.connect(Uri.parse(url));

  //   patientChannel!.stream.listen(
  //     (message) {
  //       try {
  //         print('[WS] 환자 소켓 수신: $message');

  //         final decoded = message is String ? jsonDecode(message) : message;
  //         final activeSession = decoded['data']?['active_session'];

  //         if (activeSession == null) {
  //           print('[WS] 활성 세션 없음');
  //           return;
  //         }

  //         final sessionId = activeSession['session_id'] as int;
  //         print('[WS] 활성 세션 ID: $sessionId');

  //         connectResultSocket(sessionId);
  //       } catch (e) {
  //         print('[WS] 환자 소켓 처리 오류: $e');
  //       }
  //     },
  //     onDone: () => print('[WS] 환자 소켓 종료'),
  //     onError: (e) => print('[WS] 환자 소켓 에러: $e'),
  //   );
  // }

  // void connectResultSocket(int sessionId) {
  //   if (resultChannel != null) {
  //     print('[WS] 결과 소켓 이미 연결됨, 중복 방지');
  //     return;
  //   }

  //   final url = 'wss://api.ssafywte.site/api/v1/results/ws/sessions/$sessionId';

  //   print('[WS] 결과 소켓 연결 시도: $url');
  //   resultChannel = WebSocketChannel.connect(Uri.parse(url));

  //   resultChannel!.stream.listen((message) {
  //     try {
  //       print('[WS] 결과 소켓 원본: $message');

  //       if (message is! String || !message.startsWith('{')) {
  //         print('[WS] JSON 아님, 스킵');
  //         return;
  //       }

  //       final decoded = jsonDecode(message) as Map<String, dynamic>;
  //       final eventType = decoded['event_type'];

  //       // ===== 초기 스냅샷 처리 =====
  //       if (eventType == 'SESSION_SNAPSHOT') {
  //         print('[WS] SESSION_SNAPSHOT 처리 시작');

  //         final features = decoded['data']?['features'] as List<dynamic>?;

  //         if (features == null || features.isEmpty) {
  //           print('[WS] snapshot feature 없음');
  //           return;
  //         }

  //         final snapshotPoints = features.map<HrvData>((item) {
  //           return HrvData(
  //             measuredAt: DateTime.parse(item['measured_at']),
  //             features: {
  //               'MeanNN': item['MeanNN'],
  //               'SDNN': item['SDNN'],
  //               'RMSSD': item['RMSSD'],
  //               'pNN20': item['pNN20'],
  //               'pNN50': item['pNN50'],
  //               'LF': item['LF'],
  //               'HF': item['HF'],
  //               'LFHF': item['LFHF'],
  //               'SD1': item['SD1'],
  //               'SD2': item['SD2'],
  //               'SD1SD2': item['SD1SD2'],
  //               'ApEn': item['ApEn'],
  //               'SampEn': item['SampEn'],
  //               'DFA1': item['DFA1'],
  //               'DFA2': item['DFA2'],
  //               'CorrDim': item['CorrDim'],
  //               'MSE': item['MSE'],
  //             },
  //           );
  //         }).toList();

  //         _liveController.add(
  //           LiveEvent(points: snapshotPoints, isSnapshot: true),
  //         );

  //         print('[WS] snapshot ${snapshotPoints.length}개 추가 완료');

  //         print('[WS] snapshot ${features.length}개 추가 완료');
  //         return;
  //       }

  //       // ===== 실시간 업데이트 처리 =====
  //       if (eventType != 'ANALYSIS_UPDATE') {
  //         print('[WS] ANALYSIS_UPDATE 아님: $eventType');
  //         return;
  //       }

  //       print('[WS] ANALYSIS_UPDATE 파싱 시도');

  //       final point = HrvData.fromJson(decoded);

  //       print('[WS] 파싱 성공: measuredAt=${point.measuredAt}');

  //       if (!_liveController.isClosed) {
  //         _liveController.add(LiveEvent(points: [point]));
  //         print('[WS] 스트림에 추가 완료');
  //       }
  //     } catch (e, stack) {
  //       print('[WS] 결과 소켓 오류: $e');
  //       print(stack);
  //     }
  //   });
  // }

  @override
  Widget build(BuildContext context) {
    return DesktopLayout(
      child: Container(
        color: const Color(0xFFF9F9F9),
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
                    const Text(
                      'Back to patients',
                      style: TextStyle(
                        fontSize: 16,
                        fontWeight: FontWeight.bold,
                        color: Color(0xFF005FAA),
                      ),
                    ),
                    const SizedBox(width: 32),
                    Text(
                      '환자 (${widget.patientId})',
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
                child: TabBarView(
                  children: [
                    _LiveView(
                      stream: _liveController.stream,
                      headers: _liveHeaders,
                    ),
                    _HistoryView(patientId: widget.patientId),
                  ],
                ),
              ),
            ],
          ),
        ),
      ),
    );
  }
}

class _LiveView extends StatefulWidget {
  final Stream<LiveEvent> stream;
  final List<String> headers;

  const _LiveView({required this.stream, required this.headers});

  @override
  State<_LiveView> createState() => _LiveViewState();
}

class _LiveViewState extends State<_LiveView> {
  final List<HrvData> _liveData = [];
  StreamSubscription<LiveEvent>? _sub;

  @override
  void initState() {
    super.initState();
    _sub = widget.stream.listen((event) {
      if (!mounted) return;

      setState(() {
        if (event.isSnapshot) {
          print('[UI] snapshot ${event.points.length}개 추가');

          _liveData.addAll(event.points);
        } else {
          final point = event.points.first;

          final exists = _liveData.any((e) => e.measuredAt == point.measuredAt);

          if (!exists) {
            _liveData.add(point);
          }
        }

        // 시간순 정렬
        _liveData.sort((a, b) => a.measuredAt.compareTo(b.measuredAt));
      });

      print('[UI] 현재 총 ${_liveData.length}개');
    });
  }

  @override
  void dispose() {
    _sub?.cancel();
    super.dispose();
  }

  @override
  Widget build(BuildContext context) {
    if (_liveData.isEmpty) {
      return const EmptyState(message: '실시간 데이터를 기다리는 중...');
    }

    return ListView.builder(
      padding: const EdgeInsets.all(16),
      itemCount: widget.headers.length,
      itemBuilder: (context, i) {
        final key = widget.headers[i];
        return Padding(
          padding: const EdgeInsets.only(bottom: 24),
          child: Graph(data: _liveData, featureKey: key),
        );
      },
    );
  }
}

class _HistoryView extends StatefulWidget {
  final String patientId;

  const _HistoryView({required this.patientId});

  @override
  State<_HistoryView> createState() => _HistoryViewState();
}

class _HistoryViewState extends State<_HistoryView> {
  List<HrvData> _sessionData = [];

  final List<String> _headers = [
    'MeanNN',
    'SDNN',
    'RMSSD',
    'pNN20',
    'pNN50',
    'LF',
    'HF',
    'LFHF',
    'SD1',
    'SD2',
    'SD1SD2',
    'ApEn',
    'SampEn',
    'DFA1',
    'CorrDim',
    'MSE',
  ];

  List<dynamic> _recordings = [];
  bool _isLoading = true;
  @override
  void initState() {
    super.initState();
    _loadInitialData();
  }

  Future<void> _loadInitialData() async {
    setState(() => _isLoading = true);

    // 외부로 뺀 함수 호출 (전달받은 patientId 사용)
    final data = await fetchPatientRecordings(widget.patientId);

    setState(() {
      _recordings = data;
      _isLoading = false;
    });
  }

  @override
  Widget build(BuildContext context) {
    return Column(
      children: [
        FilterBar(
          recordings: _recordings,
          onSessionLoaded: (data) {
            setState(() {
              _sessionData = data;
            });
          },
        ),
        Expanded(
          child: _sessionData.isEmpty
              ? const EmptyState(message: '분석 이력이 없습니다')
              : ListView(
                  padding: const EdgeInsets.all(16),
                  children: [
                    for (int i = 0; i < _headers.length; i++) ...[
                      Graph(data: _sessionData, featureKey: _headers[i]),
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
  final List<dynamic> recordings;
  final void Function(List<HrvData>) onSessionLoaded;

  const FilterBar({
    super.key,
    required this.recordings,
    required this.onSessionLoaded,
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
                              final res = await dio.get(
                                '/api/v1/results/${rec['session_id']}',
                              );
                              if (res.data['status'] == 'success') {
                                final features =
                                    res.data['data']['features']
                                        as List<dynamic>;
                                final hrvList = features.map<HrvData>((item) {
                                  return HrvData(
                                    measuredAt: DateTime.parse(
                                      item['measured_at'],
                                    ),
                                    features: {
                                      'MeanNN': item['MeanNN'],
                                      'SDNN': item['SDNN'],
                                      'RMSSD': item['RMSSD'],
                                      'pNN20': item['pNN20'],
                                      'pNN50': item['pNN50'],
                                      'LF': item['LF'],
                                      'HF': item['HF'],
                                      'LFHF': item['LFHF'],
                                      'SD1': item['SD1'],
                                      'SD2': item['SD2'],
                                      'SD1SD2': item['SD1SD2'],
                                      'ApEn': item['ApEn'],
                                      'SampEn': item['SampEn'],
                                      'DFA1': item['DFA1'],
                                      'DFA2': item['DFA2'],
                                      'CorrDim': item['CorrDim'],
                                      'MSE': item['MSE'],
                                    },
                                  );
                                }).toList();

                                widget.onSessionLoaded(hrvList);
                              }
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

class LiveEvent {
  final List<HrvData> points;
  final bool isSnapshot;

  LiveEvent({required this.points, this.isSnapshot = false});
}
