import 'package:caredio_frontend/features/doctor/layout/desktop_layout.dart';
import 'package:caredio_frontend/shared/dio/dio_client.dart';
import 'package:flutter/material.dart';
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

class PatientListScreen extends StatefulWidget {
  const PatientListScreen({super.key});

  @override
  State<PatientListScreen> createState() => _PatientListScreenState();
}

class _PatientListScreenState extends State<PatientListScreen> {
  String query = '';

  @override
  void initState() {
    super.initState();
    // 3. 화면에 진입하자마자 딱 한 번 실행됩니다.
    _loadData();
  }

  void _loadData() async {
    print('데이터 로딩 시작...');
    final result = await fetchPatientLists();
    print('디버그 결과 확인: $result');
  }

  @override
  Widget build(BuildContext context) {
    const double cardWidth = 220;
    const double spacing = 16;
    final maxWidth = (cardWidth * 4) + (spacing * 3);

    final criticalPatients = List.generate(
      4,
      (i) => {'id': 'c$i', 'name': '중요환자${i + 1}'},
    );

    final normalPatients = List.generate(
      200,
      (i) => {'id': 'n$i', 'name': '환자${i + 1}'},
    );

    final filteredCritical = criticalPatients
        .where((p) => (p['name'] as String).contains(query))
        .toList();

    final filteredNormal = normalPatients
        .where((p) => (p['name'] as String).contains(query))
        .toList();

    final hasCritical = filteredCritical.isNotEmpty;
    final hasNormal = filteredNormal.isNotEmpty;

    return DesktopLayout(
      child: Container(
        color: const Color(0xFFF9F9F9),
        child: LayoutBuilder(
          builder: (context, constraints) {
            return SingleChildScrollView(
              physics:
                  const AlwaysScrollableScrollPhysics(), // 내용이 적어도 스크롤 가능하게(선택)
              child: ConstrainedBox(
                constraints: BoxConstraints(
                  // 최소 높이를 화면 전체 높이로 설정하여 배경색을 끝까지 채웁니다.
                  minHeight: constraints.maxHeight,
                ),
                child: Center(
                  child: ConstrainedBox(
                    constraints: BoxConstraints(maxWidth: maxWidth),
                    child: Column(
                      crossAxisAlignment: CrossAxisAlignment.start,
                      children: [
                        Padding(
                          padding: const EdgeInsets.symmetric(
                            horizontal: 16,
                            vertical: 20,
                          ),
                          child: Column(
                            crossAxisAlignment: CrossAxisAlignment.start,
                            children: const [
                              Text(
                                'Patient Overview',
                                style: TextStyle(
                                  fontSize: 40,
                                  fontWeight: FontWeight.bold,
                                ),
                              ),
                              Text(
                                'Priority status monitoring',
                                style: TextStyle(color: Colors.grey),
                              ),
                            ],
                          ),
                        ),

                        if (hasCritical) ...[
                          Row(
                            children: [
                              Icon(Icons.priority_high, color: Colors.red),
                              SizedBox(width: 6),
                              Text(
                                'Important Patients',
                                style: TextStyle(
                                  fontSize: 18,
                                  fontWeight: FontWeight.bold,
                                  color: Colors.red,
                                ),
                              ),
                            ],
                          ),

                          const SizedBox(height: 12),
                          _PatientGrid(
                            patients: filteredCritical,
                            isCritical: true,
                          ),
                          const SizedBox(height: 32),
                        ],

                        if (hasNormal) ...[
                          const SizedBox(height: 20),
                          Padding(
                            padding: const EdgeInsets.symmetric(horizontal: 8),
                            child: Row(
                              mainAxisAlignment: MainAxisAlignment.spaceBetween,
                              children: [
                                const Row(
                                  children: [
                                    Icon(Icons.groups),
                                    SizedBox(width: 6),
                                    Text(
                                      'All Patients',
                                      style: TextStyle(
                                        fontSize: 18,
                                        fontWeight: FontWeight.bold,
                                      ),
                                    ),
                                  ],
                                ),

                                SizedBox(
                                  width: 250,
                                  height: 40,
                                  child: TextField(
                                    decoration: InputDecoration(
                                      hintText: 'Search patients...',
                                      prefixIcon: const Icon(Icons.search),
                                      contentPadding:
                                          const EdgeInsets.symmetric(
                                            vertical: 0,
                                          ),
                                      border: OutlineInputBorder(
                                        borderRadius: BorderRadius.circular(8),
                                      ),
                                    ),
                                  ),
                                ),
                              ],
                            ),
                          ),

                          const SizedBox(height: 20),

                          const Divider(),

                          const SizedBox(height: 10),

                          _PatientGrid(patients: filteredNormal),
                          const SizedBox(height: 50),
                        ],
                      ],
                    ),
                  ),
                ),
              ),
            );
          },
        ),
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

    return Center(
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

class _SectionTitle extends StatelessWidget {
  final String title;

  const _SectionTitle({required this.title});

  @override
  Widget build(BuildContext context) {
    return Padding(
      padding: const EdgeInsets.only(bottom: 12),
      child: Align(
        alignment: Alignment.center,
        child: Text(
          title,
          style: const TextStyle(fontSize: 18, fontWeight: FontWeight.bold),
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
