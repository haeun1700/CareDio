import 'dart:async';
import 'dart:convert';
import 'package:caredio_frontend/features/doctor/layout/desktop_layout.dart';
import 'package:caredio_frontend/features/doctor/model/patient_detail_model.dart';
import 'package:caredio_frontend/features/doctor/patient_detail/widgets/graph.dart';
import 'package:caredio_frontend/shared/dio/dio_client.dart';
import 'package:flutter/material.dart';
import 'package:go_router/go_router.dart';
import 'package:web_socket_channel/web_socket_channel.dart';

Future<dynamic> fetchPatientResults() async {
  try {
    final response = await dio.get('/api/v1/results?patient_id=2');
    return response.data;
  } catch (e) {
    print('Error fetching data: $e');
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

  final StreamController<HrvData> _liveController =
      StreamController<HrvData>.broadcast();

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
    'CorrDim',
    'MSE',
  ];

  @override
  void initState() {
    super.initState();
    connectWebSocket();
  }

  void connectWebSocket() {
    final url =
        'wss://api.ssafywte.site/api/v1/results/ws/patients/${widget.patientId}';

    print('[WS] 환자 소켓 연결 시도: $url');
    patientChannel = WebSocketChannel.connect(Uri.parse(url));

    patientChannel!.stream.listen(
      (message) {
        try {
          print('[WS] 환자 소켓 수신: $message');

          final decoded = message is String ? jsonDecode(message) : message;
          final activeSession = decoded['data']?['active_session'];

          if (activeSession == null) {
            print('[WS] 활성 세션 없음');
            return;
          }

          final sessionId = activeSession['session_id'] as int;
          print('[WS] 활성 세션 ID: $sessionId');

          connectResultSocket(sessionId);
        } catch (e) {
          print('[WS] 환자 소켓 처리 오류: $e');
        }
      },
      onDone: () => print('[WS] 환자 소켓 종료'),
      onError: (e) => print('[WS] 환자 소켓 에러: $e'),
    );
  }

  void connectResultSocket(int sessionId) {
    if (resultChannel != null) {
      print('[WS] 결과 소켓 이미 연결됨, 중복 방지');
      return;
    }

    final url = 'wss://api.ssafywte.site/api/v1/results/ws/sessions/$sessionId';

    print('[WS] 결과 소켓 연결 시도: $url');
    resultChannel = WebSocketChannel.connect(Uri.parse(url));

    resultChannel!.stream.listen(
      (message) {
        try {
          print('[WS] 결과 소켓 원본: $message');

          if (message is! String || !message.startsWith('{')) {
            print('[WS] JSON 아님, 스킵');
            return;
          }

          final decoded = jsonDecode(message) as Map<String, dynamic>;

          if (decoded['event_type'] != 'ANALYSIS_UPDATE') {
            print('[WS] ANALYSIS_UPDATE 아님: ${decoded['event_type']}');
            return;
          }

          print('[WS] ANALYSIS_UPDATE 파싱 시도');
          final point = HrvData.fromJson(decoded);

          print(
            '[WS] 파싱 성공: measuredAt=${point.measuredAt}, features=${point.features}',
          );

          if (!_liveController.isClosed) {
            _liveController.add(point);
            print('[WS] 스트림에 추가 완료');
          }
        } catch (e, stack) {
          print('[WS] 결과 소켓 오류: $e');
          print(stack);
        }
      },
      onDone: () => print('[WS] 결과 소켓 종료'),
      onError: (e) => print('[WS] 결과 소켓 에러: $e'),
    );
  }

  @override
  void dispose() {
    _liveController.close();
    patientChannel?.sink.close();
    resultChannel?.sink.close();
    super.dispose();
  }

  @override
  Widget build(BuildContext context) {
    return DesktopLayout(
      child: Container(
        color: const Color(0xFFF9F9F9),
        child: Column(
          children: [
            Padding(
              padding: const EdgeInsets.symmetric(horizontal: 16, vertical: 40),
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
                ],
              ),
            ),
            Expanded(
              child: _LiveView(
                stream: _liveController.stream,
                headers: _liveHeaders,
              ),
            ),
          ],
        ),
      ),
    );
  }
}

class _LiveView extends StatefulWidget {
  final Stream<HrvData> stream;
  final List<String> headers;

  const _LiveView({required this.stream, required this.headers});

  @override
  State<_LiveView> createState() => _LiveViewState();
}

class _LiveViewState extends State<_LiveView> {
  final List<HrvData> _liveData = [];
  StreamSubscription<HrvData>? _sub;

  @override
  void initState() {
    super.initState();
    _sub = widget.stream.listen((point) {
      print('[UI] 새 포인트 수신, 총 ${_liveData.length + 1}개');
      if (mounted) setState(() => _liveData.add(point));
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
