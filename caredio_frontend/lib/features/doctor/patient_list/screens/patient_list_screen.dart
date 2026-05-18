import 'dart:convert';

import 'package:caredio_frontend/features/doctor/layout/desktop_layout.dart';
import 'package:caredio_frontend/shared/dio/dio_client.dart';
import 'package:flutter/material.dart';
import 'package:local_notifier/local_notifier.dart';
import 'package:web_socket_channel/web_socket_channel.dart';
import 'package:window_manager/window_manager.dart';
import '../widgets/patient_card.dart';
import 'package:go_router/go_router.dart';

Future<dynamic> fetchPatientLists() async {
  try {
    // 실제 API 구조에 맞게 patientId를 쿼리 파라미터로 전달
    final response = await dio.get('/api/v1/assignments');
    return response.data;
  } catch (e) {
    print('Error fetching data: $e');
    return null;
  }
}

Future<dynamic> fetchAlerts() async {
  try {
    final response = await dio.get('/api/v1/alerts');
    return response.data;
  } catch (e) {
    print('Error fetching alerts: $e');
    return null;
  }
}

Future<void> markAlertAsRead(int alertId) async {
  try {
    await dio.patch('/api/v1/alerts/$alertId/read');
  } catch (e) {
    print('읽음 처리 실패: $e');
  }
}

class PatientListScreen extends StatefulWidget {
  const PatientListScreen({super.key});

  @override
  State<PatientListScreen> createState() => _PatientListScreenState();
}

class _PatientListScreenState extends State<PatientListScreen> {
  String query = '';
  List<dynamic> serverPatients = [];
  bool isLoading = true;

  bool isAlertExpanded = true;

  Map<String, List<dynamic>> groupedAlerts = {};

  WebSocketChannel? _channel;

  @override
  void initState() {
    super.initState();
    // 화면에 진입하자마자 딱 한 번 실행
    _loadData();
    _connectAlertSocket();
  }

  @override
  void dispose() {
    _channel?.sink.close();
    super.dispose();
  }

  void _loadData() async {
    setState(() => isLoading = true);

    final patientResult = await fetchPatientLists();
    final alertResult = await fetchAlerts();

    if (patientResult != null && patientResult['status'] == 'success') {
      serverPatients = patientResult['data']['items'];
    }

    if (alertResult != null && alertResult['status'] == 'success') {
      final fetchedAlerts = alertResult['data']['alerts'] ?? [];

      groupedAlerts.clear();

      for (final alert in fetchedAlerts) {
        final patientId = alert['patient_id'].toString();

        groupedAlerts.putIfAbsent(patientId, () => []);

        groupedAlerts[patientId]!.add(alert);
      }
    }
    setState(() => isLoading = false);
  }

  void _connectAlertSocket() {
    const doctorId = 1;

    _channel = WebSocketChannel.connect(
      Uri.parse('ws://api.ssafywte.site/api/v1/alerts/ws/doctors/$doctorId'),
    );

    _channel!.stream.listen(
      (event) {
        try {
          final decoded = jsonDecode(event);

          final eventType = decoded['event_type'];

          // 연결 직후 snapshot
          if (eventType == 'DOCTOR_SNAPSHOT') {
            print('doctor snapshot 수신');
          }

          // 새 알림
          if (eventType == 'ALERT_CREATED') {
            final data = decoded['data'];

            final newAlert = {
              'alert_id': data['alert_id'],
              'alert_type': 'PREICTAL',
              'alert_level': data['alert_level'],
              'title': data['title'],
              'message': data['message'],
              'status': 'CREATED',
              'patient_id': data['patient_id'],
              'triggered_at': data['occurred_at'],
              'read_at': null,
            };

            final patientId = data['patient_id'].toString();

            groupedAlerts.putIfAbsent(patientId, () => []);

            final exists = groupedAlerts[patientId]!.any(
              (a) => a['alert_id'] == data['alert_id'],
            );

            final notification = LocalNotification(
              title: data['title'],
              body: data['message'],
            );
            final GlobalKey<NavigatorState> navigatorKey =
                GlobalKey<NavigatorState>();
            notification.onClick = () async {
              await windowManager.show();
              await windowManager.focus();

              navigatorKey.currentContext?.goNamed(
                'detail',
                pathParameters: {'id': patientId},
              );
            };

            notification.show();

            if (exists) return;

            setState(() {
              groupedAlerts[patientId]!.insert(0, newAlert);

              // 최대 30개만 유지
              if (groupedAlerts[patientId]!.length > 30) {
                groupedAlerts[patientId]!.removeLast();
              }
            });
          }
        } catch (e) {
          print('웹소켓 파싱 오류: $e');
        }
      },

      onError: (e) {
        print('웹소켓 오류: $e');
      },

      onDone: () {
        print('웹소켓 연결 종료');
      },
    );
  }

  @override
  Widget build(BuildContext context) {
    const double cardWidth = 220;
    const double spacing = 16;
    final maxWidth = (cardWidth * 4) + (spacing * 3);

    final filteredNormal = serverPatients
        .where((p) {
          final name = p['name']?.toString().toLowerCase() ?? '';
          return name.contains(query.toLowerCase());
        })
        .map(
          (p) => {
            'id': p['patient_id'].toString(),
            'name': p['name'].toString(),
          },
        )
        .toList();

    final unreadCount = groupedAlerts.values
        .expand((e) => e)
        .where((a) => a['read_at'] == null)
        .length;

    return DesktopLayout(
      child: isLoading
          ? const Center(child: CircularProgressIndicator())
          : LayoutBuilder(
              builder: (context, constraints) {
                return SingleChildScrollView(
                  physics: const AlwaysScrollableScrollPhysics(),
                  child: ConstrainedBox(
                    constraints: BoxConstraints(
                      minHeight: constraints.maxHeight,
                    ),
                    // [변경 포인트 1] Center 대신 Align을 사용하여 상단 중앙에 배치
                    child: Align(
                      alignment: Alignment.topCenter,
                      child: ConstrainedBox(
                        constraints: BoxConstraints(maxWidth: maxWidth),
                        child: Padding(
                          // 상단 여백을 주어 너무 붙지 않게 조절
                          padding: const EdgeInsets.symmetric(vertical: 40),
                          child: Column(
                            // [변경 포인트 2] 위에서부터 쌓이도록 설정
                            mainAxisAlignment: MainAxisAlignment.start,
                            crossAxisAlignment: CrossAxisAlignment.start,
                            children: [
                              ElevatedButton(
                                onPressed: () async {
                                  final res = await dio.post(
                                    '/alerts/test',
                                    data: {'patient_id': 1, 'score': 0.9},
                                  );
                                  print(res);
                                },
                                child: Text('테스트'),
                              ),

                              const SizedBox(height: 16),
                              Theme(
                                data: Theme.of(context).copyWith(
                                  dividerColor: Colors.transparent,
                                  splashColor: Colors.transparent,
                                  highlightColor: Colors.transparent,
                                ),
                                child: ExpansionTile(
                                  initiallyExpanded: isAlertExpanded,
                                  onExpansionChanged: (value) {
                                    setState(() {
                                      isAlertExpanded = value;
                                    });
                                  },
                                  tilePadding: EdgeInsets.zero,
                                  childrenPadding: EdgeInsets.zero,
                                  leading: const Icon(Icons.notifications),
                                  title: Row(
                                    children: [
                                      const Text(
                                        'All Notifications',
                                        style: TextStyle(
                                          fontSize: 18,
                                          fontWeight: FontWeight.bold,
                                        ),
                                      ),

                                      const SizedBox(width: 10),

                                      if (unreadCount > 0)
                                        Container(
                                          padding: const EdgeInsets.symmetric(
                                            horizontal: 10,
                                            vertical: 4,
                                          ),

                                          decoration: BoxDecoration(
                                            color: Colors.red,
                                            borderRadius: BorderRadius.circular(
                                              999,
                                            ),
                                          ),

                                          child: Text(
                                            unreadCount.toString(),

                                            style: const TextStyle(
                                              color: Colors.white,
                                              fontSize: 12,
                                              fontWeight: FontWeight.bold,
                                            ),
                                          ),
                                        ),
                                    ],
                                  ),
                                  children: [
                                    const SizedBox(height: 10),
                                    const Divider(),

                                    const SizedBox(height: 20),

                                    if (groupedAlerts.isNotEmpty)
                                      ...groupedAlerts.entries.map((entry) {
                                        final patientId = entry.key;
                                        final patientAlerts = entry.value;

                                        patientAlerts.sort((a, b) {
                                          final aCritical =
                                              a['alert_level'] == 'CRITICAL';
                                          final bCritical =
                                              b['alert_level'] == 'CRITICAL';

                                          if (aCritical == bCritical) return 0;
                                          return aCritical ? -1 : 1;
                                        });

                                        final latestAlert = patientAlerts.first;

                                        final matchedPatient = serverPatients
                                            .firstWhere(
                                              (p) =>
                                                  p['patient_id'].toString() ==
                                                  patientId,
                                              orElse: () => null,
                                            );

                                        final patientName =
                                            matchedPatient != null
                                            ? matchedPatient['name']
                                            : '알 수 없는 환자';

                                        final unreadCountPerPatient =
                                            patientAlerts
                                                .where(
                                                  (a) => a['read_at'] == null,
                                                )
                                                .length;

                                        final isCritical =
                                            latestAlert['alert_level'] ==
                                            'CRITICAL';

                                        final triggeredAt = DateTime.tryParse(
                                          latestAlert['triggered_at'] ?? '',
                                        );

                                        final formattedTime =
                                            triggeredAt != null
                                            ? '${triggeredAt.hour.toString().padLeft(2, '0')}:'
                                                  '${triggeredAt.minute.toString().padLeft(2, '0')}'
                                            : '';

                                        return Theme(
                                          data: Theme.of(context).copyWith(
                                            dividerColor: Colors.transparent,
                                          ),

                                          child: ExpansionTile(
                                            tilePadding: EdgeInsets.zero,
                                            childrenPadding: EdgeInsets.zero,

                                            leading: Icon(
                                              isCritical
                                                  ? Icons.warning_rounded
                                                  : Icons.notifications_active,
                                              color: isCritical
                                                  ? Colors.red
                                                  : Colors.orange,
                                            ),

                                            title: Row(
                                              children: [
                                                Expanded(
                                                  child: Text(
                                                    patientName,
                                                    style: const TextStyle(
                                                      fontWeight:
                                                          FontWeight.bold,
                                                      fontSize: 16,
                                                    ),
                                                  ),
                                                ),

                                                if (unreadCountPerPatient > 0)
                                                  Container(
                                                    padding:
                                                        const EdgeInsets.symmetric(
                                                          horizontal: 10,
                                                          vertical: 4,
                                                        ),

                                                    decoration: BoxDecoration(
                                                      color: Colors.red,
                                                      borderRadius:
                                                          BorderRadius.circular(
                                                            999,
                                                          ),
                                                    ),

                                                    child: Text(
                                                      unreadCountPerPatient
                                                          .toString(),
                                                      style: const TextStyle(
                                                        color: Colors.white,
                                                        fontSize: 12,
                                                        fontWeight:
                                                            FontWeight.bold,
                                                      ),
                                                    ),
                                                  ),
                                              ],
                                            ),

                                            subtitle: Padding(
                                              padding: const EdgeInsets.only(
                                                top: 6,
                                              ),

                                              child: Text(
                                                latestAlert['message'] ?? '',
                                                maxLines: 1,
                                                overflow: TextOverflow.ellipsis,
                                              ),
                                            ),

                                            children: [
                                              const SizedBox(height: 12),

                                              ...patientAlerts.map((alert) {
                                                final isRead =
                                                    alert['read_at'] != null;

                                                final isCritical =
                                                    alert['alert_level'] ==
                                                    'CRITICAL';

                                                final time = DateTime.tryParse(
                                                  alert['triggered_at'] ?? '',
                                                );

                                                final formatted = time != null
                                                    ? '${time.hour.toString().padLeft(2, '0')}:'
                                                          '${time.minute.toString().padLeft(2, '0')}:'
                                                          '${time.second.toString().padLeft(2, '0')}'
                                                    : '';

                                                return InkWell(
                                                  borderRadius:
                                                      BorderRadius.circular(12),

                                                  onTap: () async {
                                                    final alertId =
                                                        alert['alert_id'];

                                                    await markAlertAsRead(
                                                      alertId,
                                                    );

                                                    setState(() {
                                                      alert['read_at'] =
                                                          DateTime.now()
                                                              .toIso8601String();
                                                    });

                                                    context.goNamed(
                                                      'detail',
                                                      pathParameters: {
                                                        'id': patientId,
                                                      },
                                                    );
                                                  },

                                                  child: Opacity(
                                                    opacity: isRead ? 0.5 : 1,

                                                    child: Container(
                                                      margin:
                                                          const EdgeInsets.only(
                                                            bottom: 10,
                                                          ),
                                                      padding:
                                                          const EdgeInsets.all(
                                                            14,
                                                          ),

                                                      decoration: BoxDecoration(
                                                        borderRadius:
                                                            BorderRadius.circular(
                                                              12,
                                                            ),

                                                        color: isCritical
                                                            ? Colors.red
                                                                  .withOpacity(
                                                                    0.06,
                                                                  )
                                                            : Colors.orange
                                                                  .withOpacity(
                                                                    0.06,
                                                                  ),

                                                        border: Border.all(
                                                          color: isCritical
                                                              ? Colors.red
                                                              : Colors.orange,
                                                        ),
                                                      ),

                                                      child: Row(
                                                        children: [
                                                          Expanded(
                                                            child: Column(
                                                              crossAxisAlignment:
                                                                  CrossAxisAlignment
                                                                      .start,

                                                              children: [
                                                                Text(
                                                                  alert['message'] ??
                                                                      '',
                                                                ),

                                                                const SizedBox(
                                                                  height: 6,
                                                                ),

                                                                Text(
                                                                  formatted,
                                                                  style: const TextStyle(
                                                                    color: Colors
                                                                        .grey,
                                                                    fontSize:
                                                                        12,
                                                                  ),
                                                                ),
                                                              ],
                                                            ),
                                                          ),

                                                          if (!isRead)
                                                            const Padding(
                                                              padding:
                                                                  EdgeInsets.only(
                                                                    left: 8,
                                                                  ),
                                                              child: Icon(
                                                                Icons.circle,
                                                                size: 10,
                                                                color:
                                                                    Colors.blue,
                                                              ),
                                                            ),
                                                        ],
                                                      ),
                                                    ),
                                                  ),
                                                );
                                              }),

                                              const SizedBox(height: 20),
                                            ],
                                          ),
                                        );
                                      })
                                    else
                                      const Padding(
                                        padding: EdgeInsets.symmetric(
                                          vertical: 20,
                                        ),
                                        child: Text(
                                          '알림이 없습니다.',
                                          style: TextStyle(color: Colors.grey),
                                        ),
                                      ),

                                    const SizedBox(height: 20),
                                  ],
                                ),
                              ),

                              if (!isLoading) const SizedBox(height: 20),
                              Padding(
                                padding: const EdgeInsets.symmetric(
                                  horizontal: 8,
                                ),
                                child: Row(
                                  mainAxisAlignment:
                                      MainAxisAlignment.spaceBetween,
                                  children: [
                                    const Row(
                                      children: [
                                        Icon(Icons.groups),
                                        SizedBox(width: 8),
                                        Text(
                                          'All Patients',
                                          style: TextStyle(
                                            fontSize: 18,
                                            fontWeight: FontWeight.bold,
                                          ),
                                        ),
                                      ],
                                    ),
                                  ],
                                ),
                              ),

                              const SizedBox(height: 10),
                              const Divider(),
                              const SizedBox(height: 20),

                              // 2. 환자 목록 또는 EmptyView 표시
                              if (filteredNormal.isNotEmpty)
                                _PatientGrid(patients: filteredNormal)
                              else if (!isLoading) // 로딩 중이 아닌데 데이터가 없는 경우만 표시
                                const Padding(
                                  padding: EdgeInsets.symmetric(
                                    vertical: 100,
                                  ), // 적절한 여백
                                  child: _EmptyView(),
                                ),

                              const SizedBox(height: 50),
                            ],
                          ),
                        ),
                      ),
                    ),
                  ),
                );
              },
            ),
    );
  }
}

class _PatientGrid extends StatelessWidget {
  final List<Map<String, String>> patients;
  final bool isCritical;

  const _PatientGrid({required this.patients, this.isCritical = false});

  @override
  Widget build(BuildContext context) {
    const double cardWidth = 220;
    const double spacing = 16;
    final maxWidth = (cardWidth * 4) + (spacing * 3);

    return Align(
      alignment: Alignment.centerLeft,
      child: ConstrainedBox(
        constraints: BoxConstraints(maxWidth: maxWidth),
        child: Wrap(
          spacing: spacing,
          runSpacing: spacing,
          children: patients.map((p) {
            final name = p['name']!;
            final id = p['id']!;

            return SizedBox(
              width: cardWidth,
              child: PatientCard(
                name: name,
                isCritical: isCritical,
                onTap: () {
                  final path = '/patients/$id';
                  print('이동 경로: $path');
                  context.goNamed('detail', pathParameters: {'id': id});
                },
              ),
            );
          }).toList(),
        ),
      ),
    );
  }
}

class _EmptyView extends StatelessWidget {
  const _EmptyView();

  @override
  Widget build(BuildContext context) {
    return Center(
      child: Column(
        mainAxisSize: MainAxisSize.min,
        children: const [
          Icon(Icons.person_off, size: 48, color: Colors.grey),
          SizedBox(height: 8),
          Text('환자가 없습니다', style: TextStyle(color: Colors.grey)),
        ],
      ),
    );
  }
}
